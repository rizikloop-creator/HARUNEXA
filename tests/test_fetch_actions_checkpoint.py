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


def make_artifact(checkpoint: bytes) -> bytes:
    provenance = {
        "purpose": PURPOSE,
        "checkpoint": {
            "path": CHECKPOINT_MEMBER,
            "bytes": len(checkpoint),
            "sha256": hashlib.sha256(checkpoint).hexdigest(),
        },
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(CHECKPOINT_MEMBER, checkpoint)
        archive.writestr(PROVENANCE_MEMBER, json.dumps(provenance))
    return buffer.getvalue()


class FetchActionsCheckpointTests(unittest.TestCase):
    def setUp(self):
        self.checkpoint = b"HARUNEXA-test-checkpoint-" * 100
        self.archive = make_artifact(self.checkpoint)
        self.checkpoint_sha = hashlib.sha256(self.checkpoint).hexdigest()
        self.archive_sha = hashlib.sha256(self.archive).hexdigest()

    def test_extracts_only_checkpoint_after_both_hashes_and_provenance_match(self):
        result = extract_checkpoint(self.archive, self.checkpoint_sha, self.archive_sha)
        self.assertEqual(result, self.checkpoint)

    def test_rejects_archive_digest_mismatch(self):
        with self.assertRaisesRegex(ArtifactFetchError, "Artifact ZIP SHA-256 mismatch"):
            extract_checkpoint(self.archive, self.checkpoint_sha, "0" * 64)

    def test_rejects_checkpoint_digest_mismatch(self):
        with self.assertRaisesRegex(ArtifactFetchError, "Checkpoint SHA-256 mismatch"):
            extract_checkpoint(self.archive, "0" * 64, self.archive_sha)

    def test_rejects_artifact_without_provenance(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr(CHECKPOINT_MEMBER, self.checkpoint)
        payload = buffer.getvalue()
        digest = hashlib.sha256(payload).hexdigest()
        with self.assertRaisesRegex(ArtifactFetchError, "provenance manifest"):
            extract_checkpoint(payload, self.checkpoint_sha, digest)


if __name__ == "__main__":
    unittest.main()
