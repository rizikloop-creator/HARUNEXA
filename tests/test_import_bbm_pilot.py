import tempfile
import unittest
from pathlib import Path

from scripts.import_bbm_pilot import (
    CANDIDATE_FIELDS,
    PILOT,
    load_candidate_manifest,
    select_approved_candidates,
)
from scripts.validate_rights_registry import FIELDS


VALID_TEMPLATE = {
    "filename": "002038_COMPLETO.pdf",
    "work_title": "Dom Casmurro",
    "author": "Machado de Assis",
    "translator": "",
    "publication_year": "1899",
    "source_url": "https://digital.bbm.usp.br/bitstream/bbm/4828/1/002038_COMPLETO.pdf",
    "work_rights_status": "verified_public_domain",
    "translation_rights_status": "not_applicable",
    "license": "Public-Domain",
    "license_evidence_url": "https://digital.bbm.usp.br/handle/bbm/4828",
    "training_permission": "yes",
    "commercial_use_permission": "yes",
    "checkpoint_distribution_permission": "yes",
    "attribution_obligations": "Preservar autor, título, edição, fonte e licença nos registros e avisos do projeto.",
    "decision": "approve",
    "reviewed_at": "2026-12-13",
    "reviewer": "human-reviewer",
    "rights_note": "Exact edition and source record were examined and approved for the stated use.",
}


class BBMPilotGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.candidates = self.root / "candidates.tsv"
        self.registry = self.root / "rights_registry.tsv"
        candidate_id = "machado_dom_casmurro"
        item = PILOT[candidate_id]
        candidate = {
            "candidate_id": candidate_id,
            "work_title": item["work_title"],
            "author": item["author"],
            "publication_year": item["publication_year"],
            "source_record_url": item["record_url"],
            "repository_catalog_rights": item["catalog_rights"],
            "review_status": "pending_human_review",
            "download_status": "not_downloaded",
            "training_status": "not_authorized",
            "reviewer_notes": "Review the full scan before deciding.",
        }
        self.candidates.write_text(
            "\t".join(CANDIDATE_FIELDS) + "\n"
            + "\t".join(candidate[field] for field in CANDIDATE_FIELDS) + "\n",
            encoding="utf-8",
        )

    def write_registry(self, rows):
        lines = ["\t".join(FIELDS)]
        for row in rows:
            lines.append("\t".join(row.get(field, "") for field in FIELDS))
        self.registry.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def test_pending_shortlist_does_not_authorize_download(self):
        self.write_registry([])
        self.assertEqual(select_approved_candidates(self.candidates, self.registry), [])

    def test_exact_human_approved_document_is_selected(self):
        self.write_registry([VALID_TEMPLATE])
        selected = select_approved_candidates(self.candidates, self.registry)
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0][1]["filename"], "002038_COMPLETO.pdf")

    def test_wrong_source_url_cannot_authorize_candidate(self):
        row = dict(VALID_TEMPLATE, source_url="https://digital.bbm.usp.br/other.pdf")
        self.write_registry([row])
        with self.assertRaises(ValueError):
            select_approved_candidates(self.candidates, self.registry)

    def test_different_edition_metadata_cannot_authorize_candidate(self):
        row = dict(VALID_TEMPLATE, publication_year="1900")
        self.write_registry([row])
        with self.assertRaises(ValueError):
            select_approved_candidates(self.candidates, self.registry)

    def test_unknown_candidate_is_rejected(self):
        text = self.candidates.read_text(encoding="utf-8")
        self.candidates.write_text(text.replace("machado_dom_casmurro", "unknown-work"), encoding="utf-8")
        with self.assertRaises(ValueError):
            load_candidate_manifest(self.candidates)


class ExtractionQualityTests(unittest.TestCase):
    def test_flags_sparse_text_pages_for_manual_review(self):
        from scripts.import_bbm_pilot import assess_extracted_pages

        report = assess_extracted_pages(["Texto curto", "", ""])
        self.assertEqual(report["page_count"], 3)
        self.assertEqual(report["empty_pages"], 2)
        self.assertIn("low_page_text_coverage_review_scanned_pages", report["warnings"])
        self.assertTrue(report["requires_human_sample_review"])

    def test_reports_replacement_and_duplicate_pages(self):
        from scripts.import_bbm_pilot import assess_extracted_pages

        report = assess_extracted_pages(["abc\ufffd", "abc\ufffd"])
        self.assertEqual(report["replacement_characters"], 2)
        self.assertEqual(report["duplicate_nonempty_pages"], 1)
        self.assertIn("replacement_characters_detected_review_encoding", report["warnings"])
        self.assertIn("duplicate_extracted_pages_review_possible_repetition", report["warnings"])

    def test_good_text_still_requires_human_review(self):
        from scripts.import_bbm_pilot import assess_extracted_pages

        page = " ".join(["texto"] * 600)
        report = assess_extracted_pages([page, page + " diferente"])
        self.assertEqual(report["warnings"], [])
        self.assertTrue(report["requires_human_sample_review"])


