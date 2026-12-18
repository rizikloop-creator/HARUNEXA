import csv
import tempfile
import unittest
from pathlib import Path

from scripts.validate_contributor_intake import FIELDS, audit_registry


VALID = {
    "record_id": "CONTRIB-0001",
    "contributor_id": "person-pseudonym-01",
    "contribution_title": "Explicação original sobre astronomia",
    "contribution_type": "educational_text",
    "source_url": "",
    "submitted_at": "2026-12-17",
    "content_sha256": "a" * 64,
    "originality_declaration": "yes",
    "third_party_material": "no",
    "permission_training": "yes",
    "permission_commercial": "yes",
    "permission_checkpoint_distribution": "yes",
    "permission_embeddings": "yes",
    "permission_rag": "yes",
    "license": "CC-BY-4.0",
    "license_evidence_url": "https://creativecommons.org/licenses/by/4.0/",
    "attribution_requirements": "Atribuir autoria, título, versão e licença em todos os usos.",
    "consent_evidence_ref": "private-vault://consent/CONTRIB-0001",
    "consent_evidence_sha256": "b" * 64,
    "review_decision": "approve",
    "reviewer_id": "reviewer-01",
    "reviewed_at": "2026-12-17",
    "review_notes": "Autoria e autorização verificadas em evidência privada; encaminhar para revisão de direitos.",
}


class ContributorIntakeTests(unittest.TestCase):
    def write_rows(self, rows):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "intake.tsv"
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS, delimiter="\\t", lineterminator="\\n")
            writer.writeheader()
            writer.writerows(rows)
        return path

    def test_approved_intake_is_only_referred_to_separate_rights_review(self):
        report = audit_registry(self.write_rows([dict(VALID)]))
        self.assertEqual(report["status"], "INTAKE_RECORDED_NOT_TRAINING_AUTHORIZED")
        self.assertEqual(report["records_preserved"], 1)
        record = report["records"][0]
        self.assertEqual(record["intake_status"], "READY_FOR_SEPARATE_RIGHTS_REVIEW")
        self.assertFalse(record["training_allowed"])
        self.assertFalse(record["embedding_allowed"])
        self.assertFalse(record["rag_allowed"])

    def test_missing_permission_blocks_without_dropping_record(self):
        row = dict(VALID, permission_checkpoint_distribution="no")
        report = audit_registry(self.write_rows([row]))
        self.assertEqual(report["status"], "BLOCKED")
        self.assertEqual(report["records_preserved"], 1)
        self.assertEqual(report["records"][0]["intake_status"], "BLOCKED")
        self.assertTrue(any("permission_checkpoint_distribution" in error for error in report["errors"]))

    def test_third_party_material_is_not_accepted_as_original_contribution(self):
        report = audit_registry(self.write_rows([dict(VALID, third_party_material="yes")]))
        self.assertEqual(report["status"], "BLOCKED")
        self.assertTrue(any("third-party material" in error for error in report["errors"]))

    def test_pending_review_never_authorizes_training(self):
        row = dict(VALID, review_decision="pending", reviewer_id="", reviewed_at="", review_notes="")
        report = audit_registry(self.write_rows([row]))
        self.assertEqual(report["status"], "INTAKE_RECORDED_NOT_TRAINING_AUTHORIZED")
        self.assertEqual(report["records"][0]["intake_status"], "PENDING_HUMAN_REVIEW")
        self.assertFalse(report["records"][0]["training_allowed"])

    def test_duplicate_record_ids_are_blocked_and_preserved(self):
        report = audit_registry(self.write_rows([dict(VALID), dict(VALID)]))
        self.assertEqual(report["status"], "BLOCKED")
        self.assertEqual(report["records_preserved"], 2)
        self.assertTrue(any("duplicate record_id" in error for error in report["errors"]))


if __name__ == "__main__":
    unittest.main()
