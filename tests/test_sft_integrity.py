import copy
import unittest

from training.sft_integrity import normalize_question, validate_train_validation_splits


QUESTIONS = [
    "Como preparar um planejamento financeiro doméstico para metas de longo prazo?",
    "Explique por que as folhas mudam de cor durante o outono nas regiões temperadas.",
    "Quais etapas ajudam a depurar uma falha em um programa Python com segurança?",
    "De que maneira a energia solar pode abastecer uma residência durante o dia?",
    "Como o sistema digestório transforma alimentos em nutrientes aproveitáveis pelo corpo?",
    "Quais fatores influenciam a formação de chuvas em uma região tropical?",
    "Descreva como organizar uma pequena horta com irrigação eficiente em casa.",
    "Por que a preservação de nascentes é importante para o abastecimento de água?",
    "Como comparar taxas de juros antes de contratar um financiamento pessoal?",
    "Quais cuidados melhoram a acessibilidade de uma página para leitores de tela?",
    "Explique a diferença entre memória RAM e armazenamento permanente em computadores.",
    "Como elaborar um cronograma realista para estudar uma matéria extensa?",
    "Quais medidas reduzem o desperdício de alimentos em restaurantes pequenos?",
    "De que forma a vacinação ajuda a diminuir a circulação de doenças infecciosas?",
    "Como identificar uma notícia falsa sem compartilhar informações duvidosas?",
    "Quais são as etapas básicas para testar uma API usando requisições HTTP?",
    "Por que a diversidade de espécies fortalece o equilíbrio de um ecossistema?",
    "Como calcular o consumo mensal de energia elétrica de um aparelho doméstico?",
    "Quais elementos tornam uma explicação técnica clara para pessoas iniciantes?",
    "Descreva um método simples para registrar despesas e acompanhar o orçamento.",
    "Como funciona a transferência de calor entre dois objetos em contato?",
    "Quais práticas ajudam a manter cópias de segurança de arquivos importantes?",
    "Explique como interpretar a escala de um mapa em uma atividade escolar.",
    "De que maneira a atividade física regular influencia a saúde cardiovascular?",
    "Como estruturar um projeto de software em etapas pequenas e verificáveis?",
    "Quais informações devem constar em um relatório de experimento científico?",
]


def make_record(split, index, question=None, answer=None):
    return {
        "id": f"{split}-{index:03d}",
        "group_id": f"group-{split}-{index:03d}",
        # Same high-level dataset/source identifier across splits is allowed.
        # Fine-grained source isolation is represented by families.origin.
        "source_id": "same-approved-source-catalog",
        "category": "general",
        "families": {
            "origin": f"origin-{split}-{index:03d}",
            "authorship": f"author-{split}-{index:03d}",
            "task": f"task-{split}-{index:03d}",
            "structure": f"structure-{split}-{index:03d}",
        },
        "messages": [
            {"role": "user", "content": question or QUESTIONS[index]},
            {"role": "assistant", "content": answer or (
                f"Resposta original {split} {index:03d}: análise, explicação e conclusão."
            )},
        ],
    }


def diverse_splits():
    train = [make_record("train", i) for i in range(21)]
    validation = [make_record("validation", i + 21) for i in range(5)]
    return train, validation


