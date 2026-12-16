#!/usr/bin/env python3
"""Fetch and verify a pinned HARUNEXA checkpoint without replacing it on failure."""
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

# Legacy smoke checkpoint remains the default rollback path.
DEFAULT_URL = "https://github.com/rizikloop-creator/HARUNEXA/releases/download/harunexa-synthetic-smoke/harunexa-synthetic-smoke.pt"
CHECKPOINT_MEMBER = "outputs/harunexa-synthetic-smoke.pt"
MAX_CHECKPOINT_BYTES = 10 * 1024 * 1024
MAX_ARCHIVE_BYTES = 25 * 1024 * 1024

# Exact inventory of the pinned Actions artifact. Unexpected or duplicate ZIP
# members fail closed; the checkpoint and tokenizer are verified separately.
BPE2048_ARTIFACT_URL = "https://api.github.com/repos/rizikloop-creator/HARUNEXA/actions/artifacts/16962276592/zip"
BPE2048_ARCHIVE_SHA256 = "5788893860e01e3eaaa6ab9208f3e2073c5642964c9c93ae64cdea1c1a92fd3b"
BPE2048_CHECKPOINT_MEMBER = "home/runner/work/HARUNEXA/HARUNEXA/outputs/experimental/harunexa-gutenberg-bpe2048.pt"
BPE2048_CHECKPOINT_SHA256 = "165829c625946c446e42ad46f2fa9fa5c75ba7d8e49d3aea772dc2e88c802bae"
BPE2048_TOKENIZER_MEMBER = "home/runner/work/HARUNEXA/HARUNEXA/outputs/experimental/harunexa-gutenberg-bpe2048.tokenizer.json"
BPE2048_TOKENIZER_SHA256 = "42cb1a8afbda12079d2006d6d0969b96a1e6a657d87cb404ae81d991728ac5d5"
BPE2048_MEMBERS = {
    BPE2048_CHECKPOINT_MEMBER,
    BPE2048_TOKENIZER_MEMBER,
    "home/runner/work/HARUNEXA/HARUNEXA/outputs/experimental/harunexa-gutenberg-bpe2048.metrics.jsonl",
    "home/runner/work/HARUNEXA/HARUNEXA/outputs/experimental/harunexa-gutenberg-bpe2048-validation-bpb.json",
    "home/runner/work/HARUNEXA/HARUNEXA/outputs/experimental/harunexa-gutenberg-bpe2048-test-bpb.json",
    "home/runner/work/HARUNEXA/HARUNEXA/outputs/experimental/harunexa-gutenberg-bpe2048-ptbr-evaluation.json",
    "home/runner/work/HARUNEXA/HARUNEXA/outputs/experimental/harunexa-gutenberg-bpe2048-summary.json",
    "tmp/harunexa-gutenberg/manifest.json",
    "tmp/harunexa-gutenberg/preparation-report.json",
}


class ArtifactFetchError(RuntimeError):
    """Raised when an artifact is missing, invalid, or fails integrity checks."""


CheckpointFetchError = ArtifactFetchError


def _valid_sha256(value: str) -> bool:
    return len(value) == 64 and all(c in "0123456789abcdefABCDEF" for c in value)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_checkpoint(archive_bytes: bytes, expected_sha256: str) -> bytes:
    """Legacy exact-member extractor retained for the existing smoke asset."""
    if not _valid_sha256(expected_sha256):
        raise ArtifactFetchError("Expected SHA-256 must contain exactly 64 hexadecimal characters.")
    try:
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            names = archive.namelist()
            if names.count(CHECKPOINT_MEMBER) != 1 or len(names) != 1:
                raise ArtifactFetchError("Legacy archive must contain exactly its one expected checkpoint member.")
            info = archive.getinfo(CHECKPOINT_MEMBER)
            if info.file_size > MAX_CHECKPOINT_BYTES:
                raise ArtifactFetchError("Checkpoint exceeds the allowed size.")
            checkpoint = archive.read(CHECKPOINT_MEMBER)
    except zipfile.BadZipFile as exc:
        raise ArtifactFetchError("Downloaded artifact is not a valid ZIP archive.") from exc
    actual = _sha256(checkpoint)
    if actual.lower() != expected_sha256.lower():
        raise ArtifactFetchError(f"SHA-256 mismatch: expected {expected_sha256}, received {actual}.")
    return checkpoint


