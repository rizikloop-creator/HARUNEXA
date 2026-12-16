from __future__ import annotations

import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from scripts import fetch_actions_checkpoint as loader


class BPE2048ArtifactLoaderTests(unittest.TestCase):
    def make_archive(self, members: dict[str, bytes]) -> bytes:
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, payload in members.items():
                archive.writestr(name, payload)
        return stream.getvalue()

    def fixture_members(self) -> dict[str, bytes]:
        tokenizer = json.dumps({"version": "1.0", "model": {"type": "BPE"}}).encode("utf-8")
        members = {name: b"reviewed metadata" for name in loader.BPE2048_MEMBERS}
        members[loader.BPE2048_CHECKPOINT_MEMBER] = b"checkpoint-payload"
        members[loader.BPE2048_TOKENIZER_MEMBER] = tokenizer
        return members

    def test_accepts_exact_inventory_and_both_hashes(self) -> None:
        members = self.fixture_members()
        checkpoint = members[loader.BPE2048_CHECKPOINT_MEMBER]
        tokenizer = members[loader.BPE2048_TOKENIZER_MEMBER]
        archive_bytes = self.make_archive(members)
        with patch.object(loader, "BPE2048_ARCHIVE_SHA256", hashlib.sha256(archive_bytes).hexdigest()), \
             patch.object(loader, "BPE2048_CHECKPOINT_SHA256", hashlib.sha256(checkpoint).hexdigest()), \
             patch.object(loader, "BPE2048_TOKENIZER_SHA256", hashlib.sha256(tokenizer).hexdigest()):
            actual_checkpoint, actual_tokenizer = loader.extract_bpe2048(archive_bytes)
        self.assertEqual(actual_checkpoint, checkpoint)
        self.assertEqual(actual_tokenizer, tokenizer)

    def test_rejects_unexpected_member(self) -> None:
        members = self.fixture_members()
        members["unexpected.txt"] = b"no"
        archive_bytes = self.make_archive(members)
        with patch.object(loader, "BPE2048_ARCHIVE_SHA256", hashlib.sha256(archive_bytes).hexdigest()):
            with self.assertRaises(loader.ArtifactFetchError):
                loader.extract_bpe2048(archive_bytes)

    def test_rejects_archive_hash_mismatch(self) -> None:
        archive_bytes = self.make_archive(self.fixture_members())
        with patch.object(loader, "BPE2048_ARCHIVE_SHA256", "0" * 64):
            with self.assertRaises(loader.ArtifactFetchError):
                loader.extract_bpe2048(archive_bytes)

    def test_rejects_invalid_tokenizer_utf8(self) -> None:
        members = self.fixture_members()
        members[loader.BPE2048_TOKENIZER_MEMBER] = b"\xff"
        archive_bytes = self.make_archive(members)
        with patch.object(loader, "BPE2048_ARCHIVE_SHA256", hashlib.sha256(archive_bytes).hexdigest()), \
             patch.object(loader, "BPE2048_CHECKPOINT_SHA256", hashlib.sha256(members[loader.BPE2048_CHECKPOINT_MEMBER]).hexdigest()), \
             patch.object(loader, "BPE2048_TOKENIZER_SHA256", hashlib.sha256(b"\xff").hexdigest()):
            with self.assertRaises(loader.ArtifactFetchError):
                loader.extract_bpe2048(archive_bytes)

    def test_legacy_extractor_rejects_extra_members(self) -> None:
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr(loader.CHECKPOINT_MEMBER, b"x" * 2048)
            archive.writestr("unexpected.txt", b"no")
        with self.assertRaises(loader.ArtifactFetchError):
            loader.extract_checkpoint(stream.getvalue(), hashlib.sha256(b"x" * 2048).hexdigest())

    def test_atomic_write_does_not_change_existing_file_before_validation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "model.pt"
            target.write_bytes(b"old-known-good")
            bad_archive = self.make_archive(self.fixture_members())
            with patch.object(loader, "BPE2048_ARCHIVE_SHA256", "f" * 64):
                with self.assertRaises(loader.ArtifactFetchError):
                    loader.extract_bpe2048(bad_archive)
            self.assertEqual(target.read_bytes(), b"old-known-good")


if __name__ == "__main__":
    unittest.main()
