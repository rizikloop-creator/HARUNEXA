from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import torch

from training.chat_format import format_prompt
from training.model import HarunexaGPT, ModelConfig
from training.train_sft import (
    IGNORE_INDEX, assert_disjoint_splits, collate_examples,
    load_sft_examples, prepare_example, validate_conversation,
)


def approved_row(identifier: str, user: str = "Explique fotossíntese.", answer: str = "É o processo pelo qual plantas usam luz para produzir energia química."):
    return {
        "id": identifier, "group_id": "group-" + identifier, "language": "pt-BR",
        "messages": [{"role": "user", "content": user}, {"role": "assistant", "content": answer}],
        "source_id": "harunexa-original-reviewed", "license": "CC0-1.0",
        "rights_status": "verified_license", "rights_evidence_url": "https://example.org/license-record",
        "training_permission": "yes", "commercial_use_permission": "yes",
        "checkpoint_distribution_permission": "yes",
        "attribution_obligations": "No attribution required under the recorded license.",
        "review_status": "approved", "reviewer": "independent-reviewer-1", "reviewed_at": "2026-12-14",
    }


class SFTDataTests(unittest.TestCase):
    def test_shared_chat_prompt_is_open_for_assistant(self):
        result = format_prompt([{"role": "user", "content": "Oi"}])
        self.assertTrue(result.startswith("Você é HARUNEXA"))
        self.assertTrue(result.endswith("HARUNEXA:"))
        self.assertIn("USUÁRIO:\nOi", result)

    def test_rejects_pending_rights_or_review(self):
        row = approved_row("a")
        row["review_status"] = "pending"
        with self.assertRaisesRegex(ValueError, "review_status"):
            validate_conversation(row)
        row = approved_row("b")
        row["commercial_use_permission"] = "unknown"
        with self.assertRaisesRegex(ValueError, "commercial_use_permission"):
            validate_conversation(row)

    def test_requires_ptbr_and_alternating_messages(self):
        row = approved_row("a")
        row["language"] = "pt-PT"
        with self.assertRaisesRegex(ValueError, "pt-BR"):
            validate_conversation(row)
        row = approved_row("b")
        row["messages"].append({"role": "assistant", "content": "Outra resposta"})
        with self.assertRaisesRegex(ValueError, "alternate"):
            validate_conversation(row)

    def test_loads_approved_jsonl_and_rejects_id_leakage(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "train.jsonl"
            path.write_text(json.dumps(approved_row("one"), ensure_ascii=False) + "\n", encoding="utf-8")
            loaded = load_sft_examples(path)
            self.assertEqual(len(loaded), 1)
            with self.assertRaisesRegex(ValueError, "ID leakage"):
                assert_disjoint_splits(loaded, [loaded[0]])

    def test_conversation_group_cannot_cross_splits(self):
        train = [validate_conversation(approved_row("one"))]
        other = approved_row("two", user="Pergunta diferente?", answer="Resposta diferente.")
        other["group_id"] = train[0]["group_id"]
        valid = [validate_conversation(other)]
        with self.assertRaisesRegex(ValueError, "group leakage"):
            assert_disjoint_splits(train, valid)

    def test_masks_prompt_and_keeps_assistant_targets(self):
        row = approved_row("one")
        example = prepare_example(row["messages"], tokenizer=None, block_size=220)
        self.assertLessEqual(len(example["input_ids"]), 220)
        self.assertEqual(len(example["input_ids"]), len(example["target_ids"]))
        self.assertIn(IGNORE_INDEX, example["target_ids"])
        self.assertTrue(any(token != IGNORE_INDEX for token in example["target_ids"]))

    def test_collation_and_masked_model_loss_are_finite(self):
        rows = [
            approved_row("one"),
            approved_row("two", user="Quanto é 2 + 2?", answer="4."),
        ]
        encoded = [prepare_example(row["messages"], tokenizer=None, block_size=220) for row in rows]
        x, y = collate_examples(encoded, torch.device("cpu"))
        model = HarunexaGPT(ModelConfig(
            vocab_size=257, block_size=220, n_layer=1, n_head=2, n_embd=16, dropout=0.0
        ))
        logits, _ = model(x)
        loss = torch.nn.functional.cross_entropy(
            logits.reshape(-1, 257), y.reshape(-1), ignore_index=IGNORE_INDEX
        )
        self.assertTrue(torch.isfinite(loss).item())


if __name__ == "__main__":
    unittest.main()
