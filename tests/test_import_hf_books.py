import tempfile
import unittest
from pathlib import Path

from scripts.import_hf_books import load_allowlist, split_for_filename

VALID = "obra.pdf\tCC0-1.0\thttps://arquivo.gov.br/obra\thttps://arquivo.gov.br/licenca\tObra e tradução conferidas na fonte oficial e sem restrições incompatíveis.\trevisor-humano"


class PublicBooksImporterTests(unittest.TestCase):
    def write_allowlist(self, content):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "allowlist.tsv"
        path.write_text(content, encoding="utf-8")
        return path

    def test_split_is_deterministic_and_valid(self):
        first = split_for_filename("obra-publica-001.pdf")
        self.assertEqual(first, split_for_filename("obra-publica-001.pdf"))
        self.assertIn(first, {"train", "validation", "test"})

    def test_allowlist_requires_full_rights_provenance(self):
        allowed = load_allowlist(self.write_allowlist(VALID + "\n"))
        self.assertEqual(allowed["obra.pdf"]["license"], "CC0-1.0")
        self.assertEqual(allowed["obra.pdf"]["source_url"], "https://arquivo.gov.br/obra")
        self.assertEqual(allowed["obra.pdf"]["license_evidence_url"], "https://arquivo.gov.br/licenca")
        self.assertEqual(allowed["obra.pdf"]["reviewer"], "revisor-humano")

    def test_rejects_old_three_field_format(self):
        with self.assertRaises(ValueError):
            load_allowlist(self.write_allowlist("obra.pdf\tCC0-1.0\tNota de revisão suficientemente longa.\n"))

    def test_rejects_unclear_license(self):
        with self.assertRaises(ValueError):
            load_allowlist(self.write_allowlist(VALID.replace("CC0-1.0", "unknown") + "\n"))

    def test_rejects_missing_or_invalid_urls(self):
        rows = [VALID.replace("https://arquivo.gov.br/obra", ""), VALID.replace("https://arquivo.gov.br/licenca", "http://arquivo.gov.br/licenca"), VALID.replace("https://arquivo.gov.br/licenca", "not-a-url")]
        for row in rows:
            with self.subTest(row=row), self.assertRaises(ValueError):
                load_allowlist(self.write_allowlist(row + "\n"))

    def test_rejects_missing_reviewer(self):
        with self.assertRaises(ValueError):
            load_allowlist(self.write_allowlist(VALID.rsplit("\t", 1)[0] + "\t\n"))

    def test_rejects_weak_review_note(self):
        fields = VALID.split("\t")
        fields[4] = "curto"
        with self.assertRaises(ValueError):
            load_allowlist(self.write_allowlist("\t".join(fields) + "\n"))

    def test_rejects_duplicate_filename(self):
        with self.assertRaises(ValueError):
            load_allowlist(self.write_allowlist(VALID + "\n" + VALID + "\n"))


if __name__ == "__main__":
    unittest.main()
