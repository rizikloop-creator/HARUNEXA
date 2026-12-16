import unittest
import tempfile
from pathlib import Path

from scripts.preflight_ptbr_private_sft_v3 import (
    preflight_split_gate, split_by_category, prepare_lossless_windows,
)


class PrivateSFTv3PreflightTests(unittest.TestCase):
    def make_rows(self):
        rows = []
        terms = {
            "lingua": ["sílaba", "pronomes", "concordância", "pontuação"],
            "matematica": ["polígono", "fração", "derivada", "matriz"],
            "raciocinio": ["hipótese", "premissa", "inferência", "contradição"],
        }
        for category in ("lingua", "matematica", "raciocinio"):
            for index, term in enumerate(terms[category]):
                rows.append({
                    "id": f"{category}-{index}",
                    "group_id": f"{category}-group-{index}",
                    "category": category,
                    "messages": [
                        {"role": "user", "content": f"Explique o conceito {term} em {category}."},
                        {"role": "assistant", "content": (f"Na área de {category}, o conceito {term} apresenta propriedades e aplicações específicas. " * 5) + f"Detalhe exclusivo {term}."},
                        {"role": "user", "content": f"Resuma a aplicação prática de {term}."},
                        {"role": "assistant", "content": (f"A aplicação de {term} depende de observação, contexto e critérios próprios. " * 6) + f"Exemplo particular {term}."},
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

    def test_failed_split_creates_no_train_or_validation_output_files(self):
        rows = self.make_rows()
        for row in rows:
            if row["category"] == "matematica":
                row["messages"][1]["content"] = "A mesma resposta repetida em toda a categoria."
        with tempfile.TemporaryDirectory() as temporary:
            output_dir = Path(temporary) / "fresh-preflight-output"
            with self.assertRaisesRegex(ValueError, "families are too large"):
                preflight_split_gate(rows, output_dir, validation_fraction=0.2, seed=42)
            self.assertFalse(output_dir.exists())
            self.assertFalse((output_dir / "ptbr_v3_train.jsonl").exists())
            self.assertFalse((output_dir / "ptbr_v3_valid.jsonl").exists())

    def test_existing_output_directory_is_refused_and_preserved(self):
        rows = self.make_rows()
        with tempfile.TemporaryDirectory() as temporary:
            output_dir = Path(temporary) / "prior-evidence"
            output_dir.mkdir()
            train_file = output_dir / "ptbr_v3_train.jsonl"
            valid_file = output_dir / "ptbr_v3_valid.jsonl"
            train_file.write_text("preserved-train", encoding="utf-8")
            valid_file.write_text("preserved-validation", encoding="utf-8")
            with self.assertRaisesRegex(FileExistsError, "refusing to reuse or overwrite"):
                preflight_split_gate(rows, output_dir, validation_fraction=0.2, seed=42)
            self.assertEqual(train_file.read_text(encoding="utf-8"), "preserved-train")
            self.assertEqual(valid_file.read_text(encoding="utf-8"), "preserved-validation")

    def test_all_assistant_answers_are_covered_losslessly_in_long_windows(self):
        rows = self.make_rows()[:1]
        windows, coverage = prepare_lossless_windows(rows, tokenizer=None, block_size=64, split_name="test")
        self.assertEqual(len(coverage), 2)
        self.assertTrue(all(row["lossless"] for row in coverage))
        self.assertEqual(len(windows), sum(row["windows"] for row in coverage))
        self.assertTrue(all(len(window["input_ids"]) <= 64 for window in windows))
        self.assertTrue(all(row["windows"] > 1 for row in coverage))


if __name__ == "__main__":
    unittest.main()
