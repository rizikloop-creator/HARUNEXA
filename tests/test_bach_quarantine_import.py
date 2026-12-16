import json
import tempfile
import unittest
from pathlib import Path

from training.import_bach_quarantine import import_to_quarantine


class BachQuarantineImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.data = self.root / "bach.jsonl"
        self.manifest = self.root / "sources.json"
        self.manifest.write_text(json.dumps({
            "schema_version": 1,
            "sources": [{
                "id": "BACH-ORIGINAL-001",
                "author": "Original project authoring",
                "license": "AI-Generated-Original",
                "training_permission": True,
                "commercial_use_allowed": False,
                "legal_reviewed": False,
            }],
        }), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_imports_only_to_non_trainable_quarantine(self):
        self.data.write_text(json.dumps({
            "user": "Explique RAM e SSD.",
            "assistant": "RAM é memória temporária; SSD é armazenamento.",
            "source_id": "BACH-ORIGINAL-001",
        }, ensure_ascii=False) + "\n", encoding="utf-8")
        rows, report = import_to_quarantine(self.data, self.manifest)
        self.assertEqual(len(rows), 1)
        self.assertEqual(report["status"], "QUARANTINE_CREATED_NOT_TRAINABLE")
        self.assertFalse(rows[0]["review"]["training_eligible"])
        self.assertFalse(rows[0]["review"]["commercial_eligible"])
        self.assertEqual(rows[0]["review"]["rights_status"], "pending_legal_review")
        self.assertIsNone(rows[0]["split"])
        self.assertEqual(rows[0]["family_classification_status"], "pending_human")

    def test_rejects_unknown_source(self):
        self.data.write_text(json.dumps({
            "user": "Pergunta", "assistant": "Resposta", "source_id": "UNKNOWN"
        }) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unknown or missing source_id"):
            import_to_quarantine(self.data, self.manifest)

    def test_rejects_duplicate_content(self):
        row = {"user": "Pergunta", "assistant": "Resposta", "source_id": "BACH-ORIGINAL-001"}
        self.data.write_text(
            json.dumps(row) + "\n" + json.dumps(row) + "\n", encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "duplicate conversation content"):
            import_to_quarantine(self.data, self.manifest)


    def test_rejects_duplicate_record_ids(self):
        rows = [
            {"id": "same-id", "user": "Pergunta A", "assistant": "Resposta A", "source_id": "BACH-ORIGINAL-001"},
            {"id": "same-id", "user": "Pergunta B", "assistant": "Resposta B", "source_id": "BACH-ORIGINAL-001"},
        ]
        self.data.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\\n" for row in rows),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "duplicate record id"):
            import_to_quarantine(self.data, self.manifest)

    def test_rejects_malformed_records(self):
        self.data.write_text("{bad json}\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "invalid JSON"):
            import_to_quarantine(self.data, self.manifest)


if __name__ == "__main__":
    unittest.main()
