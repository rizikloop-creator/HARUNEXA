"""Test that all final assistant responses in the 33-candidate set are fully covered by windowing with no silent truncation."""
from __future__ import annotations

import json
from pathlib import Path

import unittest

# Import after ensuring path; this test is meant to run from repo root.
try:
    from training.train_sft import prepare_examples
except ImportError:  # pragma: no cover
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from training.train_sft import prepare_examples


def encode_bytes(text: str) -> list[int]:
    return [b + 1 for b in text.encode("utf-8")]


class WindowCompletenessTests(unittest.TestCase):
    def test_all_33_final_answers_are_fully_covered_without_loss(self):
        candidates = Path(__file__).resolve().parents[1] / "data" / "conversations" / "review_queue" / "ptbr_instruction_candidates_v2.jsonl"
        self.assertTrue(candidates.is_file(), "candidates file missing")
        rows = [json.loads(line) for line in candidates.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(rows), 33, "expected exactly 33 conversations")

        block_size = 64  # matches the experimental checkpoint context
        covered_responses = 0
        for row in rows:
            messages = row["messages"]
            self.assertEqual(messages[-1]["role"], "assistant")
            answer = messages[-1]["content"]
            expected_ids = encode_bytes(answer)
            windows = prepare_examples(messages, tokenizer=None, block_size=block_size)
            reconstructed = [tok for w in windows for tok in w["answer_token_ids"]]
            self.assertEqual(reconstructed, expected_ids, f"content loss in {row['id']}")
            self.assertTrue(all(len(w["input_ids"]) <= block_size for w in windows))
            covered_responses += 1

        self.assertEqual(covered_responses, 33)
        # Also confirm no empty windows and that every token appears exactly once.
        total_tokens = sum(len(encode_bytes(r["messages"][-1]["content"])) for r in rows)
        total_covered = sum(
            sum(len(w["answer_token_ids"]) for w in prepare_examples(r["messages"], None, block_size))
            for r in rows
        )
        self.assertEqual(total_covered, total_tokens)


if __name__ == "__main__":
    unittest.main()
