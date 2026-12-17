import unittest

from training.train_sft import audit_response_diversity, normalize_answer_family


class SFTDiversityNormalizationTests(unittest.TestCase):
    def test_normalization_ignores_case_accents_and_punctuation(self):
        self.assertEqual(
            normalize_answer_family("AÇÃO, Ética e Ciência!"),
            normalize_answer_family("acao etica e ciencia"),
        )

    def test_audit_emits_category_level_reasons_without_deleting_data(self):
        rows = []
        for index in range(24):
            answer = "Não sei; preciso de uma fonte." if index < 8 else f"Resposta diferente e verificável número {index}."
            rows.append({
                "id": f"row-{index}",
                "category": "incerteza",
                "messages": [
                    {"role": "user", "content": f"Pergunta {index}?"},
                    {"role": "assistant", "content": answer},
                ],
            })
        report = audit_response_diversity(rows)
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["total_assistant_responses"], 24)
        self.assertEqual(report["categories"]["incerteza"]["assistant_responses"], 24)
        self.assertEqual(report["blocked_categories"][0]["category"], "incerteza")


if __name__ == "__main__":
    unittest.main()
