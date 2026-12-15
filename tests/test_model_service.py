import unittest

import torch

from training.model import ModelConfig
from training.serve import (
    EngineConfigurationError,
    HarunexaEngine,
    InvalidRequestError,
    format_prompt,
    build_prompt_tokens,
    load_engine,
    validate_generation_options,
    validate_messages,
    RequestRateLimiter,
)


class ByteTokenizerStub:
    vocab_size = 257

    def encode(self, text, add_eos=False):
        return [byte + 1 for byte in text.encode("utf-8")]

    def decode(self, token_ids):
        return bytes(token - 1 for token in token_ids if token).decode("utf-8", errors="replace")


class FakeModel:
    def __init__(self):
        self.config = type("Config", (), {"block_size": 64, "vocab_size": 257})()
        self.training = False
        self.received = None

    def eval(self):
        self.training = False
        return self

    def train(self, mode=True):
        self.training = mode
        return self

    def generate(self, tokens, **kwargs):
        self.received = kwargs
        suffix = torch.tensor([[ord("O") + 1, ord("K") + 1, 0]], dtype=torch.long, device=tokens.device)
        return torch.cat((tokens, suffix), dim=1)


class ModelServiceTests(unittest.TestCase):
    def test_validates_messages_and_role_contract(self):
        rows = validate_messages([{"role": "user", "content": "Olá"}])
        self.assertEqual(rows[0]["role"], "user")
        with self.assertRaises(InvalidRequestError):
            validate_messages([{"role": "tool", "content": "não permitido"}])
        with self.assertRaises(InvalidRequestError):
            validate_messages([{"role": "assistant", "content": "sem usuário"}])

    def test_validates_generation_bounds(self):
        self.assertEqual(
            validate_generation_options({"max_new_tokens": 10, "temperature": 0.7, "top_k": 20, "top_p": 0.9, "repetition_penalty": 1.1}),
            {"max_new_tokens": 10, "temperature": 0.7, "top_k": 20, "top_p": 0.9, "repetition_penalty": 1.1},
        )
        with self.assertRaises(InvalidRequestError):
            validate_generation_options({"max_new_tokens": 999})
        with self.assertRaises(InvalidRequestError):
            validate_generation_options({"top_p": 1.1})
        with self.assertRaises(InvalidRequestError):
            validate_generation_options({"repetition_penalty": 0.9})

    def test_prompt_format_preserves_latest_user_message(self):
        prompt = format_prompt([{"role": "user", "content": "Explique a memória"}])
        self.assertIn("Você é HARUNEXA", prompt)
        self.assertIn("USUÁRIO:", prompt)
        self.assertTrue(prompt.endswith("HARUNEXA:"))

    def test_prompt_budget_preserves_system_and_latest_user_turn(self):
        encode = lambda value: [byte + 1 for byte in value.encode("utf-8")]
        decode = lambda values: bytes(token - 1 for token in values).decode("utf-8", errors="replace")
        messages = [
            {"role": "system", "content": "Regras: seja honesto. Fonte recuperada: [FONTE:abc]"},
            {"role": "user", "content": "pergunta antiga " * 20},
            {"role": "assistant", "content": "resposta antiga " * 20},
            {"role": "user", "content": "Qual é a última decisão?"},
        ]
        prompt = build_prompt_tokens(messages, encode, 128)
        decoded = decode(prompt)
        self.assertLessEqual(len(prompt), 128)
        self.assertIn("INSTRUÇÕES:", decoded)
        self.assertIn("Qual é a última decisão?", decoded)

    def test_byte_prompt_truncation_keeps_utf8_boundaries(self):
        encode = lambda value: [byte + 1 for byte in value.encode("utf-8")]
        messages = [
            {"role": "system", "content": "Você é HARUNEXA. Responda com clareza, ação e precisão."},
            {"role": "user", "content": "Explique coração, ação, informação e emoji 🧠 sem cortar caracteres."},
        ]
        prompt = build_prompt_tokens(messages, encode, 64, byte_level=True)
        decoded = bytes(token - 1 for token in prompt).decode("utf-8", errors="strict")
        self.assertLessEqual(len(prompt), 64)
        self.assertTrue(decoded.endswith("HARUNEXA:"))
        self.assertNotIn("\\ufffd", decoded)

    def test_engine_calls_model_and_returns_only_generated_tokens(self):
        model = FakeModel()
        engine = HarunexaEngine(
            model, ByteTokenizerStub(), ModelConfig(vocab_size=257, block_size=64, n_layer=1, n_head=1, n_embd=8),
            checkpoint_sha256="a" * 64, checkpoint_step=3, model_id="unit-test", device=torch.device("cpu"),
            quality_status="conversation_validated",
        )
        result = engine.generate([{"role": "user", "content": "Responda"}], {"max_new_tokens": 3})
        self.assertEqual(result["response"], "OK")
        self.assertEqual(result["model_id"], "unit-test")
        self.assertEqual(result["checkpoint_step"], 3)
        self.assertEqual(model.received["max_new_tokens"], 3)
        self.assertEqual(model.received["top_p"], 0.95)
        self.assertEqual(model.received["repetition_penalty"], 1.08)
        self.assertFalse(model.training)

    def test_loaded_sft_checkpoint_identifies_tuned_stage(self):
        import hashlib
        import tempfile
        from pathlib import Path
        from training.model import HarunexaGPT
        from training.serve import load_engine

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sft.pt"
            config = ModelConfig(vocab_size=257, block_size=32, n_layer=1, n_head=1, n_embd=8, dropout=0.0)
            model = HarunexaGPT(config)
            torch.save({
                "model_state_dict": model.state_dict(),
                "model_config": config.to_dict(),
                "tokenizer": {"type": "utf8-byte"},
                "step": 15000,
                "sft_steps": 120,
            }, path)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            engine = load_engine(path, device_name="cpu", expected_sha256=digest)
            status = engine.health()
            self.assertEqual(status["sft_steps"], 120)
            self.assertTrue(engine.model_id.endswith("-sft120"))

    def test_service_loads_legacy_layernorm_checkpoint(self):
        import hashlib
        import tempfile
        from pathlib import Path

        from training.legacy_model import LegacyHarunexaGPT
        from training.checkpoint_compat import LEGACY_ARCHITECTURE

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "legacy.pt"
            config = ModelConfig(vocab_size=257, block_size=32, n_layer=1, n_head=1, n_embd=8, dropout=0.0)
            model = LegacyHarunexaGPT(config)
            torch.save({
                "model_state_dict": model.state_dict(),
                "model_config": config.to_dict(),
                "tokenizer": {"type": "utf8-byte"},
                "step": 15000,
            }, path)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            engine = load_engine(path, device_name="cpu", expected_sha256=digest)
            self.assertEqual(engine.health()["model_architecture"], LEGACY_ARCHITECTURE)
            self.assertEqual(engine.health()["checkpoint_step"], 15000)

    def test_unvalidated_checkpoint_health_is_explicitly_experimental(self):
        model = FakeModel()
        engine = HarunexaEngine(
            model, ByteTokenizerStub(), ModelConfig(vocab_size=257, block_size=64, n_layer=1, n_head=1, n_embd=8),
            checkpoint_sha256="a" * 64, checkpoint_step=120, model_id="synthetic-smoke", device=torch.device("cpu"),
        )
        self.assertEqual(engine.health()["quality_status"], "not_conversation_validated")
        self.assertTrue(engine.health()["experimental"])

    def test_rate_limiter_allows_configured_requests_then_blocks(self):
        limiter = RequestRateLimiter(max_requests=2, window_seconds=60)
        self.assertTrue(limiter.allow("client-a", now=100.0))
        self.assertTrue(limiter.allow("client-a", now=101.0))
        self.assertFalse(limiter.allow("client-a", now=102.0))
        self.assertTrue(limiter.allow("client-b", now=102.0))
        self.assertTrue(limiter.allow("client-a", now=161.1))

    def test_checkpoint_hash_mismatch_is_rejected_before_loading(self):
        from pathlib import Path
        with self.assertRaises(EngineConfigurationError):
            load_engine(Path(__file__), expected_sha256="0" * 64)


if __name__ == "__main__":
    unittest.main()
