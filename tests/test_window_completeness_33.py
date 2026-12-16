"""Verify every assistant response in the 33-dialogue pt-BR batch is windowed losslessly."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

try:
    from .sft_fixtures import make_sft_test_conversations, write_sft_test_jsonl
except ImportError:  # unittest discovery with tests/ as the top-level directory
    from sft_fixtures import make_sft_test_conversations, write_sft_test_jsonl

from training.train_sft import (
    encode_no_eos,
    load_sft_examples,
    prepare_conversation_examples,
)


class WindowCompletenessTests(unittest.TestCase):
    def test_all_99_assistant_responses_are_fully_covered_without_loss(self):
        with tempfile.TemporaryDirectory() as tmp:
            candidates = Path(tmp) / "synthetic-sft-fixtures.jsonl"
            write_sft_test_jsonl(candidates, make_sft_test_conversations(33))
            rows = load_sft_examples(candidates)
        self.assertEqual(len(rows), 33, "expected exactly 33 synthetic fixtures")

        block_size = 64  # matches the experimental checkpoint context
        covered_responses = 0
        total_answer_tokens = 0
        total_covered_tokens = 0

        for row in rows:
            responses = [
                message["content"]
                for message in row["messages"]
                if message["role"] == "assistant"
            ]
            self.assertEqual(len(responses), 3, f"unexpected response count in {row['id']}")
            windows = prepare_conversation_examples(
                row["messages"], tokenizer=None, block_size=block_size
            )
            self.assertEqual(
                {window["response_index"] for window in windows},
                set(range(len(responses))),
                f"missing assistant response windows in {row['id']}",
            )

            for response_index, answer in enumerate(responses):
                response_windows = [
                    window for window in windows
                    if window["response_index"] == response_index
                ]
                expected_ids = encode_no_eos(answer, tokenizer=None)
                reconstructed = [
                    token
                    for window in response_windows
                    for token in window["answer_token_ids"]
                ]
                self.assertGreater(len(response_windows), 0)
                self.assertEqual(
                    reconstructed, expected_ids,
                    f"content loss in {row['id']} response {response_index}",
                )
                expected_sha = hashlib.sha256(answer.encode("utf-8")).hexdigest()
                self.assertTrue(
                    all(window["response_sha256"] == expected_sha for window in response_windows)
                )
                self.assertTrue(
                    all(len(window["input_ids"]) <= block_size for window in response_windows)
                )
                covered_responses += 1
                total_answer_tokens += len(expected_ids)
                total_covered_tokens += sum(
                    len(window["answer_token_ids"]) for window in response_windows
                )

        self.assertEqual(covered_responses, 99)
        self.assertEqual(total_covered_tokens, total_answer_tokens)


if __name__ == "__main__":
    unittest.main()
