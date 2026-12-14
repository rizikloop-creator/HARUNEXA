#!/usr/bin/env python3
"""Build a conservative per-file review queue from existing BC-TEXTO snapshots.

Metadata triage only. No downloads, no automatic per-file title mapping, and no
permission for training, embeddings, or RAG is granted by this script.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

CATALOG_URL = "https://projetos.uel.br/bibliotecacomum/bc-texto/"
QUEUE_FIELDS = [
    "source_collection", "author_group_id", "filename", "author_group", "work_title",
    "title_mapping_status", "inventory_snapshot_sha256", "download_status",
    "attempted_pdf_url", "download_error", "rights_review_status",
    "per_file_license_status", "human_review_status", "training_allowed",
    "embedding_allowed", "rag_allowed", "next_action_code",
]
GROUP_FIELDS = [
    "author_group_id", "author_group", "declared_author_group_works", "title_candidates_count",
    "files_in_author_group", "title_file_count_match", "title_mapping_status",
    "title_candidates_group",
]


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def split_group(value: str) -> list[str]:
    return [part.strip() for part in (value or "").split(" | ") if part.strip()]


def build_queue(inventory_path: Path, attempts_path: Path) -> tuple[list[dict], list[dict], dict]:
    with inventory_path.open("r", encoding="utf-8-sig", newline="") as stream:
        author_groups = list(csv.DictReader(stream))
    with attempts_path.open("r", encoding="utf-8-sig", newline="") as stream:
        attempts = list(csv.DictReader(stream))

    attempt_by_file: dict[str, dict] = {}
    errors: list[str] = []
    for row in attempts:
        filename = (row.get("filename") or "").strip()
        if not filename:
            errors.append("amostra de tentativas contém filename vazio")
            continue
        if filename in attempt_by_file:
            errors.append(f"amostra de tentativas contém filename duplicado: {filename}")
        attempt_by_file[filename] = row

    inventory_sha = file_sha256(inventory_path)
    queue_rows: list[dict] = []
    group_rows: list[dict] = []
    seen: set[str] = set()
    ambiguous_groups = 0
    ambiguous_files = 0
    exact_cardinality_groups = 0

    for group_id, group in enumerate(author_groups, start=1):
        author = (group.get("Autor") or "").strip()
        titles = split_group(group.get("titulos") or "")
        filenames = split_group(group.get("arquivos") or "")
        try:
            declared = int(group.get("quantidade_obras") or 0)
        except ValueError:
            declared = -1
        match = len(titles) == len(filenames) == declared
        if match:
            exact_cardinality_groups += 1
            mapping_status = "group_counts_match_order_not_verified"
        else:
            ambiguous_groups += 1
            ambiguous_files += len(filenames)
            mapping_status = "group_title_file_mapping_ambiguous"

        group_rows.append({
            "author_group_id": group_id,
            "author_group": author,
            "declared_author_group_works": declared,
            "title_candidates_count": len(titles),
            "files_in_author_group": len(filenames),
            "title_file_count_match": "yes" if match else "no",
            "title_mapping_status": mapping_status,
            "title_candidates_group": " | ".join(titles),
        })

        for filename in filenames:
            if filename in seen:
                errors.append(f"inventário contém filename duplicado: {filename}")
                continue
            seen.add(filename)
            attempt = attempt_by_file.get(filename)
            if attempt:
                raw_status = (attempt.get("status_download") or "").strip()
                error = raw_status
                if "404" in raw_status:
                    download_status = "http_404_on_attempted_path_only"
                elif raw_status.startswith("ERRO:"):
                    download_status = "download_error_on_attempted_path"
                else:
                    download_status = "attempt_recorded_status_needs_review"
                attempted_url = ""
                marker = "url: "
                if marker in raw_status:
                    attempted_url = raw_status.split(marker, 1)[1].strip()
                next_action = "recover_correct_individual_pdf_url_before_retry"
            else:
                download_status = "not_tested_in_20_file_snapshot"
                attempted_url = ""
                error = ""
                next_action = "verify_individual_catalog_record_edition_and_rights"

            queue_rows.append({
                "source_collection": "BC-TEXTO_UEL",
                "author_group_id": group_id,
                "filename": filename,
                "author_group": author,
                "work_title": "",
                "title_mapping_status": mapping_status,
                "inventory_snapshot_sha256": inventory_sha,
                "download_status": download_status,
                "attempted_pdf_url": attempted_url,
                "download_error": error,
                "rights_review_status": "not_reviewed_for_exact_file",
                "per_file_license_status": "not_verified",
                "human_review_status": "pending_human_review",
                "training_allowed": "false",
                "embedding_allowed": "false",
                "rag_allowed": "false",
                "next_action_code": next_action,
            })

    extra_attempts = sorted(set(attempt_by_file) - seen)
    if extra_attempts:
        errors.append("arquivos da amostra de tentativas ausentes do inventário: " + ", ".join(extra_attempts))

    summary = {
        "source_catalog_url": CATALOG_URL,
        "inventory_snapshot_file": inventory_path.name,
        "inventory_snapshot_sha256": inventory_sha,
        "download_attempts_snapshot_file": attempts_path.name,
        "download_attempts_snapshot_sha256": file_sha256(attempts_path),
        "author_groups": len(author_groups),
        "documents": len(queue_rows),
        "unique_filenames": len(seen),
        "author_groups_with_matching_title_file_counts": exact_cardinality_groups,
        "author_groups_with_ambiguous_title_file_mapping": ambiguous_groups,
        "documents_in_ambiguous_author_groups": ambiguous_files,
        "attempts_in_separate_20_file_snapshot": len(attempts),
        "attempted_files_present_in_inventory": sum(1 for name in attempt_by_file if name in seen),
        "http_404_attempts": sum(1 for row in queue_rows if row["download_status"] == "http_404_on_attempted_path_only"),
        "all_permissions_false": all(row[k] == "false" for row in queue_rows for k in ("training_allowed", "embedding_allowed", "rag_allowed")),
        "errors": errors,
    }
    return queue_rows, group_rows, summary


def write_tsv(path: Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, default=Path("data/bc_texto_author_inventory_snapshot.csv"))
    parser.add_argument("--attempts", type=Path, default=Path("data/bc_texto_20_file_download_attempts_snapshot.csv"))
    parser.add_argument("--output", type=Path, default=Path("data/bc_texto_document_review_queue.tsv"))
    parser.add_argument("--group-index", type=Path, default=Path("data/bc_texto_author_group_index.tsv"))
    parser.add_argument("--summary", type=Path, default=Path("reports/bc-texto-review-queue-summary.json"))
    args = parser.parse_args()
    queue_rows, group_rows, summary = build_queue(args.inventory, args.attempts)
    write_tsv(args.output, QUEUE_FIELDS, queue_rows)
    write_tsv(args.group_index, GROUP_FIELDS, group_rows)
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 1 if summary["errors"] or not summary["all_permissions_false"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
