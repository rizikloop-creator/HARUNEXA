"""Audit unique PDF documents in the candidate PT-BR Hugging Face dataset.

This is a metadata/content triage tool only. It does not establish copyright,
license, provenance, authorship, translation status, or privacy compliance.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

DATASET_ID = "dataseek/ptbr-books-publicos"
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
URL_RE = re.compile(r"https?://\S+|\bwww\.\S+", re.IGNORECASE)
PHONE_RE = re.compile(r"(?<!\w)(?:\+?55\s*)?(?:\(?\d{2}\)?\s*)?9?\d{4}[-. ]?\d{4}(?!\w)")


def summarize_rows(rows):
    docs = {}
    category_docs = Counter()
    for row in rows:
        filename = str(row.get("filename", "")).strip()
        if not filename:
            continue
        category = str(row.get("book_type", "unknown")).strip() or "unknown"
        text = " ".join(str(row.get("text", "")).split())
        if filename not in docs:
            docs[filename] = {
                "filename": filename,
                "category": category,
                "chunks": 0,
                "characters": 0,
                "sample": text[:500],
                "privacy_pattern_flags": [],
            }
        doc = docs[filename]
        doc["chunks"] += 1
        doc["characters"] += len(text)
        combined = doc["sample"] + " " + text
        flags = []
        if EMAIL_RE.search(combined):
            flags.append("email_pattern")
        if URL_RE.search(combined):
            flags.append("url_pattern")
        if PHONE_RE.search(combined):
            flags.append("phone_pattern")
        doc["privacy_pattern_flags"] = sorted(set(doc["privacy_pattern_flags"]) | set(flags))

    for doc in docs.values():
        category_docs[doc["category"]] += 1

    return {
        "dataset": DATASET_ID,
        "records_seen": sum(doc["chunks"] for doc in docs.values()),
        "unique_documents": len(docs),
        "unique_documents_by_category": dict(sorted(category_docs.items())),
        "documents": sorted(docs.values(), key=lambda item: (item["category"], item["filename"])),
        "limitations": [
            "Category codes are reproduced as supplied; this script does not infer their meaning.",
            "A sample excerpt is not a full-document review.",
            "Pattern flags are incomplete and are not PII detection or anonymization.",
            "No title, author, source URL, license, copyright status, or translation rights are verified.",
            "Do not use this report alone to approve documents for training.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/audit"))
    args = parser.parse_args()
    try:
        from datasets import load_dataset
    except ImportError:
        parser.error("Install optional dependency first: pip install -r requirements-data.txt")

    report = summarize_rows(load_dataset(DATASET_ID, split="train"))
    args.output.mkdir(parents=True, exist_ok=True)
    json_path = args.output / "document_audit.json"
    csv_path = args.output / "document_audit.csv"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=[
            "filename", "category", "chunks", "characters", "privacy_pattern_flags", "sample"
        ])
        writer.writeheader()
        for doc in report["documents"]:
            row = dict(doc)
            row["privacy_pattern_flags"] = ";".join(row["privacy_pattern_flags"])
            writer.writerow(row)
    print(json.dumps({k: v for k, v in report.items() if k != "documents"}, ensure_ascii=False, indent=2))
    print(f"\nRelatórios: {json_path} e {csv_path}")
    print("ATENÇÃO: auditoria não comprova licença, autoria, origem ou domínio público.")


if __name__ == "__main__":
    main()
