from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from training.audit_language_corpus import audit_corpus, inspect_text


class LanguageCorpusAuditTests(unittest.TestCase):
    def test_inspect_text_flags_extraction_artifacts(self):
        text = ("Uma frase correta. Outra frase com conteúdo. " * 30) + "<p>Livro &#160; teste</p>\ufffd"
        flags, metrics = inspect_text(text)
        self.assertIn("html_tags_present", flags)
        self.assertIn("html_entities_present", flags)
        self.assertIn("unicode_replacement_character", flags)
        self.assertGreater(metrics["words"], 10)
        self.assertGreater(metrics["sentences_heuristic"], 1)

    def test_audit_detects_cross_split_duplicate_content(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths = {}
            rows = {
                "train": [{"text": "Conteúdo de teste com frases legíveis. " * 40,
                           "document_id": "doc-train", "work_title": "Obra A",
                           "source_urls": ["https://example.org/a"], "source_label": "source",
                           "language": "pt", "split": "train"}],
                "validation": [{"text": "Conteúdo de validação com frases legíveis. " * 40,
                                "document_id": "doc-validation", "work_title": "Obra B",
                                "source_urls": ["https://example.org/b"], "source_label": "source",
                                "language": "pt", "split": "validation"}],
                "test": [{"text": "Conteúdo de teste com frases legíveis. " * 40,
                          "document_id": "doc-test", "work_title": "Obra C",
                          "source_urls": ["https://example.org/c"], "source_label": "source",
                          "language": "pt", "split": "test"}],
            }
            for split, records in rows.items():
                paths[split] = root / f"{split}.jsonl"
                paths[split].write_text(
                    "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records),
                    encoding="utf-8",
                )
            # Add a form-feed control character to one validation document.
            validation_rows = rows["validation"]
            validation_rows[0]["text"] += "\f"
            paths["validation"].write_text(
                "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in validation_rows),
                encoding="utf-8",
            )
            report = audit_corpus(paths, review_samples_per_split=1)
            self.assertEqual(report["total_documents"], 3)
            validation_summary = report["splits"]["validation"]
            self.assertEqual(validation_summary["control_codepoint_counts"], {"U+000C UNNAMED": 1})
            candidates = report["flagged_manual_review_candidates"]
            control_candidates = [item for item in candidates if item["control_codepoints"]]
            self.assertEqual(len(control_candidates), 1)
            self.assertIn("control_characters", control_candidates[0]["flags"])
            self.assertIn("U+000C UNNAMED", control_candidates[0]["control_codepoints"])
            self.assertEqual(report["cross_split_exact_duplicate_content_count"], 1)
            self.assertEqual(len(report["manual_review_candidates"]), 3)
            self.assertEqual(report["decision"], "manual_language_and_source_review_required")
            self.assertNotIn("Conteúdo de teste", json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
