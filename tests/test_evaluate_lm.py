from __future__ import annotations

import math
import unittest

import torch

from training.evaluate_lm import score_stream


class UniformModel(torch.nn.Module):
    def __init__(self, vocab_size: int):
        super().__init__()
        self.vocab_size = vocab_size

    def forward(self, tokens):
        logits = torch.zeros(
            tokens.shape[0], tokens.shape[1], self.vocab_size,
            dtype=torch.float32, device=tokens.device,
        )
        return logits, None, None


class LanguageModelBitsPerByteTests(unittest.TestCase):
    def test_scores_every_text_token_once_and_excludes_eos_targets(self):
        vocab_size = 257
        # Two text windows: [1, 2, EOS] and [3, 4, EOS].
        stream = [1, 2, 0, 3, 4, 0]
        result = score_stream(
            UniformModel(vocab_size),
            stream,
            block_size=8,
            device=torch.device("cpu"),
        )
        self.assertEqual(result["scored_text_tokens"], 4)
        self.assertAlmostEqual(
            result["negative_log_likelihood_nats"],
            4 * math.log(vocab_size),
            places=5,
        )
        self.assertAlmostEqual(
            result["bits_per_token"],
            math.log2(vocab_size),
            places=5,
        )

    def test_sliding_windows_respect_the_configured_context(self):
        vocab_size = 257
        stream = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 0]
        result = score_stream(
            UniformModel(vocab_size),
            stream,
            block_size=8,
            device=torch.device("cpu"),
        )
        self.assertEqual(result["scored_text_tokens"], 10)
        self.assertTrue(math.isfinite(result["negative_log_likelihood_nats"]))


if __name__ == "__main__":
    unittest.main()
