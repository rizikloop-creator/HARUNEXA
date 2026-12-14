import json
import unittest
from pathlib import Path

from scripts.validate_legal_device_registry import validate_records


def sample_record():
    return {
        "schema_version": "1.1.0",
        "record_id": "HNX-TEST-ART-1-ADD-001",
        "target_law": {"urn": "urn:test", "title": "Lei de teste", "number": 1, "year": 2000},
        "device": {"article": "1", "paragraph": None, "inciso": None, "alinea": None, "item": None, "stable_key": "art-1"},
        "event": {
            "event_type": "addition", "operation": "insert",
            "amending_norm": {"kind": "lei", "number": 2, "year": 2020, "promulgation_date": "2020-01-01", "official_text_url": "https://example.gov.br/lei"},
            "publication": {"gazette": "Diário Oficial da União", "section": "1", "publication_date": "2020-01-02", "issue": None, "page": "1", "column": "1", "senado_index_url": "https://example.gov.br/indice"},
            "effectivity": {"status": "confirmed_from_amending_text", "date": "2020-01-02", "basis": "Art. 2º"},
            "summary": "Dispositivo incluído.", "related_event_ids": []
        },
        "status": "pending_human_review",
        "hashes": {"source_artifact_sha256": None, "prior_device_text_sha256": None, "resulting_device_text_sha256": None, "source_disposition_text_sha256": None, "canonicalization": "NFC/LF", "hash_status": "pending_source_archive"},
        "verification": {"source_text_status": "official_full_text_inspected", "source_archived": False, "publication_checked": True, "legal_review_status": "not_started", "rights_review_status": "not_started", "reviewer": None, "reviewed_at": None},
        "veto": {"status": "none_identified_for_device", "message_url": None, "notes": ""},
        "revocation": {"status": "not_applicable", "effective_date": None, "source_url": None, "notes": ""},
        "extraction": {"method_version": "1.0.0-line-anchored-exact", "source_file": "sample.visible.txt", "source_line_number": 1, "source_char_start": 0, "source_char_end": 10, "extracted_text_sha256": null, "extracted_text_role": "resulting_wording_from_amending_publication", "prior_text_status": "device_absent_before_event"},
        "permissions": {"training_allowed": False, "embedding_allowed": False, "rag_allowed": False}
    }


class TestLegalDeviceRegistry(unittest.TestCase):
    def test_repository_dataset_passes(self):
        dataset = Path(__file__).resolve().parents[1] / "data" / "lei_11340_device_events.jsonl"
        records, errors = validate_records(dataset.read_text(encoding="utf-8").splitlines())
        self.assertEqual(errors, [])
        self.assertEqual(len(records), 19)

    def test_valid_pending_record(self):
        records, errors = validate_records([json.dumps(sample_record())])
        self.assertEqual(len(records), 1)
        self.assertEqual(errors, [])

    def test_rejects_permission_promotion(self):
        record = sample_record()
        record["permissions"]["rag_allowed"] = True
        _, errors = validate_records([json.dumps(record)])
        self.assertTrue(any("rag_allowed" in error for error in errors))

    def test_rejects_malformed_hash(self):
        record = sample_record()
        record["hashes"]["resulting_device_text_sha256"] = "not-a-hash"
        _, errors = validate_records([json.dumps(record)])
        self.assertTrue(any("SHA-256" in error for error in errors))

    def test_repeal_requires_explicit_effective_status(self):
        record = sample_record()
        record["event"]["event_type"] = "repeal"
        record["event"]["operation"] = "revoke"
        _, errors = validate_records([json.dumps(record)])
        self.assertTrue(any("revogação precisa" in error for error in errors))

    def test_rejects_duplicate_record_ids(self):
        raw = json.dumps(sample_record())
        _, errors = validate_records([raw, raw])
        self.assertTrue(any("duplicado" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
