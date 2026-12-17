import unittest

from training.data import EOS_ID
from training.evaluate_tasks import generation_diagnostics


class GenerationDiagnosticsTests(unittest.TestCase):
    def test_records_eos_position(self):
        result = generation_diagnostics([11, 12, EOS_ID, 99], max_new_tokens=128)
        self.assertEqual(result["stop_reason"], "eos")
        self.assertTrue(result["eos_emitted"])
        self.assertEqual(result["eos_token_index"], 2)
        self.assertEqual(result["tokens_before_eos"], 2)
        self.assertFalse(result["reached_max_new_tokens"])

    def test_records_generation_limit_without_eos(self):
        result = generation_diagnostics([11, 12, 13, 14], max_new_tokens=4)
        self.assertEqual(result["stop_reason"], "max_new_tokens")
        self.assertFalse(result["eos_emitted"])
        self.assertIsNone(result["eos_token_index"])
        self.assertTrue(result["reached_max_new_tokens"])

    def test_unknown_stop_when_generation_short_without_eos(self):
        result = generation_diagnostics([11, 12], max_new_tokens=128)
        self.assertEqual(result["stop_reason"], "unknown")
        self.assertFalse(result["reached_max_new_tokens"])

    def test_rejects_invalid_token_values(self):
        with self.assertRaisesRegex(ValueError, "non-negative"):
            generation_diagnostics([11, -1], max_new_tokens=10)

    def test_rejects_nonpositive_budget(self):
        with self.assertRaisesRegex(ValueError, "max_new_tokens"):
            generation_diagnostics([], max_new_tokens=0)


if __name__ == "__main__":
    unittest.main()
