import unittest

from scripts.audit_hf_books import summarize_rows


class DatasetAuditTests(unittest.TestCase):
    def test_groups_chunks_by_unique_filename(self):
        report = summarize_rows([
            {"filename": "a.pdf", "book_type": "bn", "text": "primeiro trecho"},
            {"filename": "a.pdf", "book_type": "bn", "text": "segundo trecho"},
            {"filename": "b.pdf", "book_type": "bd", "text": "outro documento"},
        ])
        self.assertEqual(report["records_seen"], 3)
        self.assertEqual(report["unique_documents"], 2)
        self.assertEqual(report["unique_documents_by_category"], {"bd": 1, "bn": 1})
        a = next(doc for doc in report["documents"] if doc["filename"] == "a.pdf")
        self.assertEqual(a["chunks"], 2)
        self.assertEqual(a["characters"], len("primeiro trecho") + len("segundo trecho"))

    def test_flags_simple_patterns_without_claiming_anonymization(self):
        report = summarize_rows([
            {"filename": "a.pdf", "book_type": "bn", "text": "Contato teste@example.com"}
        ])
        self.assertIn("email_pattern", report["documents"][0]["privacy_pattern_flags"])
        self.assertTrue(any("not PII" in item or "not anonymization" in item for item in report["limitations"]))


if __name__ == "__main__":
    unittest.main()
