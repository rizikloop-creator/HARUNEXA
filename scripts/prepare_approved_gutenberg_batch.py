#!/usr/bin/env python3
"""Download, verify and prepare the individually reviewed Gutenberg batch."""
from __future__ import annotations

import argparse
import hashlib
import json
import urllib.error
import urllib.request
from pathlib import Path

from scripts.prepare_approved_gutenberg import build_rows, strip_platform, window_text
from scripts.validate_rights_registry import validate_registry
from training.authorization import validate_training_authorization

MAX_DOWNLOAD_BYTES = 25 * 1024 * 1024
USER_AGENT = "HARUNEXA-authorized-corpus-preparation/1.0"


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_text(ebook_id: str) -> tuple[str, str, bytes]:
    urls = (
        f"https://www.gutenberg.org/cache/epub/{ebook_id}/pg{ebook_id}.txt",
        f"https://www.gutenberg.org/ebooks/{ebook_id}.txt.utf-8",
    )
    failures = []
    for url in urls:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                payload = response.read(MAX_DOWNLOAD_BYTES + 1)
                if response.status != 200:
                    raise ValueError(f"HTTP {response.status}")
                if len(payload) > MAX_DOWNLOAD_BYTES:
                    raise ValueError("download exceeds 25 MiB limit")
                if len(payload) < 1024:
                    raise ValueError("download is unexpectedly small")
            return payload.decode("utf-8-sig", errors="strict"), url, payload
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, UnicodeDecodeError, ValueError) as exc:
            failures.append(f"{url}: {exc}")
    raise RuntimeError("could not download a valid UTF-8 Project Gutenberg text: " + " | ".join(failures))


def jsonl_bytes(rows: list[dict]) -> bytes:
    return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows).encode("utf-8")


def verify_header(raw: str, *, ebook_id: str, author: str) -> dict[str, str]:
    header = {}
    for key in ("Title", "Author", "Language"):
        prefix = key + ":"
        line = next((line.strip() for line in raw.splitlines() if line.startswith(prefix)), "")
        if not line:
            raise ValueError(f"eBook #{ebook_id}: missing {key} header")
        header[key.lower()] = line.split(":", 1)[1].strip()
    if header["author"] != author:
        raise ValueError(
            f"eBook #{ebook_id}: author mismatch; expected {author!r}, received {header['author']!r}"
        )
    if header["language"].casefold() != "portuguese":
        raise ValueError(f"eBook #{ebook_id}: expected original Portuguese text")
    return header


def write_jsonl(path: Path, rows: list[dict]) -> dict:
    payload = jsonl_bytes(rows)
    path.write_bytes(payload)
    return {"sha256": sha256_bytes(payload), "bytes": len(payload), "documents": len(rows)}


