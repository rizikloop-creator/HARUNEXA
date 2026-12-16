import unittest

from training.sft_data_quality import (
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
        rows = []
        for category in ("lingua", "matematica", "raciocinio"):
            for index in range(10):
                answer = (
                    "A resposta para a reunião foi concluída com sucesso."
                    if index == 0 else
                    f"A explicação independente número {index} sobre {category} contém detalhes próprios."
                )
                rows.append({
                    "id": f"{category}-{index}",
                    "group_id": f"{category}-group-{index}",
                    "category": category,
                    "messages": [
                        {"role": "user", "content": f"Pergunta independente {index} de {category}?"},
                        {"role": "assistant", "content": answer},
                    ],
                })
        rows[1]["messages"][1]["content"] = "A resposta para a planilha foi concluída com sucesso."
        return rows

    def test_audit_counts_exact_and_near_duplicate_response_families(self):
        rows = self.make_rows()
        report = audit_response_families(rows, similarity_threshold=0.70)
        self.assertEqual(report["assistant_responses"], 30)
        self.assertEqual(report["repeated_normalized_response_values"], 0)
        self.assertGreater(report["near_similarity_pairs"], 0)
        self.assertLess(report["response_family_count"], report["unique_normalized_responses"])

    def test_split_keeps_exact_and_near_template_families_together(self):
        rows = self.make_rows()
        train, valid = split_by_leakage_components(
            rows, validation_fraction=0.2, seed=42, similarity_threshold=0.70
        )
        self.assert_no_cross_split_family(train, valid, threshold=0.70)
        self.assertEqual({r["category"] for r in train}, {"lingua", "matematica", "raciocinio"})
        self.assertEqual({r["category"] for r in valid}, {"lingua", "matematica", "raciocinio"})

    def assert_no_cross_split_family(self, train, valid, threshold):
        assert_no_response_family_leakage(train, valid, similarity_threshold=threshold)

    def test_tokenizer_round_trip_preserves_ptbr_utf8(self):
        texts = ["Ação, coração, português brasileiro: maçã e avó.", "HARUNEXA — memória, ciência e razão."]
        tokenizer = ByteBPETokenizer.train(texts * 3, vocab_size=300, min_frequency=2)
        metadata = tokenizer.to_dict()
        restored = ByteBPETokenizer.from_dict(metadata)
        for text in texts:
            self.assertEqual(restored.decode(restored.encode(text, add_eos=False)), text)
            self.assertEqual(restored.decode(restored.encode(text)), text)

    def test_prompt_format_is_shared_and_bounded_encoding_round_trips(self):
        tokenizer = ByteBPETokenizer.train(["Você é HARUNEXA. Pergunta. Resposta." ] * 3, vocab_size=300)
        messages = [
            {"role": "user", "content": "Explique a diferença entre mas e mais."},
        ]
        canonical = format_prompt(messages)
        expected = tokenizer.encode(canonical, add_eos=False)
        actual = encode_bounded_prompt(
            messages, lambda value: tokenizer.encode(value, add_eos=False),
            max_tokens=len(expected) + 8,
        )
        self.assertEqual(actual, expected)

    def test_target_ids_mask_only_prompt_and_supervise_answer_plus_eos(self):
        messages = [
            {"role": "user", "content": "Explique a diferença entre mas e mais."},
            {"role": "assistant", "content": "Mas indica oposição; mais indica quantidade."},
        ]
        tokenizer = ByteBPETokenizer.train(
            [messages[0]["content"], messages[1]["content"]] * 3, vocab_size=300
        )
        windows = prepare_examples(messages, tokenizer, block_size=100)
        expected_answer = encode_no_eos(messages[-1]["content"], tokenizer) + [EOS_ID]
        supervised = []
        for index, window in enumerate(windows):
            labels = window["target_ids"]
            self.assertEqual(len(labels), len(window["input_ids"]))
            self.assertTrue(any(token != IGNORE_INDEX for token in labels))
            supervised.extend(token for token in labels if token != IGNORE_INDEX)
            self.assertTrue(all(token == IGNORE_INDEX for token in labels[:max(0, len(labels) - len(window["answer_token_ids"]) - (1 if index == len(windows)-1 else 0))]))
        self.assertEqual(supervised, expected_answer)


if __name__ == "__main__":
    unittest.main()
