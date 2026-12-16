#!/usr/bin/env python3
"""Fetch and verify the pinned experimental HARUNEXA checkpoint."""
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

DEFAULT_URL = "https://api.github.com/repos/rizikloop-creator/HARUNEXA/releases/assets/883398327"
CHECKPOINT_MEMBER = "outputs/harunexa-synthetic-smoke.pt"
MAX_CHECKPOINT_BYTES = 10 * 1024 * 1024


class ArtifactFetchError(RuntimeError):
    """Raised when an artifact is missing, invalid, or fails integrity checks."""


CheckpointFetchError = ArtifactFetchError


def extract_checkpoint(archive_bytes: bytes, expected_sha256: str) -> bytes:
    try:
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            members = [n for n in archive.namelist() if n == CHECKPOINT_MEMBER]
            if len(members) != 1:
                raise ArtifactFetchError("Artifact must contain exactly one expected checkpoint member.")
            info = archive.getinfo(CHECKPOINT_MEMBER)
            if info.file_size > MAX_CHECKPOINT_BYTES:
                raise ArtifactFetchError("Checkpoint exceeds the allowed size.")
            checkpoint = archive.read(CHECKPOINT_MEMBER)
    except zipfile.BadZipFile as exc:
        raise ArtifactFetchError("Downloaded artifact is not a valid ZIP archive.") from exc
    if len(expected_sha256) != 64 or any(c not in "0123456789abcdefABCDEF" for c in expected_sha256):
        raise ArtifactFetchError("Expected SHA-256 must contain exactly 64 hexadecimal characters.")
    actual = hashlib.sha256(checkpoint).hexdigest()
    if actual.lower() != expected_sha256.lower():
        raise ArtifactFetchError(f"SHA-256 mismatch: expected {expected_sha256}, received {actual}.")
    return checkpoint


def fetch_checkpoint(url: str, expected_sha256: str, output: Path) -> dict:
    if url != DEFAULT_URL:
        raise ValueError("checkpoint URL must be the pinned HARUNEXA release asset API endpoint")
    token = os.environ.get("HARUNEXA_GITHUB_TOKEN", "").strip()
    if not token:
        raise ArtifactFetchError("HARUNEXA_GITHUB_TOKEN is required to download this private GitHub Release asset.")
    request = urllib.request.Request(url, headers={
        "User-Agent": "HARUNEXA-experimental-deployer",
        "Accept": "application/octet-stream",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            if response.status != 200:
                raise ArtifactFetchError(f"Release download returned HTTP {response.status}.")
            payload = response.read(MAX_CHECKPOINT_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise ArtifactFetchError(f"GitHub Release download failed with HTTP {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise ArtifactFetchError(f"Could not reach GitHub Releases: {exc}") from exc
    if len(payload) > MAX_CHECKPOINT_BYTES or len(payload) < 1024:
        raise ArtifactFetchError("Checkpoint size is outside the allowed 1 KB–10 MB range.")
    actual = hashlib.sha256(payload).hexdigest()
    if actual.lower() != expected_sha256.lower():
        raise ArtifactFetchError(f"SHA-256 mismatch: expected {expected_sha256}, received {actual}.")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_bytes(payload)
    temporary.replace(output)
    return {"checkpoint_path": str(output), "checkpoint_bytes": len(payload),
            "checkpoint_sha256": actual, "source": "authenticated_github_release_asset", "release_asset_id": 883398327}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--output", type=Path, default=Path("/tmp/harunexa-model/harunexa.pt"))
    args = parser.parse_args()
    try:
        result = fetch_checkpoint(args.url, args.sha256, args.output)
    except (ArtifactFetchError, OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
