import unittest

import torch

from training.checkpoint_compat import (
    CURRENT_ARCHITECTURE,
    LEGACY_ARCHITECTURE,
    build_model_for_checkpoint,
    forward_with_optional_cache,
)
from training.legacy_model import LegacyHarunexaGPT
from training.model import HarunexaGPT, ModelConfig


class CheckpointCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.config = ModelConfig(
            vocab_size=257,
            block_size=32,
            n_layer=1,
            n_head=2,
            n_embd=16,
            dropout=0.0,
        )

    def test_legacy_layernorm_checkpoint_loads_strictly(self):
        original = LegacyHarunexaGPT(self.config)
        restored, architecture = build_model_for_checkpoint(
            self.config, original.state_dict(), device=torch.device("cpu")
        )
        self.assertEqual(architecture, LEGACY_ARCHITECTURE)
        self.assertIsInstance(restored, LegacyHarunexaGPT)

        tokens = torch.randint(0, self.config.vocab_size, (2, 8))
        logits, loss, cache = forward_with_optional_cache(restored, tokens, tokens)
        self.assertEqual(tuple(logits.shape), (2, 8, self.config.vocab_size))
        self.assertTrue(torch.isfinite(loss).item())
        self.assertIsNone(cache)

    def test_rope_rmsnorm_checkpoint_loads_strictly(self):
        original = HarunexaGPT(self.config)
        restored, architecture = build_model_for_checkpoint(
            self.config, original.state_dict(), device=torch.device("cpu")
        )
        self.assertEqual(architecture, CURRENT_ARCHITECTURE)
        self.assertIsInstance(restored, HarunexaGPT)

        tokens = torch.randint(0, self.config.vocab_size, (2, 8))
        logits, loss, cache = forward_with_optional_cache(restored, tokens, tokens)
        self.assertEqual(tuple(logits.shape), (2, 8, self.config.vocab_size))
        self.assertTrue(torch.isfinite(loss).item())
        self.assertIsInstance(cache, list)

    def test_mismatched_state_dict_is_not_silently_converted(self):
        legacy = LegacyHarunexaGPT(self.config)
        state = dict(legacy.state_dict())
        state.pop("position_embedding.weight")
        with self.assertRaises(RuntimeError):
            build_model_for_checkpoint(self.config, state, device=torch.device("cpu"))


if __name__ == "__main__":
    unittest.main()
