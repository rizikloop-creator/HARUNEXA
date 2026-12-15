from __future__ import annotations

import contextlib
import io
import sys
import unittest
from unittest.mock import patch

from training import diagnose_tokenizer, tokenizer_compare


class TokenizerAuthorizationCLITests(unittest.TestCase):
    def _assert_cli_denied_before_read(self, module, argv: list[str], gate_target: str) -> None:
        with patch.object(sys, "argv", argv):
            with patch(gate_target, side_effect=PermissionError("rights are pending")) as gate:
                with patch(f"{module.__name__}.load_texts") as load_texts:
                    with contextlib.redirect_stderr(io.StringIO()):
                        with self.assertRaises(SystemExit) as raised:
                            module.main()
        self.assertEqual(2, raised.exception.code)
        gate.assert_called_once()
        load_texts.assert_not_called()

    def test_bpe_diagnostics_refuse_pending_corpus_before_reading_it(self):
        self._assert_cli_denied_before_read(
            diagnose_tokenizer,
            [
                "diagnose_tokenizer",
                "--train", "train.jsonl",
                "--valid", "validation.jsonl",
                "--test", "test.jsonl",
                "--manifest", "pending-manifest.json",
                "--output", "diagnostics.json",
            ],
            "training.diagnose_tokenizer.validate_training_authorization",
        )

    def test_bpe_comparison_refuses_pending_corpus_before_reading_it(self):
        self._assert_cli_denied_before_read(
            tokenizer_compare,
            [
                "tokenizer_compare",
                "--train", "train.jsonl",
                "--valid", "validation.jsonl",
                "--test", "test.jsonl",
                "--manifest", "pending-manifest.json",
                "--output", "comparison.json",
            ],
            "training.tokenizer_compare.validate_training_authorization",
        )


if __name__ == "__main__":
    unittest.main()
