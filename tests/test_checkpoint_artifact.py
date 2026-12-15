from __future__ import annotations

import hashlib
import io
import json
import unittest
import zipfile

from scripts.fetch_actions_checkpoint import (
    ArtifactFetchError,
    CHECKPOINT_MEMBER,
    PROVENANCE_MEMBER,
    extract_checkpoint,
)


PURPOSE = (
    "synthetic smoke test only; not a production model and not trained on "
    "the audited book/DOU datasets"
)


class CheckpointArtifactTests(unittest.TestCase):
    def make_archive(self, payload: bytes, *, include_checkpoint: bool = True) -> bytes:
        provenance = {
            "purpose": PURPOSE,
            "checkpoint": {
                "path": CHECKPOINT_MEMBER,
                "bytes": len(payload),
                "sha256": hashlib.sha256(payload).hexdigest(),
            },
        }
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            if include_checkpoint:
                archive.writestr(CHECKPOINT_MEMBER, payload)
            archive.writestr(PROVENANCE_MEMBER, json.dumps(provenance))
            archive.writestr("outputs/other-report.json", b"not a checkpoint")
        return stream.getvalue()

    def extract(self, archive: bytes, expected_checkpoint_sha: str | None = None):
        expected = expected_checkpoint_sha or hashlib.sha256(
            b"synthetic test checkpoint bytes" * 100
        ).hexdigest()
        archive_sha = hashlib.sha256(archive).hexdigest()
        return extract_checkpoint(archive, expected, archive_sha)

    def test_extracts_only_the_expected_checkpoint_after_both_hashes_and_provenance(self):
        payload = b"synthetic test checkpoint bytes" * 100
        archive = self.make_archive(payload)
        expected = hashlib.sha256(payload).hexdigest()
        archive_sha = hashlib.sha256(archive).hexdigest()
        self.assertEqual(extract_checkpoint(archive, expected, archive_sha), payload)

    def test_rejects_checkpoint_hash_mismatch(self):
        payload = b"another synthetic checkpoint" * 100
        archive = self.make_archive(payload)
        archive_sha = hashlib.sha256(archive).hexdigest()
        with self.assertRaisesRegex(ArtifactFetchError, "Checkpoint SHA-256 mismatch"):
            extract_checkpoint(archive, "0" * 64, archive_sha)

    def test_rejects_artifact_digest_mismatch(self):
        payload = b"synthetic test checkpoint bytes" * 100
        archive = self.make_archive(payload)
        expected = hashlib.sha256(payload).hexdigest()
        with self.assertRaisesRegex(ArtifactFetchError, "Artifact ZIP SHA-256 mismatch"):
            extract_checkpoint(archive, expected, "0" * 64)

    def test_rejects_missing_checkpoint_member(self):
        payload = b"synthetic test checkpoint bytes" * 100
        archive = self.make_archive(payload, include_checkpoint=False)
        expected = hashlib.sha256(payload).hexdigest()
        archive_sha = hashlib.sha256(archive).hexdigest()
        with self.assertRaisesRegex(ArtifactFetchError, "exactly one expected checkpoint"):
            extract_checkpoint(archive, expected, archive_sha)


if __name__ == "__main__":
    unittest.main()
