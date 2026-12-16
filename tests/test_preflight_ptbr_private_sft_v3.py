import unittest

from scripts.preflight_ptbr_private_sft_v3 import stratified_split


def make_row(category: str, index: int) -> dict:
    return {
        "id": f"{category}-{index}",
        "group_id": f"group-{category}-{index}",
        "category": category,
        "messages": [
            {"role": "user", "content": f"Pergunta {category} {index}"},
            {"role": "assistant", "content": f"Resposta {category} {index}"},
        ],
    }


class PrivateSFTV3SplitTests(unittest.TestCase):
    def test_split_is_deterministic_stratified_and_group_disjoint(self):
        rows = [make_row(category, i) for category in ("lingua", "ciencias", "dados") for i in range(12)]
        train_a, valid_a = stratified_split(rows, validation_per_category=2, seed=42)
        train_b, valid_b = stratified_split(rows, validation_per_category=2, seed=42)
        self.assertEqual([item["id"] for item in valid_a], [item["id"] for item in valid_b])
        self.assertEqual((len(train_a), len(valid_a)), (30, 6))
        self.assertEqual({item["category"] for item in valid_a}, {"lingua", "ciencias", "dados"})
        train_groups = {item["group_id"] for item in train_a}
        valid_groups = {item["group_id"] for item in valid_a}
        self.assertFalse(train_groups & valid_groups)

    def test_split_rejects_category_that_cannot_supply_holdout(self):
        rows = [make_row("lingua", i) for i in range(2)] + [make_row("ciencias", 0)]
        with self.assertRaises(ValueError):
            stratified_split(rows, validation_per_category=1, seed=42)


if __name__ == "__main__":
    unittest.main()
