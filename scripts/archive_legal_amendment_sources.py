#!/usr/bin/env python3
"""Archive official legislative-repository publication texts for Lei 11.340/2006 amendments.

The preserved HTML is a source record, not an authorization to train, embed, or use in RAG.
Unless explicitly marked as a DOU image/PDF, repository HTML is not a DOU facsimile.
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
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ALLOWED_HOSTS = {
    "www.planalto.gov.br",
    "planalto.gov.br",
    "www2.camara.leg.br",
    "legis.senado.leg.br",
}
MAX_BYTES = 5_000_000
USER_AGENT = "Mozilla/5.0 (compatible; HARUNEXA-LegalSourceArchive/1.1; +https://github.com/rizikloop-creator/HARUNEXA)"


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
        if tag in self.SKIP:
            for index in range(len(self.skip) - 1, -1, -1):
                if self.skip[index] == tag:
                    del self.skip[index:]
                    break
        elif not self.skip and tag in {"p", "div", "br", "li", "h1", "h2", "h3", "tr"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def normalize(text: str) -> str:
    text = text.replace("\u00a0", " ").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def allowed(url: str) -> bool:
    parsed = urlparse(url)
    try:
        port_ok = parsed.port in (None, 443)
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and parsed.hostname in ALLOWED_HOSTS
        and port_ok
        and not parsed.username
        and not parsed.password
    )


def fetch(url: str) -> tuple[bytes, str, str]:
    if not allowed(url):
        raise ValueError("URL fora da lista de hosts oficiais permitidos")
    request = Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.5",
            "Connection": "close",
        },
    )
    with urlopen(request, timeout=40) as response:
        final_url = response.geturl()
        if not allowed(final_url):
            raise ValueError("Redirecionamento para host não autorizado")
        content_type = response.headers.get("Content-Type", "").lower()
        if "html" not in content_type and "xhtml" not in content_type:
            raise ValueError("Resposta não é HTML: " + content_type)
        raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("Fonte excedeu limite de 5 MB")
        if not raw:
            raise ValueError("Resposta HTML vazia")
        return raw, content_type, final_url


def fetch_source(source: dict) -> tuple[bytes, str, str, str, list[dict]]:
    urls = source.get("urls") or [source.get("url")]
    urls = [url for url in urls if url]
    if not urls:
        raise ValueError("Nenhuma URL de fonte foi configurada")
    attempts = []
    for url in urls:
        if not allowed(url):
            attempts.append({"url": url, "error": "URL fora da lista de hosts oficiais permitidos"})
            continue
        for retry in range(2):
            try:
                raw, content_type, final_url = fetch(url)
                return raw, content_type, final_url, url, attempts
            except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
                attempts.append({
                    "url": url,
                    "retry": retry + 1,
                    "error": type(exc).__name__ + ": " + str(exc),
                })
                if retry == 0:
                    time.sleep(1)
    details = "; ".join(f"{item['url']}: {item['error']}" for item in attempts)
    raise ValueError("Todas as fontes oficiais falharam. " + details)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def expected_heading(number: int) -> re.Pattern:
    major, minor = divmod(number, 1000)
    return re.compile(rf"LEI\s*N[º°o]\s*{major}[.,]?{minor:03d}\b", re.IGNORECASE)


def source_kind(host: str) -> str:
    if host == "www2.camara.leg.br":
        return "camara_publicacao_original_html_transcription_not_dou_facsimile"
    if host == "legis.senado.leg.br":
        return "senado_publicacao_original_html_transcription_not_dou_facsimile"
    return "planalto_full_text_portal_html_not_dou_facsimile"


def archive(config: dict, output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    entries, errors = [], []
    for source in config["sources"]:
        label = source["label"]
        attempted_urls = source.get("urls") or [source.get("url")]
        attempts = []
        try:
            raw, content_type, final_url, successful_url, attempts = fetch_source(source)
            decoded = raw.decode("utf-8-sig", errors="replace")
            parser = TextExtractor()
            parser.feed(decoded)
            parser.close()
            visible = normalize("".join(parser.parts))
            heading = expected_heading(int(source["number"])).search(visible)

            raw_path = output / f"{label}.source.html"
            text_path = output / f"{label}.visible.txt"
            raw_path.write_bytes(raw)
            text_path.write_text(visible + "\n", encoding="utf-8")

            host = urlparse(final_url).hostname or ""
            entry = {
                "label": label,
                "number": source["number"],
                "year": source["year"],
                "requested_urls": attempted_urls,
                "successful_requested_url": successful_url,
                "final_url": final_url,
                "source_host": host,
                "content_type": content_type,
                "raw_file": raw_path.name,
                "visible_text_file": text_path.name,
                "raw_bytes": len(raw),
                "raw_sha256": sha(raw),
                "visible_text_characters": len(visible),
                "visible_text_sha256": sha(visible.encode("utf-8")),
                "law_heading_found": bool(heading),
                "publication_reference": {
                    "date": source["publication_date"],
                    "page": source["publication_page"],
                    "column": source.get("publication_column"),
                    "gazette": "Diário Oficial da União",
                    "section": "1",
                    "verification_source": source.get("publication_reference_source", "Câmara dos Deputados / Senado Federal"),
                    "original_dou_facsimile_archived": False,
                },
                "device_keys_for_followup_extraction": source["devices"],
                "source_archived": True,
                "source_archive_kind": source_kind(host),
                "failed_attempts_before_success": attempts,
                "training_allowed": False,
                "embedding_allowed": False,
                "rag_allowed": False,
                "human_review_status": "pending",
            }
            if not entry["law_heading_found"]:
                raw_path.unlink(missing_ok=True)
                text_path.unlink(missing_ok=True)
                raise ValueError("Cabeçalho da lei não localizado no texto visível")
            entries.append(entry)
        except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
            errors.append({
                "label": label,
                "attempted_urls": attempted_urls,
                "failed_attempts": attempts,
                "error": type(exc).__name__ + ": " + str(exc),
            })

    manifest = {
        "schema_version": "1.1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_count": len(config["sources"]),
        "sources_archived": len(entries),
        "sources_failed": len(errors),
        "all_permissions_false": bool(entries) and all(
            e["training_allowed"] is False
            and e["embedding_allowed"] is False
            and e["rag_allowed"] is False
            for e in entries
        ),
        "entries": entries,
        "errors": errors,
        "limitations": [
            "Câmara/Senado publication-original HTML is an official repository transcription, not the DOU facsimile itself.",
            "The DOU original issue/facsimile must still be archived independently when accessible.",
            "Raw source hashes and visible-text hashes are not device-text hashes.",
            "No prior/resulting device text hash is populated by this source-only step.",
            "A device extractor must verify exact quoted boundaries and preserve punctuation before device hashes are calculated.",
            "Publication date/page/column references are metadata and do not replace verification against the DOU image.",
            "Every record remains pending human review with training, embedding, and RAG permissions false.",
        ],
    }
    (output / "source-archive-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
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
        "all_permissions_false": manifest["all_permissions_false"],
    }, ensure_ascii=False))
    return 0 if manifest["sources_failed"] == 0 and manifest["sources_archived"] == manifest["source_count"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
