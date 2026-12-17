from __future__ import annotations

import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import torch

from training.chat_format import encode_bounded_prompt, format_prompt
from training.model import HarunexaGPT, ModelConfig
from training.train_sft import (
    IGNORE_INDEX, assert_disjoint_splits, collate_examples,
    load_sft_examples, main as train_sft_main, prepare_example, sha256_file,
    validate_conversation,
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

    def test_one_step_sft_writes_separate_checkpoint_and_preserves_base(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = ModelConfig(
                vocab_size=257, block_size=64, n_layer=1, n_head=2, n_embd=16, dropout=0.0
            )
            base_model = HarunexaGPT(config)
            base_path = root / "base.pt"
            torch.save({
                "model_state_dict": base_model.state_dict(),
                "model_config": config.to_dict(),
                "step": 10,
                "sft_steps": 3,
                "tokenizer": {"type": "utf8-byte"},
            }, base_path)
            before_sha = sha256_file(base_path)

            train_path = root / "train.jsonl"
            valid_path = root / "valid.jsonl"
            train_rows = [
                approved_row("train-1", user="Explique água.", answer="Água é H2O.") | {"category": "lingua"},
                approved_row("train-2", user="Defina linguagem.", answer="Linguagem permite comunicação.") | {"category": "lingua"},
                approved_row("train-3", user="Quanto é dois mais dois?", answer="O resultado é quatro.") | {"category": "matematica"},
                approved_row("train-4", user="Quanto é três vezes três?", answer="O resultado é nove.") | {"category": "matematica"},
            ]
            valid_row = approved_row("valid-1", user="O que é o Sol?", answer="O Sol é uma estrela.")
            train_path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in train_rows), encoding="utf-8")
            valid_path.write_text(json.dumps(valid_row, ensure_ascii=False) + "\n", encoding="utf-8")
            output_path = root / "sft.pt"

            arguments = [
                "train_sft", "--checkpoint", str(base_path),
                "--train", str(train_path), "--valid", str(valid_path),
                "--output", str(output_path), "--steps", "1",
                "--batch-size", "1", "--eval-interval", "1", "--device", "cpu",
                "--min-unique-answers-per-category", "2",
                "--max-dominant-answer-share", "1.0",
                "--max-dominant-opening-share", "1.0",
            ]
            with patch.object(sys, "argv", arguments):
                train_sft_main()

            self.assertTrue(output_path.is_file())
            self.assertEqual(sha256_file(base_path), before_sha)
            result = torch.load(output_path, map_location="cpu", weights_only=True)
            self.assertEqual(result["base_checkpoint_sha256"], before_sha)
            self.assertEqual(result["task"], "supervised-fine-tuning-pt-BR-conversations-v1")
            self.assertEqual(result["sft_step"], 1)
            self.assertEqual(result["sft_steps"], 4)
            self.assertEqual(result["sft_data"]["train_examples"], 4)
            self.assertEqual(result["sft_data"]["validation_examples"], 1)
            self.assertTrue(output_path.with_suffix(".metrics.jsonl").is_file())

    def test_sft_and_inference_share_the_same_bounded_prompt(self):
        messages = [
            {"role": "user", "content": "Explique a diferença entre massa e peso."},
            {"role": "assistant", "content": "Massa mede a quantidade de matéria; peso é força gravitacional."},
            {"role": "user", "content": "E na Lua, o que muda?"},
            {"role": "assistant", "content": "A massa permanece; o peso diminui por causa da gravidade menor."},
        ]
        block_size = 96
        answer_ids = [byte + 1 for byte in messages[-1]["content"].encode("utf-8")]
        # The final window also stores EOS, so the shared prompt budget is one token smaller.
        prompt_budget = block_size - len(answer_ids) - 1
        expected_prompt = encode_bounded_prompt(
            messages[:-1],
            lambda value: [byte + 1 for byte in value.encode("utf-8")],
            prompt_budget,
            byte_level=True,
        )
        example = prepare_example(messages, tokenizer=None, block_size=block_size)
        self.assertEqual(example["input_ids"][:len(expected_prompt)], expected_prompt)
        self.assertLessEqual(len(example["input_ids"]), block_size)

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
        logits, _, _ = model(x)
        loss = torch.nn.functional.cross_entropy(
            logits.reshape(-1, 257), y.reshape(-1), ignore_index=IGNORE_INDEX
        )
        self.assertTrue(torch.isfinite(loss).item())


if __name__ == "__main__":
    unittest.main()
