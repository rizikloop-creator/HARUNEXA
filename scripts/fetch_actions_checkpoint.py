#!/usr/bin/env python3
"""Fetch and verify a pinned HARUNEXA GitHub Actions checkpoint artifact."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

REPOSITORY = "rizikloop-creator/HARUNEXA"
API_URL = "https://api.github.com/repos/" + REPOSITORY + "/actions/artifacts/{artifact_id}/zip"
CHECKPOINT_MEMBER = "outputs/harunexa-synthetic-smoke.pt"
PROVENANCE_MEMBER = "outputs/training-provenance.json"
MAX_ARCHIVE_BYTES = 25 * 1024 * 1024
MAX_CHECKPOINT_BYTES = 10 * 1024 * 1024


class ArtifactFetchError(RuntimeError):
    """Raised when an artifact is missing, invalid, or fails integrity checks."""


CheckpointFetchError = ArtifactFetchError


def _valid_sha256(value: str, label: str) -> str:
    if len(value) != 64 or any(c not in "0123456789abcdefABCDEF" for c in value):
        raise ArtifactFetchError(f"{label} must contain exactly 64 hexadecimal characters.")
    return value.lower()


def extract_checkpoint(
    archive_bytes: bytes,
    expected_sha256: str,
    expected_artifact_sha256: str,
) -> bytes:
    expected_sha256 = _valid_sha256(expected_sha256, "Expected checkpoint SHA-256")
    expected_artifact_sha256 = _valid_sha256(expected_artifact_sha256, "Expected artifact SHA-256")

    if len(archive_bytes) > MAX_ARCHIVE_BYTES:
        raise ArtifactFetchError("Downloaded artifact exceeds the allowed archive size.")
    archive_digest = hashlib.sha256(archive_bytes).hexdigest()
    if archive_digest != expected_artifact_sha256:
        raise ArtifactFetchError(
            f"Artifact ZIP SHA-256 mismatch: expected {expected_artifact_sha256}, received {archive_digest}."
        )

    try:
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            names = archive.namelist()
            if names.count(CHECKPOINT_MEMBER) != 1:
                raise ArtifactFetchError("Artifact must contain exactly one expected checkpoint member.")
            if names.count(PROVENANCE_MEMBER) != 1:
                raise ArtifactFetchError("Artifact must contain exactly one training provenance manifest.")
            checkpoint_info = archive.getinfo(CHECKPOINT_MEMBER)
            if checkpoint_info.file_size < 1024 or checkpoint_info.file_size > MAX_CHECKPOINT_BYTES:
                raise ArtifactFetchError("Checkpoint size is outside the allowed 1 KB–10 MB range.")
            checkpoint = archive.read(CHECKPOINT_MEMBER)
            provenance = json.loads(archive.read(PROVENANCE_MEMBER).decode("utf-8", errors="strict"))
    except zipfile.BadZipFile as exc:
        raise ArtifactFetchError("Downloaded artifact is not a valid ZIP archive.") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ArtifactFetchError("Training provenance manifest is not valid UTF-8 JSON.") from exc

    actual = hashlib.sha256(checkpoint).hexdigest()
    if actual != expected_sha256:
        raise ArtifactFetchError(
            f"Checkpoint SHA-256 mismatch: expected {expected_sha256}, received {actual}."
        )
    manifest_checkpoint = provenance.get("checkpoint", {})
    manifest_sha = str(manifest_checkpoint.get("sha256", "")).lower()
    manifest_bytes = manifest_checkpoint.get("bytes")
    if manifest_sha != expected_sha256 or manifest_bytes != len(checkpoint):
        raise ArtifactFetchError("Training provenance does not match the pinned checkpoint hash and size.")
    if provenance.get("purpose") != "synthetic smoke test only; not a production model and not trained on the audited book/DOU datasets":
        raise ArtifactFetchError("Artifact provenance purpose does not match the approved experimental smoke artifact.")
    return checkpoint


def fetch_checkpoint(
    artifact_id: int,
    expected_sha256: str,
    expected_artifact_sha256: str,
    token: str,
    output: Path,
) -> dict:
    if artifact_id <= 0:
        raise ValueError("artifact ID must be a positive integer")
    if not token or token.strip() != token:
        raise ArtifactFetchError("A GitHub token with Actions read access is required.")

    url = API_URL.format(artifact_id=artifact_id)
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "HARUNEXA-experimental-deployer",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            if response.status != 200:
                raise ArtifactFetchError(f"GitHub Actions artifact download returned HTTP {response.status}.")
            payload = response.read(MAX_ARCHIVE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise ArtifactFetchError(f"GitHub Actions artifact download failed with HTTP {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise ArtifactFetchError(f"Could not reach GitHub Actions artifacts: {exc}") from exc

    checkpoint = extract_checkpoint(payload, expected_sha256, expected_artifact_sha256)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_bytes(checkpoint)
    temporary.replace(output)
    return {
        "checkpoint_path": str(output),
        "checkpoint_bytes": len(checkpoint),
        "checkpoint_sha256": hashlib.sha256(checkpoint).hexdigest(),
        "artifact_id": artifact_id,
        "artifact_sha256": hashlib.sha256(payload).hexdigest(),
        "source": "github_actions_artifact",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-id", type=int, required=True)
    parser.add_argument("--artifact-sha256", required=True)
    parser.add_argument("--sha256", required=True, help="SHA-256 of the checkpoint inside the ZIP")
    parser.add_argument("--token-env", default="HARUNEXA_GITHUB_TOKEN")
    parser.add_argument("--output", type=Path, default=Path("/tmp/harunexa-model/harunexa.pt"))
    args = parser.parse_args()
    try:
        token = os.environ.get(args.token_env, "")
        result = fetch_checkpoint(
            args.artifact_id, args.sha256, args.artifact_sha256, token, args.output
        )
    except (ArtifactFetchError, OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
