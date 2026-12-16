import unittest

from scripts.audit_sft_diversity import collect_metrics, evaluate_gate


def make_rows(*, repeated: bool = False) -> list[dict]:
    rows = []
    for category in ("lingua", "matematica"):
        for index in range(20):
            answers = (
                ["Não."] * 3
                if repeated
                else [
                    f"{category}: resposta variada número {index}, turno {turn}."
                    for turn in range(3)
                ]
            )
            messages = []
            for turn, answer in enumerate(answers):
                messages.extend([
                    {"role": "user", "content": f"Pergunta {index}, turno {turn}?"},
                    {"role": "assistant", "content": answer},
                ])
            rows.append({"id": f"{category}-{index}", "category": category, "messages": messages})
    return rows


class SFTDiversityGateTests(unittest.TestCase):
    def test_diverse_synthetic_fixture_passes_starting_guardrails(self):
        metrics = collect_metrics(make_rows())
        self.assertEqual(metrics["assistant_responses"], 120)
        self.assertEqual(metrics["distinct_assistant_answers"], 120)
        self.assertEqual(evaluate_gate(metrics), [])

    def test_repetitive_refusal_fixture_fails_global_and_category_gates(self):
        metrics = collect_metrics(make_rows(repeated=True))
        failures = evaluate_gate(metrics)
        self.assertGreaterEqual(len(failures), 4)
        self.assertEqual(metrics["global_unique_ratio"], 0.008333)
        self.assertEqual(metrics["negative_start_share"], 1.0)

    def test_whitespace_and_case_variants_are_canonicalized(self):
        rows = [{
            "id": "one",
            "category": "lingua",
            "messages": [
                {"role": "user", "content": "Pergunta?"},
                {"role": "assistant", "content": "  Oi   Mundo "},
                {"role": "assistant", "content": "oi mundo"},
            ],
        }]
        metrics = collect_metrics(rows)
        self.assertEqual(metrics["distinct_assistant_answers"], 1)
        self.assertEqual(metrics["global_unique_ratio"], 0.5)


if __name__ == "__main__":
    unittest.main()
