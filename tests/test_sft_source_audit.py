import copy
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import build_ptbr_instruction_candidates_v3 as builder
from training.sft_source_audit import audit_source_templates, template_signature


def diverse_row(index):
    prompts = [
        "Explique o processo de fotossíntese nas plantas.",
        "Compare a energia solar com a energia eólica.",
        "Descreva como funciona a erosão costeira.",
        "Quais são as etapas de uma experiência científica?",
        "Por que a água do mar apresenta salinidade?",
        "Como a memória RAM participa do funcionamento do computador?",
    ]
    return {
        "id": f"candidate-{index}",
        "category": "general",
        "families": {
            "origin": f"origin-{index % 3}",
            "authorship": f"author-{index % 3}",
            "task": f"task-{index % 3}",
            "structure": f"structure-{index % 3}",
        },
        "messages": [
            {"role": "user", "content": prompts[index % len(prompts)]},
            {"role": "assistant", "content": [
                "A fotossíntese converte energia luminosa em energia química.",
                "A energia eólica usa o movimento do ar para gerar eletricidade.",
                "A erosão costeira modifica o litoral pela ação das ondas e correntes.",
                "Uma experiência científica testa hipóteses por meio de observações controladas.",
                "A salinidade marinha resulta principalmente de sais dissolvidos na água.",
                "A memória RAM armazena temporariamente dados usados pelo processador.",
            ][index % len(prompts)]},
        ],
    }


