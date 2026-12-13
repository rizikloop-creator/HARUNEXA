import tempfile
import unittest
from pathlib import Path

from scripts.import_hf_books import load_allowlist, split_for_filename


class PublicBooksImporterTests(unittest.TestCase):
    def test_split_is_deterministic_and_valid(self):
        first = split_for_filename("obra-publica-001.pdf")
        self.assertEqual(first, split_for_filename("obra-publica-001.pdf"))
        self.assertIn(first, {"train", "validation", "test"})

    def test_allowlist_requires_explicit_license_and_review_note(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "allowlist.tsv"
            path.write_text(
                "obra.pdf\tCC0-1.0\tDireitos de domínio público conferidos na fonte oficial.\n",
                encoding="utf-8",
            )
            allowed = load_allowlist(path)
            self.assertEqual(allowed["obra.pdf"][0], "CC0-1.0")

    def test_allowlist_rejects_unclear_license(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "allowlist.tsv"
            path.write_text(
                "obra.pdf\tunknown\tLicença ainda não confirmada para esta obra.\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                load_allowlist(path)

    def test_allowlist_rejects_missing_review_note(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "allowlist.tsv"
            path.write_text("obra.pdf\tCC0-1.0\tcurto\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_allowlist(path)


if __name__ == "__main__":
    unittest.main()
