#!/usr/bin/env python3
"""Prepare one Project Gutenberg candidate for human rights review.

Default is dry-run metadata only. It does not download or approve anything.
Pass --download only after the matching rights_registry row is decision=approve.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

CANDIDATES = {
    "54829": {
        "title": "Memórias póstumas de Brás Cubas",
        "author": "Machado de Assis",
        "year": 1881,
        "url": "https://www.gutenberg.org/ebooks/54829",
        "txt_url": "https://www.gutenberg.org/files/54829/54829-0.txt",
    }
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ebook-id", default="54829")
    parser.add_argument("--registry", type=Path, default=Path("data/rights_registry.pending.tsv"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw/gutenberg_review"))
    parser.add_argument("--download", action="store_true", help="Refused unless registry decision is approve")
    args = parser.parse_args()
    meta = CANDIDATES.get(args.ebook_id)
    if meta is None:
        raise SystemExit(f"unknown ebook id {args.ebook_id}")
    report = {
        "ebook_id": args.ebook_id,
        "status": "REVIEW_ONLY_NOT_DOWNLOADED",
        "download_requested": args.download,
        "metadata": meta,
        "note": "No training authorization. Fill data/rights_registry.pending.tsv with decision=approve before any download.",
    }
    if args.download:
        text = args.registry.read_text(encoding="utf-8") if args.registry.is_file() else ""
        if "\tdecision\t" in text and "\tapprove\t" in text and args.ebook_id in text:
            report["status"] = "DOWNLOAD_ALLOWED_BY_REGISTRY"
        else:
            report["status"] = "DOWNLOAD_BLOCKED_REGISTRY_NOT_APPROVED"
            print(json.dumps(report, ensure_ascii=False, indent=2))
            raise SystemExit(2)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / f"{args.ebook_id}-review.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
