import unittest

from training.tokenizer_compare import compare_vocab_sizes


class TokenizerComparisonTests(unittest.TestCase):
    def test_compares_requested_sizes_on_identical_splits(self):
        train = ["Olá mundo. HARUNEXA aprende português."] * 5
        validation = ["Texto de validação: coração e ação."]
        report = compare_vocab_sizes(
            train, {"validation": validation}, [257, 280, 300]
        )
        self.assertEqual(
            [257, 280, 300],
            [item["requested_vocab_size"] for item in report["results"]],
        )
        for item in report["results"]:
            self.assertIn("validation", item["splits"])
            self.assertEqual(1, item["splits"]["validation"]["documents"])
            self.assertGreater(item["actual_vocab_size"], 0)

    def test_byte_baseline_ratio_is_one_at_base_vocabulary(self):
        report = compare_vocab_sizes(["á", "abc"], {"validation": ["🙂"]}, [257])
        measured = report["results"][0]["splits"]["validation"]
        self.assertEqual(1.0, measured["compression_vs_byte_baseline"])

    def test_evaluation_text_does_not_change_learned_merges(self):
        train = ["casa coração ação"] * 4
        first = compare_vocab_sizes(train, {"validation": ["palavra inédita"]}, [280])
        second = compare_vocab_sizes(train, {"validation": ["outro texto diferente"]}, [280])
        self.assertEqual(
            first["results"][0]["learned_merges"],
            second["results"][0]["learned_merges"],
        )

    def test_rejects_duplicate_or_too_small_vocab_sizes(self):
        with self.assertRaisesRegex(ValueError, "unique"):
            compare_vocab_sizes(["texto"], {}, [280, 280])
        with self.assertRaisesRegex(ValueError, "at least"):
            compare_vocab_sizes(["texto"], {}, [256])


if __name__ == "__main__":
    unittest.main()
