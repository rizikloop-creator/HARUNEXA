import unittest

from training.train_sft import prepare_balanced_training_windows


class AnswerBalancingTests(unittest.TestCase):
    def make_rows(self):
        rows = []
        for index in range(9):
            rows.append({
                "id": f"repeat-{index}",
                "category": "incerteza",
                "messages": [
                    {"role": "user", "content": f"Pergunta diferente {index}?"},
                    {"role": "assistant", "content": "Não tenho esse fato; preciso de uma fonte verificável."},
                ],
            })
        rows.extend([
            {
                "id": "unique-a",
                "category": "incerteza",
                "messages": [
                    {"role": "user", "content": "Como verifico uma fonte?"},
                    {"role": "assistant", "content": "Confira autoria, data, método e documento original."},
                ],
            },
            {
                "id": "unique-b",
                "category": "incerteza",
                "messages": [
                    {"role": "user", "content": "O que fazer sem observação?"},
                    {"role": "assistant", "content": "Registre a ausência de observação e não estime um resultado."},
                ],
            },
        ])
        return rows

    def test_caps_exact_repeated_answers_but_keeps_unique_answers(self):
        selected, report = prepare_balanced_training_windows(
            self.make_rows(), tokenizer=None, block_size=64,
            max_identical_answer_per_category=2, seed=42,
        )
        counts = {}
        for window in selected:
            counts[window["response_sha256"]] = counts.get(window["response_sha256"], 0) + 1
        self.assertEqual(report["train_response_occurrences_before_balance"], 11)
        self.assertEqual(report["train_response_occurrences_after_balance"], 4)
        self.assertEqual(report["train_response_occurrences_dropped"], 7)
        self.assertEqual(len(counts), 3)
        self.assertEqual(max(counts.values()), 2)

    def test_balancing_is_deterministic(self):
        a, report_a = prepare_balanced_training_windows(
            self.make_rows(), tokenizer=None, block_size=64,
            max_identical_answer_per_category=2, seed=123,
        )
        b, report_b = prepare_balanced_training_windows(
            self.make_rows(), tokenizer=None, block_size=64,
            max_identical_answer_per_category=2, seed=123,
        )
        self.assertEqual(
            [(w["response_sha256"], w["input_ids"], w["target_ids"]) for w in a],
            [(w["response_sha256"], w["input_ids"], w["target_ids"]) for w in b],
        )
        self.assertEqual(report_a, report_b)

    def test_rejects_zero_repeat_cap(self):
        with self.assertRaisesRegex(ValueError, "must be positive"):
            prepare_balanced_training_windows(
                self.make_rows(), tokenizer=None, block_size=64,
                max_identical_answer_per_category=0,
            )


if __name__ == "__main__":
    unittest.main()
