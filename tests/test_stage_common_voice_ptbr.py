from __future__ import annotations

import csv
import hashlib
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

from scripts.stage_common_voice_ptbr import (
    DATASET_ID,
    REFERENCE_COUNTS,
    stage_archive,
    stage_records,
)


def tsv_bytes(rows):
    fields = ["client_id", "path", "sentence_id", "sentence", "up_votes", "down_votes",
              "age", "gender", "accents", "variant", "localesegment"]
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, delimiter="\t")
    writer.writeheader()
    for row in rows:
        writer.writerow({
            "client_id": "must-not-be-kept",
            "path": "clips/secret.mp3",
            "sentence_id": row["id"],
            "sentence": row["text"],
            "up_votes": str(row.get("up", 1)),
            "down_votes": str(row.get("down", 0)),
            "age": "twenties",
            "gender": "not-specified",
            "accents": "Paranaense",
            "variant": "pt-BR",
            "localesegment": "Brazil",
        })
    return output.getvalue().encode("utf-8")


def make_archive(path: Path, splits: dict[str, list[dict]]):
    with tarfile.open(path, "w:gz") as archive:
        for split, rows in splits.items():
            data = tsv_bytes(rows)
            info = tarfile.TarInfo(f"cv-corpus/pt-BR/{split}.tsv")
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))


class CommonVoicePtbrStagingTests(unittest.TestCase):
    def test_reference_manifest_is_the_curated_brazilian_portuguese_release(self):
        self.assertEqual(DATASET_ID, "cmruxo9ew00d3md07veethj6k")
        self.assertEqual(REFERENCE_COUNTS, {"train": 3762, "dev": 862, "test": 427})

    def test_stages_text_only_and_keeps_test_split_out_of_train(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "fixture.tar.gz"
            output = root / "out"
            splits = {
                "train": [
                    {"id": "tr-1", "text": "Esta frase é um exemplo claro em português brasileiro."},
                    {"id": "tr-2", "text": "Uma segunda frase válida para testar o preparador."},
                    {"id": "tr-3", "text": "Acesse https://example.com para obter mais informações."},
                ],
                "dev": [
                    {"id": "dv-1", "text": "Esta frase é um exemplo claro em português brasileiro."},
                    {"id": "dv-2", "text": "A avaliação valida um texto diferente para o conjunto."},
                ],
                "test": [
                    {"id": "te-1", "text": "Esta frase é um exemplo claro em português brasileiro."},
                    {"id": "te-2", "text": "O teste reservado contém uma sentença independente e clara."},
                ],
            }
            make_archive(archive, splits)
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            report = stage_archive(archive, output, digest, enforce_reference_counts=False)

            self.assertEqual(report["dataset_id"], DATASET_ID)
            self.assertFalse(report["training_authorized"])
            self.assertEqual(report["authorization_status"], "PENDING_DOCUMENT_REVIEW")
            self.assertEqual(report["cross_split_exact_duplicates_removed"], 2)
            self.assertEqual(report["candidate_output_counts"]["candidate_test.jsonl"], 2)
            self.assertEqual(report["candidate_output_counts"]["candidate_validation.jsonl"], 1)
            self.assertEqual(report["candidate_output_counts"]["candidate_train.jsonl"], 1)

            test_rows = [json.loads(x) for x in (output / "candidate_test.jsonl").read_text(encoding="utf-8").splitlines()]
            train_rows = [json.loads(x) for x in (output / "candidate_train.jsonl").read_text(encoding="utf-8").splitlines()]
            all_rows = test_rows + train_rows
            self.assertTrue(all(row["language"] == "pt-BR" for row in all_rows))
            self.assertTrue(all(row["license"] == "CC0-1.0" for row in all_rows))
            self.assertTrue(all("client_id" not in row and "age" not in row and "gender" not in row for row in all_rows))
            self.assertFalse(any("example.com" in row["text"] for row in all_rows))
            self.assertNotIn("text", (output / "summary.json").read_text(encoding="utf-8"))

            review = (output / "document_review_template.tsv").read_text(encoding="utf-8")
            self.assertIn("text_sha256", review)
            self.assertNotIn("secret.mp3", review)
            self.assertNotIn("must-not-be-kept", review)

    def test_rejects_wrong_archive_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "fixture.tar.gz"
            make_archive(archive, {"train": [], "dev": [], "test": []})
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                stage_archive(archive, root / "out", "0" * 64, enforce_reference_counts=False)

    def test_rejects_unvalidated_vote_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "fixture.tar.gz"
            make_archive(archive, {
                "train": [{"id": "tr-1", "text": "Frase com voto negativo inválido.", "up": 1, "down": 1}],
                "dev": [{"id": "dv-1", "text": "Frase de desenvolvimento válida e clara."}],
                "test": [{"id": "te-1", "text": "Frase de teste válida e clara."}],
            })
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError, "published validated-clip filter"):
                stage_archive(archive, root / "out", digest, enforce_reference_counts=False)

    def test_stage_records_requires_exact_source_splits(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "exactly train, dev and test"):
                stage_records({"train": [], "dev": []}, Path(directory), archive_sha256="a" * 64)

    def test_archive_must_contain_all_three_named_partitions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "fixture.tar.gz"
            make_archive(archive, {
                "train": [{"id": "tr-1", "text": "Frase de treino válida em português brasileiro."}],
                "dev": [{"id": "dv-1", "text": "Frase de validação válida em português brasileiro."}],
                "test": [{"id": "te-1", "text": "Frase de teste válida em português brasileiro."}],
            })
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError, "missing TSV splits"):
                stage_archive(archive, root / "out", digest, enforce_reference_counts=False)


if __name__ == "__main__":
    unittest.main()
