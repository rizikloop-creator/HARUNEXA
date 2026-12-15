import unittest

import torch

from training.model import ModelConfig
from training.serve import (
    EngineConfigurationError,
    GeneratedTextDecodeError,
    HarunexaEngine,
    decode_generated_utf8,
)


class OfflineEvaluationOnlyModel:
    def __init__(self):
        self.training = False

    def eval(self):
        self.training = False
        return self

    def train(self, mode=True):
        self.training = mode
        return self

    def generate(self, tokens, **kwargs):
        suffix_bytes = "Olá".encode("utf-8")
        suffix = torch.tensor(
            [[byte + 1 for byte in suffix_bytes] + [0]],
            dtype=torch.long,
            device=tokens.device,
        )
        return torch.cat((tokens, suffix), dim=1)


class GeneratedUtf8DiagnosticsTests(unittest.TestCase):
    def test_valid_portuguese_utf8_round_trips(self):
        value = "Olá, HARUNEXA! Você está funcionando."
        self.assertEqual(decode_generated_utf8(value.encode("utf-8")), value)

    def test_invalid_continuation_byte_is_reported_without_replacement(self):
        with self.assertRaises(GeneratedTextDecodeError) as caught:
            decode_generated_utf8(b"Oi \xff!")
        error = caught.exception
        self.assertEqual(error.start, 3)
        self.assertEqual(error.invalid_bytes_hex, "ff")
        self.assertIn("invalid", error.reason)

    def test_incomplete_multibyte_sequence_is_reported(self):
        with self.assertRaises(GeneratedTextDecodeError) as caught:
            decode_generated_utf8(b"Ol\xc3")
        error = caught.exception
        self.assertEqual(error.start, 2)
        self.assertEqual(error.invalid_bytes_hex, "c3")
        self.assertIn("unexpected end", error.reason)

    def test_unvalidated_checkpoint_can_generate_only_with_explicit_offline_flag(self):
        engine = HarunexaEngine(
            model=OfflineEvaluationOnlyModel(),
            tokenizer=None,
            config=ModelConfig(
                vocab_size=257, block_size=128, n_layer=1, n_head=1, n_embd=8, dropout=0.0
            ),
            checkpoint_sha256="a" * 64,
            checkpoint_step=15000,
            model_id="legacy-offline-test",
            device=torch.device("cpu"),
            model_architecture="legacy-layernorm-learned-position-v1",
            tokenizer_type="fast-byte-bpe",
            quality_status="not_independently_validated",
        )
        with self.assertRaises(EngineConfigurationError):
            engine.generate([{"role": "user", "content": "Olá"}])

        result = engine.generate(
            [{"role": "user", "content": "Olá"}],
            {"max_new_tokens": 4},
            allow_unvalidated_for_evaluation=True,
        )
        self.assertEqual(result["response"], "Olá")
        self.assertEqual(engine.health()["generation_enabled"], False)
        self.assertTrue(engine.health()["experimental"])

    def test_unvalidated_checkpoint_cannot_generate_chat_response(self):
        engine = HarunexaEngine(
            model=None,
            tokenizer=None,
            config=None,
            checkpoint_sha256="0" * 64,
            checkpoint_step=120,
            model_id="harunexa-smoke-test",
            device=__import__("torch").device("cpu"),
            quality_status="not_conversation_validated",
        )
        with self.assertRaisesRegex(
            EngineConfigurationError, "not passed independent conversational validation"
        ):
            engine.generate([{"role": "user", "content": "Olá"}])


if __name__ == "__main__":
    unittest.main()
