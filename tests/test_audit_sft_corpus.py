import unittest

from scripts.audit_sft_corpus import audit_rows, check_split_family_isolation


def make_row(identifier, category, family, user, answer):
    return {
        "id": identifier,
        "category": category,
        "family_id": family,
        "messages": [
            {"role": "user", "content": user},
            {"role": "assistant", "content": answer},
        ],
    }


class SFTCorpusAuditTests(unittest.TestCase):
    def test_blocks_missing_task_family_ids(self):
        rows = [make_row("a", "lingua", "fam-a", "Explique mas e mais.", "Mas indica oposição.")]
        rows[0].pop("family_id")
        report = audit_rows(rows, min_unique_answers_per_category=1, min_families_per_category=2)
        self.assertEqual(report["status"], "BLOCKED")
        self.assertEqual(report["missing_family_record_count"], 1)
        self.assertIn("family_id_missing", {item["gate"] for item in report["failures"]})

    def test_blocks_repeated_answers_and_few_families(self):
        rows = [
            make_row(f"id-{i}", "incerteza", f"family-{i}", f"Pergunta {i}?", "Não sei.")
            for i in range(10)
        ]
        report = audit_rows(
            rows,
            min_unique_answers_per_category=5,
            min_families_per_category=5,
            max_exact_answer_repeats=3,
            max_single_answer_share=0.2,
        )
        gates = {item["gate"] for item in report["failures"]}
        self.assertEqual(report["status"], "BLOCKED")
        self.assertIn("too_few_unique_assistant_answers", gates)
        self.assertIn("repeated_answer_template", gates)

    def test_passes_diverse_family_annotated_fixture(self):
        rows = [
            make_row(f"id-{i}", "lingua", f"family-{i}", f"Pergunta {i}?", f"Resposta variada número {i}.")
            for i in range(8)
        ]
        report = audit_rows(
            rows,
            min_unique_answers_per_category=5,
            min_families_per_category=5,
            max_exact_answer_repeats=2,
            max_single_answer_share=0.2,
        )
        self.assertEqual(report["status"], "PASS")

    def test_split_family_overlap_is_rejected(self):
        train = [make_row("a", "lingua", "same-family", "Pergunta A?", "Resposta A.")]
        valid = [make_row("b", "lingua", "same-family", "Pergunta B?", "Resposta B.")]
        with self.assertRaisesRegex(ValueError, "task-family leakage"):
            check_split_family_isolation(train, valid)

    def test_missing_family_in_split_is_rejected(self):
        train = [make_row("a", "lingua", "family-a", "Pergunta A?", "Resposta A.")]
        valid = [make_row("b", "lingua", "family-b", "Pergunta B?", "Resposta B.")]
        valid[0].pop("family_id")
        with self.assertRaisesRegex(ValueError, "without family_id"):
            check_split_family_isolation(train, valid)


if __name__ == "__main__":
    unittest.main()
