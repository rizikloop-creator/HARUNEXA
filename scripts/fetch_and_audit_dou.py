#!/usr/bin/env python3
"""Download one pinned DOU Parquet snapshot and run metadata/privacy triage.

The source Parquet and temporary JSONL stay inside a temporary directory.
Only a text-free audit report is written to the requested output path.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import tempfile
from datetime import date, datetime
from pathlib import Path

import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download

from scripts.audit_dou_records import audit_records

DATASET_ID = "dataseek/ptbr-dou"
REVISION = "23d9aef6ab7744ae76ef3af222ec82ec5cc66772"
PARQUET_NAME = "data/data_0.parquet"
EXPECTED_BYTES = 30_169_798
EXPECTED_SHA256 = "44faec35a011fd9eab3aee68e4668dcdd7641bc4dfe76eb7305fac17ffe8d607"
EXPECTED_ROWS = 20_124


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_and_audit(output_path: Path) -> dict:
    with tempfile.TemporaryDirectory(prefix="harunexa-dou-audit-") as temp:
        temp_dir = Path(temp)
        parquet_path = Path(hf_hub_download(
            repo_id=DATASET_ID,
            repo_type="dataset",
            filename=PARQUET_NAME,
            revision=REVISION,
            cache_dir=str(temp_dir / "hf-cache"),
        ))
        parquet_bytes = parquet_path.stat().st_size
        parquet_sha = sha256_file(parquet_path)
        if parquet_bytes != EXPECTED_BYTES:
            raise ValueError(
                f"Parquet byte size mismatch: expected {EXPECTED_BYTES}, got {parquet_bytes}"
            )
        if parquet_sha != EXPECTED_SHA256:
            raise ValueError(
                f"Parquet SHA-256 mismatch: expected {EXPECTED_SHA256}, got {parquet_sha}"
            )

        parquet = pq.ParquetFile(parquet_path)
        if parquet.metadata.num_rows != EXPECTED_ROWS:
            raise ValueError(
                f"Parquet row count mismatch: expected {EXPECTED_ROWS}, "
                f"got {parquet.metadata.num_rows}"
            )

        jsonl_path = temp_dir / "source.jsonl"
        required = {
            "id_materia", "article_id", "pub_name", "pub_date", "art_type",
            "art_category", "art_class", "edition_number", "page_number",
            "pdf_url", "identifica", "titulo", "ementa", "text", "n_chars", "n_words",
        }
        columns = set(parquet.schema.names)
        missing = sorted(required - columns)
        if missing:
            raise ValueError(f"Parquet schema missing required columns: {missing}")

        with jsonl_path.open("w", encoding="utf-8") as stream:
            for batch in parquet.iter_batches(batch_size=512):
                for record in batch.to_pylist():
                    for key, value in list(record.items()):
                        if isinstance(value, (datetime, date)):
                            record[key] = value.isoformat()
                    stream.write(json.dumps(record, ensure_ascii=False) + "\n")

        report = audit_records(jsonl_path)

    report["dataset_id"] = DATASET_ID
    report["dataset_revision"] = REVISION
    report["parquet_file"] = PARQUET_NAME
    report["parquet_bytes"] = parquet_bytes
    report["parquet_sha256"] = parquet_sha
    report["expected_record_count"] = EXPECTED_ROWS
    report["training_authorized"] = 0
    report["policy"] = (
        report["policy"]
        + " This run verifies and audits the pinned public dataset snapshot only; "
        "it does not establish legal approval for training."
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        report = fetch_and_audit(args.output)
    except Exception as exc:
        parser.error(f"pinned source audit failed: {type(exc).__name__}: {exc}")
    print(json.dumps({
        "dataset_id": report["dataset_id"],
        "dataset_revision": report["dataset_revision"],
        "parquet_sha256": report["parquet_sha256"],
        "records_audited": report["records_audited"],
        "review_status_counts": report["review_status_counts"],
        "privacy_and_quality_flag_counts": report["privacy_and_quality_flag_counts"],
        "duplicate_id_materia_count": report["duplicate_id_materia_count"],
        "training_authorized": 0,
        "output": str(args.output),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
