#!/usr/bin/env python3
"""Audit Corpus Carolina TEI rights metadata without importing or exposing text.

Reads JSONL rows with a TEI XML field named "meta". The "text" field is ignored.
This tool is triage only: it never authorizes training, embeddings, or RAG.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlparse
from xml.etree import ElementTree as ET

def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def text_of(element: ET.Element | None) -> str:
    if element is None:
        return ""
    return " ".join("".join(element.itertext()).split())


def first_text(root: ET.Element, names: set[str]) -> str:
    for node in root.iter():
        if local_name(node.tag) in names:
            value = text_of(node)
            if value:
                return value
    return ""


def first_url(root: ET.Element) -> str:
    for node in root.iter():
        if local_name(node.tag) in {"media", "ref"}:
            for key, value in node.attrib.items():
                if local_name(key) in {"url", "target"} and value.strip():
                    return value.strip()
    return ""


def canonical_license(target: str, description: str) -> str:
    parsed = urlparse(target.strip())
    host = (parsed.hostname or "").lower()
    path = parsed.path.lower().rstrip("/")
    if host in {"creativecommons.org", "www.creativecommons.org"}:
        if path.endswith("/publicdomain/zero/1.0"):
            return "CC0-1.0"
        if path.endswith("/licenses/by/4.0"):
            return "CC-BY-4.0"
        if path.endswith("/licenses/by-sa/4.0"):
            return "CC-BY-SA-4.0"
        if path.endswith("/licenses/by-nc/4.0"):
            return "CC-BY-NC-4.0"
        if path.endswith("/licenses/by-nc-sa/4.0"):
            return "CC-BY-NC-SA-4.0"
        if path.endswith("/licenses/by-nc-nd/4.0"):
            return "CC-BY-NC-ND-4.0"
    folded = unicodedata.normalize("NFKD", description.casefold())
    without_accents = "".join(char for char in folded if not unicodedata.combining(char))
    normalized = re.sub(r"[^a-z0-9]+", " ", without_accents).strip()
    public_domain = "dominio publico" in normalized or "public domain" in normalized
    negated = any(term in normalized for term in (
        "nao e dominio publico", "nao esta em dominio publico",
        "not public domain", "not in public domain", "non public domain",
    ))
    if public_domain and not negated:
        return "Public-Domain"
    return "unknown"


def classify_metadata(meta: str) -> dict:
    result = {
        "title": "",
        "author": "",
        "availability": "",
        "source_url": "",
        "license_description": "",
        "license_target": "",
        "license": "unknown",
        "review_status": "hold_invalid_or_missing_metadata",
        "training_allowed": False,
        "embedding_allowed": False,
        "notes": "",
    }
    try:
        root = ET.fromstring(meta)
    except (ET.ParseError, TypeError, ValueError):
        result["notes"] = "TEI metadata is missing or invalid XML."
        return result

    result["title"] = first_text(root, {"title"})
    result["author"] = first_text(root, {"author"})
    result["source_url"] = first_url(root)

    availability_nodes = [
        node for node in root.iter() if local_name(node.tag) == "availability"
    ]
    if len(availability_nodes) != 1:
        result["notes"] = "Expected exactly one document-level availability element."
        return result

    availability = availability_nodes[0]
    result["availability"] = availability.attrib.get("status", "").strip().lower()
    license_nodes = [
        node for node in availability.iter()
        if local_name(node.tag) in {"license", "licence"}
    ]
    if len(license_nodes) != 1:
        result["notes"] = "Expected exactly one source-document license entry."
        return result

    license_node = license_nodes[0]
    result["license_description"] = text_of(license_node)
    result["license_target"] = (
        license_node.attrib.get("target") or ""
    ).strip()
    result["license"] = canonical_license(
        result["license_target"], result["license_description"]
    )

    if result["availability"] != "free":
        result["review_status"] = "hold_access_not_confirmed_free"
        result["notes"] = "The source record does not declare availability status=free."
    elif (
        not result["title"] or not result["author"] or
        urlparse(result["source_url"]).scheme != "https" or
        not urlparse(result["source_url"]).netloc
    ):
        result["review_status"] = "hold_incomplete_provenance"
        result["notes"] = "Title, author, and an HTTPS original source URL are required."
    elif result["license"] in {"CC0-1.0", "Public-Domain"}:
        result["review_status"] = "candidate_for_human_rights_review"
        result["notes"] = (
            "Candidate only. Independently verify the exact work, edition, source, "
            "license target, translation rights, privacy, and permission for the intended training use."
        )
    else:
        result["review_status"] = "hold_license_not_on_current_allowlist"
        result["notes"] = (
            "Not eligible under the current HARUNEXA import allowlist. Do not broaden it "
            "without a documented compatibility review."
        )
    return result


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def audit_jsonl(path: Path) -> dict:
    rows = []
    with path.open("r", encoding="utf-8") as stream:
        for line_number, raw in enumerate(stream, start=1):
            if not raw.strip():
                continue
            try:
                record = json.loads(raw)
            except json.JSONDecodeError:
                rows.append({
                    "record_index": line_number,
                    "review_status": "hold_invalid_json",
                    "training_allowed": False,
                    "embedding_allowed": False,
                    "notes": "The metadata record is not valid JSON.",
                })
                continue
            if not isinstance(record, dict) or not isinstance(record.get("meta"), str):
                rows.append({
                    "record_index": line_number,
                    "review_status": "hold_missing_metadata_field",
                    "training_allowed": False,
                    "embedding_allowed": False,
                    "notes": "Expected a JSON object with a string field named meta.",
                })
                continue
            audit = classify_metadata(record["meta"])
            audit["record_index"] = line_number
            rows.append(audit)

    counts: dict[str, int] = {}
    for row in rows:
        key = row["review_status"]
        counts[key] = counts.get(key, 0) + 1
    return {
        "source_file": path.name,
        "source_sha256": sha256_file(path),
        "records_audited": len(rows),
        "status_counts": counts,
        "policy": (
            "Metadata triage only. Text content was not read into output. "
            "No row is approved automatically; training_allowed and embedding_allowed remain false."
        ),
        "records": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="JSONL with TEI metadata in field meta")
    parser.add_argument("--output", required=True, type=Path, help="JSON audit report")
    args = parser.parse_args()
    if not args.input.is_file():
        parser.error(f"input file does not exist: {args.input}")
    report = audit_jsonl(args.input)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "records_audited": report["records_audited"],
        "status_counts": report["status_counts"],
        "source_sha256": report["source_sha256"],
        "training_authorized": 0,
        "report": str(args.output),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
