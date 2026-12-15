from __future__ import annotations

import csv
import hashlib
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

from scripts.stage_common_voice_audio_ptbr import stage_audio_archive


def mp3_fixture():
    # MPEG-1 Layer III, 128 kbps, 44.1 kHz frame header plus fixture payload.
    return bytes.fromhex("FF FB 90 64") + (b"\x00" * 128)


def add_file(archive, name, data):
    info = tarfile.TarInfo(name)
    info.size = len(data)
    archive.addfile(info, io.BytesIO(data))


def make_audio_archive(path: Path):
    rows = {
        "train": [("tr-1", "clips/tr-1.mp3", "Uma frase válida para o treino de áudio.")],
        "dev": [("dv-1", "clips/dv-1.mp3", "Uma frase válida para a validação do áudio.")],
        "test": [("te-1", "clips/te-1.mp3", "Uma frase válida para o teste reservado de áudio.")],
    }
    with tarfile.open(path, "w:gz") as archive:
        for split, records in rows.items():
            out = io.StringIO(newline="")
            writer = csv.DictWriter(out, fieldnames=[
                "client_id", "path", "sentence_id", "sentence", "up_votes", "down_votes",
                "age", "gender", "accents"
            ], delimiter="\t")
            writer.writeheader()
            for sid, audio_path, sentence in records:
                writer.writerow({
                    "client_id": "must-not-be-retained", "path": audio_path,
                    "sentence_id": sid, "sentence": sentence, "up_votes": 1,
                    "down_votes": 0, "age": "unknown", "gender": "unknown",
                    "accents": "must-not-be-retained"
                })
                add_file(archive, f"cv-corpus/pt-BR/clips/{sid}.mp3", mp3_fixture())
            add_file(archive, f"cv-corpus/pt-BR/{split}.tsv", out.getvalue().encode())


class CommonVoiceAudioStagingTests(unittest.TestCase):
    def test_stages_audio_and_pairs_each_transcript_without_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / "fixture.tar.gz"
            output = root / "out"
            make_audio_archive(archive)
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            report = stage_audio_archive(archive, output, digest, enforce_reference_counts=False)
            self.assertTrue(report["checks"]["audio_transcript_pairing"] == "PASS")
            self.assertEqual(report["staged_audio_counts"], {"train": 1, "validation": 1, "test": 1})
            self.assertFalse(report["training_authorized"])
            records = [json.loads(x) for x in (output / "audio_manifest.jsonl").read_text().splitlines()]
            self.assertEqual(len(records), 3)
            self.assertTrue(all("client_id" not in row and "age" not in row for row in records))
            self.assertTrue((output / "train/tr-1.mp3").is_file())

    def test_rejects_wrong_archive_hash(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / "fixture.tar.gz"
            make_audio_archive(archive)
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                stage_audio_archive(archive, root / "out", "0" * 64, enforce_reference_counts=False)

    def test_rejects_transcript_privacy_pattern(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / "fixture.tar.gz"
            make_audio_archive(archive)
            raw = archive.read_bytes()
            # Rebuild is intentionally omitted: exercise privacy through a minimal patched TSV fixture.
            with tarfile.open(archive, "w:gz") as tar:
                for split in ("train", "dev", "test"):
                    out = io.StringIO(newline="")
                    writer = csv.DictWriter(out, fieldnames=["path","sentence_id","sentence","up_votes","down_votes"], delimiter="\t")
                    writer.writeheader()
                    sentence = "Contato pessoa@example.com para detalhes." if split == "train" else f"Texto válido do conjunto {split} com conteúdo."
                    writer.writerow({"path":f"clips/{split}.mp3","sentence_id":split,"sentence":sentence,"up_votes":1,"down_votes":0})
                    add_file(tar, f"cv-corpus/pt-BR/{split}.tsv", out.getvalue().encode())
                    add_file(tar, f"cv-corpus/pt-BR/clips/{split}.mp3", mp3_fixture())
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            with self.assertRaisesRegex(ValueError, "possible_personal_data"):
                stage_audio_archive(archive, root / "out", digest, enforce_reference_counts=False)


if __name__ == "__main__":
    unittest.main()
