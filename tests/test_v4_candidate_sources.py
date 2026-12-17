import json
import unittest
from pathlib import Path


class V4CandidateSourcesTests(unittest.TestCase):
    def test_candidates_are_never_auto_approved(self):
        path = Path(__file__).resolve().parents[1] / "data" / "rights_reviews" / "v4_candidate_sources.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        self.assertFalse(payload["policy"]["training_eligible_by_default"])
        self.assertTrue(payload["policy"]["require_exact_file_sha256"])
        self.assertTrue(payload["policy"]["require_source_and_edition_provenance"])
        self.assertGreaterEqual(len(payload["sources"]), 1)
        for source in payload["sources"]:
            self.assertFalse(source["training_eligible"], source["source_id"])
            self.assertFalse(source["commercial_training_eligible"], source["source_id"])
            self.assertIn("pending", source["rights_status"], source["source_id"])
            self.assertTrue(source["required_before_training"], source["source_id"])

    def test_opus_does_not_get_approved_from_package_license_alone(self):
        path = Path(__file__).resolve().parents[1] / "data" / "rights_reviews" / "v4_candidate_sources.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        opus = next(item for item in payload["sources"] if item["source_id"] == "OPUS-CAPES-V1-PT")
        self.assertEqual(opus["source_license"], "CC-BY-4.0 (declaração do pacote OPUS)")
        self.assertFalse(opus["training_eligible"])
        self.assertIn("underlying_document_rights_pending", opus["rights_status"])


if __name__ == "__main__":
    unittest.main()
