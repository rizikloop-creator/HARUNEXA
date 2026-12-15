#!/usr/bin/env python3
"""Prepare Common Voice 26 pt-BR audio locally for ASR training review.

The source archive must be obtained directly through Mozilla Data Collective.
This tool never downloads, publishes, mirrors or uploads dataset content.
It validates archive identity, split TSV/audio pairing, basic MP3 structure,
privacy patterns in transcripts, and split leakage before copying audio locally.
It does not identify speakers or claim full audio decoding validation.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import tarfile
import unicodedata
from collections import Counter
from pathlib import Path, PurePosixPath

DATASET_ID = "cmruxo9ew00d3md07veethj6k"
SOURCE_URL = f"https://mozilladatacollective.com/datasets/{DATASET_ID}"
LICENSE = "CC0-1.0"
EXPECTED_COUNTS = {"train": 3762, "dev": 862, "test": 427}
OUTPUT_SPLITS = {"train": "train", "dev": "validation", "test": "test"}
EMAIL_RE = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)\S+")
CPF_RE = re.compile(r"(?<!\d)\d{3}[. ]?\d{3}[. ]?\d{3}[- ]?\d{2}(?!\d)")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?55\s*)?(?:\(?\d{2}\)?\s*)?9?\d{4}[- ]?\d{4}(?!\d)")
REQUIRED = {"sentence_id", "sentence", "path", "up_votes", "down_votes"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_text(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).split()).strip()


def privacy_reason(text: str) -> str | None:
    if any(p.search(text) for p in (EMAIL_RE, URL_RE, CPF_RE, PHONE_RE)):
        return "possible_personal_data"
    if any(ord(ch) < 32 and ch not in "\t\n\r" for ch in text):
        return "control_character"
    return None


def valid_mp3_header(data: bytes) -> bool:
    """Conservative structural check: ID3 tag or a valid MPEG audio frame header."""
    if len(data) < 4:
        return False
    if data.startswith(b"ID3"):
        # ID3 header must be at least 10 bytes; require a frame sync after tag if present.
        if len(data) < 10:
            return False
        size_bytes = data[6:10]
        if any(b & 0x80 for b in size_bytes):
            return False
        tag_size = ((size_bytes[0] << 21) | (size_bytes[1] << 14) |
                    (size_bytes[2] << 7) | size_bytes[3])
        offset = 10 + tag_size
        data = data[offset:]
        if len(data) < 4:
            return False
    if data[0] != 0xFF or (data[1] & 0xE0) != 0xE0:
        return False
    version = (data[1] >> 3) & 0x03
    layer = (data[1] >> 1) & 0x03
    bitrate_index = (data[2] >> 4) & 0x0F
    sample_index = (data[2] >> 2) & 0x03
    return version != 0x01 and layer != 0 and bitrate_index not in (0, 15) and sample_index != 3


def _safe_member_name(name: str) -> str:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"unsafe archive member path: {name}")
    return str(path)


def _read_tsv(archive: tarfile.TarFile, member: tarfile.TarInfo, split: str):
    stream = archive.extractfile(member)
    if stream is None:
        raise ValueError(f"cannot read {member.name}")
    reader = csv.DictReader(io.TextIOWrapper(stream, encoding="utf-8", newline=""), delimiter="\t")
    if not reader.fieldnames or not REQUIRED.issubset(set(reader.fieldnames)):
        raise ValueError(f"{split}.tsv missing required columns: {sorted(REQUIRED)}")
    rows = []
    for line, row in enumerate(reader, 2):
        try:
            up, down = int(row["up_votes"]), int(row["down_votes"])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{split}.tsv line {line}: invalid vote counts") from exc
        if up <= 0 or down != 0:
            raise ValueError(f"{split}.tsv line {line}: clip fails published vote filter")
        sid = (row.get("sentence_id") or "").strip()
        rel = (row.get("path") or "").strip()
        text = normalize_text(row.get("sentence") or "")
        if not sid or not rel or not text:
            raise ValueError(f"{split}.tsv line {line}: empty sentence_id/path/sentence")
        rel_path = PurePosixPath(rel)
        if rel_path.is_absolute() or ".." in rel_path.parts:
            raise ValueError(f"{split}.tsv line {line}: unsafe audio path")
        reason = privacy_reason(text)
        if reason:
            raise ValueError(f"{split}.tsv line {line}: transcript rejected ({reason})")
        rows.append({"sentence_id": sid, "path": str(rel_path), "text": text})
    return rows


def stage_audio_archive(archive_path: Path, output_dir: Path, expected_sha256: str,
                        enforce_reference_counts: bool = True) -> dict:
    if not re.fullmatch(r"[0-9a-fA-F]{64}", expected_sha256 or ""):
        raise ValueError("--expected-sha256 must be a 64-character SHA-256")
    archive_hash = sha256_file(archive_path)
    if archive_hash.lower() != expected_sha256.lower():
        raise ValueError(f"archive SHA-256 mismatch: expected {expected_sha256}, got {archive_hash}")

    with tarfile.open(archive_path, "r:gz") as archive:
        members = {}
        for member in archive.getmembers():
            if not member.isfile():
                continue
            name = _safe_member_name(member.name)
            if name in members:
                raise ValueError(f"duplicate archive member: {name}")
            members[name] = member

        tsvs = {}
        for split in ("train", "dev", "test"):
            matches = [m for n, m in members.items() if PurePosixPath(n).name.lower() == f"{split}.tsv"]
            if len(matches) != 1:
                raise ValueError(f"expected exactly one {split}.tsv, found {len(matches)}")
            tsvs[split] = matches[0]

        all_rows = {}
        for split, member in tsvs.items():
            rows = _read_tsv(archive, member, split)
            if enforce_reference_counts and len(rows) != EXPECTED_COUNTS[split]:
                raise ValueError(f"{split} count mismatch: expected {EXPECTED_COUNTS[split]}, got {len(rows)}")
            all_rows[split] = rows

        seen_ids, seen_audio, seen_text = set(), set(), {}
        for split in ("test", "dev", "train"):
            for row in all_rows[split]:
                sid, rel, text = row["sentence_id"], row["path"], row["text"]
                if sid in seen_ids:
                    raise ValueError(f"duplicate sentence_id across dataset: {sid}")
                seen_ids.add(sid)
                if rel in seen_audio:
                    raise ValueError(f"audio path reused across dataset: {rel}")
                seen_audio.add(rel)
                digest = hashlib.sha256(text.casefold().encode("utf-8")).hexdigest()
                if digest in seen_text:
                    raise ValueError(f"normalized transcript leakage across splits: {seen_text[digest]} and {split}")
                seen_text[digest] = split

        # Resolve only files inside the archive's clips directory; no path guessing by basename.
        clip_members = {}
        for name, member in members.items():
            parts = PurePosixPath(name).parts
            if "clips" in parts:
                idx = parts.index("clips")
                rel = PurePosixPath(*parts[idx + 1:]).as_posix()
                if rel:
                    if rel in clip_members:
                        raise ValueError(f"ambiguous clips path in archive: {rel}")
                    clip_members[rel] = member

        output_dir.mkdir(parents=True, exist_ok=True)
        counts, bytes_total, rejected = {}, 0, Counter()
        manifest_path = output_dir / "audio_manifest.jsonl"
        with manifest_path.open("w", encoding="utf-8", newline="\n") as manifest:
            for source_split in ("train", "dev", "test"):
                out_split = OUTPUT_SPLITS[source_split]
                split_dir = output_dir / out_split
                split_dir.mkdir(parents=True, exist_ok=True)
                count = 0
                for row in all_rows[source_split]:
                    member = clip_members.get(row["path"])
                    if member is None:
                        raise ValueError(f"missing MP3 for {source_split} sentence_id={row['sentence_id']}")
                    if member.size <= 0 or member.size > 50 * 1024 * 1024:
                        raise ValueError(f"invalid MP3 size for {row['sentence_id']}: {member.size}")
                    source = archive.extractfile(member)
                    if source is None:
                        raise ValueError(f"cannot read MP3 for {row['sentence_id']}")
                    audio = source.read()
                    if len(audio) != member.size or not valid_mp3_header(audio[:65536]):
                        raise ValueError(f"invalid/truncated MP3 structure for {row['sentence_id']}")
                    audio_hash = sha256_bytes(audio)
                    # Use opaque sentence ID as local filename; participant metadata is never retained.
                    target = split_dir / f"{row['sentence_id']}.mp3"
                    if target.exists():
                        raise ValueError(f"output filename collision: {target.name}")
                    target.write_bytes(audio)
                    bytes_total += len(audio)
                    record = {
                        "id": row["sentence_id"], "audio": f"{out_split}/{target.name}",
                        "audio_sha256": audio_hash, "audio_bytes": len(audio),
                        "text": row["text"], "language": "pt-BR", "split": out_split,
                        "dataset_id": DATASET_ID, "source": SOURCE_URL, "license": LICENSE,
                        "authorization_status": "PENDING_AUDIO_REVIEW",
                    }
                    manifest.write(json.dumps(record, ensure_ascii=False) + "\n")
                    count += 1
                counts[out_split] = count

    report = {
        "dataset_id": DATASET_ID, "source_archive_sha256": archive_hash,
        "source_counts": {OUTPUT_SPLITS[k]: len(v) for k, v in all_rows.items()},
        "staged_audio_counts": counts, "staged_audio_bytes": bytes_total,
        "audio_manifest": manifest_path.name,
        "checks": {
            "archive_sha256": "PASS", "three_source_splits": "PASS",
            "audio_transcript_pairing": "PASS", "duplicate_ids_and_audio_paths": "PASS",
            "cross_split_transcript_leakage": "PASS", "basic_mp3_frame_header": "PASS",
            "transcript_privacy_patterns": "PASS",
        },
        "limitations": [
            "MP3 validation checks structure/header and byte integrity, not full decoding or listening review.",
            "Privacy pattern screening is heuristic and is not proof of anonymization.",
            "No speaker identification or speaker profiling is performed.",
            "Dataset files must remain local and must not be re-hosted, mirrored or redistributed.",
            "This staging report is not legal approval or training authorization.",
        ],
        "authorization_status": "PENDING_AUDIO_REVIEW",
        "training_authorized": False,
    }
    (output_dir / "audio_staging_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    if not args.archive.is_file():
        parser.error(f"archive does not exist: {args.archive}")
    try:
        print(json.dumps(stage_audio_archive(args.archive, args.output_dir, args.expected_sha256),
                         ensure_ascii=False, indent=2))
    except (OSError, tarfile.TarError, UnicodeDecodeError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
