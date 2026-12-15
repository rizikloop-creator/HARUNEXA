#!/usr/bin/env python3
"""Fetch the pinned experimental HARUNEXA checkpoint from a public GitHub Release."""
from __future__ import annotations
import argparse
import hashlib
import json
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_URL = "https://github.com/rizikloop-creator/HARUNEXA/releases/download/harunexa-synthetic-smoke/harunexa-synthetic-smoke.pt"
MAX_CHECKPOINT_BYTES = 10 * 1024 * 1024


class CheckpointFetchError(RuntimeError):
    pass


def fetch_checkpoint(url: str, expected_sha256: str, output: Path) -> dict:
    if not url.startswith("https://github.com/rizikloop-creator/HARUNEXA/releases/download/"):
        raise ValueError("checkpoint URL must be an HTTPS asset from the HARUNEXA GitHub Releases")
    if len(expected_sha256) != 64 or any(c not in "0123456789abcdefABCDEF" for c in expected_sha256):
        raise ValueError("expected SHA-256 must contain exactly 64 hexadecimal characters")
    request = urllib.request.Request(url, headers={"User-Agent": "HARUNEXA-experimental-deployer"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            if response.status != 200:
                raise CheckpointFetchError(f"Release download returned HTTP {response.status}.")
            checkpoint = response.read(MAX_CHECKPOINT_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise CheckpointFetchError(f"GitHub Release download failed with HTTP {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise CheckpointFetchError(f"Could not reach GitHub Releases: {exc}") from exc
    if len(checkpoint) > MAX_CHECKPOINT_BYTES or len(checkpoint) < 1024:
        raise CheckpointFetchError("Checkpoint size is outside the allowed 1 KB–10 MB range.")
    actual = hashlib.sha256(checkpoint).hexdigest()
    if actual.lower() != expected_sha256.lower():
        raise CheckpointFetchError(f"Checkpoint SHA-256 mismatch: expected {expected_sha256}, received {actual}.")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_bytes(checkpoint)
    temporary.replace(output)
    return {"checkpoint_path": str(output), "checkpoint_bytes": len(checkpoint),
            "checkpoint_sha256": actual, "source": "github_release"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--output", type=Path, default=Path("/tmp/harunexa-model/harunexa.pt"))
    args = parser.parse_args()
    try:
        result = fetch_checkpoint(args.url, args.sha256, args.output)
    except (CheckpointFetchError, OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
