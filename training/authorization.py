"""Fail-closed authorization checks for every HARUNEXA training run."""
from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlparse


ALLOWED_LICENSES = {"CC0-1.0", "Public-Domain"}
VERIFIED_RIGHTS = {"verified_public_domain", "verified_license"}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _https(value: object) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    return parsed.scheme == "https" and bool(parsed.netloc) and not any(ch.isspace() for ch in value)


def _read_split(path: Path, expected_split: str, root: Path, files: dict) -> list[dict]:
    resolved = path.resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(f"{path} is outside the authorization manifest directory") from exc

    entry = files.get(path.name)
    if not isinstance(entry, dict) or not isinstance(entry.get("sha256"), str):
        raise ValueError(f"manifest has no SHA-256 authorization for {path.name}")
    if _sha256(resolved) != entry["sha256"]:
        raise ValueError(f"SHA-256 mismatch for {path.name}; regenerate and review the manifest")
    if "bytes" in entry and resolved.stat().st_size != entry["bytes"]:
        raise ValueError(f"byte-count mismatch for {path.name}")

    rows = []
    with resolved.open("r", encoding="utf-8") as stream:
        for line_number, raw in enumerate(stream, start=1):
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSON in {path.name}, line {line_number}") from exc
            if not isinstance(row, dict) or not isinstance(row.get("text"), str) or not row["text"].strip():
                raise ValueError(f"missing text in {path.name}, line {line_number}")
            if row.get("split") != expected_split:
                raise ValueError(f"wrong split label in {path.name}, line {line_number}")
            rows.append(row)

    if not rows:
        raise ValueError(f"{path.name} is empty")
    if "documents" in entry and len(rows) != entry["documents"]:
        raise ValueError(f"document-count mismatch for {path.name}")
    return rows


def _valid_rights_record(record: object) -> bool:
    if not isinstance(record, dict):
        return False
    required = (
        "filename", "work_title", "author", "publication_year", "source_url",
        "work_rights_status", "translation_rights_status", "license",
        "license_evidence_url", "training_permission", "commercial_use_permission",
        "checkpoint_distribution_permission", "attribution_obligations", "decision",
        "reviewed_at", "reviewer", "rights_note",
    )
    if any(not isinstance(record.get(key), str) or not record[key].strip() for key in required):
        return False
    if not isinstance(record.get("translator"), str):
        return False
    if record["work_rights_status"] not in VERIFIED_RIGHTS:
        return False
    if record["translation_rights_status"] not in VERIFIED_RIGHTS | {"not_applicable"}:
        return False
    if record["translator"].strip() and record["translation_rights_status"] == "not_applicable":
        return False
    if not record["translator"].strip() and record["translation_rights_status"] != "not_applicable":
        return False
    if record["license"] not in ALLOWED_LICENSES:
        return False
    if any(record[key] != "yes" for key in (
        "training_permission", "commercial_use_permission", "checkpoint_distribution_permission"
    )):
        return False
    if record["decision"] != "approve" or len(record["rights_note"].strip()) < 40:
        return False
    if len(record["attribution_obligations"].strip()) < 10:
        return False
    if not _https(record["source_url"]) or not _https(record["license_evidence_url"]):
        return False
    try:
        date.fromisoformat(record["reviewed_at"])
    except ValueError:
        return False
    return True


