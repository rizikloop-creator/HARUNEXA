from __future__ import annotations

import hashlib
import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.fetch_actions_checkpoint import (
    ArtifactFetchError,
    CHECKPOINT_MEMBER,
    extract_checkpoint,
)


class CheckpointArtifactTests(unittest.TestCase):
    def make_archive(self, files: dict[str, bytes]) -> bytes:
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        return stream.getvalue()

    def test_extracts_only_the_expected_checkpoint_after_hash_verification(self):
        payload = b"synthetic test checkpoint bytes" * 100
        archive = self.make_archive({
            CHECKPOINT_MEMBER: payload,
            "outputs/other-report.json": b"not a checkpoint",
        })
        expected = hashlib.sha256(payload).hexdigest()
        self.assertEqual(extract_checkpoint(archive, expected), payload)

    def test_rejects_hash_mismatch(self):
        payload = b"another synthetic checkpoint" * 100
        archive = self.make_archive({CHECKPOINT_MEMBER: payload})
        with self.assertRaisesRegex(ArtifactFetchError, "SHA-256 mismatch"):
            extract_checkpoint(archive, "0" * 64)

    def test_rejects_missing_checkpoint_member(self):
        archive = self.make_archive({"outputs/metrics.json": b"{}"})
        with self.assertRaisesRegex(ArtifactFetchError, "must contain exactly one"):
            extract_checkpoint(archive, "0" * 64)


if __name__ == "__main__":
    unittest.main()
