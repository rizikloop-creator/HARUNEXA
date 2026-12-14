#!/usr/bin/env python3
"""Fetch and audit separately published official versions of one legal act.

The script saves official source pages and extracted text as CI artifacts, computes
raw and normalized SHA-256 hashes, checks basic text integrity, detects exact
duplicates, and counts privacy-risk patterns. It does not approve data for RAG,
embeddings, or training.
"""
from __future__ import annotations

import argparse
import hashlib
from collections import Counter
import json
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ALLOWED_HOSTS = {
    "www2.camara.leg.br",
    "legis.senado.leg.br",
}
MAX_RESPONSE_BYTES = 4_000_000
USER_AGENT = "HARUNEXA-LegislationVersionAudit/0.1 (metadata-and-integrity review)"


class VisibleTextParser(HTMLParser):
    """Extract visible text while excluding page chrome and executable content."""
    SKIP_TAGS = {"script", "style", "noscript", "svg", "nav", "header", "footer", "aside", "form", "button"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip_stack: list[str] = []
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in self.SKIP_TAGS:
            self.skip_stack.append(tag)
        elif not self.skip_stack and tag in {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in self.skip_stack:
            index = len(self.skip_stack) - 1 - self.skip_stack[::-1].index(tag)
            self.skip_stack = self.skip_stack[:index]
        elif not self.skip_stack and tag in {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip_stack:
            self.parts.append(data)

    def text(self):
        return normalize_text("".join(self.parts))


def normalize_text(value: str) -> str:
    value = value.replace("\u00a0", " ")
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    value = re.sub(r"[ \t\f\v]+", " ", value)
    value = re.sub(r" *\n *", "\n", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def allowed_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme == "https" and parsed.hostname in ALLOWED_HOSTS and not parsed.username and not parsed.password


def fetch(url: str, timeout: int = 15) -> tuple[bytes, str, str]:
    if not allowed_url(url):
        raise ValueError("URL fora da lista de hosts oficiais permitidos")
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html"})
    with urlopen(req, timeout=timeout) as response:
        final_url = response.geturl()
        if not allowed_url(final_url):
            raise ValueError("Redirecionamento para host não autorizado")
        content_type = response.headers.get("Content-Type", "").lower()
        if "text/html" not in content_type:
            raise ValueError("Resposta não é HTML: " + content_type)
        raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError("Página excedeu limite de 4 MB")
        match = re.search(r"charset=([\w-]+)", content_type)
        charset = match.group(1) if match else "utf-8"
        return raw, charset, final_url


def extract_act_text(page_text: str) -> tuple[str, bool, bool]:
    """Isolate the act body between its official heading and enactment signature."""
    starts = list(re.finditer(
        r"LEI\s*N[º°o]\s*11\.340\s*,?\s*DE\s*7\s*DE\s*AGOSTO\s*DE\s*2006",
        page_text,
        re.IGNORECASE,
    ))
    if not starts:
        return "", False, False
    # Official portal pages repeat the act heading in page metadata and navigation.
    # Select the last occurrence, which is the actual document heading.
    start = starts[-1]
    tail = page_text[start.start():]
    end = re.search(r"Bras[ií]lia,\s*7\s*de\s*agosto\s*de\s*2006", tail, re.IGNORECASE)
    if end:
        return normalize_text(tail[:end.end()]), True, True
    return normalize_text(tail), True, False



def article_identifiers(text: str) -> list[str]:
    """Return unique article identifiers for this law, including inline Art. 43/45."""
    matches = re.findall(
        r"(?:^|\n|\(NR\)\s*)Art\.\s*(\d+(?:-[A-Z])?)\s*[º°o.]?",
        text,
        re.MULTILINE,
    )
    identifiers = {value for value in matches if int(value.split("-")[0]) <= 46}
    return sorted(identifiers, key=lambda value: (int(value.split("-")[0]), value))



def extract_senado_metadata(page_text: str, source_url: str) -> dict | None:
    heading = re.search(
        r"LEI\s*N[º°o]\s*11\.340\s*,?\s*DE\s*7\s*DE\s*AGOSTO\s*DE\s*2006",
        page_text,
        re.IGNORECASE,
    )
    norm_id_match = re.search(r"/norma/(\d+)", source_url)
    if not heading or not norm_id_match:
        return None
    return {
        "source_portal": "Senado Federal",
        "source_url": source_url,
        "norm_id": norm_id_match.group(1),
        "title": normalize_text(heading.group(0)),
        "legislation_date": "2006-08-07",
        "extraction_method": "official_publication_page_heading",
    }


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def count_mojibake_patterns(text: str) -> int:
    """Count common UTF-8 decoding artifacts without flagging valid Portuguese Ã accents."""
    pattern = r"(?:Ã[¡-¿]|Â[¡-¿]|â€[™œž“”–—]|ï¿½)"
    return len(re.findall(pattern, text))


def privacy_signals(text: str) -> dict:
    patterns = {
        "cpf_like": r"(?<!\d)\d{3}[. ]?\d{3}[. ]?\d{3}[- ]?\d{2}(?!\d)",
        "cnpj_like": r"(?<!\d)\d{2}[. ]?\d{3}[. ]?\d{3}[/ ]?\d{4}[- ]?\d{2}(?!\d)",
        "email_like": r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        "phone_like": r"(?<!\d)(?:\+?55[ .-]?)?(?:\(?\d{2}\)?[ .-]?)?9?\d{4}[ .-]?\d{4}(?!\d)",
    }
    return {name: len(re.findall(pattern, text)) for name, pattern in patterns.items()}


def audit_versions(config: dict, output_dir: Path) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    errors = []
    for item in config["versions"]:
        label = item["label"]
        try:
            print(f"Fetching official source: {label}", file=sys.stderr, flush=True)
            raw, charset, final_url = fetch(item["url"])
            print(f"Fetched {label}: {len(raw)} bytes", file=sys.stderr, flush=True)
            decoded = raw.decode(charset, errors="replace")
            parser = VisibleTextParser()
            parser.feed(decoded)
            page_text = parser.text()
            text, start_found, end_found = extract_act_text(page_text)
            raw_path = output_dir / f"{label}.source.html"
            text_path = output_dir / f"{label}.extracted.txt"
            raw_path.write_bytes(raw)
            text_path.write_text(text + "\n", encoding="utf-8")
            normalized_bytes = text.encode("utf-8")
            replacement_count = decoded.count("\ufffd")
            control_count = sum(1 for ch in text if ord(ch) < 32 and ch not in "\n\t")
            mojibake_count = count_mojibake_patterns(text)
            senado_metadata = extract_senado_metadata(page_text, final_url) if item.get("source_portal") == "Senado Federal" else None
            entries.append({
                "label": label,
                "senado_metadata": senado_metadata,
                "version_kind": item["version_kind"],
                "source_url": item["url"],
                "final_url": final_url,
                "http_content_type": "text/html",
                "charset": charset,
                "raw_bytes": len(raw),
                "page_extracted_characters": len(page_text),
                "extracted_characters": len(text),
                "document_start_found": start_found,
                "document_end_found": end_found,
                "document_extraction_scope": "act_heading_to_enactment_signature",
                "raw_sha256": sha256(raw),
                "page_text_sha256": sha256(page_text.encode("utf-8")),
                "normalized_text_sha256": sha256(normalized_bytes),
                "replacement_character_count": replacement_count,
                "control_character_count": control_count,
                "mojibake_pattern_count": mojibake_count,
                "article_marker_count": len(article_identifiers(text)),
                "article_identifiers": article_identifiers(text),
                "privacy_signals": privacy_signals(text),
                "extraction_nonempty": bool(text),
                "training_allowed": False,
                "embedding_allowed": False,
                "rag_allowed": False,
            })
        except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
            errors.append({"label": label, "error": type(exc).__name__ + ": " + str(exc)})

    pairwise_comparisons = []
    for i, left in enumerate(entries):
        for right in entries[i + 1:]:
            left_text = (output_dir / f"{left['label']}.extracted.txt").read_text(encoding="utf-8").strip()
            right_text = (output_dir / f"{right['label']}.extracted.txt").read_text(encoding="utf-8").strip()
            left_lines = left_text.splitlines()
            right_lines = right_text.splitlines()
            left_set = set(left_lines)
            right_set = set(right_lines)
            union = left_set | right_set
            line_jaccard = len(left_set & right_set) / len(union) if union else 1.0
            left_tokens = set(re.findall(r"\w+", left_text.lower(), re.UNICODE))
            right_tokens = set(re.findall(r"\w+", right_text.lower(), re.UNICODE))
            token_union = left_tokens | right_tokens
            token_jaccard = len(left_tokens & right_tokens) / len(token_union) if token_union else 1.0
            left_token_counts = Counter(re.findall(r"\w+", left_text.lower(), re.UNICODE))
            right_token_counts = Counter(re.findall(r"\w+", right_text.lower(), re.UNICODE))
            token_intersection_count = sum((left_token_counts & right_token_counts).values())
            token_union_count = sum((left_token_counts | right_token_counts).values())
            token_multiset_jaccard = token_intersection_count / token_union_count if token_union_count else 1.0
            pairwise_comparisons.append({
                "left": left["label"],
                "right": right["label"],
                "exact_normalized_text_match": left["normalized_text_sha256"] == right["normalized_text_sha256"],
                "line_set_jaccard_similarity": round(line_jaccard, 6),
                "token_set_jaccard_similarity": round(token_jaccard, 6),
                "token_multiset_jaccard_similarity": round(token_multiset_jaccard, 6),
                "shared_token_occurrences": token_intersection_count,
                "token_union_occurrences": token_union_count,
                "left_line_count": len(left_lines),
                "right_line_count": len(right_lines),
                "left_only_line_count": len(set(left_lines) - set(right_lines)),
                "right_only_line_count": len(set(right_lines) - set(left_lines)),
            })

    by_hash: dict[str, list[str]] = {}
    for entry in entries:
        by_hash.setdefault(entry["normalized_text_sha256"], []).append(entry["label"])
    duplicate_groups = [labels for labels in by_hash.values() if len(labels) > 1]
    original_entry = next((x for x in entries if x["label"] == "original_senado_copy"), None)
    current_entry = next((x for x in entries if x["label"] == "updated_camara_current"), None)
    article_structure_comparison = None
    if original_entry and current_entry:
        original_ids = set(original_entry["article_identifiers"])
        current_ids = set(current_entry["article_identifiers"])
        article_structure_comparison = {
            "baseline_original_label": original_entry["label"],
            "current_consolidated_label": current_entry["label"],
            "original_article_identifiers": sorted(original_ids, key=lambda value: (int(value.split("-")[0]), value)),
            "current_article_identifiers": sorted(current_ids, key=lambda value: (int(value.split("-")[0]), value)),
            "retained_article_identifiers": sorted(original_ids & current_ids, key=lambda value: (int(value.split("-")[0]), value)),
            "added_article_identifiers": sorted(current_ids - original_ids, key=lambda value: (int(value.split("-")[0]), value)),
            "missing_article_identifiers": sorted(original_ids - current_ids, key=lambda value: (int(value.split("-")[0]), value)),
            "note": "Structural marker comparison only; does not determine legal effect, revocation, or whether provisions remain in force.",
        }
    return {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "act_identifier": config.get("act_identifier"),
        "entries": entries,
        "senado_metadata_records": [x["senado_metadata"] for x in entries if x.get("senado_metadata")],
        "errors": errors,
        "exact_normalized_text_duplicate_groups": duplicate_groups,
        "pairwise_version_comparisons": pairwise_comparisons,
        "article_structure_comparison": article_structure_comparison,
        "integrity_summary": {
            "sources_requested": len(config["versions"]),
            "sources_fetched": len(entries),
            "sources_failed": len(errors),
            "all_extractions_nonempty": bool(entries) and all(x["extraction_nonempty"] for x in entries),
            "all_document_headings_found": bool(entries) and all(x["document_start_found"] for x in entries),
            "all_enactment_signatures_found": bool(entries) and all(x["document_end_found"] for x in entries),
            "all_permissions_false": all(
                x["training_allowed"] is False and x["embedding_allowed"] is False and x["rag_allowed"] is False
                for x in entries
            ),
        },
        "privacy_scan_limit": "Heuristic counts only (CPF/CNPJ/email/phone patterns); not a legal or comprehensive PII review.",
        "decision": "pending_manual_version_integrity_privacy_and_rights_review",
        "text_artifacts_are_official_source_extractions_not_approved_training_data": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    report = audit_versions(config, args.output_dir)
    report_path = args.output_dir / "version-audit.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "sources_fetched": report["integrity_summary"]["sources_fetched"],
        "sources_failed": report["integrity_summary"]["sources_failed"],
        "duplicate_groups": len(report["exact_normalized_text_duplicate_groups"]),
        "comparisons": report["pairwise_version_comparisons"],
        "senado_metadata_records": report["senado_metadata_records"],
        "source_checks": [
            {
                "label": row["label"],
                "raw_sha256": row["raw_sha256"],
                "normalized_text_sha256": row["normalized_text_sha256"],
                "document_start_found": row["document_start_found"],
                "document_end_found": row["document_end_found"],
                "article_marker_count": row["article_marker_count"],
                "privacy_signals": row["privacy_signals"],
                "replacement_character_count": row["replacement_character_count"],
                "mojibake_pattern_count": row["mojibake_pattern_count"],
            }
            for row in report["entries"]
        ],
        "all_permissions_false": report["integrity_summary"]["all_permissions_false"],
        "report": str(report_path),
    }))
    if report["errors"] or not report["integrity_summary"]["all_extractions_nonempty"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
