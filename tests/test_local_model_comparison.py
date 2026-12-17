import json
import tempfile
import unittest
from pathlib import Path

from scripts.compare_local_models import (
    blind_pair,
    build_harunexa_payload,
    build_messages,
    build_qwen_payload,
    read_tasks,
)
import random


class LocalModelComparisonTests(unittest.TestCase):
    def test_task_loader_excludes_reference_answers_and_review_criteria(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "tasks.jsonl"
            source.write_text(json.dumps({
                "id": "task-1",
                "category": "portugues",
                "difficulty": "facil",
                "prompt": "Explique mas e mais.",
                "reference_answer": "RESPOSTA-QUE-NAO-DEVE-SAIR",
                "review_criteria": "CRITERIO-QUE-NAO-DEVE-SAIR",
            }, ensure_ascii=False) + "\n", encoding="utf-8")
            task = read_tasks(source)[0]
        self.assertEqual(task["prompt"], "Explique mas e mais.")
        self.assertNotIn("reference_answer", task)
        self.assertNotIn("review_criteria", task)
        self.assertNotIn("RESPOSTA-QUE-NAO-DEVE-SAIR", json.dumps(task, ensure_ascii=False))

    def test_both_backends_receive_the_same_user_message_and_generation_limits(self):
        messages = build_messages("Quanto é 2 + 2?")
        harunexa = build_harunexa_payload(
            messages, max_tokens=64, temperature=0.2, top_k=40, top_p=0.95, repeat_penalty=1.08
        )
        qwen = build_qwen_payload(
            messages, model="qwen-local", max_tokens=64, temperature=0.2,
            top_k=40, top_p=0.95, repeat_penalty=1.08
        )
        self.assertEqual(harunexa["messages"], qwen["messages"])
        self.assertEqual(messages[0]["role"], "system")
        self.assertEqual(messages[0]["content"], qwen["messages"][0]["content"])
        self.assertEqual(messages[1]["content"], "Quanto é 2 + 2?")
        self.assertEqual(harunexa["options"]["max_new_tokens"], qwen["max_tokens"])
        self.assertEqual(harunexa["options"]["temperature"], qwen["temperature"])
        self.assertEqual(harunexa["options"]["top_k"], qwen["top_k"])
        self.assertEqual(harunexa["options"]["top_p"], qwen["top_p"])
        self.assertEqual(harunexa["options"]["repetition_penalty"], qwen["repeat_penalty"])


    def test_qwen_empty_final_content_is_rejected(self):
        from unittest.mock import patch
        from scripts.compare_local_models import generate_qwen

        response = {"choices": [{"message": {"content": ""}, "finish_reason": "length"}]}
        with patch("scripts.compare_local_models.post_json", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "empty final content"):
                generate_qwen("http://127.0.0.1:8081", {"model": "qwen-local"}, timeout=1)

    def test_blind_pair_outputs_do_not_contain_model_identity(self):
        row, key = blind_pair(
            "Resposta de teste A",
            "Resposta de teste B",
            harunexa_seconds=1.25,
            qwen_seconds=2.5,
            rng=random.Random(17),
            blind_id="blind-001",
        )
        encoded = json.dumps(row, ensure_ascii=False)
        self.assertNotIn("HARUNEXA", encoded)
        self.assertNotIn("Qwen", encoded)
        self.assertIn(key["candidate_a"], {"HARUNEXA", "Qwen3-0.6B"})
        self.assertIn(key["candidate_b"], {"HARUNEXA", "Qwen3-0.6B"})
        self.assertNotEqual(key["candidate_a"], key["candidate_b"])


if __name__ == "__main__":
    unittest.main()
