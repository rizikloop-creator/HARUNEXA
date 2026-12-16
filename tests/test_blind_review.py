import json
import tempfile
import unittest
from pathlib import Path

from training.create_blind_review import create_blind_review


class BlindReviewTests(unittest.TestCase):
    def test_packet_hides_model_identity_and_reference_answers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report = root / "report.json"
            output = root / "blind.jsonl"
            report.write_text(json.dumps({
                "checkpoint_sha256": "secret-checkpoint-hash",
                "results": [
                    {
                        "id": "ptbr-001", "category": "portugues", "difficulty": "facil",
                        "prompt": "Explique a diferença entre mas e mais.",
                        "response": "Mas indica oposição; mais indica quantidade.",
                        "reference_answer": "RESPOSTA-OCULTA",
                        "review_criteria": "Distinguir os usos corretamente.",
                    },
                    {
                        "id": "mat-001", "category": "matematica", "difficulty": "facil",
                        "prompt": "Quanto é 2 + 2?",
                        "response": "4",
                        "reference_answer": "4",
                        "review_criteria": "Resultado correto.",
                    },
                ],
            }, ensure_ascii=False), encoding="utf-8")

            result = create_blind_review(report, output, seed=7)
            rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
            serialized = output.read_text(encoding="utf-8")

            self.assertEqual(result["sample_count"], 2)
            self.assertFalse(result["contains_checkpoint_identity"])
            self.assertFalse(result["contains_reference_answers"])
            self.assertNotIn("secret-checkpoint-hash", serialized)
            self.assertNotIn("RESPOSTA-OCULTA", serialized)
            self.assertTrue(all(row["blind_id"].startswith("amostra-") for row in rows))
            self.assertTrue(all(row["human_score"] is None for row in rows))

    def test_duplicate_task_ids_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report = root / "report.json"
            report.write_text(json.dumps({"results": [
                {"id": "same", "prompt": "Pergunta", "response": "Resposta", "review_criteria": "Critério"},
                {"id": "same", "prompt": "Pergunta 2", "response": "Resposta 2", "review_criteria": "Critério"},
            ]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate task id"):
                create_blind_review(report, root / "blind.jsonl")


if __name__ == "__main__":
    unittest.main()
