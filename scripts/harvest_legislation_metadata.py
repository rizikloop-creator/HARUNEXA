#!/usr/bin/env python3
"""Collect Schema.org/Legislation JSON-LD metadata from explicitly supplied official pages.

Metadata-only: this script does not download or store legal text and never grants
permission for training, embeddings, or RAG. URLs must be explicitly supplied.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlparse
from urllib.request import Request, urlopen


ALLOWED_HOSTS = {
    "lexml.gov.br", "www.lexml.gov.br",
    "www.planalto.gov.br", "www4.planalto.gov.br",
    "legis.senado.leg.br", "www12.senado.leg.br",
    "www25.senado.leg.br", "pesquisa.in.gov.br",
}
MAX_RESPONSE_BYTES = 2_000_000
USER_AGENT = "HARUNEXA-MetadataResearch/0.1 (+metadata-only; contact: repository maintainer)"


class JsonLdParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._inside = False
        self._parts: list[str] = []
        self.blocks: list[str] = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag.lower() == "script" and attrs.get("type", "").lower() == "application/ld+json":
            self._inside = True
            self._parts = []

    def handle_data(self, data):
        if self._inside:
            self._parts.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "script" and self._inside:
            self.blocks.append("".join(self._parts))
            self._inside = False
            self._parts = []


def is_allowed_url(url: str) -> bool:
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and host in ALLOWED_HOSTS and not parsed.username and not parsed.password


def _flatten_jsonld(value):
    if isinstance(value, list):
        for item in value:
            yield from _flatten_jsonld(item)
    elif isinstance(value, dict):
        yield value
        graph = value.get("@graph")
        if graph is not None:
            yield from _flatten_jsonld(graph)


def _types(item: dict) -> set[str]:
    raw = item.get("@type", [])
    if isinstance(raw, str):
        raw = [raw]
    return {str(value).rsplit("/", 1)[-1].rsplit("#", 1)[-1] for value in raw}


def _plain(value) -> str:
    if isinstance(value, dict):
        value = value.get("name") or value.get("@id") or value.get("value") or ""
    if isinstance(value, list):
        return " | ".join(filter(None, (_plain(v) for v in value)))
    return str(value).strip() if value is not None else ""



class PageMetadataParser(HTMLParser):
    """Extract page title, description and visible text as a fallback to JSON-LD."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts = []
        self.description = ""
        self.text_parts = []
        self.in_title = False
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        tag = tag.lower()
        if tag == "title":
            self.in_title = True
        if tag == "meta" and attrs.get("name", "").lower() == "description":
            self.description = attrs.get("content", "").strip()
        if tag in {"script", "style", "noscript"}:
            self.skip_depth += 1

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "title":
            self.in_title = False
        if tag in {"script", "style", "noscript"} and self.skip_depth:
            self.skip_depth -= 1

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)
        if not self.skip_depth:
            self.text_parts.append(data)

    @property
    def title(self):
        return " ".join(" ".join(self.title_parts).split())

    @property
    def visible_text(self):
        return " ".join(" ".join(self.text_parts).split())


