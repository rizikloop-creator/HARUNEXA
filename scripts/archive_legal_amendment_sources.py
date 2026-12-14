#!/usr/bin/env python3
"""Archive official full-text HTML sources for amendments to Lei 11.340/2006."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ALLOWED_HOSTS = {"www.planalto.gov.br", "planalto.gov.br"}
MAX_BYTES = 5_000_000
USER_AGENT = "HARUNEXA-LegalSourceArchive/1.0 (source provenance and integrity)"


class TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "header", "footer", "aside", "form"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = []
        self.parts = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in self.SKIP:
            self.skip.append(tag)
        elif not self.skip and tag in {"p", "div", "br", "li", "h1", "h2", "h3", "tr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in self.skip:
            i = len(self.skip) - 1 - self.skip[::-1].index(tag)
            self.skip = self.skip[:i]
        elif not self.skip and tag in {"p", "div", "br", "li", "h1", "h2", "h3", "tr"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def normalize(text: str) -> str:
    text = text.replace("\\u00a0", " ").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \\t\\f\\v]+", " ", text)
    text = re.sub(r" *\\n *", "\\n", text)
    text = re.sub(r"\\n{3,}", "\\n\\n", text)
    return text.strip()


def allowed(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme == "https" and parsed.hostname in ALLOWED_HOSTS and parsed.port in (None, 443) and not parsed.username and not parsed.password


def fetch(url: str) -> tuple[bytes, str, str]:
    if not allowed(url):
        raise ValueError("URL fora da lista de hosts oficiais permitidos")
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html"})
    with urlopen(request, timeout=30) as response:
        final_url = response.geturl()
        if not allowed(final_url):
            raise ValueError("Redirecionamento para host não autorizado")
        content_type = response.headers.get("Content-Type", "").lower()
        if "html" not in content_type:
            raise ValueError("Resposta não é HTML: " + content_type)
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("Fonte excedeu limite de 5 MB")
        return raw, content_type, final_url


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def archive(config: dict, output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    entries, errors = [], []
    for source in config["sources"]:
        label = source["label"]
        try:
            raw, content_type, final_url = fetch(source["url"])
            # Official portal pages are generally UTF-8; preserve raw bytes independently.
            decoded = raw.decode("utf-8", errors="replace")
            parser = TextExtractor()
            parser.feed(decoded)
            visible = normalize("".join(parser.parts))
            heading = re.search(
                rf"LEI\\s*N[º°o]\\s*{source['number']:,}".replace(",", r"\\.?"),
                visible, re.IGNORECASE
            )
            raw_path = output / f"{label}.source.html"
            text_path = output / f"{label}.visible.txt"
            raw_path.write_bytes(raw)
            text_path.write_text(visible + "\\n", encoding="utf-8")
            entry = {
                "label": label,
                "number": source["number"],
                "year": source["year"],
                "requested_url": source["url"],
                "final_url": final_url,
                "content_type": content_type,
                "raw_bytes": len(raw),
                "raw_sha256": sha(raw),
                "visible_text_characters": len(visible),
                "visible_text_sha256": sha(visible.encode("utf-8")),
                "law_heading_found": bool(heading),
                "publication_reference": {
                    "date": source["publication_date"],
                    "page": source["publication_page"],
                    "gazette": "Diário Oficial da União",
                    "section": "1",
                    "verification_source": "Senado Federal norma index; publication original must still be archived separately"
                },
                "device_keys_for_followup_extraction": source["devices"],
                "source_archived": True,
                "source_archive_kind": "official_full_text_portal_html_not_DOU_facsimile",
                "training_allowed": False,
                "embedding_allowed": False,
                "rag_allowed": False
            }
            if not entry["law_heading_found"]:
                raise ValueError("Cabeçalho da lei não localizado no texto visível")
            entries.append(entry)
        except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
            errors.append({"label": label, "error": type(exc).__name__ + ": " + str(exc)})

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_count": len(config["sources"]),
        "sources_archived": len(entries),
        "sources_failed": len(errors),
        "all_permissions_false": all(
            e["training_allowed"] is False and e["embedding_allowed"] is False and e["rag_allowed"] is False
            for e in entries
        ),
        "entries": entries,
        "errors": errors,
        "limitations": [
            "This workflow archives official portal HTML; it is not a facsimile of the DOU publication.",
            "Raw source hashes and visible-text hashes are not device-text hashes.",
            "No prior/resulting device text hash is populated by this source-only step.",
            "A device extractor must verify exact quoted boundaries and preserve punctuation before device hashes are calculated.",
            "Publication date/page references must be linked to the original DOU item in the next stage."
        ]
    }
    (output / "source-archive-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="data/lei_11340_amending_sources.json")
    parser.add_argument("--output-dir", default="reports/lei-11340-amending-sources")
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    manifest = archive(config, Path(args.output_dir))
    print(json.dumps({
        "source_count": manifest["source_count"],
        "sources_archived": manifest["sources_archived"],
        "sources_failed": manifest["sources_failed"],
        "all_permissions_false": manifest["all_permissions_false"]
    }, ensure_ascii=False))
    return 0 if manifest["sources_failed"] == 0 and manifest["sources_archived"] == manifest["source_count"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
