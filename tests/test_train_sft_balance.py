import random
import unittest

from training.train_sft import (
    audit_response_diversity,
    prepare_training_windows,
    sample_balanced_training_batch,
)


def build_rows():
    rows = []
    for category in ("lingua", "matematica"):
        for index in range(20):
            rows.append({
                "id": f"{category}-{index:02d}",
                "category": category,
                "messages": [
                    {"role": "user", "content": f"Pergunta {category} número {index}?"},
                    {"role": "assistant", "content": f"Resposta exclusiva {category} item {index} com explicação útil."},
                ],
            })
    return rows


class SFTDiversityGateTests(unittest.TestCase):
    def test_varied_categories_pass_without_dropping_any_response(self):
        rows = build_rows()
        windows, groups, report = prepare_training_windows(rows, tokenizer=None, block_size=220)
        self.assertEqual(report["source_training_responses"], 40)
        self.assertEqual(report["retained_training_responses"], 40)
        self.assertEqual(report["discarded_training_responses"], 0)
        self.assertEqual(report["source_training_windows"], len(windows))
        self.assertEqual(report["retained_training_windows"], len(windows))
        self.assertEqual(report["discarded_training_windows"], 0)
        self.assertEqual(set(groups), {"lingua", "matematica"})
        self.assertEqual(report["diversity_audit"]["status"], "passed")

    def test_low_unique_answer_count_blocks_category(self):
        rows = []
        for index in range(25):
            rows.append({
                "id": f"incerteza-{index}",
                "category": "incerteza",
                "messages": [
                    {"role": "user", "content": f"Pergunta {index}?"},
                    {"role": "assistant", "content": "Não sei; preciso de uma fonte verificável."},
                ],
            })
        report = audit_response_diversity(rows)
        self.assertEqual(report["status"], "blocked")
        self.assertFalse(report["training_allowed"])
        category = report["categories"]["incerteza"]
        self.assertEqual(category["unique_normalized_answers"], 1)
        self.assertTrue(any("unique_answers=" in reason for reason in category["reasons"]))

    def test_dominant_answer_share_blocks_even_with_many_unique_answers(self):
        rows = []
        for index in range(20):
            answer = "Não sei; preciso de uma fonte verificável." if index < 8 else f"Resposta variada número {index} com detalhes."
            rows.append({
                "id": f"dados-{index}",
                "category": "dados",
                "messages": [
                    {"role": "user", "content": f"Pergunta {index}?"},
                    {"role": "assistant", "content": answer},
                ],
            })
        report = audit_response_diversity(rows)
        category = report["categories"]["dados"]
        self.assertGreaterEqual(category["unique_normalized_answers"], 13)
        self.assertEqual(report["status"], "blocked")
        self.assertTrue(any("dominant_exact_answer_share=" in reason for reason in category["reasons"]))

    def test_repeated_answer_opening_blocks_template_variation(self):
        rows = []
        for index in range(20):
            rows.append({
                "id": f"dialogo-{index}",
                "category": "dialogo",
                "messages": [
                    {"role": "user", "content": f"Contexto {index}?"},
                    {"role": "assistant", "content": f"A resposta para esta situação depende de detalhes únicos número {index}."},
                ],
            })
        report = audit_response_diversity(rows)
        category = report["categories"]["dialogo"]
        self.assertEqual(category["unique_normalized_answers"], 20)
        self.assertEqual(category["dominant_8_token_opening_share"], 1.0)
        self.assertTrue(any("dominant_8_token_opening_share=" in reason for reason in category["reasons"]))

    def test_category_sampling_is_balanced_and_deterministic(self):
        _, groups, _ = prepare_training_windows(build_rows(), tokenizer=None, block_size=220)
        first = sample_balanced_training_batch(groups, 1000, random.Random(42))
        second = sample_balanced_training_batch(groups, 1000, random.Random(42))
        self.assertEqual([row["input_ids"] for row in first], [row["input_ids"] for row in second])
        counts = {"lingua": 0, "matematica": 0}
        for row in first:
            counts[row["category"]] += 1
        self.assertGreater(counts["lingua"], 450)
        self.assertGreater(counts["matematica"], 450)
        self.assertLess(abs(counts["lingua"] - counts["matematica"]), 100)


if __name__ == "__main__":
    unittest.main()