def prepare(args: argparse.Namespace) -> dict:
    source_manifest = json.loads(args.source_manifest.read_text(encoding="utf-8"))
    if source_manifest.get("approved_by") != "project_owner":
        raise PermissionError("source batch lacks project-owner approval")
    if source_manifest.get("evidence") != "user-authorization:chat-2026-12-15-gutenberg-batch":
        raise PermissionError("source batch authorization evidence does not match the recorded approval")
    if source_manifest.get("not_mixed_with_54829_windows") is not True:
        raise PermissionError("Memórias póstumas (#54829) must remain separate from this batch")

    approved_rows, errors = validate_registry(args.rights_registry)
    if errors:
        raise ValueError("rights registry rejected: " + "; ".join(errors))
    rights_by_id = {row["filename"]: row for row in approved_rows}
    works = source_manifest.get("works")
    if not isinstance(works, list) or len(works) != 12:
        raise ValueError("expected the exact 12-work approved Gutenberg batch")
    expected_ids = {f"gutenberg-{work['ebook_id']}" for work in works}
    if set(rights_by_id) != expected_ids or len(approved_rows) != 12:
        raise PermissionError("rights registry must contain exactly one approved row for each of the 12 works")

    held_out = set(source_manifest.get("held_out_whole_works", []))
    split_books = {"train": [], "validation": [], "test": []}
    split_rows = {"train": [], "validation": [], "test": []}
    integrity = []

    for work in works:
        ebook_id = str(work["ebook_id"])
        document_id = f"gutenberg-{ebook_id}"
        split = work["split"]
        rights = rights_by_id[document_id]
        if split not in split_rows:
            raise ValueError(f"invalid split for eBook #{ebook_id}: {split}")
        for field, expected in (
            ("source_url", work["source_url"]),
            ("work_title", work["title"]),
            ("author", work["author"]),
            ("publication_year", work["publication_year"]),
        ):
            if rights[field] != expected:
                raise PermissionError(f"{document_id}: rights registry {field} does not match approved batch")
        if rights["decision"] != "approve" or rights["license"] != "Public-Domain":
            raise PermissionError(f"{document_id}: document is not individually approved as Public-Domain")

        raw, raw_url, raw_payload = download_text(ebook_id)
        header = verify_header(raw, ebook_id=ebook_id, author=work["author"])
        cleaned = strip_platform(raw)
        clean_bytes = cleaned.encode("utf-8")
        clean_sha = sha256_bytes(clean_bytes)
        if clean_sha != work["clean_sha256"]:
            raise ValueError(
                f"{document_id}: clean-text SHA-256 mismatch; expected {work['clean_sha256']}, received {clean_sha}"
            )
        if len(cleaned) != int(work["chars"]):
            raise ValueError(f"{document_id}: cleaned character count differs from the approved manifest")

        chunks = window_text(cleaned)
        original_words = cleaned.split()
        chunk_words = [word for chunk in chunks for word in chunk.split()]
        if chunk_words != original_words:
            raise ValueError(f"{document_id}: windowing changed, split or dropped words")
        rows = build_rows(
            cleaned,
            ebook_id=ebook_id,
            title=work["title"],
            author=work["author"],
            year=work["publication_year"],
            split=split,
            source_url=rights["source_url"],
            license_evidence_url=rights["license_evidence_url"],
        )
        if len(rows) != len(chunks):
            raise AssertionError(f"{document_id}: row/window count mismatch")
        split_rows[split].extend(rows)
        split_books[split].append(document_id)

        per_work_payload = jsonl_bytes(rows)
        integrity.append({
            "document_id": document_id,
            "ebook_id": ebook_id,
            "title": work["title"],
            "source_header_title": header["title"],
            "author": header["author"],
            "language": header["language"],
            "split": split,
            "raw_text_url": raw_url,
            "raw_text_sha256": sha256_bytes(raw_payload),
            "clean_sha256": clean_sha,
            "characters": len(cleaned),
            "previous_window_count": int(work["windows"]),
            "prepared_window_count": len(rows),
            "previous_jsonl_sha256": work["jsonl_sha256"],
            "prepared_jsonl_sha256": sha256_bytes(per_work_payload),
            "word_sequence_preserved": True,
            "rights_registry_filename": rights["filename"],
            "platform_license_policy_url": work["platform_license_policy_url"],
            "brazilian_license_evidence_url": rights["license_evidence_url"],
        })

    if len(split_books["train"]) != 10 or len(split_books["validation"]) != 1 or len(split_books["test"]) != 1:
        raise ValueError("split must remain 10 whole training works, 1 whole validation work and 1 whole test work")
    if set(split_books["validation"] + split_books["test"]) != {
        f"gutenberg-{ebook_id}" for ebook_id in held_out
    }:
        raise ValueError("held-out whole-work assignments changed")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    split_paths = {
        "train": args.output_dir / "train.jsonl",
        "validation": args.output_dir / "valid.jsonl",
        "test": args.output_dir / "test.jsonl",
    }
    file_entries = {
        "train.jsonl": write_jsonl(split_paths["train"], split_rows["train"]),
        "valid.jsonl": write_jsonl(split_paths["validation"], split_rows["validation"]),
        "test.jsonl": write_jsonl(split_paths["test"], split_rows["test"]),
    }
    rights_review = {document_id: rights_by_id[document_id] for document_id in sorted(rights_by_id)}
    authorization_manifest = {
        "corpus_type": "approved_external_documents",
        "rights_decision": "APPROVED_BY_DOCUMENT_REVIEW",
        "batch": source_manifest["batch"],
        "approval_evidence": source_manifest["evidence"],
        "not_mixed_with_54829_windows": True,
        "approved_files": sorted(rights_review),
        "rights_review": rights_review,
        "files": file_entries,
        "source_manifest_sha256": sha256_file(args.source_manifest),
        "rights_registry_sha256": sha256_file(args.rights_registry),
        "windowing_version": 2,
        "work_integrity": integrity,
    }
    manifest_path = args.output_dir / "manifest.json"
    manifest_path.write_text(
        json.dumps(authorization_manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    authorization = validate_training_authorization(
        manifest_path,
        split_paths["train"],
        split_paths["validation"],
        split_paths["test"],
    )
    report = {
        "status": "AUTHORIZED_CORPUS_PREPARED",
        "authorization": authorization,
        "manifest_sha256": sha256_file(manifest_path),
        "source_manifest_sha256": authorization_manifest["source_manifest_sha256"],
        "rights_registry_sha256": authorization_manifest["rights_registry_sha256"],
        "work_count": len(integrity),
        "train_works": len(split_books["train"]),
        "validation_works": len(split_books["validation"]),
        "test_works": len(split_books["test"]),
        "train_windows": len(split_rows["train"]),
        "validation_windows": len(split_rows["validation"]),
        "test_windows": len(split_rows["test"]),
        "train_characters": sum(x["characters"] for x in integrity if x["split"] == "train"),
        "validation_characters": sum(x["characters"] for x in integrity if x["split"] == "validation"),
        "test_characters": sum(x["characters"] for x in integrity if x["split"] == "test"),
        "word_sequence_preserved_for_all_works": all(x["word_sequence_preserved"] for x in integrity),
        "files": file_entries,
        "work_integrity": integrity,
        "manifest_path": str(manifest_path),
    }
    report_path = args.output_dir / "preparation-report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--rights-registry", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = prepare(args)
    except (OSError, ValueError, PermissionError, RuntimeError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps({key: value for key, value in report.items() if key != "work_integrity"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
