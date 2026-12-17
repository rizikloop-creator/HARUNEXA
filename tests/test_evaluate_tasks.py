from __future__ import annotations

import unittest

from training.evaluate_tasks import decode_completion


class DecodeCompletionTests(unittest.TestCase):
    def test_invalid_legacy_utf8_is_recorded_without_replacement(self):
        # 0xC3 starts a two-byte UTF-8 sequence; the second byte is absent.
        response, diagnostic = decode_completion([0xC3 + 1], tokenizer=None)
        self.assertIsNone(response)
        self.assertEqual(diagnostic["status"], "invalid_utf8")
        self.assertEqual(diagnostic["byte_offset"], 0)
        self.assertEqual(diagnostic["invalid_bytes_hex"], "c3")

    def test_valid_legacy_utf8_is_reported(self):
        response, diagnostic = decode_completion([ord("O") + 1, ord("i") + 1], tokenizer=None)
        self.assertEqual(response, "Oi")
        self.assertEqual(diagnostic["status"], "valid_utf8")


if __name__ == "__main__":
    unittest.main()
