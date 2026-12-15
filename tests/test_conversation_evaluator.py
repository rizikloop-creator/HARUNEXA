import json
import tempfile
import unittest
from pathlib import Path

from training.evaluate_conversations import load_conversation_tasks


class ConversationEvaluationTests(unittest.TestCase):
    def test_loads_multi_turn_evaluation_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "conversations.jsonl"
            path.write_text(json.dumps({
                "id": "turn-1",
                "category": "context",
                "messages": [
                    {"role": "user", "content": "O projeto se chama HARUNEXA."},
                    {"role": "assistant", "content": "Entendi."},
                    {"role": "user", "content": "Qual é o nome do projeto?"},
                ],
                "review_criteria": "Identifica HARUNEXA sem inventar.",
            }) + "\\n", encoding="utf-8")
            rows = load_conversation_tasks(path)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["id"], "turn-1")
            self.assertEqual(len(rows[0]["messages"]), 3)

    def test_rejects_duplicate_ids_and_single_turn_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "invalid.jsonl"
            row = {
                "id": "same", "category": "context",
                "messages": [{"role": "user", "content": "Olá"}],
                "review_criteria": "Responde.",
            }
            path.write_text(json.dumps(row) + "\\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "multi-turn"):
                load_conversation_tasks(path)
            path.write_text("\\n".join([json.dumps({**row,"messages":[
                {"role":"user","content":"Olá"},{"role":"assistant","content":"Oi"},{"role":"user","content":"Vamos?"}
            ]})]*2)+"\\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate"):
                load_conversation_tasks(path)


if __name__ == "__main__":
    unittest.main()
