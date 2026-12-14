#!/usr/bin/env python3
"""Extract authoritative pre-event device snapshots for selected legal amendments.

This is a provenance and hashing stage only. It does not determine legal effect,
approve content, or authorize training, embeddings, or RAG.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path

METHOD_VERSION = "1.1.0-prior-snapshot-line-anchored"

# Each entry points to the last official wording before the target event.
# The sources are deliberately independent from the post-amendment wording.
PRIOR_SOURCES = {
    "HNX-11340-2026-ART22-P5-REV-002": {
        "directory": "amending",
        "file": "lei_15125_2025.visible.txt",
        "source_label": "lei_15125_2025",
        "version_label": None,
        "anchor": r"^§\\s*5º Nos casos previstos neste artigo,",
    },
    "HNX-11340-2026-ART12C-CAPUT-AMEND-015": {
        "directory": "amending",
        "file": "lei_14188_2021.visible.txt",
        "source_label": "lei_14188_2021",
        "version_label": None,
        "anchor": r'^"?Art\\. 12-C\\.',
    },
    "HNX-11340-2026-ART22-P4-AMEND-016": {
        "directory": "versions",
        "file": "original_camara_2006.extracted.txt",
        "source_label": None,
        "version_label": "original_camara_2006",
        "anchor": r"^§\\s*4º Aplica-se às hipóteses previstas neste artigo,",
    },
}


def canonicalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    return text.replace("\\r\\n", "\\n").replace("\\r", "\\n").strip()


def strip_publication_wrappers(line: str) -> str:
    text = line.strip()
    if text.startswith('"') or text.startswith("“"):
        text = text[1:]
    for pattern in (
        r'["”]\\s*\\(NR\\)(?=\\s*Art\\.\\s*\\d+|$)',
        r'["”]\\s*Art\\.\\s*\\d+',
        r'["”]\\s*\\(NR\\).*$', 
    ):
        match = re.search(pattern, text)
        if match:
            text = text[:match.start()]
            break
    if text.endswith('"') or text.endswith("”"):
        text = text[:-1]
    return canonicalize(text)


def extract_line(source_text: str, anchor: str) -> dict:
    regex = re.compile(anchor, re.MULTILINE)
    matches = []
    offset = 0
    for line_number, raw_line in enumerate(source_text.splitlines(keepends=True), 1):
        line = raw_line.rstrip("\\r\\n")
        if regex.search(line):
            matches.append({
                "line_number": line_number,
                "start_offset": offset,
                "end_offset": offset + len(line),
                "source_line": line,
            })
        offset += len(raw_line)
    if len(matches) != 1:
        raise ValueError(f"esperada exatamente uma linha histórica; encontradas {len(matches)}")
    match = matches[0]
    text = strip_publication_wrappers(match["source_line"])
    if not text:
        raise ValueError("texto histórico extraído está vazio")
    match["device_text"] = text
    match["device_text_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return match


def source_provenance(spec: dict, amending_dir: Path, versions_dir: Path) -> dict:
    if spec["directory"] == "amending":
        manifest_path = amending_dir / "source-archive-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        source = next(
            (x for x in manifest["sources"] if x["label"] == spec["source_label"]),
            None,
        )
        if source is None or not source.get("source_archived"):
            raise ValueError(f"fonte histórica não arquivada: {spec['source_label']}")
        source_path = amending_dir / spec["file"]
        return {
            "source_file": spec["file"],
            "source_artifact_sha256": source["raw_sha256"],
            "source_text_sha256": source["visible_text_sha256"],
            "source_url": source["final_url"],
            "source_kind": source["source_archive_kind"],
            "source_text_path": source_path,
        }

    if spec["directory"] == "versions":
        manifest_path = versions_dir / "version-audit.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        source = next(
            (x for x in manifest["entries"] if x["label"] == spec["version_label"]),
            None,
        )
        if source is None or not source.get("extraction_nonempty"):
            raise ValueError(f"versão histórica não auditada: {spec['version_label']}")
        source_path = versions_dir / spec["file"]
        return {
            "source_file": spec["file"],
            "source_artifact_sha256": source["raw_sha256"],
            "source_text_sha256": source["normalized_text_sha256"],
            "source_url": source["final_url"],
            "source_kind": source["version_kind"],
            "source_text_path": source_path,
        }

    raise ValueError(f"diretório de fonte desconhecido: {spec['directory']}")


def build_report(registry_path: Path, amending_dir: Path, versions_dir: Path) -> dict:
    records = [
        json.loads(line)
        for line in registry_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    entries = []
    errors = []
    for record in records:
        event_type = record["event"]["event_type"]
        item = {
            "record_id": record["record_id"],
            "device_key": record["device"]["stable_key"],
            "event_type": event_type,
            "prior_text_status": None,
            "prior_device_text": None,
            "prior_device_text_sha256": None,
            "prior_source": None,
            "training_allowed": False,
            "embedding_allowed": False,
            "rag_allowed": False,
        }
        try:
            if event_type == "addition":
                item["prior_text_status"] = "device_absent_before_event"
            else:
                spec = PRIOR_SOURCES.get(record["record_id"])
                if spec is None:
                    item["prior_text_status"] = "prior_snapshot_pending"
                    raise ValueError("não há fonte histórica mapeada para este evento")
                provenance = source_provenance(spec, amending_dir, versions_dir)
                if not provenance["source_text_path"].is_file():
                    raise ValueError(f"arquivo histórico ausente: {provenance['source_text_path']}")
                source_text = provenance["source_text_path"].read_text(encoding="utf-8")
                extracted = extract_line(source_text, spec["anchor"])
                item.update({
                    "prior_text_status": "prior_snapshot_extracted",
                    "prior_device_text": extracted["device_text"],
                    "prior_device_text_sha256": extracted["device_text_sha256"],
                    "prior_source": {
                        "method_version": METHOD_VERSION,
                        "source_file": provenance["source_file"],
                        "source_url": provenance["source_url"],
                        "source_kind": provenance["source_kind"],
                        "source_artifact_sha256": provenance["source_artifact_sha256"],
                        "source_text_sha256": provenance["source_text_sha256"],
                        "source_line_number": extracted["line_number"],
                        "source_char_start": extracted["start_offset"],
                        "source_char_end": extracted["end_offset"],
                        "source_line": extracted["source_line"],
                        "extracted_text_sha256": extracted["device_text_sha256"],
                        "canonicalization": "UTF-8; Unicode NFC; CRLF/CR converted to LF; trim outer whitespace only; preserve internal spacing, punctuation and legal markers.",
                    },
                })
        except (OSError, ValueError, KeyError, TypeError) as exc:
            item["error"] = f"{type(exc).__name__}: {exc}"
            errors.append({"record_id": record["record_id"], "error": item["error"]})
        entries.append(item)

    return {
        "schema_version": "1.0.0",
        "method_version": METHOD_VERSION,
        "records_total": len(records),
        "prior_snapshots_extracted": sum(x["prior_text_status"] == "prior_snapshot_extracted" for x in entries),
        "prior_not_applicable": sum(x["prior_text_status"] == "device_absent_before_event" for x in entries),
        "prior_snapshots_pending": sum(x["prior_text_status"] == "prior_snapshot_pending" for x in entries),
        "records_failed": len(errors),
        "all_permissions_false": bool(entries) and all(
            x["training_allowed"] is False and x["embedding_allowed"] is False and x["rag_allowed"] is False
            for x in entries
        ),
        "entries": entries,
        "errors": errors,
        "limitations": [
            "Prior text hashes identify only the exact archived source wording extracted by the recorded method.",
            "The 2006 prior snapshot is an official Câmara extraction; amendment sources are official repository transcriptions, not DOU facsimiles.",
            "The source offsets refer to the archived extracted-text file, not to visual coordinates on the DOU page.",
            "All records remain pending human legal and rights review; permissions remain false.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", default="data/lei_11340_device_events.jsonl")
    parser.add_argument("--amending-sources-dir", default="reports/lei-11340-amending-sources")
    parser.add_argument("--versions-dir", default="reports/lei-11340")
    parser.add_argument("--output", default="reports/lei-11340-devices/prior-device-snapshots.json")
    args = parser.parse_args()
    result = build_report(Path(args.registry), Path(args.amending_sources_dir), Path(args.versions_dir))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(json.dumps({
        key: result[key] for key in (
            "records_total", "prior_snapshots_extracted", "prior_not_applicable",
            "prior_snapshots_pending", "records_failed", "all_permissions_false",
        )
    }, ensure_ascii=False))
    return 0 if result["records_failed"] == 0 and result["prior_snapshots_pending"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
