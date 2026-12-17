import unittest

from training.prepare_sft_splits import assign_components, build_leakage_components


def row(identifier, question, answer, *, group=None, task=None):
    return {
        "id": identifier,
        "group_id": group or f"group-{identifier}",
        "source_id": "approved-corpus-catalog",
        "category": "science",
        "families": {
            "origin": f"origin-{identifier}",
            "authorship": f"author-{identifier}",
            "task": task or f"task-{identifier}",
            "structure": f"structure-{identifier}",
        },
        "messages": [
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer},
        ],
    }


class PrepareSFTSplitsTests(unittest.TestCase):
    def test_exact_prompt_duplicates_are_joined_without_dropping_rows(self):
        rows = [
            row("a", "Como funciona o ciclo da água na natureza?", "Resposta original A."),
            row("b", "COMO FUNCIONA O CICLO DA AGUA NA NATUREZA!!!", "Resposta original B."),
            row("c", "Quais são os efeitos da poluição nos rios?", "Resposta original C."),
        ]
        components, audit = build_leakage_components(rows)
        grouped = [set(component) for component in components]
        self.assertIn({"a", "b"}, grouped)
        self.assertEqual(audit["exact_duplicate_question_groups"][0]["count"], 2)
        self.assertEqual(audit["records"], 3)
        self.assertEqual(sum(len(component) for component in components), 3)
        self.assertEqual([item["messages"][1]["content"] for item in rows],
                         ["Resposta original A.", "Resposta original B.", "Resposta original C."])

    def test_near_prompt_variants_are_joined(self):
        rows = [
            row(
                "a",
                "Explique como funciona o sistema respiratório humano para transportar oxigênio "
                "ao sangue e eliminar dióxido de carbono.",
                "Resposta original A.",
            ),
            row(
                "b",
                "Explique como funciona o sistema respiratorio humano para levar oxigenio "
                "ao sangue e eliminar dioxido de carbono.",
                "Resposta original B.",
            ),
            row("c", "Como a energia geotérmica pode ser aproveitada em residências?", "Resposta C."),
        ]
        components, audit = build_leakage_components(rows)
        grouped = [set(component) for component in components]
        self.assertIn({"a", "b"}, grouped)
        self.assertGreaterEqual(audit["near_duplicate_question_pair_count"], 1)

    def test_shared_task_family_and_group_join_records_before_splitting(self):
        rows = [
            row("a", "Como o coração bombeia sangue pelo corpo humano?", "Resposta A.", task="task-shared"),
            row("b", "Quais estruturas participam da circulação sanguínea?", "Resposta B.", task="task-shared"),
            row("c", "Como ocorre a fotossíntese nas folhas verdes?", "Resposta C.", group="group-a"),
        ]
        components, _ = build_leakage_components(rows)
        grouped = [set(component) for component in components]
        self.assertIn({"a", "b", "c"}, grouped)

    def test_component_assignment_is_deterministic_and_lossless(self):
        rows = [
            row(f"id-{i}", f"Pergunta original distinta sobre assunto {i} e contexto {i * 7}?", f"Resposta {i}.")
            for i in range(18)
        ]
        components, _ = build_leakage_components(rows)
        first = assign_components(rows, components, seed=123)
        second = assign_components(rows, components, seed=123)
        self.assertEqual(first, second)
        assigned = [record_id for split in first.values() for record_id in split]
        self.assertEqual(sorted(assigned), sorted(item["id"] for item in rows))
        self.assertEqual(len(assigned), len(set(assigned)))

    def test_duplicate_family_values_are_not_split_across_assignments(self):
        rows = [
            row("a", "Como ocorre a erosão do solo pela água?", "Resposta A.", task="same-task"),
            row("b", "Quais fatores aceleram a erosão costeira?", "Resposta B.", task="same-task"),
            row("c", "Como os vulcões alteram a paisagem?", "Resposta C."),
            row("d", "Por que os oceanos influenciam o clima?", "Resposta D."),
        ]
        components, _ = build_leakage_components(rows)
        assignment = assign_components(rows, components, seed=42)
        owner = {
            record_id: split
            for split, record_ids in assignment.items()
            for record_id in record_ids
        }
        self.assertEqual(owner["a"], owner["b"])


if __name__ == "__main__":
    unittest.main()
