import tempfile
import unittest
from pathlib import Path

from scripts.import_hf_books import load_allowlist
from scripts.validate_rights_registry import FIELDS, export_allowlist, validate_registry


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


class RightsRegistryTests(unittest.TestCase):
    def write_registry(self, rows):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "registry.tsv"
        lines = ["\t".join(FIELDS)]
        for row in rows:
            lines.append("\t".join(row.get(field, "") for field in FIELDS))
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path, Path(temp.name)

    def test_valid_document_is_approved(self):
        path, _ = self.write_registry([VALID])
        approved, errors = validate_registry(path)
        self.assertEqual(errors, [])
        self.assertEqual(len(approved), 1)

    def test_translation_requires_separate_rights_review(self):
        row = dict(VALID, translator="Tradutor identificado", translation_rights_status="not_applicable")
        path, _ = self.write_registry([row])
        approved, errors = validate_registry(path)
        self.assertEqual(approved, [])
        self.assertTrue(any("separate translation rights review" in error for error in errors))

    def test_unverified_rights_are_rejected(self):
        row = dict(VALID, work_rights_status="unknown")
        path, _ = self.write_registry([row])
        approved, errors = validate_registry(path)
        self.assertEqual(approved, [])
        self.assertTrue(errors)

    def test_training_permission_is_required(self):
        path, _ = self.write_registry([dict(VALID, training_permission="no")])
        approved, errors = validate_registry(path)
        self.assertEqual(approved, [])
        self.assertTrue(any("training permission" in error for error in errors))

    def test_commercial_use_permission_is_required(self):
        path, _ = self.write_registry([dict(VALID, commercial_use_permission="unclear")])
        approved, errors = validate_registry(path)
        self.assertEqual(approved, [])
        self.assertTrue(any("commercial-use permission" in error for error in errors))

    def test_checkpoint_distribution_permission_is_required(self):
        path, _ = self.write_registry([dict(VALID, checkpoint_distribution_permission="no")])
        approved, errors = validate_registry(path)
        self.assertEqual(approved, [])
        self.assertTrue(any("checkpoint-distribution permission" in error for error in errors))

    def test_attribution_obligations_must_be_documented(self):
        path, _ = self.write_registry([dict(VALID, attribution_obligations="")])
        approved, errors = validate_registry(path)
        self.assertEqual(approved, [])
        self.assertTrue(any("attribution_obligations" in error for error in errors))

    def test_invalid_urls_and_weak_note_are_rejected(self):
        row = dict(VALID, source_url="http://insecure.example/item", rights_note="short")
        path, _ = self.write_registry([row])
        approved, errors = validate_registry(path)
        self.assertEqual(approved, [])
        self.assertGreaterEqual(len(errors), 2)

    def test_duplicate_filename_is_rejected(self):
        path, _ = self.write_registry([VALID, VALID])
        approved, errors = validate_registry(path)
        self.assertEqual(approved, [])
        self.assertTrue(any("duplicate filename" in error for error in errors))

    def test_incomplete_tsv_row_is_rejected_without_crashing(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "registry.tsv"
        header = "\t".join(FIELDS)
        values = [VALID[field] for field in FIELDS[:-2]]
        path.write_text(header + "\n" + "\t".join(values) + "\n", encoding="utf-8")
        approved, errors = validate_registry(path)
        self.assertEqual(approved, [])
        self.assertTrue(any("incomplete field" in error for error in errors))

    def test_extra_tsv_values_are_rejected(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "registry.tsv"
        header = "\t".join(FIELDS)
        values = [VALID[field] for field in FIELDS] + ["unexpected"]
        path.write_text(header + "\n" + "\t".join(values) + "\n", encoding="utf-8")
        approved, errors = validate_registry(path)
        self.assertEqual(approved, [])
        self.assertTrue(any("unexpected extra TSV" in error for error in errors))

    def test_publication_year_must_be_numeric(self):
        path, _ = self.write_registry([dict(VALID, publication_year="unknown")])
        approved, errors = validate_registry(path)
        self.assertEqual(approved, [])
        self.assertTrue(any("publication_year" in error for error in errors))

    def test_export_preserves_full_review_and_round_trips_into_importer(self):
        path, root = self.write_registry([VALID])
        approved, errors = validate_registry(path)
        self.assertEqual(errors, [])
        destination = root / "allowlist.tsv"
        export_allowlist(approved, destination)
        lines = destination.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], "\t".join(FIELDS))
        self.assertEqual(len(lines[1].split("\t")), len(FIELDS))
        imported = load_allowlist(destination)
        self.assertEqual(imported["obra.pdf"]["author"], VALID["author"])
        self.assertEqual(imported["obra.pdf"]["reviewed_at"], VALID["reviewed_at"])



if __name__ == "__main__":
    unittest.main()
