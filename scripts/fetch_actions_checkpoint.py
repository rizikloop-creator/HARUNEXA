#!/usr/bin/env python3
"""Fetch one public HARUNEXA Actions artifact and extract its verified checkpoint."""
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

OWNER = "rizikloop-creator"
REPOSITORY = "HARUNEXA"
ARTIFACT_NAME = "harunexa-synthetic-smoke-training"
CHECKPOINT_MEMBER = "outputs/harunexa-synthetic-smoke.pt"
MAX_ARCHIVE_BYTES = 20 * 1024 * 1024
MAX_CHECKPOINT_BYTES = 10 * 1024 * 1024


class ArtifactFetchError(RuntimeError):
    pass


def _request(url: str, timeout: int = 60) -> bytes:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2026-03-10",
        "User-Agent": "HARUNEXA-experimental-deployer",
    }
    token = os.environ.get("HARUNEXA_GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(MAX_ARCHIVE_BYTES + 1)
    except urllib.error.HTTPError as exc:
        if exc.code == 410:
            raise ArtifactFetchError("GitHub Actions artifact expired; run smoke training again and update the artifact ID.") from exc
        raise ArtifactFetchError(f"GitHub artifact request failed with HTTP {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise ArtifactFetchError(f"Could not reach GitHub Actions artifacts: {exc}") from exc
    if len(body) > MAX_ARCHIVE_BYTES:
        raise ArtifactFetchError("Artifact archive exceeded the 20 MB safety limit.")
    return body


def extract_checkpoint(archive_bytes: bytes, expected_sha256: str) -> bytes:
    try:
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            matches = [item for item in archive.infolist() if item.filename == CHECKPOINT_MEMBER]
            if len(matches) != 1:
                raise ArtifactFetchError(f"Artifact must contain exactly one {CHECKPOINT_MEMBER}.")
            item = matches[0]
            if item.file_size < 1024 or item.file_size > MAX_CHECKPOINT_BYTES:
                raise ArtifactFetchError("Checkpoint size is outside the allowed 1 KB–10 MB range.")
            checkpoint = archive.read(item)
    except (zipfile.BadZipFile, OSError) as exc:
        raise ArtifactFetchError("GitHub did not return a valid workflow artifact ZIP.") from exc
    actual = hashlib.sha256(checkpoint).hexdigest()
    if actual.lower() != expected_sha256.lower():
        raise ArtifactFetchError(f"Checkpoint SHA-256 mismatch: expected {expected_sha256}, received {actual}.")
    return checkpoint


def fetch_checkpoint(artifact_id: int, expected_sha256: str, output: Path) -> dict:
    if artifact_id <= 0:
        raise ValueError("artifact ID must be positive")
    if len(expected_sha256) != 64 or any(ch not in "0123456789abcdefABCDEF" for ch in expected_sha256):
        raise ValueError("expected SHA-256 must contain exactly 64 hexadecimal characters")
    api_root = f"https://api.github.com/repos/{OWNER}/{REPOSITORY}/actions/artifacts/{artifact_id}"
    metadata = json.loads(_request(api_root).decode("utf-8"))
    if metadata.get("expired") is True:
        raise ArtifactFetchError("GitHub Actions artifact is expired; run the smoke-training workflow again.")
    if metadata.get("name") != ARTIFACT_NAME:
        raise ArtifactFetchError(f"Unexpected artifact name: {metadata.get('name')!r}.")
    archive = _request(api_root + "/zip")
    checkpoint = extract_checkpoint(archive, expected_sha256)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_bytes(checkpoint)
    temporary.replace(output)
    return {"artifact_id": artifact_id, "artifact_name": ARTIFACT_NAME,
            "checkpoint_path": str(output), "checkpoint_bytes": len(checkpoint),
            "checkpoint_sha256": expected_sha256.lower()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-id", type=int, default=int(os.environ.get("HARUNEXA_ARTIFACT_ID", "0")))
    parser.add_argument("--sha256", default=os.environ.get("HARUNEXA_EXPECTED_SHA256", ""))
    parser.add_argument("--output", type=Path, default=Path("/tmp/harunexa-model/harunexa.pt"))
    args = parser.parse_args()
    try:
        result = fetch_checkpoint(args.artifact_id, args.sha256, args.output)
    except (ArtifactFetchError, OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
