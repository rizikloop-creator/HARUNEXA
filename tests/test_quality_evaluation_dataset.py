import json
import unittest
from pathlib import Path

from training.evaluate_tasks import build_task_prompt_tokens, load_tasks


class QualityEvaluationDatasetTests(unittest.TestCase):
    def test_benchmark_uses_the_canonical_chat_prompt(self):
        prompt = "Explique, em português brasileiro, como organizar um estudo semanal."
        tokens = build_task_prompt_tokens(prompt, tokenizer=None, block_size=128)
        decoded = bytes(token - 1 for token in tokens).decode("utf-8", errors="strict")
        self.assertLessEqual(len(tokens), 128)
        self.assertIn("USUÁRIO:", decoded)
        self.assertIn(prompt, decoded)
        self.assertTrue(decoded.endswith("HARUNEXA:"))

    def test_portuguese_quality_dataset_is_valid_and_diverse(self):
        path = Path(__file__).parents[1] / "data" / "evaluation" / "ptbr_quality_v1.jsonl"
        tasks = load_tasks(path)
        self.assertEqual(len(tasks), 15)
        self.assertEqual(len({task["id"] for task in tasks}), 15)
        categories = {task["category"] for task in tasks}
        self.assertGreaterEqual(len(categories), 8)
        self.assertTrue(all(task.get("difficulty") == "intermediario" for task in tasks))
        self.assertTrue(all(task.get("review_criteria") for task in tasks))


if __name__ == "__main__":
    unittest.main()
