#!/usr/bin/env python3
"""Stream raw Corpus Carolina .xml.gz files into a metadata-only review queue.

The output contains TEI headers, document/text hashes, taxonomy and source-file
provenance. It never writes document body text. No record is approved for training.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Iterator


ALLOWED_TAXONOMIES = {
    "datasets_and_other_corpora",
    "judicial_branch",
    "legislative_branch",
    "public_domain_works",
    "university_domains",
    "social_media",
    "wikis",
}


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].split(":")[-1]


def first_descendant(root: ET.Element, name: str) -> ET.Element | None:
    return next((node for node in root.iter() if local_name(node.tag) == name), None)


def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def iter_documents(path: Path) -> Iterator[ET.Element]:
    """Yield each document-level TEI element from a compressed corpus file."""
    with gzip.open(path, "rb") as stream:
        stack: list[ET.Element] = []
        found = 0
        for event, element in ET.iterparse(stream, events=("start", "end")):
            if event == "start":
                stack.append(element)
                continue
            if local_name(element.tag) == "TEI":
                found += 1
                yield element
                if len(stack) > 1:
                    stack[-2].remove(element)
                else:
                    element.clear()
            stack.pop()
        if found == 0:
            raise ValueError(f"{path} contains no TEI document elements")


def export_metadata(
    root: Path,
    output_dir: Path,
    taxonomies: list[str],
    source_revision: str,
) -> dict:
    if not re.fullmatch(r"[0-9a-fA-F]{7,40}", source_revision):
        raise ValueError("source_revision must be a pinned Git commit SHA or prefix (7-40 hex chars)")
    for taxonomy in taxonomies:
        if taxonomy not in ALLOWED_TAXONOMIES:
            raise ValueError(f"unsupported taxonomy: {taxonomy}")
        if not (root / taxonomy).is_dir():
            raise ValueError(f"taxonomy folder not found: {root / taxonomy}")

    output_dir.mkdir(parents=True, exist_ok=True)
    queue_path = output_dir / "carolina_te i_metadata_pending.jsonl".replace(" ", "")
    manifest_path = output_dir / "carolina_raw_source_manifest.json"
    counts: Counter[str] = Counter()
    file_records = []
    queue_count = 0

    with queue_path.open("w", encoding="utf-8", newline="\n") as queue:
        for taxonomy in sorted(set(taxonomies)):
            files = sorted((root / taxonomy).rglob("*.xml.gz"))
            for source_file in files:
                file_hash = sha256_file(source_file)
                document_count = 0
                with queue_path.open("a", encoding="utf-8", newline="\n") if queue.closed else _NullContext(queue) as writer:
                    for document_index, tei in enumerate(iter_documents(source_file), 1):
                        header = first_descendant(tei, "teiHeader")
                        body = first_descendant(tei, "text")
                        if header is None:
                            counts["documents_missing_tei_header"] += 1
                            continue
                        if body is None:
                            counts["documents_missing_text"] += 1
                            continue
                        header_xml = ET.tostring(header, encoding="unicode")
                        body_text = " ".join("".join(body.itertext()).split())
                        identifier = tei.attrib.get("{http://www.w3.org/XML/1998/namespace}id")
                        if not identifier:
                            identifier = f"{source_file.relative_to(root).as_posix()}#{document_index}"
                        record = {
                            "id": identifier,
                            "taxonomy": taxonomy,
                            "source_file": source_file.relative_to(root).as_posix(),
                            "source_file_sha256": file_hash,
                            "source_revision": source_revision.lower(),
                            "document_index_in_file": document_index,
                            "meta": header_xml,
                            "document_text_sha256": hashlib.sha256(body_text.encode("utf-8")).hexdigest(),
                            "document_text_characters": len(body_text),
                            "text_exported": False,
                            "training_authorized": False,
                        }
                        writer.write(json.dumps(record, ensure_ascii=False) + "\n")
                        document_count += 1
                        queue_count += 1
                        counts[f"taxonomy:{taxonomy}"] += 1
                        counts["documents_exported"] += 1
                file_records.append({
                    "path": source_file.relative_to(root).as_posix(),
                    "sha256": file_hash,
                    "documents_exported": document_count,
                })

    manifest = {
        "pipeline": "carolina-raw-tei-metadata-export-v1",
        "source_repository": "carolina-c4ai/corpus-carolina",
        "source_revision": source_revision.lower(),
        "source_root": str(root),
        "taxonomy_selection": sorted(set(taxonomies)),
        "source_files": len(file_records),
        "documents_in_metadata_queue": queue_count,
        "counts": dict(sorted(counts.items())),
        "queue_file": queue_path.name,
        "file_manifest": file_records,
        "text_policy": "Document body text is hashed and counted but never written to the metadata queue.",
        "authorization": "NONE — every document remains pending individual rights review.",
        "decision": "METADATA_ONLY_NO_TRAINING_AUTHORIZATION",
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


class _NullContext:
    """Tiny context manager for an already-open output stream."""

    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self.value

    def __exit__(self, exc_type, exc, traceback):
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Root folder containing taxonomy subfolders")
    parser.add_argument("--taxonomy", action="append", required=True, help="Taxonomy folder; repeat for each selected folder")
    parser.add_argument("--source-revision", required=True, help="Pinned source Git commit SHA/prefix")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    try:
        manifest = export_metadata(args.root, args.output_dir, args.taxonomy, args.source_revision)
    except (OSError, ValueError, ET.ParseError, gzip.BadGzipFile) as exc:
        parser.error(str(exc))
    print(json.dumps({
        "documents_in_metadata_queue": manifest["documents_in_metadata_queue"],
        "source_files": manifest["source_files"],
        "taxonomy_selection": manifest["taxonomy_selection"],
        "training_authorized": False,
        "queue_file": manifest["queue_file"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
