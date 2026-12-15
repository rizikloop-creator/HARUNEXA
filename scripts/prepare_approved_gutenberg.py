#!/usr/bin/env python3
"""Strip Project Gutenberg wrappers and window an already-downloaded text.

Does not download and does not approve anything. The caller must pass a file
whose rights row is already decision=approve. Platform trademark, license and
transcriber credit lines are removed before any training window is written.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

START = "*** START OF THE PROJECT GUTENBERG EBOOK"
END = "*** END OF THE PROJECT GUTENBERG EBOOK"


def strip_platform(raw: str) -> str:
    start = raw.find(START)
    end = raw.find(END)
    if start < 0 or end < 0 or end <= start:
        raise ValueError("Project Gutenberg start/end markers were not found")
    body = raw[raw.find("\n", start) + 1 : end]
    lines = body.splitlines()
    index = 0
    while index < len(lines) and not lines[index].strip():
        index += 1
    if index < len(lines) and lines[index].lower().startswith("produced by"):
        while index < len(lines) and lines[index].strip():
            index += 1
        while index < len(lines) and not lines[index].strip():
            index += 1
    kept = []
    for line in lines[index:]:
        stripped = line.strip()
        if stripped.lower().startswith("[illustration"):
            continue
        kept.append(line.rstrip())
    text = "\n".join(kept).strip() + "\n"
    lowered = text.lower()
    if "project gutenberg" in lowered or "gutenberg.org" in lowered:
        raise ValueError("platform residue remained after stripping")
    if "\ufffd" in text:
        raise ValueError("replacement character in body")
    return text


def split_long_paragraph(paragraph: str, target: int) -> list[str]:
    """Split only at whitespace; never cut a word at a fixed character offset."""
    pieces: list[str] = []
    start = 0
    while start < len(paragraph):
        limit = min(start + target, len(paragraph))
        end = limit
        if limit < len(paragraph):
            boundary = paragraph.rfind(" ", start + 1, limit + 1)
            if boundary <= start:
                boundary = paragraph.find(" ", limit)
                if boundary < 0:
                    boundary = len(paragraph)
            end = boundary
        piece = paragraph[start:end].strip()
        if piece:
            pieces.append(piece)
        start = end
    return pieces


def window_text(text: str, target: int = 2000) -> list[str]:
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    chunks: list[str] = []
    buffer = ""
    for paragraph in paragraphs:
        if len(paragraph) > target * 2:
            if buffer:
                chunks.append(buffer)
                buffer = ""
            chunks.extend(split_long_paragraph(paragraph, target))
            continue
        candidate = paragraph if not buffer else buffer + "\n\n" + paragraph
        if buffer and len(candidate) > target:
            chunks.append(buffer)
            buffer = paragraph
        else:
            buffer = candidate
    if buffer:
        chunks.append(buffer)
    return chunks


def build_rows(
    text: str, *, ebook_id: str, title: str, author: str, year: str,
    split: str, source_url: str, license_evidence_url: str,
) -> list[dict]:
    rows = []
    for index, chunk in enumerate(window_text(text), start=1):
        doc_id = f"gutenberg-{ebook_id}-{index:04d}"
        rows.append(
            {
                "id": doc_id,
                "document_id": f"gutenberg-{ebook_id}",
                "work_title": title,
                "author": author,
                "language": "pt-BR",
                "source_id": f"gutenberg:{ebook_id}",
                "source": source_url,
                "license": "Public-Domain",
                "license_evidence_url": license_evidence_url,
                "rights_status": "verified_public_domain",
                "text": chunk,
                "split": split,
                "publication_year": year,
            }
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--clean", type=Path, required=True)
    parser.add_argument("--jsonl", type=Path, required=True)
    parser.add_argument("--ebook-id", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--author", required=True)
    parser.add_argument("--year", required=True)
    parser.add_argument("--split", choices=("train", "validation", "test"), required=True)
    parser.add_argument("--source-url", required=True)
    parser.add_argument("--license-evidence-url", required=True)
    args = parser.parse_args()
    if not args.source_url.startswith("https://") or not args.license_evidence_url.startswith("https://"):
        parser.error("source and license evidence URLs must use HTTPS")
    cleaned = strip_platform(args.input.read_text(encoding="utf-8"))
    rows = build_rows(
        cleaned,
        ebook_id=args.ebook_id,
        title=args.title,
        author=args.author,
        year=args.year,
        split=args.split,
        source_url=args.source_url,
        license_evidence_url=args.license_evidence_url,
    )
    args.clean.parent.mkdir(parents=True, exist_ok=True)
    args.clean.write_text(cleaned, encoding="utf-8")
    args.jsonl.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    print(json.dumps({"ebook_id": args.ebook_id, "chars": len(cleaned), "windows": len(rows), "split": args.split}))


if __name__ == "__main__":
    main()
