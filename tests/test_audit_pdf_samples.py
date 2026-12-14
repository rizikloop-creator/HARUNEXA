import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.audit_pdf_samples import (
    audit_pdf,
    choose_sample_pages,
    parse_page_selection,
)


class SampleSelectionTests(unittest.TestCase):
    def test_evenly_spaced_selection_includes_first_and_last(self):
        self.assertEqual(choose_sample_pages(10, 3), [0, 4, 9])

    def test_single_sample_uses_middle_page(self):
        self.assertEqual(choose_sample_pages(8, 1), [4])

    def test_small_document_samples_every_page(self):
        self.assertEqual(choose_sample_pages(3, 9), [0, 1, 2])

    def test_explicit_pages_are_one_based_sorted_and_validated(self):
        self.assertEqual(parse_page_selection("5,1,3", 5), [0, 2, 4])
        with self.assertRaises(ValueError):
            parse_page_selection("1,1", 5)
        with self.assertRaises(ValueError):
            parse_page_selection("0,2", 5)
        with self.assertRaises(ValueError):
            parse_page_selection("x", 5)


class PdfAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.pdf_path = Path(self.temp.name) / "local.pdf"
        self.pdf_path.write_bytes(b"%PDF-test-placeholder")

    def install_reader(self, pages):
        fake_module = types.SimpleNamespace(
            PdfReader=lambda _path, strict=False: types.SimpleNamespace(pages=pages)
        )
        patcher = patch.dict(sys.modules, {"pypdf": fake_module})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_page_report_contains_indexes_metrics_and_sample_snippets(self):
        pages = [
            types.SimpleNamespace(extract_text=lambda: "A" * 120),
            types.SimpleNamespace(extract_text=lambda: ""),
            types.SimpleNamespace(extract_text=lambda: "B" * 160),
            types.SimpleNamespace(extract_text=lambda: "C" * 200),
            types.SimpleNamespace(extract_text=lambda: "D" * 240),
        ]
        self.install_reader(pages)

        report = audit_pdf(self.pdf_path, sample_count=3, snippet_chars=20)

        self.assertEqual(report["sampled_page_numbers"], [1, 3, 5])
        self.assertEqual(report["page_count"], 5)
        self.assertNotIn("source_path", report)
        self.assertEqual(report["empty_pages"], 1)
        self.assertEqual(report["pages"][0]["page_index_zero_based"], 0)
        self.assertEqual(report["pages"][0]["snippet"], "A" * 20)
        self.assertTrue(report["pages"][0]["snippet_truncated"])
        self.assertNotIn("snippet", report["pages"][1])
        self.assertTrue(report["pages"][1]["empty"])
        self.assertTrue(report["requires_human_sample_review"])
        self.assertFalse(report["network_accessed"])
        self.assertFalse(report["corpus_modified"])

    def test_explicit_sample_indexes_are_checked(self):
        self.install_reader([types.SimpleNamespace(extract_text=lambda: "text")])
        with self.assertRaises(ValueError):
            audit_pdf(self.pdf_path, selected_pages=[2])

    def test_page_extraction_exception_is_recorded_not_hidden(self):
        def broken():
            raise ValueError("damaged page")
        self.install_reader([types.SimpleNamespace(extract_text=broken)])

        report = audit_pdf(self.pdf_path)

        self.assertIn("page_text_extraction_failed", report["pages"][0]["warnings"])
        self.assertIn("damaged page", report["pages"][0]["extraction_error"])

    def test_duplicate_pages_and_no_text_pdf_are_flagged(self):
        self.install_reader([
            types.SimpleNamespace(extract_text=lambda: "same text " * 20),
            types.SimpleNamespace(extract_text=lambda: "same text " * 20),
        ])
        report = audit_pdf(self.pdf_path)
        self.assertEqual(report["duplicate_nonempty_pages"], 1)
        self.assertIn("duplicate_nonempty_pages_detected", report["warnings"])

        self.install_reader([types.SimpleNamespace(extract_text=lambda: "")])
        empty_report = audit_pdf(self.pdf_path)
        self.assertIn(
            "no_extractable_text_possible_image_only_pdf", empty_report["warnings"]
        )

    def test_missing_pdf_is_rejected(self):
        with self.assertRaises(FileNotFoundError):
            audit_pdf(Path(self.temp.name) / "missing.pdf")


if __name__ == "__main__":
    unittest.main()