def extract_bpe2048(archive_bytes: bytes) -> tuple[bytes, bytes]:
    """Validate archive digest, exact member inventory, checkpoint and tokenizer."""
    if len(archive_bytes) > MAX_ARCHIVE_BYTES:
        raise ArtifactFetchError("BPE-2048 archive exceeds the allowed size.")
    archive_digest = _sha256(archive_bytes)
    if archive_digest != BPE2048_ARCHIVE_SHA256:
        raise ArtifactFetchError(
            f"Archive SHA-256 mismatch: expected {BPE2048_ARCHIVE_SHA256}, received {archive_digest}."
        )
    try:
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            infos = archive.infolist()
            names = [item.filename for item in infos]
            if len(names) != len(set(names)):
                raise ArtifactFetchError("Artifact contains duplicate ZIP members.")
            if set(names) != BPE2048_MEMBERS:
                missing = sorted(BPE2048_MEMBERS - set(names))
                unexpected = sorted(set(names) - BPE2048_MEMBERS)
                raise ArtifactFetchError(
                    f"Artifact member inventory mismatch; missing={missing}; unexpected={unexpected}."
                )
            by_name = {item.filename: item for item in infos}
            if by_name[BPE2048_CHECKPOINT_MEMBER].file_size > 20 * 1024 * 1024:
                raise ArtifactFetchError("BPE-2048 checkpoint exceeds the allowed size.")
            if by_name[BPE2048_TOKENIZER_MEMBER].file_size > 1024 * 1024:
                raise ArtifactFetchError("BPE-2048 tokenizer exceeds the allowed size.")
            checkpoint = archive.read(BPE2048_CHECKPOINT_MEMBER)
            tokenizer = archive.read(BPE2048_TOKENIZER_MEMBER)
    except zipfile.BadZipFile as exc:
        raise ArtifactFetchError("BPE-2048 artifact is not a valid ZIP archive.") from exc

    checkpoint_digest = _sha256(checkpoint)
    tokenizer_digest = _sha256(tokenizer)
    if checkpoint_digest != BPE2048_CHECKPOINT_SHA256:
        raise ArtifactFetchError(
            f"Checkpoint SHA-256 mismatch: expected {BPE2048_CHECKPOINT_SHA256}, received {checkpoint_digest}."
        )
    if tokenizer_digest != BPE2048_TOKENIZER_SHA256:
        raise ArtifactFetchError(
            f"Tokenizer SHA-256 mismatch: expected {BPE2048_TOKENIZER_SHA256}, received {tokenizer_digest}."
        )
    try:
        json.loads(tokenizer.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ArtifactFetchError("Tokenizer is not valid UTF-8 JSON.") from exc
    return checkpoint, tokenizer


def _download(url: str, token: str, max_bytes: int) -> bytes:
    headers = {
        "User-Agent": "HARUNEXA-experimental-deployer",
        "Accept": "application/vnd.github+json, application/octet-stream",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            if response.status != 200:
                raise ArtifactFetchError(f"GitHub download returned HTTP {response.status}.")
            payload = response.read(max_bytes + 1)
    except urllib.error.HTTPError as exc:
        raise ArtifactFetchError(f"GitHub download failed with HTTP {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise ArtifactFetchError(f"Could not reach GitHub: {exc}") from exc
    if len(payload) > max_bytes:
        raise ArtifactFetchError("Downloaded file exceeds the allowed size.")
    return payload


def _atomic_write(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".verified.tmp")
    temporary.write_bytes(payload)
    temporary.replace(path)


def fetch_checkpoint(url: str, expected_sha256: str, output: Path) -> dict:
    """Fetch legacy smoke checkpoint; unchanged behavior and defaults."""
    if url != DEFAULT_URL:
        raise ValueError("legacy checkpoint URL must be the pinned HARUNEXA smoke release asset URL")
    if not _valid_sha256(expected_sha256):
        raise ArtifactFetchError("Expected SHA-256 must contain exactly 64 hexadecimal characters.")
    payload = _download(url, os.environ.get("HARUNEXA_GITHUB_TOKEN", "").strip(), MAX_CHECKPOINT_BYTES)
    if len(payload) < 1024:
        raise ArtifactFetchError("Checkpoint size is below the allowed minimum.")
    actual = _sha256(payload)
    if actual.lower() != expected_sha256.lower():
        raise ArtifactFetchError(f"SHA-256 mismatch: expected {expected_sha256}, received {actual}.")
    _atomic_write(output, payload)
    return {"checkpoint_path": str(output), "checkpoint_bytes": len(payload),
            "checkpoint_sha256": actual, "source": "github_release_asset",
            "release_asset_id": 883398327, "model": "synthetic-smoke"}


def fetch_bpe2048(output: Path, tokenizer_output: Path) -> dict:
    token = os.environ.get("HARUNEXA_GITHUB_TOKEN", "").strip()
    if not token:
        raise ArtifactFetchError("HARUNEXA_GITHUB_TOKEN is required to download the private Actions artifact.")
    archive = _download(BPE2048_ARTIFACT_URL, token, MAX_ARCHIVE_BYTES)
    checkpoint, tokenizer = extract_bpe2048(archive)
    # No target path is touched until archive, member inventory, both hashes,
    # and tokenizer UTF-8/JSON have all passed.
    _atomic_write(tokenizer_output, tokenizer)
    _atomic_write(output, checkpoint)
    return {
        "model": "gutenberg-bpe2048-experimental",
        "checkpoint_path": str(output),
        "checkpoint_bytes": len(checkpoint),
        "checkpoint_sha256": _sha256(checkpoint),
        "tokenizer_path": str(tokenizer_output),
        "tokenizer_bytes": len(tokenizer),
        "tokenizer_sha256": _sha256(tokenizer),
        "archive_sha256": _sha256(archive),
        "source": "github_actions_artifact",
        "artifact_id": 16962276592,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("synthetic-smoke", "bpe2048"), default="synthetic-smoke")
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--sha256", default=os.environ.get(
        "HARUNEXA_EXPECTED_SHA256", "ce5fbf8f29a6176235c063f0586ac43cb078d412d6321cbe656a1a7ee8150cd0"))
    parser.add_argument("--output", type=Path, default=Path("/tmp/harunexa-model/harunexa.pt"))
    parser.add_argument("--tokenizer-output", type=Path,
                        default=Path("/tmp/harunexa-model/tokenizer.json"))
    args = parser.parse_args()
    try:
        if args.model == "bpe2048":
            result = fetch_bpe2048(args.output, args.tokenizer_output)
        else:
            result = fetch_checkpoint(args.url, args.sha256, args.output)
    except (ArtifactFetchError, OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
