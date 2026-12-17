import unittest

from training.train_sft import prepare_balanced_training_windows


class ResponsePrefixWeightingTests(unittest.TestCase):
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
        for index in range(3):
            rows.append({
                "id": f"sim-{index}",
                "category": "dialogo",
                "messages": [
                    {"role": "user", "content": f"Confirma o caso {index}?"},
                    {"role": "assistant", "content": "Sim. Posso continuar com os dados informados."},
                ],
            })
        rows.append({
            "id": "unique",
            "category": "verificacao",
            "messages": [
                {"role": "user", "content": "Como verifico uma fonte?"},
                {"role": "assistant", "content": "Confira autoria, data, método e documento original."},
            ],
        })
        return rows

    def test_repeated_openings_are_weighted_not_deleted(self):
        selected, report = prepare_balanced_training_windows(
            self.make_rows(), tokenizer=None, block_size=64, prefix_words=5, seed=42,
        )
        self.assertEqual(report["train_response_occurrences_before_weighting"], 13)
        self.assertEqual(report["train_response_occurrences_after_weighting"], 13)
        self.assertEqual(report["train_response_occurrences_dropped"], 0)
        self.assertTrue(report["source_responses_preserved"])
        self.assertEqual(len(selected), 13)
        self.assertLess(
            report["weighted_nao_first_token_share"],
            report["raw_nao_first_token_share"],
        )

        nao_weights = [
            row["sampling_weight"] for row in selected
            if row["response_first_token"] == "nao"
        ]
        self.assertEqual(len(nao_weights), 9)
        self.assertAlmostEqual(sum(nao_weights), 1.0 / 3.0, places=7)
        self.assertEqual(set(report["category_effective_sampling_mass"]), {"incerteza", "dialogo", "verificacao"})
        self.assertTrue(all(abs(weight - 1.0 / 3.0) < 1e-5 for weight in report["category_effective_sampling_mass"].values()))

    def test_weighting_is_deterministic_and_positive(self):
        a, report_a = prepare_balanced_training_windows(
            self.make_rows(), tokenizer=None, block_size=64, prefix_words=5, seed=123,
        )
        b, report_b = prepare_balanced_training_windows(
            self.make_rows(), tokenizer=None, block_size=64, prefix_words=5, seed=123,
        )
        self.assertEqual(
            [(w["response_sha256"], w["sampling_weight"], w["input_ids"], w["target_ids"]) for w in a],
            [(w["response_sha256"], w["sampling_weight"], w["input_ids"], w["target_ids"]) for w in b],
        )
        self.assertEqual(report_a, report_b)
        self.assertTrue(all(row["sampling_weight"] > 0 for row in a))

    def test_long_answer_windows_keep_full_target_mass(self):
        answer = ("HARUNEXA preserva todo o conteúdo e não corta respostas longas. " * 35).strip()
        rows = [{
            "id": "long-a",
            "category": "lingua",
            "messages": [
                {"role": "user", "content": "Explique o procedimento completo."},
                {"role": "assistant", "content": answer},
            ],
        }, {
            "id": "long-b",
            "category": "lingua",
            "messages": [
                {"role": "user", "content": "Explique o procedimento completo de novo."},
                {"role": "assistant", "content": answer},
            ],
        }]
        selected, report = prepare_balanced_training_windows(
            rows, tokenizer=None, block_size=64, prefix_words=5, seed=42,
        )
        response_weights = {}
        for window in selected:
            digest = window["response_sha256"]
            response_weights[digest] = response_weights.get(digest, 0.0) + window["sampling_weight"]
        self.assertEqual(len(selected), report["train_windows_after_weighting"])
        self.assertTrue(all(len(window["input_ids"]) <= 64 for window in selected))
        self.assertEqual(len(response_weights), 1)
        self.assertAlmostEqual(next(iter(response_weights.values())), 1.0, places=7)

    def test_rejects_zero_prefix_word_count(self):
        with self.assertRaisesRegex(ValueError, "prefix_words must be positive"):
            prepare_balanced_training_windows(
                self.make_rows(), tokenizer=None, block_size=64, prefix_words=0,
            )


if __name__ == "__main__":
    unittest.main()
