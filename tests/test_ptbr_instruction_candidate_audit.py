from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.audit_ptbr_instruction_candidates import audit, validate_record


def sample():
    return {
        "id": "ptbr-test-001",
        "group_id": "ptbr-test-group-001",
        "language": "pt-BR",
        "category": "matematica",
        "messages": [
            {"role": "user", "content": "Quanto é 2 + 2?"},
            {"role": "assistant", "content": "4."},
        ],
        "source_id": "harunexa-original-authored-candidate",
        "evidence_urls": [],
        "license": "PENDING_REVIEW",
        "rights_status": "pending",
        "rights_evidence_url": "pending-user-review",
        "training_permission": "pending",
        "commercial_use_permission": "no",
        "checkpoint_distribution_permission": "no",
        "attribution_obligations": "Original candidate; needs explicit review and permission.",
        "review_status": "pending",
        "reviewer": "",
        "reviewed_at": "",
        "authoring_status": "assistant_authored_candidate_not_training_data",
        "ai_quality_precheck": "assisted_pre_review_complete_human_signoff_pending",
    }


class InstructionCandidateAuditTests(unittest.TestCase):
    def test_valid_candidate_remains_pending(self):
        self.assertEqual(validate_record(sample(), 1), [])

    def test_private_authorization_is_recorded_without_quality_approval(self):
        row = sample()
        row.update({
            "license": "INTERNAL-PRIVATE-TRAINING",
            "rights_status": "user_authorized_synthetic",
            "rights_evidence_url": "user-authorization:chat-2026-12-15",
            "training_permission": "yes",
        })
        self.assertEqual(validate_record(row, 1), [])

    def test_approved_requires_explicit_project_owner_signoff(self):
        row = sample()
        row.update({"review_status": "approved", "reviewer": "project_owner_confirmed", "reviewed_at": "2026-12-15", "authoring_status": "assistant_authored_candidate_human_review_approved", "ai_quality_precheck": "assisted_pre_review_and_human_review_approved"})
        self.assertEqual(validate_record(row, 1), [])

    def test_approved_without_reviewer_is_rejected(self):
        row = sample()
        row.update({"review_status": "approved", "authoring_status": "assistant_authored_candidate_human_review_approved", "ai_quality_precheck": "assisted_pre_review_and_human_review_approved"})
        self.assertTrue(any("requires the recorded project-owner sign-off" in item for item in validate_record(row, 1)))

    def test_rejects_private_authorization_with_distribution_permission(self):
        row = sample()
        row.update({
            "license": "INTERNAL-PRIVATE-TRAINING",
            "rights_status": "user_authorized_synthetic",
            "rights_evidence_url": "user-authorization:chat-2026-12-15",
            "training_permission": "yes",
            "checkpoint_distribution_permission": "yes",
        })
        self.assertTrue(any("supported pending or private-only authorization state" in item for item in validate_record(row, 1)))

    def test_rejects_non_alternating_roles(self):
        row = sample()
        row["messages"][0]["role"] = "assistant"
        self.assertTrue(any("role user" in item for item in validate_record(row, 1)))

    def test_rejects_basic_pii_pattern(self):
        row = sample()
        row["messages"][1]["content"] = "Meu contato é teste@example.org"
        self.assertTrue(any("PII pattern" in item for item in validate_record(row, 1)))

    def test_dataset_audit_counts_records_and_no_approvals(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "candidates.jsonl"
            rows = [sample(), {**sample(), "id": "ptbr-test-002", "group_id": "ptbr-test-group-002", "messages": [{"role": "user", "content": "Quanto é 3 + 3?"}, {"role": "assistant", "content": "6."}]}]
            path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
            report = audit(path)
            self.assertEqual(report["records"], 2)
            self.assertEqual(report["private_use_authorized"], 0)
            self.assertEqual(report["human_quality_review_approved"], 0)
            self.assertEqual(report["training_ready"], 0)
            self.assertEqual(report["status"], "STRUCTURAL_PREAUDIT_PASSED_USER_AUTHORIZATION_PENDING", report["errors"])

    def test_dataset_audit_separates_private_authorization_from_training_readiness(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "candidates.jsonl"
            row = sample()
            row.update({
                "license": "INTERNAL-PRIVATE-TRAINING",
                "rights_status": "user_authorized_synthetic",
                "rights_evidence_url": "user-authorization:chat-2026-12-15",
                "training_permission": "yes",
            })
            path.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
            report = audit(path)
            self.assertEqual(report["private_use_authorized"], 1)
            self.assertEqual(report["human_quality_review_approved"], 0)
            self.assertEqual(report["training_ready"], 0)
            self.assertEqual(report["status"], "PRIVATE_USE_AUTHORIZED_HUMAN_QUALITY_REVIEW_PENDING", report["errors"])


if __name__ == "__main__":
    unittest.main()
