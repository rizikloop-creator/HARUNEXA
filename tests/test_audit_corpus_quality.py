import json
import tempfile
import unittest
from pathlib import Path

from scripts.audit_corpus_quality import audit_corpus


class CorpusQualityAuditTests(unittest.TestCase):
    def write_split(self, root, name, rows):
        path = root / f"{name}.jsonl"
        path.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )
        return path

    def make_row(self, text, document_id, split, language="pt-BR"):
        return {
            "text": text,
            "document_id": document_id,
            "source": "https://example.org/source",
            "license": "CC0-1.0",
            "language": language,
            "split": split,
        }

    def test_report_never_contains_text_and_requires_manual_review(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            long_text = ("Texto de exemplo em português brasileiro. " * 40)
            paths = {
                "train": self.write_split(root, "train", [self.make_row(long_text, "doc-a", "train")]),
                "validation": self.write_split(root, "validation", [self.make_row("curto", "doc-b", "validation")]),
                "test": self.write_split(root, "test", [self.make_row(long_text + " conteúdo secreto", "doc-c", "test")]),
            }
            report = audit_corpus(paths)
            rendered = json.dumps(report, ensure_ascii=False)
            self.assertNotIn("Texto de exemplo", rendered)
            self.assertNotIn("conteúdo secreto", rendered)
            self.assertEqual(report["decision"], "manual_review_required")

    def test_detects_cross_split_document_and_exact_content_leakage(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            repeated = "Texto suficientemente longo para avaliação. " * 35
            paths = {
                "train": self.write_split(root, "train", [self.make_row(repeated, "same-doc", "train")]),
                "validation": self.write_split(root, "validation", [self.make_row(repeated, "same-doc", "validation")]),
                "test": self.write_split(root, "test", []),
            }
            report = audit_corpus(paths)
            self.assertEqual(report["cross_split_document_leakage_count"], 1)
            self.assertEqual(report["cross_split_exact_duplicate_content_count"], 1)

    def test_flags_short_text_and_non_ptbr_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            paths = {
                "train": self.write_split(root, "train", [self.make_row("curto", "doc-a", "train", language="pt")]),
                "validation": self.write_split(root, "validation", []),
                "test": self.write_split(root, "test", []),
            }
            report = audit_corpus(paths)
            flags = report["splits"]["train"]["flagged_records"][0]["flags"]
            self.assertIn("text_too_short", flags)
            self.assertIn("language_metadata_not_pt-BR", flags)

    def test_flags_obvious_email_url_and_phone_patterns_without_copying_values(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            text = ("Contato pessoa@example.org https://example.org 44999998888. " * 25)
            paths = {
                "train": self.write_split(root, "train", [self.make_row(text, "doc-a", "train")]),
                "validation": self.write_split(root, "validation", []),
                "test": self.write_split(root, "test", []),
            }
            report = audit_corpus(paths)
            rendered = json.dumps(report, ensure_ascii=False)
            self.assertIn("possible_personal_or_link_pattern", rendered)
            self.assertNotIn("pessoa@example.org", rendered)
            self.assertNotIn("44999998888", rendered)

    def test_rejects_missing_split_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            train = self.write_split(root, "train", [])
            with self.assertRaises(FileNotFoundError):
                audit_corpus({
                    "train": train,
                    "validation": root / "missing.jsonl",
                    "test": train,
                })


if __name__ == "__main__":
    unittest.main()
