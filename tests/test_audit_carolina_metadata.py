import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.audit_carolina_metadata import audit_jsonl, classify_metadata


def tei(license_target="https://creativecommons.org/publicdomain/zero/1.0/",
        license_text="CC0 1.0", availability="free", source_url="https://example.org/work"):
    return f"""<TEI xmlns="http://www.tei-c.org/ns/1.0">
      <teiHeader><fileDesc>
        <titleStmt><title>Obra de Exemplo</title><author>Autora Exemplo</author></titleStmt>
        <publicationStmt><availability status="{availability}">
          <license target="{license_target}">{license_text}</license>
        </availability></publicationStmt>
        <sourceDesc><p><media url="{source_url}" mimeType="text/html"/></p></sourceDesc>
      </fileDesc></teiHeader>
      <text><body><p>Este conteúdo não deve aparecer no relatório.</p></body></text>
    </TEI>"""


class TestCarolinaMetadataAudit(unittest.TestCase):
    def test_cc0_is_only_a_candidate_not_automatically_approved(self):
        result = classify_metadata(tei())
        self.assertEqual(result["license"], "CC0-1.0")
        self.assertEqual(result["review_status"], "candidate_for_human_rights_review")
        self.assertFalse(result["training_allowed"])
        self.assertFalse(result["embedding_allowed"])

    def test_cc_by_nc_is_held_outside_current_allowlist(self):
        result = classify_metadata(tei(
            "https://creativecommons.org/licenses/by-nc/4.0/",
            "CC BY-NC 4.0",
        ))
        self.assertEqual(result["license"], "CC-BY-NC-4.0")
        self.assertEqual(result["review_status"], "hold_license_not_on_current_allowlist")

    def test_public_domain_claim_still_requires_human_review(self):
        result = classify_metadata(tei(
            "https://example.org/original-record",
            "Autorizado para domínio público",
        ))
        self.assertEqual(result["license"], "Public-Domain")
        self.assertEqual(result["review_status"], "candidate_for_human_rights_review")
        self.assertFalse(result["training_allowed"])

    def test_negated_public_domain_claim_is_not_accepted(self):
        result = classify_metadata(tei(
            "https://example.org/original-record",
            "Não é domínio público",
        ))
        self.assertEqual(result["license"], "unknown")
        self.assertEqual(result["review_status"], "hold_license_not_on_current_allowlist")

    def test_non_https_source_url_is_held(self):
        result = classify_metadata(tei(source_url="http://example.org/work"))
        self.assertEqual(result["review_status"], "hold_incomplete_provenance")

    def test_restricted_availability_is_held(self):
        result = classify_metadata(tei(availability="restricted"))
        self.assertEqual(result["review_status"], "hold_access_not_confirmed_free")

    def test_missing_license_is_held(self):
        metadata = tei().replace(
            '<license target="https://creativecommons.org/publicdomain/zero/1.0/">CC0 1.0</license>',
            "",
        )
        result = classify_metadata(metadata)
        self.assertEqual(result["review_status"], "hold_invalid_or_missing_metadata")

    def test_multiple_license_entries_are_held(self):
        metadata = tei().replace(
            "</availability>",
            '<license target="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</license>'
            "</availability>",
        )
        result = classify_metadata(metadata)
        self.assertEqual(result["review_status"], "hold_invalid_or_missing_metadata")

    def test_invalid_xml_is_held_without_raising(self):
        result = classify_metadata("<TEI>")
        self.assertEqual(result["review_status"], "hold_invalid_or_missing_metadata")

    def test_cli_writes_parseable_json_with_real_trailing_newline(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "input.jsonl"
            output = Path(folder) / "audit.json"
            source.write_text(json.dumps({"meta": tei(), "text": "ignored"}) + "\\n",
                              encoding="utf-8")
            subprocess.run(
                [sys.executable, "scripts/audit_carolina_metadata.py",
                 "--input", str(source), "--output", str(output)],
                check=True,
                capture_output=True,
                text=True,
            )
            raw = output.read_bytes()
            self.assertTrue(raw.endswith(b"\\n"))
            self.assertEqual(json.loads(raw.decode("utf-8"))["records_audited"], 1)

    def test_audit_ignores_text_and_never_authorizes_records(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "input.jsonl"
            output = Path(folder) / "audit.json"
            source.write_text(json.dumps({
                "meta": tei(),
                "text": "PRIVATE TEXT MUST NOT BE COPIED",
            }) + "\\n", encoding="utf-8")
            report = audit_jsonl(source)
            output.write_text(json.dumps(report), encoding="utf-8")
            rendered = output.read_text(encoding="utf-8")
            self.assertNotIn("PRIVATE TEXT MUST NOT BE COPIED", rendered)
            self.assertEqual(report["records_audited"], 1)
            self.assertEqual(report["records"][0]["record_index"], 1)
            self.assertFalse(report["records"][0]["training_allowed"])
            self.assertFalse(report["records"][0]["embedding_allowed"])


if __name__ == "__main__":
    unittest.main()
