import unittest

from scripts.preflight_ptbr_private_sft_v3 import audit_duplicate_conversations, split_by_category, prepare_lossless_windows


class PrivateSFTv3PreflightTests(unittest.TestCase):
    def make_rows(self):
        rows = []
        for category in ("lingua", "matematica", "raciocinio"):
            for index in range(4):
                rows.append({
                    "id": f"{category}-{index}",
                    "group_id": f"{category}-group-{index}",
                    "category": category,
                    "messages": [
                        {"role": "user", "content": f"Explique o conceito de {category}."},
                        {"role": "assistant", "content": (f"Esta é uma resposta completa sobre {category}. " * 5) + str(index)},
                        {"role": "user", "content": f"Resuma {category} de outro modo."},
                        {"role": "assistant", "content": (f"A segunda resposta sobre {category} também precisa ser preservada. " * 6) + str(index)},
                    ],
                })
        return rows

    def test_category_split_is_deterministic_disjoint_and_balanced(self):
        rows = self.make_rows()
        train_a, valid_a = split_by_category(rows, validation_fraction=0.25, seed=42)
        train_b, valid_b = split_by_category(rows, validation_fraction=0.25, seed=42)
        self.assertEqual([row["id"] for row in valid_a], [row["id"] for row in valid_b])
        self.assertEqual(len(train_a), 9)
        self.assertEqual(len(valid_a), 3)
        self.assertFalse({row["group_id"] for row in train_a} & {row["group_id"] for row in valid_a})
        self.assertEqual({row["category"] for row in valid_a}, {"lingua", "matematica", "raciocinio"})

    def test_duplicate_audit_rejects_exact_and_normalized_duplicates(self):
        rows = self.make_rows()
        self.assertEqual(audit_duplicate_conversations(rows)['normalized_duplicate_groups'], 0)
        exact = [dict(rows[0]), {**rows[0], 'id': 'duplicate-exact'}]
        with self.assertRaisesRegex(ValueError, 'exact duplicate'):
            audit_duplicate_conversations(exact)
        normalized = [dict(rows[0]), {**rows[1], 'messages': [
            {'role': 'user', 'content': ' EXPLIQUE O CONCEITO DE LINGUA!!! '},
            {'role': 'assistant', 'content': rows[0]['messages'][1]['content'].upper()},
            {'role': 'user', 'content': rows[0]['messages'][2]['content']},
            {'role': 'assistant', 'content': rows[0]['messages'][3]['content']},
        ]}]
        with self.assertRaisesRegex(ValueError, 'normalized duplicate'):
            audit_duplicate_conversations(normalized)

    def test_group_ids_cannot_cross_categories(self):
        rows = self.make_rows()
        rows[4]['group_id'] = rows[0]['group_id']
        with self.assertRaisesRegex(ValueError, 'group_id reused across categories'):
            audit_duplicate_conversations(rows)
    def test_all_assistant_answers_are_covered_losslessly_in_long_windows(self):
        rows = self.make_rows()[:1]
        windows, coverage = prepare_lossless_windows(rows, tokenizer=None, block_size=64, split_name="test")
        self.assertEqual(len(coverage), 2)
        self.assertTrue(all(row["lossless"] for row in coverage))
        from training.data import EOS_ID
        from training.train_sft import IGNORE_INDEX, encode_no_eos
        supervised = [token for window in windows if window['response_index'] == 0 for token in window['target_ids'] if token != IGNORE_INDEX]
        self.assertEqual(supervised, encode_no_eos(rows[0]['messages'][1]['content'], None) + [EOS_ID])
        self.assertEqual(len(windows), sum(row["windows"] for row in coverage))
        self.assertTrue(all(len(window["input_ids"]) <= 64 for window in windows))
        self.assertTrue(all(row["windows"] > 1 for row in coverage))


if __name__ == "__main__":
    unittest.main()
