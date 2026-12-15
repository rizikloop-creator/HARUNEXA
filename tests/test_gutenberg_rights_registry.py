from __future__ import annotations

import json
from pathlib import Path
import unittest

from scripts.validate_rights_registry import validate_registry


class GutenbergRightsRegistryTests(unittest.TestCase):
    def test_all_12_approved_works_have_individual_brazil_rights_reviews(self):
        root = Path(__file__).resolve().parents[1]
        registry_path = root / "data" / "rights_registry.tsv"
        batch_path = root / "data" / "raw" / "gutenberg_approved" / "manifest-2026-12-15.json"
        approved, errors = validate_registry(registry_path)
        self.assertEqual(errors, [])
        self.assertEqual(len(approved), 12)

        batch = json.loads(batch_path.read_text(encoding="utf-8"))
        expected = {f"gutenberg-{work['ebook_id']}": work for work in batch["works"]}
        self.assertEqual({row["filename"] for row in approved}, set(expected))

        for row in approved:
            work = expected[row["filename"]]
            self.assertEqual(row["work_title"], work["title"])
            self.assertEqual(row["author"], work["author"])
            self.assertEqual(row["publication_year"], work["publication_year"])
            self.assertEqual(row["source_url"], work["source_url"])
            self.assertEqual(row["work_rights_status"], "verified_public_domain")
            self.assertEqual(row["translation_rights_status"], "not_applicable")
            self.assertEqual(row["license"], "Public-Domain")
            self.assertEqual(row["training_permission"], "yes")
            self.assertEqual(row["commercial_use_permission"], "yes")
            self.assertEqual(row["checkpoint_distribution_permission"], "yes")
            self.assertEqual(row["decision"], "approve")
            self.assertEqual(row["reviewed_at"], "2026-12-15")
            self.assertTrue(row["license_evidence_url"].startswith("https://www.planalto.gov.br/"))
            self.assertGreaterEqual(len(row["rights_note"]), 40)
            self.assertIn("https://www.gutenberg.org/policy/license", row["rights_note"])


if __name__ == "__main__":
    unittest.main()
