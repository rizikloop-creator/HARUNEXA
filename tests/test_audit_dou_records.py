import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.audit_dou_records import audit_records, official_inlabs_url, text_flags


def dou_row(**overrides):
    row = {
        "id_materia": "12345",
        "article_id": "abc-1",
        "pub_name": "DO1",
        "pub_date": "2026-12-01",
        "art_type": "Decreto",
        "art_category": "Atos do Poder Executivo",
        "art_class": "Decreto",
        "edition_number": "230",
        "page_number": "1",
        "pdf_url": "https://www.in.gov.br/web/dou/-/decreto-exemplo",
        "identifica": "Portaria GM/MDIC No 353, DE 26 DE DEZEMBRO DE 2025",
        "titulo": "Decreto de Exemplo",
        "ementa": "Dispõe sobre um assunto de exemplo.",
        "text": "Este é um texto oficial de exemplo, com conteúdo suficiente para análise.",
        "n_chars": len("Este é um texto oficial de exemplo, com conteúdo suficiente para análise."),
        "n_words": 13,
    }
    row.update(overrides)
    return row


class TestDouRecordAudit(unittest.TestCase):
    def test_detects_email_phone_cpf_and_sensitive_context(self):
        flags = text_flags(
            "Contato teste@example.org telefone (61) 3333-4444 CPF 123.456.789-00."
        )
        self.assertIn("email", flags)
        self.assertIn("phone", flags)
        self.assertIn("formatted_cpf", flags)
        self.assertIn("sensitive_identifier_or_context", flags)

    def test_clean_official_record_is_only_a_human_review_candidate(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dou.jsonl"
            row = dou_row()
            path.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
            report = audit_records(path)
        result = report["records"][0]
        self.assertEqual(result["review_status"], "candidate_for_human_review")
        self.assertFalse(result["training_allowed"])
        self.assertFalse(result["embedding_allowed"])

    def test_privacy_flags_hold_record_without_exposing_body(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dou.jsonl"
            body = "Contato privado teste@example.org. CPF 123.456.789-00."
            path.write_text(json.dumps(dou_row(text=body), ensure_ascii=False) + "\n",
                            encoding="utf-8")
            report = audit_records(path)
        rendered = json.dumps(report, ensure_ascii=False)
        self.assertNotIn("teste@example.org", rendered)
        self.assertNotIn("Contato privado", rendered)
        self.assertEqual(report["records"][0]["review_status"], "hold_review_required")
        self.assertIn("email", report["records"][0]["flags"])
        self.assertIn("formatted_cpf", report["records"][0]["flags"])

    def test_official_legacy_http_viewer_url_is_allowed(self):
        self.assertTrue(official_inlabs_url(
            "http://pesquisa.in.gov.br/imprensa/jsp/visualiza/index.jsp?data=29/12/2025"
        ))
        self.assertFalse(official_inlabs_url("http://example.org/file.pdf"))
        self.assertFalse(official_inlabs_url("https://pesquisa.in.gov.br.evil.test/file.pdf"))

    def test_identifica_is_used_when_titulo_is_blank(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dou.jsonl"
            path.write_text(json.dumps(dou_row(titulo="")) + "\n", encoding="utf-8")
            report = audit_records(path)
        self.assertEqual(report["records"][0]["title"], "Portaria GM/MDIC No 353, DE 26 DE DEZEMBRO DE 2025")

    def test_nonofficial_pdf_url_is_held(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dou.jsonl"
            path.write_text(json.dumps(dou_row(pdf_url="https://example.org/file.pdf")) + "\n",
                            encoding="utf-8")
            report = audit_records(path)
        self.assertIn("pdf_url_not_verified_inlabs_domain", report["records"][0]["issues"])
        self.assertEqual(report["records"][0]["review_status"], "hold_review_required")

    def test_non_dou_section_is_held(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dou.jsonl"
            path.write_text(json.dumps(dou_row(pub_name="DO2")) + "\n", encoding="utf-8")
            report = audit_records(path)
        self.assertIn("outside_DO1_DO1E", report["records"][0]["issues"])

    def test_duplicate_materia_is_flagged(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dou.jsonl"
            rows = [dou_row(article_id="a"), dou_row(article_id="b")]
            path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            report = audit_records(path)
        self.assertEqual(report["duplicate_id_materia_count"], 1)
        self.assertIn("duplicate_id_materia", report["records"][1]["issues"])

    def test_missing_required_fields_are_held(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dou.jsonl"
            path.write_text(json.dumps(dou_row(text="")) + "\n", encoding="utf-8")
            report = audit_records(path)
        self.assertTrue(any(issue.startswith("missing_or_empty") for issue in report["records"][0]["issues"]))

    def test_cli_writes_valid_json_and_never_authorizes_training(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dou.jsonl"
            output = Path(folder) / "report.json"
            path.write_text(json.dumps(dou_row(), ensure_ascii=False) + "\n", encoding="utf-8")
            subprocess.run(
                [sys.executable, "scripts/audit_dou_records.py",
                 "--input", str(path), "--output", str(output)],
                check=True, capture_output=True, text=True,
            )
            raw = output.read_bytes()
        self.assertTrue(raw.endswith(b"\n"))
        parsed = json.loads(raw.decode("utf-8"))
        self.assertEqual(parsed["records_audited"], 1)
        self.assertFalse(parsed["records"][0]["training_allowed"])


if __name__ == "__main__":
    unittest.main()
