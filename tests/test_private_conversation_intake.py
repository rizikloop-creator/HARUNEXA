from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.audit_private_conversation_intake import audit_private_corpus, validate_record
from training.prepare_sft_splits import build_leakage_components


def make_row(index: int, *, author_family: str = "one-author"):
    messages = [
        {"role": "user", "content": f"Explique um cenário original de teste número {index}."},
        {"role": "assistant", "content": f"A resposta específica para o cenário {index} apresenta uma justificativa diferente."},
    ]
    canonical = json.dumps(
        messages, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return {
        "id": f"fixture-{index}",
        "group_id": f"group-{index}",
        "language": "pt-BR",
        "category": "dialogo",
        "task": f"task-{index}",
        "source_id": "fixture-source",
        "source_type": "original_synthetic_ai_authored",
        "author": "IA de teste, autoria declarada",
        "created_at": "2026-12-17",
        "provenance": "Fixture criada exclusivamente para teste automatizado.",
        "families": {
            "origin": f"origin-{index}",
            "authorship": author_family,
            "task": f"task-family-{index}",
            "structure": f"structure-{index}",
        },
        "license": "INTERNAL-PRIVATE-TRAINING",
        "rights_status": "user_authorized_synthetic",
        "rights_evidence_url": "user-authorization:test-fixture",
        "training_permission": "pending_human_review",
        "commercial_use_permission": "no",
        "checkpoint_distribution_permission": "no",
        "attribution_obligations": "Uso privado de teste; não redistribuir.",
        "review_status": "pending_human_review",
        "reviewer": "pending_independent_human_review",
        "reviewed_at": None,
        "messages": messages,
        "content_sha256": digest,
    }


class PrivateConversationIntakeTests(unittest.TestCase):
    def test_pending_human_review_is_valid_intake_but_not_approved(self):
        row = make_row(1)
        self.assertEqual(validate_record(row)["review_status"], "pending_human_review")
        self.assertEqual(row["training_permission"], "pending_human_review")

    def test_content_hash_mismatch_is_rejected(self):
        row = make_row(2)
        row["content_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "content_sha256"):
            validate_record(row)

    def test_missing_authorship_family_is_rejected(self):
        row = make_row(3)
        row["families"].pop("authorship")
        with self.assertRaisesRegex(ValueError, "families.authorship"):
            validate_record(row)

    def test_one_shared_author_family_links_records_into_one_component(self):
        rows = [make_row(i, author_family="same-real-author") for i in range(1, 5)]
        components, summary = build_leakage_components(rows)
        self.assertEqual(len(components), 1)
        self.assertEqual(len(components[0]), 4)
        self.assertTrue(summary["all_records_assigned_once"])

    def test_private_synthetic_permissions_are_restricted(self):
        row = make_row(5)
        row["commercial_use_permission"] = "yes"
        with self.assertRaisesRegex(ValueError, "commercial use"):
            validate_record(row)

    def test_intake_auditor_never_authorizes_sft(self):
        row = make_row(6)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "private-candidate.jsonl"
            path.write_text(json.dumps(row, ensure_ascii=False) + "\\n", encoding="utf-8")
            report = audit_private_corpus(path)
        self.assertFalse(report["sft_authorized"])
        self.assertEqual(report["split_status"], "BLOCKED_TOO_FEW_INDEPENDENT_COMPONENTS")


if __name__ == "__main__":
    unittest.main()