if __name__ == "__main__":
    unittest.main()



class DownloadSafetyTests(unittest.TestCase):
    def test_rejects_non_https_or_unapproved_host_before_network(self):
        from scripts.import_bbm_pilot import download_pdf

        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "sample.pdf"
            for url in (
                "http://digital.bbm.usp.br/sample.pdf",
                "https://example.com/sample.pdf",
            ):
                with self.subTest(url=url):
                    with self.assertRaises(ValueError):
                        download_pdf(url, destination)
            self.assertFalse(destination.exists())

    def test_rejects_redirect_outside_approved_host(self):
        from unittest.mock import patch
        from scripts.import_bbm_pilot import download_pdf

        class Response:
            def __enter__(self):
                return self
            def __exit__(self, exc_type, exc, traceback):
                return False
            headers = {}
            def geturl(self):
                return "https://example.com/redirected.pdf"
            def read(self, size):
                return b"%PDF-1.7"

        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "sample.pdf"
            with patch("scripts.import_bbm_pilot.urllib.request.urlopen", return_value=Response()):
                with self.assertRaisesRegex(ValueError, "redirected outside"):
                    download_pdf("https://digital.bbm.usp.br/sample.pdf", destination)
            self.assertFalse(destination.exists())

    def test_rejects_non_pdf_response(self):
        from unittest.mock import patch
        from scripts.import_bbm_pilot import download_pdf

        class Response:
            def __enter__(self):
                return self
            def __exit__(self, exc_type, exc, traceback):
                return False
            headers = {}
            def geturl(self):
                return "https://digital.bbm.usp.br/sample.pdf"
            def read(self, size):
                return b"<html>not a pdf</html>"

        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "sample.pdf"
            with patch("scripts.import_bbm_pilot.urllib.request.urlopen", return_value=Response()):
                with self.assertRaisesRegex(ValueError, "not a PDF"):
                    download_pdf("https://digital.bbm.usp.br/sample.pdf", destination)
            self.assertFalse(destination.exists())

    def test_rejects_oversized_response(self):
        from unittest.mock import patch
        from scripts.import_bbm_pilot import download_pdf

        class Response:
            def __enter__(self):
                return self
            def __exit__(self, exc_type, exc, traceback):
                return False
            headers = {}
            def geturl(self):
                return "https://digital.bbm.usp.br/sample.pdf"
            def read(self, size):
                return b"%PDF-" + b"x" * 20

        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "sample.pdf"
            with patch("scripts.import_bbm_pilot.urllib.request.urlopen", return_value=Response()):
                with self.assertRaisesRegex(ValueError, "size limit"):
                    download_pdf("https://digital.bbm.usp.br/sample.pdf", destination, max_bytes=10)
            self.assertFalse(destination.exists())

    def test_valid_pdf_is_hashed_and_identical_repeat_is_idempotent(self):
        import hashlib
        from unittest.mock import patch
        from scripts.import_bbm_pilot import download_pdf

        payload = b"%PDF-1.7\\nminimal test fixture"
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, exc_type, exc, traceback):
                return False
            headers = {"Content-Length": str(len(payload))}
            def geturl(self):
                return "https://digital.bbm.usp.br/sample.pdf"
            def read(self, size):
                return payload

        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "sample.pdf"
            with patch("scripts.import_bbm_pilot.urllib.request.urlopen", return_value=Response()):
                digest, size = download_pdf("https://digital.bbm.usp.br/sample.pdf", destination)
                second_digest, second_size = download_pdf("https://digital.bbm.usp.br/sample.pdf", destination)
            self.assertEqual(digest, hashlib.sha256(payload).hexdigest())
            self.assertEqual((digest, size), (second_digest, second_size))
            self.assertEqual(destination.read_bytes(), payload)