def extract_legislation_metadata(html: str, page_url: str) -> list[dict]:
    parser = JsonLdParser()
    parser.feed(html)
    records = []
    for block in parser.blocks:
        try:
            decoded = json.loads(block)
        except (json.JSONDecodeError, TypeError):
            continue
        for item in _flatten_jsonld(decoded):
            types = _types(item)
            if "Legislation" not in types and "LegislationObject" not in types:
                continue
            record = {
                "source": "LexML/Schema.org JSON-LD",
                "source_page_url": page_url,
                "identifier": _plain(item.get("identifier") or item.get("@id")),
                "name": _plain(item.get("name") or item.get("headline")),
                "legislation_type": _plain(item.get("legislationType")),
                "legislation_identifier": _plain(item.get("legislationIdentifier")),
                "legislation_date": _plain(item.get("legislationDate") or item.get("datePublished")),
                "jurisdiction": _plain(item.get("legislationJurisdiction")),
                "issuing_authority": _plain(item.get("legislationPassedBy") or item.get("creator")),
                "in_language": _plain(item.get("inLanguage")),
                "canonical_url": _plain(item.get("url") or item.get("sameAs") or item.get("@id")),
                "metadata_sha256": hashlib.sha256(
                    json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
                ).hexdigest(),
                "collected_at": datetime.now(timezone.utc).isoformat(),
                "review_status": "pending_official_version_and_rights_review",
                "training_allowed": False,
                "embedding_allowed": False,
                "rag_allowed": False,
                "text_collected": False,
            }
            record["extraction_method"] = "schema_org_jsonld"
            records.append(record)
    if records:
        return records

    # Some live LexML responses omit the documented JSON-LD block. Use only
    # visible page metadata as a clearly labeled fallback; never infer approval.
    parsed_url = urlparse(page_url)
    path = unquote(parsed_url.path + ((";" + parsed_url.params) if parsed_url.params else ""))
    host = (parsed_url.hostname or "").lower()
    if host in {"lexml.gov.br", "www.lexml.gov.br"} and "/urn/" in path:
        identifier = path.split("/urn/", 1)[1]
        source_label = "LexML page HTML metadata fallback"
        portal_label = "LexML / Senado Federal metadata portal"
    elif host == "legis.senado.leg.br" and path.rstrip("/").startswith("/norma/"):
        identifier = "senado:" + path.split("/norma/", 1)[1].split("/", 1)[0]
        source_label = "Senado Federal legislation page HTML metadata fallback"
        portal_label = "Senado Federal"
    else:
        return []
    fallback = PageMetadataParser()
    fallback.feed(html)
    title = fallback.title
    visible_text = fallback.visible_text
    if "lei" not in title.lower() and not re.search(r"Lei\s*n[º°]?\s*11\.340", visible_text, re.IGNORECASE):
        return []
    if "lei" not in title.lower():
        title_match = re.search(r"Lei\s*n[º°]?\s*11\.340[^.]{0,100}", visible_text, re.IGNORECASE)
        title = title_match.group(0).strip() if title_match else "Lei nº 11.340/2006"
    date_match = re.search(r"\bData\s*[:：]?\s*(\d{2}/\d{2}/\d{4})", visible_text, re.IGNORECASE)
    if not date_match:
        date_match = re.search(r"\bde\s+(\d{2}/\d{2}/\d{4})", title + " " + visible_text, re.IGNORECASE)
    date_value = date_match.group(1) if date_match else ""
    normalized_title = title.split("::", 1)[0].strip()
    payload = {
        "identifier": identifier,
        "name": normalized_title,
        "legislation_date": date_value,
        "description": fallback.description,
        "source_page_url": page_url,
    }
    records.append({
        "source": source_label,
        "source_page_url": page_url,
        "identifier": identifier,
        "name": normalized_title,
        "legislation_type": "Lei",
        "legislation_identifier": "",
        "legislation_date": date_value,
        "jurisdiction": "Brasil; Federal" if "Brasil" in visible_text and "Federal" in visible_text else "",
        "issuing_authority": "",
        "source_portal": portal_label,
        "in_language": "pt-BR",
        "canonical_url": page_url,
        "description": fallback.description,
        "metadata_sha256": hashlib.sha256(
            json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest(),
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "extraction_method": "html_title_and_visible_metadata_fallback",
        "review_status": "pending_official_version_and_rights_review",
        "training_allowed": False,
        "embedding_allowed": False,
        "rag_allowed": False,
        "text_collected": False,
    })
    return records


def fetch_page(url: str, timeout: int = 20) -> str:
    if not is_allowed_url(url):
        raise ValueError("URL must use HTTPS and an explicitly allowed official host.")
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html"})
    with urlopen(request, timeout=timeout) as response:
        final_url = response.geturl()
        if not is_allowed_url(final_url):
            raise ValueError("Redirect left the allowlisted official hosts.")
        content_type = response.headers.get("Content-Type", "").lower()
        if "text/html" not in content_type:
            raise ValueError(f"Expected text/html, received {content_type or 'unknown content type'}.")
        raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError("Response exceeds the 2 MB metadata-only limit.")
        charset_match = re.search(r"charset=([\w-]+)", content_type)
        charset = charset_match.group(1) if charset_match else "utf-8"
        return raw.decode(charset, errors="replace")


def collect(urls: list[str], delay_seconds: float = 1.0) -> dict:
    records = []
    errors = []
    seen = set()
    for index, url in enumerate(urls):
        url = url.strip()
        if not url or url.startswith("#"):
            continue
        if url in seen:
            errors.append({"url": url, "error": "duplicate_input_url"})
            continue
        seen.add(url)
        try:
            html = fetch_page(url)
            found = extract_legislation_metadata(html, url)
            if not found:
                errors.append({"url": url, "error": "no_schema_org_legislation_jsonld_found"})
            records.extend(found)
        except (HTTPError, URLError, TimeoutError, ValueError, OSError) as exc:
            errors.append({"url": url, "error": type(exc).__name__ + ": " + str(exc)})
        if index < len(urls) - 1 and delay_seconds:
            time.sleep(delay_seconds)
    # Deduplicate by canonical identifier, retaining records without identifiers separately.
    unique = {}
    for row in records:
        key = row["identifier"] or row["metadata_sha256"]
        unique.setdefault(key, row)
    output_records = list(unique.values())
    return {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "records_collected": len(output_records),
        "errors_count": len(errors),
        "policy": "Metadata only. No document body fetched or stored. All permissions remain false pending human review.",
        "records": output_records,
        "errors": errors,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--urls-file", required=True, type=Path, help="UTF-8 file with one official HTTPS URL per line")
    parser.add_argument("--output", required=True, type=Path, help="Output JSON metadata manifest")
    parser.add_argument("--delay", type=float, default=1.0, help="Delay between requests (default: 1 second)")
    args = parser.parse_args()
    if not args.urls_file.is_file():
        parser.error(f"URLs file does not exist: {args.urls_file}")
    if args.delay < 0 or args.delay > 30:
        parser.error("--delay must be between 0 and 30 seconds")
    urls = args.urls_file.read_text(encoding="utf-8").splitlines()
    report = collect(urls, args.delay)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "records_collected": report["records_collected"],
        "errors_count": report["errors_count"],
        "output": str(args.output),
        "all_permissions_false": all(
            not row["training_allowed"] and not row["embedding_allowed"] and not row["rag_allowed"]
            for row in report["records"]
        ),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