def validate_training_authorization(
    manifest_path: Path, train_path: Path, valid_path: Path, test_path: Path | None = None
) -> dict:
    """Verify file hashes and require either internal synthetic data or per-file rights approval."""
    manifest_path = manifest_path.resolve()
    root = manifest_path.parent
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read authorization manifest: {exc}") from exc
    if not isinstance(manifest, dict):
        raise ValueError("authorization manifest must be a JSON object")
    common_voice = manifest.get("manifest_type") == "HARUNEXA_COMMON_VOICE_26_PTBR_RIGHTS_AND_QUALITY_MANIFEST"
    if common_voice:
        splits = manifest.get("splits")
        if not isinstance(splits, dict):
            raise ValueError("Common Voice manifest has no split map")
        files = {}
        for split_name, entry in splits.items():
            if split_name not in {"train", "validation", "test"} or not isinstance(entry, dict):
                raise ValueError("Common Voice manifest contains an invalid split entry")
            files[f"candidate_{'validation' if split_name == 'validation' else split_name}.jsonl"] = {
                "sha256": entry.get("file_sha256"),
                "documents": entry.get("records"),
            }
    else:
        files = manifest.get("files")
        if not isinstance(files, dict):
            raise ValueError("authorization manifest has no files map")

    train_rows = _read_split(train_path, "train", root, files)
    valid_rows = _read_split(valid_path, "validation", root, files)
    test_rows = _read_split(test_path, "test", root, files) if test_path is not None else []

    # Prevent whole documents or exact normalized text from crossing any splits.
    split_rows = [("train", train_rows), ("validation", valid_rows)]
    if test_path is not None:
        split_rows.append(("test", test_rows))
    seen_documents: dict[str, str] = {}
    seen_texts: dict[str, str] = {}
    for split_name, rows in split_rows:
        for index, row in enumerate(rows, start=1):
            document_id = row.get("document_id")
            if not isinstance(document_id, str) or not document_id.strip():
                raise ValueError(f"{split_name} record {index} has no document_id")
            previous_split = seen_documents.get(document_id)
            if previous_split is not None and previous_split != split_name:
                raise ValueError(
                    f"cross-split document_id leakage: {document_id} appears in "
                    f"{previous_split} and {split_name}"
                )
            seen_documents[document_id] = split_name
            normalized = " ".join(row["text"].split()).casefold()
            text_digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
            previous_text_split = seen_texts.get(text_digest)
            if previous_text_split is not None and previous_text_split != split_name:
                raise ValueError(
                    f"cross-split normalized-text leakage between {previous_text_split} and {split_name}"
                )
            seen_texts[text_digest] = split_name

    if common_voice:
        if manifest.get("dataset_id") != "cmruxo9ew00d3md07veethj6k":
            raise PermissionError("unrecognized Common Voice dataset; expected the reviewed pt-BR 26.0 release")
        if manifest.get("license") != "CC0-1.0" or not isinstance(manifest.get("archive_sha256"), str) or len(manifest["archive_sha256"]) != 64:
            raise PermissionError("Common Voice source/license provenance is incomplete")
        if manifest.get("human_content_review") != "APPROVED_BY_PROJECT_OWNER":
            raise PermissionError("Common Voice content review is not approved by the project owner")
        if manifest.get("training_release") != "AUTHORIZED_FOR_EXPERIMENTAL_PRETRAINING_TRAIN_SPLIT_ONLY":
            raise PermissionError("Common Voice is not authorized for experimental train-split-only pretraining")
        scope = manifest.get("training_scope")
        if not isinstance(scope, dict) or scope.get("input") != "candidate_train.jsonl" or scope.get("records") != len(train_rows):
            raise PermissionError("Common Voice training scope does not match the approved train file")
        if scope.get("no_split_merging") is not True or scope.get("checkpoint_distribution") != "NOT_AUTHORIZED":
            raise PermissionError("Common Voice split or checkpoint-distribution restrictions are missing")
        if scope.get("original_bpe2048_checkpoint") != "PRESERVE_UNCHANGED":
            raise PermissionError("the original BPE-2048 checkpoint must remain unchanged")
        if test_path is None:
            raise PermissionError("Common Voice validation and test files are required to enforce held-out splits")
        if set(splits) != {"train", "validation", "test"}:
            raise PermissionError("all three Common Voice source splits must be present")
        for split_name, rows in split_rows:
            for index, row in enumerate(rows, start=1):
                if row.get("dataset_id") != manifest["dataset_id"] or row.get("license") != "CC0-1.0":
                    raise PermissionError(f"{split_name} record {index} does not match the approved Common Voice dataset")
                if row.get("language") != "pt-BR" or row.get("source") != manifest.get("source_url"):
                    raise PermissionError(f"{split_name} record {index} has mismatched language or source provenance")
        return {
            "authorization_type": "common_voice_dataset_level_experimental_pretraining",
            "manifest_sha256": _sha256(manifest_path),
            "dataset_id": manifest["dataset_id"],
            "train_documents": len(train_rows),
            "validation_documents": len(valid_rows),
            "test_documents": len(test_rows),
            "checkpoint_distribution_authorized": False,
            "original_checkpoints_modified": False,
        }

    if manifest.get("corpus_type") == "internal_synthetic_smoke":
        if manifest.get("third_party_sources") != [] or manifest.get("not_a_legal_approval") is not True:
            raise PermissionError("synthetic smoke manifest is missing its explicit internal-only declarations")
        split_rows = [("train", train_rows), ("validation", valid_rows)]
        if test_path is not None:
            split_rows.append(("test", test_rows))
        for split_name, rows in split_rows:
            for index, row in enumerate(rows, start=1):
                if row.get("source_class") != "internal_synthetic":
                    raise PermissionError(f"{split_name} record {index} is not marked as internally authored")
                if not str(row.get("source", "")).startswith("harunexa-original-synthetic:"):
                    raise PermissionError(f"{split_name} record {index} has an unexpected source")
                if not str(row.get("rights_basis", "")).startswith("Original synthetic text authored for internal pipeline validation"):
                    raise PermissionError(f"{split_name} record {index} lacks the internal authorship basis")
        return {
            "authorization_type": "internal_synthetic_smoke",
            "manifest_sha256": _sha256(manifest_path),
            "train_documents": len(train_rows),
            "validation_documents": len(valid_rows),
            "test_documents": len(test_rows) if test_path is not None else None,
        }

    if manifest.get("rights_decision") != "APPROVED_BY_DOCUMENT_REVIEW":
        raise PermissionError(
            "corpus rights are not approved; only a document-level reviewed import manifest can authorize training"
        )
    reviews = manifest.get("rights_review")
    approved_files = manifest.get("approved_files")
    if not isinstance(reviews, dict) or not reviews or not isinstance(approved_files, list):
        raise PermissionError("manifest lacks the document-level rights review and approved file list")

    for split_name, rows in split_rows:
        for index, row in enumerate(rows, start=1):
            document_id = row.get("document_id")
            record = reviews.get(document_id) if isinstance(document_id, str) else None
            if document_id not in approved_files or not _valid_rights_record(record):
                raise PermissionError(f"{split_name} record {index} has no valid document-level rights approval")
            if record["filename"] != document_id:
                raise PermissionError(f"{split_name} record {index} does not match its approved filename")
            if row.get("source") != record["source_url"]:
                raise PermissionError(f"{split_name} record {index} source does not match the reviewed source")
            if row.get("license") != record["license"]:
                raise PermissionError(f"{split_name} record {index} license does not match the reviewed license")
            if row.get("license_evidence_url") != record["license_evidence_url"]:
                raise PermissionError(f"{split_name} record {index} license evidence does not match the review")

    return {
        "authorization_type": "human_reviewed_external_documents",
        "manifest_sha256": _sha256(manifest_path),
        "train_documents": len(train_rows),
        "validation_documents": len(valid_rows),
        "test_documents": len(test_rows) if test_path is not None else None,
    }
