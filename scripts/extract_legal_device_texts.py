#!/usr/bin/env python3
"""Extract exact device wording from archived official amendment-page transcriptions.

This stage is deliberately limited to source-side extraction. It does not infer
historical prior wording, approve legal meaning, or authorize model use.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path

METHOD_VERSION = "1.0.0-line-anchored-exact"
SOURCE_FILES = {
    15125: "lei_15125_2025.visible.txt",
    15383: "lei_15383_2026.visible.txt",
    15411: "lei_15411_2026.visible.txt",
    15412: "lei_15412_2026.visible.txt",
    15438: "lei_15438_2026.visible.txt",
    15455: "lei_15455_2026.visible.txt",
}

# Match a single complete source line. More context-sensitive keys use distinct anchors.
RULES = {
    ("art-22-par-5", "addition"): r"^§\s*5º Nos casos previstos neste artigo,",
    ("art-22-par-5", "repeal"): r"^§\s*5º \(Revogado\)\.?$",
    ("art-12-d", "addition"): r'^"?Art\. 12-D\.',
    ("art-12-d-inc-i", "addition"): r"^I - pela autoridade judicial;",
    ("art-12-d-inc-ii", "addition"): r"^II - pelo delegado de polícia,",
    ("art-12-d-par-unico", "addition"): r"^Parágrafo único\. Na hipótese do inciso II do caput",
    ("art-22-inc-viii", "addition"): r"^VIII - monitoração eletrônica,",
    ("art-22-par-6", "addition"): r"^§\s*6º A aplicação da medida",
    ("art-22-par-7", "addition"): r"^§\s*7º Para a efetivação da medida",
    ("art-22-par-8", "addition"): r"^§\s*8º O sistema de monitoração eletrônica",
    ("art-22-par-9", "addition"): r"^§\s*9º Nos casos previstos no § 6º",
    ("art-24-a-par-4", "addition"): r"^§\s*4º A pena será aumentada",
    ("art-35-par-unico", "addition"): r"^Parágrafo único\. As campanhas a que se refere",
    ("art-39-par-unico", "addition"): r"^Parágrafo único\. Na implementação das medidas",
    ("art-12-c-caput", "amendment"): r'^"?Art\. 12-C\.',
    ("art-22-par-4", "amendment"): r"^§\s*4º Na aplicação das medidas protetivas",
    ("art-22-par-10", "addition"): r"^§\s*10 As medidas protetivas de natureza cível",
    ("art-16-a", "addition"): r'^"?Art\. 16-A\.',
    ("art-11-par-unico", "addition"): r"^Parágrafo único\. Verificados indícios de redução",
}


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonicalize_device_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()


def strip_amendment_wrappers(line: str) -> str:
    """Remove only typographical quotation wrappers and the amendment marker (NR)."""
    text = line.strip()
    if text.startswith('"') or text.startswith("“"):
        text = text[1:]
    # The amendment indicator and the next law article sometimes share one parser line.
    for pattern in (
        r'["”]\s*\(NR\)(?=\s*Art\.\s*\d+|$)',
        r'["”]\s*Art\.\s*\d+',
        r'["”]\\s*\\(NR\\).*$',
    ):
        match = re.search(pattern, text)
        if match:
            text = text[:match.start()]
            break
    if text.endswith('"') or text.endswith("”"):
        text = text[:-1]
    return canonicalize_device_text(text)


def extract_device_line(source_text: str, anchor_pattern: str) -> dict:
    regex = re.compile(anchor_pattern, re.MULTILINE)
    matches = []
    offset = 0
    for line_number, line in enumerate(source_text.splitlines(keepends=True), 1):
        content = line.rstrip("\r\n")
        if regex.search(content):
            matches.append({
                "line_number": line_number,
                "start_offset": offset,
                "end_offset": offset + len(content),
                "source_line": content,
            })
        offset += len(line)
    if len(matches) != 1:
        raise ValueError(f"esperada exatamente uma linha correspondente; encontradas {len(matches)}")
    match = matches[0]
    device_text = strip_amendment_wrappers(match["source_line"])
    if not device_text:
        raise ValueError("extração resultou em texto vazio")
    return {
        "device_text": device_text,
        "source_line": match["source_line"],
        "source_line_number": match["line_number"],
        "source_char_start": match["start_offset"],
        "source_char_end": match["end_offset"],
    }


def extract_records(registry_path: Path, sources_dir: Path) -> dict:
    records = [json.loads(line) for line in registry_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    entries, errors = [], []
    for record in records:
        stable_key = record["device"]["stable_key"]
        event_type = record["event"]["event_type"]
        number = int(record["event"]["amending_norm"]["number"])
        rule = RULES.get((stable_key, event_type))
        source_file = SOURCE_FILES.get(number)
        entry = {
            "record_id": record["record_id"],
            "device_key": stable_key,
            "event_type": event_type,
            "operation": record["event"]["operation"],
            "amending_law_number": number,
            "source_file": source_file,
            "source_artifact_sha256": record["hashes"]["source_artifact_sha256"],
            "extraction_method_version": METHOD_VERSION,
            "status": "pending_human_review",
            "prior_device_text_sha256": None,
            "resulting_device_text_sha256": None,
            "source_disposition_text_sha256": None,
            "prior_text_status": "not_yet_sourced",
            "training_allowed": False,
            "embedding_allowed": False,
            "rag_allowed": False,
        }
        try:
            if not rule:
                raise ValueError("não há regra de extração específica para a chave e tipo de evento")
            if not source_file:
                raise ValueError("arquivo-fonte não mapeado")
            path = sources_dir / source_file
            if not path.is_file():
                raise ValueError(f"arquivo-fonte ausente: {path}")
            source_text = path.read_text(encoding="utf-8")
            extracted = extract_device_line(source_text, rule)
            extracted_text = extracted["device_text"]
            entry.update(extracted)
            entry["extracted_text_sha256"] = sha256(extracted_text)
            entry["extraction_status"] = "exact_source_line_extracted"
            if event_type == "repeal":
                # This hashes the repeal marker, not a nonexistent post-repeal operative text.
                entry["source_disposition_text_sha256"] = entry["extracted_text_sha256"]
                entry["extracted_text_role"] = "explicit_repeal_marker"
            else:
                entry["resulting_device_text_sha256"] = entry["extracted_text_sha256"]
                entry["extracted_text_role"] = "resulting_wording_from_amending_publication"
            entries.append(entry)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            entry["extraction_status"] = "not_extracted"
            entry["error"] = type(exc).__name__ + ": " + str(exc)
            errors.append({"record_id": record.get("record_id"), "error": entry["error"]})
            entries.append(entry)

    return {
        "schema_version": "1.0.0",
        "method_version": METHOD_VERSION,
        "source_records": len(records),
        "records_extracted": sum(x["extraction_status"] == "exact_source_line_extracted" for x in entries),
        "records_failed": len(errors),
        "all_permissions_false": bool(entries) and all(
            x["training_allowed"] is False and x["embedding_allowed"] is False and x["rag_allowed"] is False
            for x in entries
        ),
        "entries": entries,
        "errors": errors,
        "limitations": [
            "This stage extracts the wording appearing in the amending publication; it does not reconstruct the immediately previous wording.",
            "prior_device_text_sha256 remains null until an authoritative pre-event snapshot is archived and extracted.",
            "For a repeal, source_disposition_text_sha256 hashes the explicit repeal marker; resulting_device_text_sha256 remains null because no operative wording remains.",
            "The extracted wording is line-anchored and exact to the archived visible-text file; legal punctuation and internal spacing are preserved.",
            "Extraction is technical evidence only. All records remain pending human review and excluded from training, embeddings and RAG.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", default="data/lei_11340_device_events.jsonl")
    parser.add_argument("--sources-dir", default="reports/lei-11340-amending-sources")
    parser.add_argument("--output-dir", default="reports/lei-11340-devices")
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = extract_records(Path(args.registry), Path(args.sources_dir))
    output = output_dir / "device-extraction-manifest.json"
    output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output_dir / "device-extracted-texts.jsonl").write_text(
        "".join(json.dumps({
            "record_id": item["record_id"],
            "device_key": item["device_key"],
            "amending_law_number": item["amending_law_number"],
            "extraction_status": item["extraction_status"],
            "device_text": item.get("device_text"),
            "extracted_text_sha256": item.get("extracted_text_sha256"),
            "resulting_device_text_sha256": item.get("resulting_device_text_sha256"),
            "source_disposition_text_sha256": item.get("source_disposition_text_sha256"),
            "prior_device_text_sha256": None,
            "training_allowed": False,
            "embedding_allowed": False,
            "rag_allowed": False,
        }, ensure_ascii=False) + "\n" for item in manifest["entries"]),
        encoding="utf-8",
    )
    print(json.dumps({
        "source_records": manifest["source_records"],
        "records_extracted": manifest["records_extracted"],
        "records_failed": manifest["records_failed"],
        "all_permissions_false": manifest["all_permissions_false"],
    }, ensure_ascii=False))
    return 0 if manifest["records_failed"] == 0 and manifest["records_extracted"] == manifest["source_records"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
,
    ):
        match = re.search(pattern, text)
        if match:
            text = text[:match.start()]
            break
    if text.endswith('"') or text.endswith("”"):
        text = text[:-1]
    return canonicalize_device_text(text)


def extract_device_line(source_text: str, anchor_pattern: str) -> dict:
    regex = re.compile(anchor_pattern, re.MULTILINE)
    matches = []
    offset = 0
    for line_number, line in enumerate(source_text.splitlines(keepends=True), 1):
        content = line.rstrip("\r\n")
        if regex.search(content):
            matches.append({
                "line_number": line_number,
                "start_offset": offset,
                "end_offset": offset + len(content),
                "source_line": content,
            })
        offset += len(line)
    if len(matches) != 1:
        raise ValueError(f"esperada exatamente uma linha correspondente; encontradas {len(matches)}")
    match = matches[0]
    device_text = strip_amendment_wrappers(match["source_line"])
    if not device_text:
        raise ValueError("extração resultou em texto vazio")
    return {
        "device_text": device_text,
        "source_line": match["source_line"],
        "source_line_number": match["line_number"],
        "source_char_start": match["start_offset"],
        "source_char_end": match["end_offset"],
    }


def extract_records(registry_path: Path, sources_dir: Path) -> dict:
    records = [json.loads(line) for line in registry_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    entries, errors = [], []
    for record in records:
        stable_key = record["device"]["stable_key"]
        event_type = record["event"]["event_type"]
        number = int(record["event"]["amending_norm"]["number"])
        rule = RULES.get((stable_key, event_type))
        source_file = SOURCE_FILES.get(number)
        entry = {
            "record_id": record["record_id"],
            "device_key": stable_key,
            "event_type": event_type,
            "operation": record["event"]["operation"],
            "amending_law_number": number,
            "source_file": source_file,
            "source_artifact_sha256": record["hashes"]["source_artifact_sha256"],
            "extraction_method_version": METHOD_VERSION,
            "status": "pending_human_review",
            "prior_device_text_sha256": None,
            "resulting_device_text_sha256": None,
            "source_disposition_text_sha256": None,
            "prior_text_status": "not_yet_sourced",
            "training_allowed": False,
            "embedding_allowed": False,
            "rag_allowed": False,
        }
        try:
            if not rule:
                raise ValueError("não há regra de extração específica para a chave e tipo de evento")
            if not source_file:
                raise ValueError("arquivo-fonte não mapeado")
            path = sources_dir / source_file
            if not path.is_file():
                raise ValueError(f"arquivo-fonte ausente: {path}")
            source_text = path.read_text(encoding="utf-8")
            extracted = extract_device_line(source_text, rule)
            extracted_text = extracted["device_text"]
            entry.update(extracted)
            entry["extracted_text_sha256"] = sha256(extracted_text)
            entry["extraction_status"] = "exact_source_line_extracted"
            if event_type == "repeal":
                # This hashes the repeal marker, not a nonexistent post-repeal operative text.
                entry["source_disposition_text_sha256"] = entry["extracted_text_sha256"]
                entry["extracted_text_role"] = "explicit_repeal_marker"
            else:
                entry["resulting_device_text_sha256"] = entry["extracted_text_sha256"]
                entry["extracted_text_role"] = "resulting_wording_from_amending_publication"
            entries.append(entry)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            entry["extraction_status"] = "not_extracted"
            entry["error"] = type(exc).__name__ + ": " + str(exc)
            errors.append({"record_id": record.get("record_id"), "error": entry["error"]})
            entries.append(entry)

    return {
        "schema_version": "1.0.0",
        "method_version": METHOD_VERSION,
        "source_records": len(records),
        "records_extracted": sum(x["extraction_status"] == "exact_source_line_extracted" for x in entries),
        "records_failed": len(errors),
        "all_permissions_false": bool(entries) and all(
            x["training_allowed"] is False and x["embedding_allowed"] is False and x["rag_allowed"] is False
            for x in entries
        ),
        "entries": entries,
        "errors": errors,
        "limitations": [
            "This stage extracts the wording appearing in the amending publication; it does not reconstruct the immediately previous wording.",
            "prior_device_text_sha256 remains null until an authoritative pre-event snapshot is archived and extracted.",
            "For a repeal, source_disposition_text_sha256 hashes the explicit repeal marker; resulting_device_text_sha256 remains null because no operative wording remains.",
            "The extracted wording is line-anchored and exact to the archived visible-text file; legal punctuation and internal spacing are preserved.",
            "Extraction is technical evidence only. All records remain pending human review and excluded from training, embeddings and RAG.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", default="data/lei_11340_device_events.jsonl")
    parser.add_argument("--sources-dir", default="reports/lei-11340-amending-sources")
    parser.add_argument("--output-dir", default="reports/lei-11340-devices")
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = extract_records(Path(args.registry), Path(args.sources_dir))
    output = output_dir / "device-extraction-manifest.json"
    output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output_dir / "device-extracted-texts.jsonl").write_text(
        "".join(json.dumps({
            "record_id": item["record_id"],
            "device_key": item["device_key"],
            "amending_law_number": item["amending_law_number"],
            "extraction_status": item["extraction_status"],
            "device_text": item.get("device_text"),
            "extracted_text_sha256": item.get("extracted_text_sha256"),
            "resulting_device_text_sha256": item.get("resulting_device_text_sha256"),
            "source_disposition_text_sha256": item.get("source_disposition_text_sha256"),
            "prior_device_text_sha256": None,
            "training_allowed": False,
            "embedding_allowed": False,
            "rag_allowed": False,
        }, ensure_ascii=False) + "\n" for item in manifest["entries"]),
        encoding="utf-8",
    )
    print(json.dumps({
        "source_records": manifest["source_records"],
        "records_extracted": manifest["records_extracted"],
        "records_failed": manifest["records_failed"],
        "all_permissions_false": manifest["all_permissions_false"],
    }, ensure_ascii=False))
    return 0 if manifest["records_failed"] == 0 and manifest["records_extracted"] == manifest["source_records"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
