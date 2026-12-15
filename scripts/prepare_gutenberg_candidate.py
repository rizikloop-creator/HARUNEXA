#!/usr/bin/env python3
"""Prepare Project Gutenberg candidates for human rights review.

Default is dry-run metadata only. It does not download or approve anything.
Pass --download only after the matching rights_registry row is decision=approve.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

CANDIDATES = {
    "54829": {
        "title": "Memórias póstumas de Brás Cubas",
        "author": "Machado de Assis",
        "year": 1881,
        "url": "https://www.gutenberg.org/ebooks/54829",
        "txt_url": "https://www.gutenberg.org/files/54829/54829-0.txt",
    },
    "55752": {
        "title": "Dom Casmurro",
        "author": "Machado de Assis",
        "year": 1899,
        "url": "https://www.gutenberg.org/ebooks/55752",
        "txt_url": "https://www.gutenberg.org/files/55752/55752-0.txt",
    },
    "55682": {
        "title": "Quincas Borba",
        "author": "Machado de Assis",
        "year": 1891,
        "url": "https://www.gutenberg.org/ebooks/55682",
        "txt_url": "https://www.gutenberg.org/files/55682/55682-0.txt",
    },
    "67535": {
        "title": "Triste Fim de Policarpo Quaresma",
        "author": "Lima Barreto",
        "year": 1915,
        "url": "https://www.gutenberg.org/ebooks/67535",
        "txt_url": "https://www.gutenberg.org/files/67535/67535-0.txt",
    },
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ebook-id", default="54829")
    parser.add_argument("--all", action="store_true", help="Emit review metadata for every candidate")
    parser.add_argument("--registry", type=Path, default=Path("data/rights_registry.pending.tsv"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw/gutenberg_review"))
    parser.add_argument("--download", action="store_true", help="Refused unless registry decision is approve")
    args = parser.parse_args()
    ids = list(CANDIDATES) if args.all else [args.ebook_id]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for ebook_id in ids:
        meta = CANDIDATES.get(ebook_id)
        if meta is None:
            raise SystemExit(f"unknown ebook id {ebook_id}")
        report = {
            "ebook_id": ebook_id,
            "status": "REVIEW_ONLY_NOT_DOWNLOADED",
            "download_requested": args.download,
            "metadata": meta,
            "note": "No training authorization. Set decision=approve in data/rights_registry.pending.tsv before any download.",
        }
        if args.download:
            text = args.registry.read_text(encoding="utf-8") if args.registry.is_file() else ""
            if "\tapprove\t" in text and ebook_id in text:
                report["status"] = "DOWNLOAD_ALLOWED_BY_REGISTRY"
            else:
                report["status"] = "DOWNLOAD_BLOCKED_REGISTRY_NOT_APPROVED"
                print(json.dumps(report, ensure_ascii=False, indent=2))
                raise SystemExit(2)
        (args.output_dir / f"{ebook_id}-review.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