class SFTSourceAuditTests(unittest.TestCase):
    def test_template_signature_removes_case_numbers_and_quoted_values(self):
        left = 'Caso 12: Como diferencio “mas” de “mais” nesta frase?'
        right = 'Caso 98: Como diferencio “mal” de “mau” nesta frase?'
        self.assertEqual(template_signature(left), template_signature(right))

    def test_read_only_source_audit_passes_genuinely_varied_fixture(self):
        rows = [diverse_row(index) for index in range(6)]
        before = copy.deepcopy(rows)
        report = audit_source_templates(
            rows,
            min_unique_prompt_templates=6,
            min_unique_question_families=6,
            min_unique_answers=6,
            min_families_per_dimension=3,
            max_template_share=0.25,
            max_exact_answer_share=0.25,
            max_answer_opening_share=0.25,
        )
        self.assertEqual(report["status"], "PASS", report["failures"])
        self.assertTrue(report["read_only"])
        self.assertEqual(report["records_preserved"], 6)
        self.assertEqual(rows, before)

    def test_near_duplicate_questions_do_not_count_as_distinct_source_families(self):
        variants = [
            "Explique como funciona o sistema respiratório humano para transportar oxigênio ao sangue e eliminar dióxido de carbono.",
            "Explique como funciona o sistema respiratório humano para levar oxigênio ao sangue e eliminar dióxido de carbono.",
            "Explique como funciona o sistema respiratório humano para conduzir oxigênio ao sangue e eliminar dióxido de carbono.",
            "Explique como funciona o sistema respiratório humano para transportar oxigênio ao sangue e remover dióxido de carbono.",
            "Explique como funciona o sistema respiratório humano para levar oxigênio ao sangue e remover dióxido de carbono.",
            "Explique como funciona o sistema respiratório humano para conduzir oxigênio ao sangue e remover dióxido de carbono.",
        ]
        distinct = [
            "Como a energia geotérmica pode ser aproveitada em edifícios residenciais?",
            "Quais fatores determinam a salinidade dos oceanos em diferentes regiões?",
            "Descreva a função das mitocôndrias no metabolismo das células humanas.",
            "Como calcular o consumo de energia de um equipamento doméstico?",
            "Quais etapas compõem uma análise estatística de dados experimentais?",
            "Por que a erosão do solo aumenta em áreas sem cobertura vegetal?",
            "Explique como funciona a criptografia de chave pública na internet.",
            "Como organizar um sistema de irrigação por gotejamento em pequenas hortas?",
            "Quais processos geológicos participam da formação de rochas sedimentares?",
            "De que maneira a biodiversidade contribui para a estabilidade dos ecossistemas?",
            "Como testar a segurança de uma interface que recebe dados externos?",
            "Quais evidências permitem reconstruir mudanças climáticas antigas?",
            "Explique a diferença entre memória RAM e armazenamento permanente.",
            "Como a pressão atmosférica influencia a formação de tempestades?",
            "Quais cuidados reduzem perdas de alimentos durante o transporte?",
            "Descreva o papel dos polinizadores na reprodução de plantas com flores.",
            "Como comparar custos de diferentes fontes de energia em uma cidade?",
            "Quais critérios ajudam a avaliar a acessibilidade de um site?",
        ]
        questions = variants + distinct
        rows = []
        for index, question in enumerate(questions):
            rows.append({
                "id": f"near-source-{index}",
                "category": "general",
                "families": {
                    "origin": f"origin-{index % 5}",
                    "authorship": f"author-{index % 5}",
                    "task": f"task-{index % 5}",
                    "structure": f"structure-{index % 5}",
                },
                "messages": [
                    {"role": "user", "content": question},
                    {"role": "assistant", "content": f"Conclusão {index}: análise original sobre o assunto."},
                ],
            })
        report = audit_source_templates(rows)
        self.assertEqual(report["status"], "BLOCKED")
        gates = {failure["gate"] for failure in report["failures"]}
        self.assertIn("too_few_independent_question_families", gates)
        self.assertEqual(report["categories"]["general"]["unique_prompt_templates"], 24)
        self.assertLess(report["categories"]["general"]["unique_question_families"], 20)
        self.assertEqual(report["records_preserved"], 24)

    def test_repeated_followup_questions_across_turns_are_counted(self):
        rows = [diverse_row(index) for index in range(30)]
        for index, row in enumerate(rows):
            row["messages"].extend([
                {"role": "user", "content": "Me dê um exemplo de cada."},
                {"role": "assistant", "content": f"Exemplo original específico {index}."},
            ])
        before = copy.deepcopy(rows)
        report = audit_source_templates(rows)
        self.assertEqual(report["status"], "BLOCKED")
        gates = {failure["gate"] for failure in report["failures"]}
        self.assertIn("question_family_concentration", gates)
        self.assertEqual(report["categories"]["general"]["user_question_occurrences"], 60)
        self.assertEqual(report["categories"]["general"]["records"], 30)
        self.assertEqual(report["records_preserved"], 30)
        self.assertEqual(rows, before)

    def test_repeated_template_variants_block_without_deleting_rows(self):
        rows = []
        for index in range(30):
            left = ["mas", "mal", "há"][index % 3]
            right = ["mais", "mau", "a"][index % 3]
            rows.append({
                "id": f"repeat-{index}",
                "category": "lingua",
                "families": {
                    "origin": "one-origin",
                    "authorship": "one-author",
                    "task": "one-task",
                    "structure": "one-structure",
                },
                "messages": [
                    {"role": "user", "content": f'Caso {index}: Como diferencio “{left}” de “{right}”?'},
                    {"role": "assistant", "content": f'“{left}” indica uso A; “{right}” indica uso B.'},
                ],
            })
        before = copy.deepcopy(rows)
        report = audit_source_templates(rows)
        self.assertEqual(report["status"], "BLOCKED")
        self.assertIn(
            "too_few_independent_prompt_templates",
            {failure["gate"] for failure in report["failures"]},
        )
        self.assertIn(
            "too_few_authorship_families",
            {failure["gate"] for failure in report["failures"]},
        )
        self.assertEqual(report["records_preserved"], 30)
        self.assertEqual(rows, before)

    def test_legacy_v3_builder_is_blocked_before_any_file_is_written(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            captured = io.StringIO()
            with patch.object(builder, "ROOT", root):
                with contextlib.redirect_stdout(captured):
                    with self.assertRaisesRegex(SystemExit, "Source-level SFT audit blocked"):
                        builder.build_instructions()
            source_report = json.loads(captured.getvalue())
            self.assertEqual(source_report["status"], "BLOCKED")
            self.assertEqual(source_report["records_preserved_in_memory"], 1200)
            self.assertEqual(len(source_report["categories"]), 12)
            self.assertTrue(source_report["failures"])
            self.assertFalse((root / "data/conversations/review_queue/ptbr_instruction_candidates_v3.jsonl").exists())
            self.assertFalse((root / "data/conversations/review_queue/ptbr_instruction_candidates_v3_human_review.tsv").exists())
            self.assertFalse((root / "data/authorizations/ptbr_instruction_candidates_v3.authorization.json").exists())

    def test_legacy_v3_builder_refuses_to_overwrite_existing_authorized_data(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "data/conversations/review_queue/ptbr_instruction_candidates_v3.jsonl"
            data.parent.mkdir(parents=True)
            original = '{"preserve":"original"}\n'
            data.write_text(original, encoding="utf-8")
            with patch.object(builder, "ROOT", root):
                with self.assertRaisesRegex(SystemExit, "V3 is immutable"):
                    builder.build_instructions()
            self.assertEqual(data.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
