import unittest

from training.sft_data_quality import (
    RESPONSE_SIMILARITY_THRESHOLD,
    audit_response_families,
    assert_no_response_family_leakage,
    split_by_leakage_components,
)
from training.chat_format import format_prompt, encode_bounded_prompt
from training.tokenizer import ByteBPETokenizer
from training.train_sft import IGNORE_INDEX, encode_no_eos, prepare_examples
from training.data import EOS_ID


class SFTv3DataQualityTests(unittest.TestCase):
    def make_rows(self):
        answers = [
            "O cavalo atravessou o campo antes do amanhecer.",
            "Não. Eu uso só o que você informar sobre a reunião e pergunto de novo se faltar algo.",
            "Planetas gasosos possuem atmosferas extensas e densas.",
            "A equipe documentou cuidadosamente o processo inteiro.",
            "Receitas tradicionais variam bastante entre regiões.",
            "Microscópios ampliam estruturas muito pequenas.",
            "O transporte público conecta bairros distantes.",
            "Bibliotecas preservam obras e documentos históricos.",
            "Algoritmos ordenam conjuntos de dados de várias formas.",
            "A fotografia registra mudanças sutis na iluminação.",
            "Caminhantes observaram pegadas perto da cachoeira.",
            "Astrônomos calcularam a órbita de um cometa.",
            "O museu restaurou uma pintura do século passado.",
            "Engenheiros projetaram uma ponte sobre o vale.",
            "Jardineiros cultivaram sementes em solo fértil.",
            "Músicos ensaiaram uma composição para quarteto.",
            "Pesquisadores catalogaram minerais encontrados na serra.",
            "A embarcação retornou ao porto durante a tarde.",
            "O observatório mediu a intensidade das estrelas.",
            "A oficina consertou motores antigos.",
            "Pássaros migratórios cruzaram a região costeira.",
            "A ceramista moldou vasos com argila vermelha.",
            "O laboratório comparou amostras de água.",
            "A biblioteca digital indexou manuscritos raros.",
            "O trem percorreu túneis entre duas cidades.",
            "A cozinheira preparou legumes com ervas frescas.",
            "O fotógrafo ajustou a lente para retratos.",
            "A equipe médica organizou os materiais da sala.",
            "O veleiro contornou a ilha ao entardecer.",
            "A pesquisadora publicou mapas geológicos detalhados.",
        ]
        rows = []
        for category_index, category in enumerate(("lingua", "matematica", "raciocinio")):
            for index in range(10):
                answer = answers[category_index * 10 + index]
                rows.append({
                    "id": f"{category}-{index}",
                    "group_id": f"{category}-group-{index}",
                    "category": category,
                    "messages": [
                        {"role": "user", "content": f"Pergunta independente sobre {category}, item {index}?"},
                        {"role": "assistant", "content": answer},
                    ],
                })
        rows[10]["messages"][1]["content"] = rows[0]["messages"][1]["content"]
        rows[11]["messages"][1]["content"] = "Não. Eu uso só o que você informar sobre a planilha e pergunto de novo se faltar algo."
        return rows

    def test_canonical_similarity_threshold_is_shared_by_default_audit(self):
        self.assertEqual(RESPONSE_SIMILARITY_THRESHOLD, 0.75)
        report = audit_response_families(self.make_rows())
        self.assertEqual(report["near_similarity_threshold"], RESPONSE_SIMILARITY_THRESHOLD)

    def test_audit_counts_exact_and_near_duplicate_response_families(self):
        rows = self.make_rows()
        report = audit_response_families(rows, similarity_threshold=0.75)
        self.assertEqual(report["assistant_responses"], 30)
        self.assertEqual(report["repeated_normalized_response_values"], 1)
        self.assertGreater(report["near_similarity_pairs"], 0)
        self.assertLess(report["response_family_count"], report["unique_normalized_responses"])

    def test_split_keeps_exact_and_near_template_families_together(self):
        rows = self.make_rows()
        train, valid = split_by_leakage_components(
            rows, validation_fraction=0.2, seed=42, similarity_threshold=0.75
        )
        assert_no_response_family_leakage(train, valid, similarity_threshold=0.75)
        self.assertEqual({r["category"] for r in train}, {"lingua", "matematica", "raciocinio"})
        self.assertEqual({r["category"] for r in valid}, {"lingua", "matematica", "raciocinio"})

    def test_split_fails_closed_if_one_category_is_a_single_response_family(self):
        rows = self.make_rows()
        for row in rows:
            if row["category"] == "matematica":
                row["messages"][1]["content"] = "A mesma resposta repetida em toda a categoria."
        with self.assertRaisesRegex(ValueError, "families are too large"):
            split_by_leakage_components(rows, validation_fraction=0.2, seed=42, similarity_threshold=0.75)

    def test_tokenizer_round_trip_preserves_ptbr_utf8(self):
        texts = ["Ação, coração, português brasileiro: maçã e avó.", "HARUNEXA — memória, ciência e razão."]
        tokenizer = ByteBPETokenizer.train(texts * 3, vocab_size=300, min_frequency=2)
        restored = ByteBPETokenizer.from_dict(tokenizer.to_dict())
        for text in texts:
            self.assertEqual(restored.decode(restored.encode(text, add_eos=False)), text)
            self.assertEqual(restored.decode(restored.encode(text)), text)

    def test_fast_tokenizer_round_trip_when_dependency_is_available(self):
        try:
            from training.fast_tokenizer import FastByteBPETokenizer
            tokenizer = FastByteBPETokenizer.train(
                ["Ação, coração e português brasileiro.", "HARUNEXA — ciência e razão."] * 4,
                vocab_size=300,
            )
        except RuntimeError as exc:
            self.skipTest(str(exc))
        text = "Ação, coração e português brasileiro: maçã, avó e ciência."
        restored = FastByteBPETokenizer.from_dict(tokenizer.to_dict())
        self.assertEqual(restored.decode(restored.encode(text, add_eos=False)), text)
        self.assertEqual(restored.decode(restored.encode(text)), text)

    def test_prompt_format_is_shared_and_bounded_encoding_round_trips(self):
        tokenizer = ByteBPETokenizer.train(["Você é HARUNEXA. Pergunta. Resposta."] * 3, vocab_size=300)
        messages = [{"role": "user", "content": "Explique a diferença entre mas e mais."}]
        canonical = format_prompt(messages)
        expected = tokenizer.encode(canonical, add_eos=False)
        actual = encode_bounded_prompt(
            messages, lambda value: tokenizer.encode(value, add_eos=False),
            max_tokens=len(expected) + 8,
        )
        self.assertEqual(actual, expected)

    def test_target_ids_mask_only_prompt_and_supervise_answer_plus_one_eos(self):
        messages = [
            {"role": "user", "content": "Explique a diferença entre mas e mais."},
            {"role": "assistant", "content": "Mas indica oposição; mais indica quantidade. " * 8},
        ]
        windows = prepare_examples(messages, tokenizer=None, block_size=64)
        expected_answer = encode_no_eos(messages[-1]["content"], None) + [EOS_ID]
        supervised = []
        for index, window in enumerate(windows):
            labels = window["target_ids"]
            answer_ids = window["answer_token_ids"]
            is_final = index == len(windows) - 1
            expected_window_targets = answer_ids + ([EOS_ID] if is_final else [])
            prefix_target_count = len(labels) - len(expected_window_targets)
            self.assertGreaterEqual(prefix_target_count, 0)
            self.assertTrue(all(token == IGNORE_INDEX for token in labels[:prefix_target_count]))
            self.assertEqual(labels[prefix_target_count:], expected_window_targets)
            supervised.extend(token for token in labels if token != IGNORE_INDEX)
        self.assertEqual(supervised, expected_answer)
        self.assertEqual(supervised.count(EOS_ID), 1)


if __name__ == "__main__":
    unittest.main()
