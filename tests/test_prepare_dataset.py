import json
import tempfile
import unittest
from pathlib import Path

from scripts.prepare_dataset import prepare


def record(text, split="train", **overrides):
    value = {
        "text": text,
        "source": overrides.pop("source", f"fixture-{text[:30]}"),
        "license": "CC0-1.0",
        "language": "pt-BR",
        "split": split,
    }
    value.update(overrides)
    return value


class DatasetPreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "input.jsonl"
        self.output = self.root / "processed"

    def tearDown(self):
        self.temp.cleanup()

    def write(self, rows):
        self.source.write_text(
            "\n".join(item if isinstance(item, str) else json.dumps(item, ensure_ascii=False) for item in rows),
            encoding="utf-8",
        )

    def test_valid_records_are_written_to_separate_splits(self):
        self.write([
            record("Texto de treino suficientemente longo para passar na validação."),
            record("Texto de validação suficientemente longo para passar na regra.", "validation"),
            record("Texto de teste suficientemente longo para passar na regra.", "test"),
        ])
        report = prepare(self.source, self.output, min_chars=30)
        self.assertEqual(report["counts"]["accepted"], 3)
        self.assertEqual(report["splits"], {"train": 1, "validation": 1, "test": 1})

    def test_normalized_duplicate_cannot_leak_across_splits(self):
        self.write([
            record("Texto duplicado com tamanho suficiente para passar na regra.", "train"),
            record("  TEXTO   DUPLICADO com tamanho suficiente para passar na regra. ", "test"),
        ])
        report = prepare(self.source, self.output, min_chars=20)
        self.assertEqual(report["counts"]["accepted"], 1)
        self.assertEqual(report["counts"]["duplicates"], 1)
        self.assertEqual(report["splits"]["test"], 0)

    def test_malformed_and_missing_metadata_are_rejected_without_raw_content(self):
        missing = record("Conteúdo com tamanho suficiente, mas sem licença declarada.")
        del missing["license"]
        self.write(["{not-json", missing])
        report = prepare(self.source, self.output, min_chars=20)
        self.assertEqual(report["counts"]["rejected"], 2)
        rejected = (self.output / "rejected.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("Conteúdo com tamanho", rejected)
        self.assertIn("invalid-json", rejected)
        self.assertIn("missing-or-empty:license", rejected)

    def test_same_source_cannot_cross_train_validation_or_test(self):
        self.write([
            record("Primeiro trecho da mesma obra com texto suficientemente longo.", "train", source="obra-123"),
            record("Segundo trecho da mesma obra com texto suficientemente longo.", "validation", source="obra-123"),
        ])
        report = prepare(self.source, self.output, min_chars=20)
        self.assertEqual(report["counts"]["accepted"], 1)
        self.assertEqual(report["counts"]["rejected"], 1)
        rejected = (self.output / "rejected.jsonl").read_text(encoding="utf-8")
        self.assertIn("source-split-conflict", rejected)

    def test_invalid_license_evidence_does_not_poison_source_or_dedup_state(self):
        self.write([
            record("Conteúdo original suficientemente longo para testar validação.", "train",
                   source="obra-a", license_evidence_url="http://invalid.example/license"),
            record("Conteúdo original suficientemente longo para testar validação.", "train",
                   source="obra-a", license_evidence_url="https://valid.example/license"),
        ])
        report = prepare(self.source, self.output, min_chars=20)
        self.assertEqual(report["counts"]["accepted"], 1)
        self.assertEqual(report["counts"]["rejected"], 1)
        self.assertEqual(report["counts"]["duplicates"], 0)

    def test_invalid_split_and_short_text_are_rejected(self):
        self.write([
            record("Texto suficientemente longo para passar no tamanho.", "development"),
            record("curto"),
        ])
        report = prepare(self.source, self.output, min_chars=20)
        self.assertEqual(report["counts"]["rejected"], 2)

    def test_blank_lines_are_counted_and_empty_input_is_supported(self):
        self.write(["", " "])
        report = prepare(self.source, self.output)
        self.assertEqual(report["counts"]["read"], 2)
        self.assertEqual(report["counts"]["rejected"], 2)
        self.assertEqual(report["counts"]["accepted"], 0)
        self.assertTrue((self.output / "manifest.json").is_file())

        self.source.write_text("", encoding="utf-8")
        empty_report = prepare(self.source, self.output)
        self.assertEqual(empty_report["counts"]["read"], 0)
        self.assertEqual(empty_report["counts"]["accepted"], 0)

    def test_non_positive_minimum_is_rejected(self):
        self.write([])
        with self.assertRaises(ValueError):
            prepare(self.source, self.output, min_chars=0)


    def test_license_evidence_url_is_preserved(self):
        evidence = "https://arquivo.gov.br/licenca"
        self.write([record("Texto com tamanho suficiente para preservar a proveniência.", license_evidence_url=evidence)])
        report = prepare(self.source, self.output, min_chars=20)
        self.assertEqual(report["counts"]["accepted"], 1)
        rows = [json.loads(line) for line in (self.output / "train.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(rows[0]["license_evidence_url"], evidence)

    def test_invalid_license_evidence_url_is_rejected(self):
        self.write([record("Texto com tamanho suficiente para testar a URL.", license_evidence_url="http://arquivo.gov.br/licenca")])
        report = prepare(self.source, self.output, min_chars=20)
        self.assertEqual(report["counts"]["accepted"], 0)
        self.assertEqual(report["counts"]["rejected"], 1)


if __name__ == "__main__":
    unittest.main()
