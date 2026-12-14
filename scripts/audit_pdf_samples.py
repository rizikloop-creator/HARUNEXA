"""Create a local, read-only sample audit for an already downloaded PDF.

The tool has no network code and never changes the PDF or corpus. It writes JSON
to stdout unless an explicit --output path is supplied.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def choose_sample_pages(page_count: int, sample_count: int) -> list[int]:
    """Return deterministic, zero-based, evenly spaced page indexes."""
    if page_count < 0:
        raise ValueError("page_count cannot be negative")
    if sample_count < 1:
        raise ValueError("sample_count must be at least 1")
    if page_count == 0:
        return []
    if page_count <= sample_count:
        return list(range(page_count))
    if sample_count == 1:
        return [page_count // 2]
    return sorted({
        round(index * (page_count - 1) / (sample_count - 1))
        for index in range(sample_count)
    })


def parse_page_selection(value: str, page_count: int) -> list[int]:
    """Parse comma-separated, one-based page numbers into zero-based indexes."""
    try:
        numbers = [int(part.strip()) for part in value.split(",") if part.strip()]
    except ValueError as exc:
        raise ValueError("--pages must be comma-separated page numbers") from exc
    if not numbers:
        raise ValueError("--pages must contain at least one page number")
    if len(numbers) != len(set(numbers)):
        raise ValueError("--pages cannot contain duplicates")
    invalid = [number for number in numbers if number < 1 or number > page_count]
    if invalid:
        raise ValueError(
            f"page numbers must be between 1 and {page_count}; invalid: {invalid}"
        )
    return sorted(number - 1 for number in numbers)


def _page_warnings(text: str) -> list[str]:
    warnings = []
    if not text.strip():
        warnings.append("empty_page_possible_scan_or_blank")
        return warnings
    if len(text.strip()) < 80:
        warnings.append("short_text_page_review_context")
    if "\ufffd" in text:
        warnings.append("replacement_character_detected")
    if any(ord(char) < 32 and char not in "\n\r\t" for char in text):
        warnings.append("unexpected_control_character_detected")
    return warnings


def audit_pdf(
    pdf_path: Path,
    sample_count: int = 9,
    snippet_chars: int = 350,
    selected_pages: list[int] | None = None,
) -> dict:
    """Inspect an existing PDF and return page metrics plus sampled snippets."""
    pdf_path = Path(pdf_path)
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF does not exist or is not a file: {pdf_path}")
    if sample_count < 1:
        raise ValueError("sample_count must be at least 1")
    if snippet_chars < 1 or snippet_chars > 5000:
        raise ValueError("snippet_chars must be between 1 and 5000")

    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("Install pypdf from requirements-data.txt") from exc

    reader = PdfReader(str(pdf_path), strict=False)
    page_count = len(reader.pages)
    sample_indexes = (
        sorted(set(selected_pages))
        if selected_pages is not None
        else choose_sample_pages(page_count, sample_count)
    )
    invalid_indexes = [index for index in sample_indexes if index < 0 or index >= page_count]
    if invalid_indexes:
        raise ValueError(
            f"zero-based sample indexes must be between 0 and {page_count - 1}: "
            f"{invalid_indexes}"
        )

    sample_set = set(sample_indexes)
    extracted = []
    page_records = []
    for index, page in enumerate(reader.pages):
        page_error = None
        try:
            page_text = (page.extract_text() or "").strip()
        except Exception as exc:  # Keep the report useful when one page is damaged.
            page_text = ""
            page_error = f"{type(exc).__name__}: {exc}"
        warnings = _page_warnings(page_text)
        if page_error:
            warnings.append("page_text_extraction_failed")
        extracted.append(page_text)
        record = {
            "page_index_zero_based": index,
            "page_number_one_based": index + 1,
            "characters": len(page_text),
            "empty": not bool(page_text),
            "sampled": index in sample_set,
            "warnings": warnings,
        }
        if index in sample_set:
            record["snippet"] = page_text[:snippet_chars]
            record["snippet_truncated"] = len(page_text) > snippet_chars
        if page_error:
            record["extraction_error"] = page_error
        page_records.append(record)

    normalized_nonempty = [" ".join(value.split()) for value in extracted if value]
    duplicate_count = len(normalized_nonempty) - len(set(normalized_nonempty))
    empty_count = sum(not value for value in extracted)
    total_chars = sum(len(value) for value in extracted)
    report_warnings = []
    if page_count and empty_count / page_count >= 0.2:
        report_warnings.append("many_empty_pages_check_scans_or_extraction")
    if duplicate_count:
        report_warnings.append("duplicate_nonempty_pages_detected")
    if not any(extracted):
        report_warnings.append("no_extractable_text_possible_image_only_pdf")

    return {
        "source_pdf": pdf_path.name,
        "source_path": str(pdf_path),
        "file_size_bytes": pdf_path.stat().st_size,
        "page_count": page_count,
        "sampled_page_numbers": [index + 1 for index in sample_indexes],
        "total_extracted_characters": total_chars,
        "pages_with_text": page_count - empty_count,
        "empty_pages": empty_count,
        "duplicate_nonempty_pages": duplicate_count,
        "warnings": report_warnings,
        "requires_human_sample_review": True,
        "network_accessed": False,
        "corpus_modified": False,
        "pages": page_records,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", required=True, type=Path, help="path to an existing local PDF")
    parser.add_argument("--sample-count", type=int, default=9, help="number of evenly spaced pages")
    parser.add_argument("--pages", help="explicit one-based page numbers, e.g. 1,20,40")
    parser.add_argument("--snippet-chars", type=int, default=350)
    parser.add_argument("--output", type=Path, help="optional JSON report path; defaults to stdout")
    args = parser.parse_args()

    try:
        selected = None
        if args.pages:
            try:
                from pypdf import PdfReader
            except ImportError as exc:
                raise RuntimeError("Install pypdf from requirements-data.txt") from exc
            if not args.pdf.is_file():
                raise FileNotFoundError(f"PDF does not exist or is not a file: {args.pdf}")
            selected = parse_page_selection(
                args.pages, len(PdfReader(str(args.pdf), strict=False).pages)
            )
        report = audit_pdf(
            args.pdf,
            sample_count=args.sample_count,
            snippet_chars=args.snippet_chars,
            selected_pages=selected,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))

    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
        print(f"Sample audit written to {args.output}")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
