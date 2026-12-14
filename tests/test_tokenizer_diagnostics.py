from __future__ import annotations

import unittest

from training.diagnose_tokenizer import measure_split
from training.fast_tokenizer import FastByteBPETokenizer


class TokenizerDiagnosticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tokenizer = FastByteBPETokenizer.train(
            [
                "A língua portuguesa tem acentos e pontuação.",
                "A língua portuguesa tem palavras bonitas.",
                "Coração, ação e informação.",
            ],
            vocab_size=300,
            min_frequency=2,
        )

    def test_measurement_reports_exact_round_trip_and_compression(self):
        texts = ["Ação e coração.", "Informação em português."]
        metrics = measure_split(texts, self.tokenizer, word_sample_limit=20)
        self.assertTrue(metrics["round_trip_exact"])
        self.assertEqual(metrics["exact_round_trip_documents"], 2)
        self.assertGreater(metrics["utf8_bytes"], 0)
        self.assertGreater(metrics["tokens_without_eos"], 0)
        self.assertIsNotNone(metrics["bytes_per_token"])
        self.assertEqual(metrics["word_fragmentation_sample"]["sampled_whitespace_units"], 5)

    def test_empty_split_is_rejected(self):
        with self.assertRaises(ValueError):
            measure_split([], self.tokenizer)


if __name__ == "__main__":
    unittest.main()