class SFTIntegrityTests(unittest.TestCase):
    def test_diverse_data_passes_and_records_source_metadata(self):
        train, validation = diverse_splits()
        report = validate_train_validation_splits(train, validation)
        self.assertEqual(report["status"], "PASS")
        self.assertTrue(report["read_only"])
        self.assertEqual(report["records_preserved"], {"train": 21, "validation": 5})
        self.assertEqual(report["question_integrity"]["cross_split_exact_question_overlaps"], 0)
        self.assertEqual(report["question_integrity"]["cross_split_near_duplicate_pairs"], 0)
        self.assertEqual(report["category_diversity"]["train"]["status"], "PASS")

    def test_short_explicit_question_is_not_ignored_for_leakage(self):
        train, validation = diverse_splits()
        train[0]["messages"][0]["content"] = "Quanto custa?"
        validation[0]["messages"][0]["content"] = "Quanto custa"
        with self.assertRaisesRegex(ValueError, "repeated normalized user questions"):
            validate_train_validation_splits(train, validation)

    def test_normalization_detects_case_accents_and_punctuation_variants(self):
        self.assertEqual(
            normalize_question("Como a água é absorvida pelas raízes das plantas?"),
            normalize_question("COMO A AGUA E ABSORVIDA PELAS RAIZES DAS PLANTAS!!!"),
        )

    def test_exact_repeated_question_across_splits_is_blocked(self):
        train, validation = diverse_splits()
        validation[0]["messages"][0]["content"] = train[0]["messages"][0]["content"]
        validation[0]["messages"][1]["content"] = "Uma resposta original diferente para a mesma pergunta."
        with self.assertRaisesRegex(ValueError, "repeated normalized user questions"):
            validate_train_validation_splits(train, validation)

    def test_accent_and_punctuation_question_variant_cannot_cross_splits(self):
        train, validation = diverse_splits()
        train[0]["messages"][0]["content"] = "Como a água é absorvida pelas raízes das plantas?"
        validation[0]["messages"][0]["content"] = "COMO A AGUA E ABSORVIDA PELAS RAIZES DAS PLANTAS!!!"
        with self.assertRaisesRegex(ValueError, "repeated normalized user questions"):
            validate_train_validation_splits(train, validation)

    def test_near_duplicate_question_variant_cannot_cross_splits(self):
        train, validation = diverse_splits()
        train[0]["messages"][0]["content"] = (
            "Explique como funciona o sistema respiratório humano para transportar "
            "oxigênio ao sangue e eliminar dióxido de carbono."
        )
        validation[0]["messages"][0]["content"] = (
            "Explique como funciona o sistema respiratorio humano para levar "
            "oxigenio ao sangue e eliminar dioxido de carbono."
        )
        with self.assertRaisesRegex(ValueError, "near-duplicate question variants"):
            validate_train_validation_splits(train, validation)

    def test_family_leakage_in_any_dimension_is_blocked(self):
        for dimension in ("origin", "authorship", "task", "structure"):
            with self.subTest(dimension=dimension):
                train, validation = diverse_splits()
                validation[0]["families"][dimension] = train[0]["families"][dimension]
                with self.assertRaisesRegex(ValueError, f"{dimension} family leakage"):
                    validate_train_validation_splits(train, validation)

    def test_missing_category_in_validation_blocks_sft(self):
        train, validation = diverse_splits()
        train[0]["category"] = "science"
        with self.assertRaisesRegex(ValueError, "SFT category coverage mismatch"):
            validate_train_validation_splits(train, validation)

    def test_missing_family_dimension_is_blocked(self):
        train, validation = diverse_splits()
        del train[0]["families"]["structure"]
        with self.assertRaisesRegex(ValueError, "families.structure"):
            validate_train_validation_splits(train, validation)

    def test_repeated_questions_inside_split_are_reported_not_deleted(self):
        train, validation = diverse_splits()
        train[1]["messages"][0]["content"] = train[0]["messages"][0]["content"]
        before = copy.deepcopy((train, validation))
        report = validate_train_validation_splits(train, validation)
        self.assertEqual(len(train), 21)
        self.assertEqual(len(validation), 5)
        self.assertEqual(train, before[0])
        self.assertEqual(validation, before[1])
        repeated = report["question_integrity"]["train_repeated_exact_questions"]
        self.assertEqual(len(repeated), 1)
        self.assertEqual(repeated[0]["count"], 2)
        self.assertEqual(len(repeated[0]["record_ids"]), 2)

    def test_excessive_repeated_questions_in_a_category_block_sft(self):
        train, validation = diverse_splits()
        for row in train[:8]:
            row["messages"][0]["content"] = "Como organizar uma rotina de estudos eficiente?"
        with self.assertRaisesRegex(ValueError, "SFT category diversity gate blocked training"):
            validate_train_validation_splits(train, validation)

    def test_near_duplicate_paraphrases_do_not_count_as_independent_questions(self):
        train, validation = diverse_splits()
        variants = [
            "Explique como funciona o sistema respiratório humano para transportar oxigênio ao sangue e eliminar dióxido de carbono.",
            "Explique como funciona o sistema respiratório humano para levar oxigênio ao sangue e eliminar dióxido de carbono.",
            "Explique como funciona o sistema respiratório humano para transportar oxigênio ao sangue e remover dióxido de carbono.",
            "Explique como funciona o sistema respiratório humano para levar oxigênio ao sangue e remover dióxido de carbono.",
            "Explique como funciona o sistema respiratório humano para transportar oxigênio ao sangue e retirar dióxido de carbono.",
            "Explique como funciona o sistema respiratório humano para levar oxigênio ao sangue e retirar dióxido de carbono.",
        ]
        for index, question in enumerate(variants):
            train[index]["messages"][0]["content"] = question
        with self.assertRaisesRegex(ValueError, "independent question families"):
            validate_train_validation_splits(train, validation)

    def test_low_response_diversity_in_any_category_blocks_sft(self):
        train, validation = diverse_splits()
        for row in train:
            row["messages"][1]["content"] = "Não sei."
        with self.assertRaisesRegex(ValueError, "SFT category diversity gate blocked training"):
            validate_train_validation_splits(train, validation)

    def test_same_group_can_have_multiple_records_inside_one_split(self):
        train, validation = diverse_splits()
        train[1]["group_id"] = train[0]["group_id"]
        report = validate_train_validation_splits(train, validation)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["records_preserved"]["train"], 21)

    def test_same_source_catalog_id_is_not_mistaken_for_same_source_family(self):
        train, validation = diverse_splits()
        self.assertEqual(
            {row["source_id"] for row in train},
            {row["source_id"] for row in validation},
        )
        report = validate_train_validation_splits(train, validation)
        self.assertEqual(report["status"], "PASS")


if __name__ == "__main__":
    unittest.main()
