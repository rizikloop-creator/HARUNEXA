"""Gate and import the three individually reviewed BBM/USP pilot PDFs.

This tool never infers permission from a title or catalogue label. It requires a
complete, valid human-approved row in data/rights_registry.tsv for the exact PDF.
The default mode is a dry run. Downloading is opt-in via --download.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from scripts.validate_rights_registry import validate_registry

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE_FIELDS = (
    "candidate_id",
    "work_title",
    "author",
    "publication_year",
    "source_record_url",
    "repository_catalog_rights",
    "review_status",
    "download_status",
    "training_status",
    "reviewer_notes",
)
MAX_PDF_BYTES = 20 * 1024 * 1024
ALLOWED_HOST = "digital.bbm.usp.br"

PILOT = {
    "machado_dom_casmurro": {
        "work_title": "Dom Casmurro",
        "author": "Machado de Assis",
        "publication_year": "1899",
        "record_url": "https://digital.bbm.usp.br/handle/bbm/4828",
        "pdf_filename": "002038_COMPLETO.pdf",
        "pdf_url": "https://digital.bbm.usp.br/bitstream/bbm/4828/1/002038_COMPLETO.pdf",
        "catalog_rights": "Domínio Público",
    },
    "machado_memorias_postumas": {
        "work_title": "Memórias póstumas de Brás Cubas",
        "author": "Machado de Assis",
        "publication_year": "1881",
        "record_url": "https://digital.bbm.usp.br/handle/bbm/4826?locale=pt_BR",
        "pdf_filename": "002078_COMPLETO.pdf",
        "pdf_url": "https://digital.bbm.usp.br/bitstream/bbm/4826/1/002078_COMPLETO.pdf",
        "catalog_rights": "Domínio público",
    },
    "machado_quincas_borba": {
        "work_title": "Quincas Borba",
        "author": "Machado de Assis",
        "publication_year": "1891",
        "record_url": "https://digital.bbm.usp.br/handle/bbm/5251",
        "pdf_filename": "002113_COMPLETO.pdf",
        "pdf_url": "https://digital.bbm.usp.br/bitstream/bbm/5251/1/002113_COMPLETO.pdf",
        "catalog_rights": "Domínio público",
    },
}


def load_candidate_manifest(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if reader.fieldnames != list(CANDIDATE_FIELDS):
            raise ValueError("candidate manifest header does not match the required schema")
        rows = list(reader)

    seen: set[str] = set()
    for line, row in enumerate(rows, start=2):
        candidate_id = row.get("candidate_id", "").strip()
        if candidate_id not in PILOT:
            raise ValueError(f"line {line}: unknown candidate_id {candidate_id!r}")
        if candidate_id in seen:
            raise ValueError(f"line {line}: duplicate candidate_id {candidate_id}")
        seen.add(candidate_id)
        expected = PILOT[candidate_id]
        for field, expected_value in (
            ("work_title", expected["work_title"]),
            ("author", expected["author"]),
            ("publication_year", expected["publication_year"]),
            ("source_record_url", expected["record_url"]),
            ("repository_catalog_rights", expected["catalog_rights"]),
        ):
            if row.get(field, "").strip() != expected_value:
                raise ValueError(f"line {line}: {field} does not match the reviewed pilot record")
    return rows


def select_approved_candidates(
    candidate_path: Path, registry_path: Path
) -> list[tuple[dict[str, str], dict[str, str]]]:
    candidates = load_candidate_manifest(candidate_path)
    approved_rows, errors = validate_registry(registry_path)
    if errors:
        raise ValueError("rights registry rejected:\n" + "\n".join(errors))

    by_filename = {row["filename"].strip(): row for row in approved_rows}
    selected = []
    for candidate in candidates:
        expected = PILOT[candidate["candidate_id"]]
        rights = by_filename.get(expected["pdf_filename"])
        if rights is None:
            continue

        checks = {
            "work_title": expected["work_title"],
            "author": expected["author"],
            "translator": "",
            "publication_year": expected["publication_year"],
            "source_url": expected["pdf_url"],
            "license": "Public-Domain",
            "license_evidence_url": expected["record_url"],
            "work_rights_status": "verified_public_domain",
            "translation_rights_status": "not_applicable",
            "training_permission": "yes",
            "decision": "approve",
        }
        mismatches = [
            field for field, expected_value in checks.items()
            if rights.get(field, "").strip() != expected_value
        ]
        if mismatches:
            raise ValueError(
                f"{expected['pdf_filename']}: approval metadata mismatch in "
                + ", ".join(mismatches)
            )
        selected.append((candidate, rights))
    return selected


def download_pdf(url: str, destination: Path, max_bytes: int = MAX_PDF_BYTES) -> tuple[str, int]:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != ALLOWED_HOST:
        raise ValueError("PDF URL must use HTTPS on the approved BBM/USP host")

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "HARUNEXA-corpus-pilot/1.0"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        final_host = urlparse(response.geturl()).hostname
        if final_host != ALLOWED_HOST:
            raise ValueError("download redirected outside the approved BBM/USP host")
        length = response.headers.get("Content-Length")
        if length and int(length) > max_bytes:
            raise ValueError(f"PDF exceeds the {max_bytes}-byte size limit")
        data = response.read(max_bytes + 1)

    if len(data) > max_bytes:
        raise ValueError(f"PDF exceeds the {max_bytes}-byte size limit")
    if not data.startswith(b"%PDF-"):
        raise ValueError("downloaded content is not a PDF")
    digest = hashlib.sha256(data).hexdigest()

    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        existing_digest = hashlib.sha256(destination.read_bytes()).hexdigest()
        if existing_digest != digest:
            raise FileExistsError(f"refusing to overwrite different file: {destination}")
        return digest, len(data)

    fd, temporary_name = tempfile.mkstemp(prefix=destination.name + ".", dir=destination.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        Path(temporary_name).replace(destination)
    except Exception:
        Path(temporary_name).unlink(missing_ok=True)
        raise
    return digest, len(data)


def assess_extracted_pages(pages: list[str]) -> dict:
    """Return transparent extraction diagnostics; never silently label text as clean."""
    page_count = len(pages)
    nonempty = [page for page in pages if page.strip()]
    chars = sum(len(page) for page in pages)
    replacement_chars = sum(page.count("\ufffd") for page in pages)
    control_chars = sum(
        1 for page in pages for char in page
        if ord(char) < 32 and char not in "\n\r\t"
    )
    normalized = [" ".join(page.split()) for page in nonempty]
    duplicate_pages = len(normalized) - len(set(normalized))
    empty_pages = page_count - len(nonempty)
    coverage = (len(nonempty) / page_count) if page_count else 0.0
    average_chars = (chars / page_count) if page_count else 0.0

    warnings = []
    if coverage < 0.8:
        warnings.append("low_page_text_coverage_review_scanned_pages")
    if average_chars < 500:
        warnings.append("low_average_characters_per_page_review_extraction")
    if replacement_chars:
        warnings.append("replacement_characters_detected_review_encoding")
    if control_chars:
        warnings.append("unexpected_control_characters_detected")
    if duplicate_pages:
        warnings.append("duplicate_extracted_pages_review_possible_repetition")

    return {
        "page_count": page_count,
        "pages_with_text": len(nonempty),
        "empty_pages": empty_pages,
        "text_coverage": round(coverage, 4),
        "total_characters": chars,
        "average_characters_per_page": round(average_chars, 2),
        "replacement_characters": replacement_chars,
        "unexpected_control_characters": control_chars,
        "duplicate_nonempty_pages": duplicate_pages,
        "warnings": warnings,
        "requires_human_sample_review": True,
    }


def extract_text(pdf_path: Path, destination: Path) -> tuple[dict, str]:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("Install pypdf from requirements-data.txt to extract PDF text") from exc

    reader = PdfReader(str(pdf_path), strict=False)
    pages = [(page.extract_text() or "").strip() for page in reader.pages]
    quality = assess_extracted_pages(pages)
    text_content = "\n\n".join(pages).strip()
    if not text_content:
        raise ValueError(f"no text layer found in {pdf_path.name}; OCR is not run automatically")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text_content + "\n", encoding="utf-8")
    return quality, text_content

def run(
    candidate_path: Path,
    registry_path: Path,
    output_dir: Path,
    download: bool = False,
) -> dict:
    selected = select_approved_candidates(candidate_path, registry_path)
    result = {
        "mode": "download_and_extract" if download else "dry_run",
        "approved_candidate_count": len(selected),
        "documents": [],
        "note": "This prepares reviewed text only; it does not train or fine-tune HARUNEXA.",
    }
    if not selected:
        result["note"] = (
            "No pilot PDF has a matching, complete human-approved rights-registry row. "
            "Nothing was downloaded."
        )
        return result
    if not download:
        result["documents"] = [
            {
                "candidate_id": candidate["candidate_id"],
                "filename": PILOT[candidate["candidate_id"]]["pdf_filename"],
                "action": "would_download_after_explicit_--download",
            }
            for candidate, _ in selected
        ]
        return result

    document_dir = output_dir / "documents"
    text_dir = output_dir / "text"
    for candidate, rights in selected:
        expected = PILOT[candidate["candidate_id"]]
        pdf_path = document_dir / expected["pdf_filename"]
        digest, size = download_pdf(expected["pdf_url"], pdf_path)
        quality, extracted_text = extract_text(
            pdf_path, text_dir / f"{candidate['candidate_id']}.txt"
        )
        result["documents"].append({
            "candidate_id": candidate["candidate_id"],
            "work_title": expected["work_title"],
            "pdf_filename": expected["pdf_filename"],
            "source_url": expected["pdf_url"],
            "source_record_url": expected["record_url"],
            "sha256": digest,
            "size_bytes": size,
            "extraction_quality": quality,
            "extracted_text_characters": len(extracted_text),
            "rights_review": rights,
            "text_file": f"text/{candidate['candidate_id']}.txt",
        })

    result["created_at_utc"] = datetime.now(timezone.utc).isoformat()
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "pilot_manifest.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidates", type=Path, default=ROOT / "data/corpus_pilot_candidates.tsv")
    parser.add_argument("--registry", type=Path, default=ROOT / "data/rights_registry.tsv")
    parser.add_argument("--output", type=Path, default=ROOT / "data/raw/bbm-pilot")
    parser.add_argument(
        "--download",
        action="store_true",
        help="download only PDFs that have an exact, fully approved rights-registry row",
    )
    args = parser.parse_args()
    try:
        result = run(args.candidates, args.registry, args.output, download=args.download)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
