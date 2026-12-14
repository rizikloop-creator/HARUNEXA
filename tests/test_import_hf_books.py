import tempfile
import unittest
from pathlib import Path

from types import SimpleNamespace

from scripts.import_hf_books import load_allowlist, resolve_dataset_revision, split_for_filename
from scripts.validate_rights_registry import FIELDS

VALID = {
    "filename": "obra.pdf",
    "work_title": "Obra pública",
    "author": "Autor identificado",
    "translator": "",
    "publication_year": "1900",
    "source_url": "https://arquivo.gov.br/obra",
    "work_rights_status": "verified_public_domain",
    "translation_rights_status": "not_applicable",
    "license": "Public-Domain",
    "license_evidence_url": "https://arquivo.gov.br/direitos",
    "training_permission": "yes",
    "commercial_use_permission": "yes",
    "checkpoint_distribution_permission": "yes",
    "attribution_obligations": "Preservar autor, título, edição, fonte e licença nos registros e avisos do projeto.",
    "decision": "approve",
    "reviewed_at": "2026-12-13",
    "reviewer": "revisor-responsavel",
    "rights_note": "Autoria, edição consultada e situação jurídica verificadas na fonte oficial.",
}


class PublicBooksImporterTests(unittest.TestCase):
    def write_registry(self, rows, header=True):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "rights_registry.tsv"
        lines = ["\t".join(FIELDS)] if header else []
        lines.extend("\t".join(row.get(field, "") for field in FIELDS) for row in rows)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def test_split_is_deterministic_and_valid(self):
        first = split_for_filename("obra-publica-001.pdf")
        self.assertEqual(first, split_for_filename("obra-publica-001.pdf"))
        self.assertIn(first, {"train", "validation", "test"})

    def test_dataset_branch_resolves_to_immutable_commit_sha(self):
        class FakeApi:
            def dataset_info(self, dataset_id, revision):
                self.dataset_id = dataset_id
                self.revision = revision
                return SimpleNamespace(sha="a" * 40)

        api = FakeApi()
        resolved = resolve_dataset_revision("main", api)
        self.assertEqual(resolved, "a" * 40)
        self.assertEqual(api.dataset_id, "dataseek/ptbr-books-publicos")
        self.assertEqual(api.revision, "main")

    def test_rejects_unresolved_dataset_revision(self):
        class FakeApi:
            def dataset_info(self, dataset_id, revision):
                return SimpleNamespace(sha="not-a-full-sha")

        with self.assertRaises(ValueError):
            resolve_dataset_revision("main", FakeApi())

    def test_importer_accepts_full_registry_with_header(self):
        allowed = load_allowlist(self.write_registry([VALID]))
        self.assertEqual(allowed["obra.pdf"]["license"], "Public-Domain")
        self.assertEqual(allowed["obra.pdf"]["author"], "Autor identificado")
        self.assertEqual(allowed["obra.pdf"]["translation_rights_status"], "not_applicable")

    def test_rejects_old_six_field_allowlist(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "old.tsv"
        path.write_text(
            "filename\tlicense\tsource_url\tlicense_evidence_url\trights_note\treviewer\n"
            "obra.pdf\tCC0-1.0\thttps://arquivo.gov.br/obra\thttps://arquivo.gov.br/licenca\t"
            "Obra e tradução conferidas na fonte oficial e sem restrições incompatíveis.\trevisor-humano\n",
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
            load_allowlist(path)

    def test_rejects_unapproved_or_incomplete_rights(self):
        with self.assertRaises(ValueError):
            load_allowlist(self.write_registry([dict(VALID, training_permission="no")]))
        with self.assertRaises(ValueError):
            load_allowlist(self.write_registry([dict(VALID, translation_rights_status="unknown")]))

    def test_rejects_duplicate_filename(self):
        with self.assertRaises(ValueError):
            load_allowlist(self.write_registry([VALID, VALID]))

    def test_empty_registry_is_rejected(self):
        with self.assertRaises(ValueError):
            load_allowlist(self.write_registry([]))


if __name__ == "__main__":
    unittest.main()
