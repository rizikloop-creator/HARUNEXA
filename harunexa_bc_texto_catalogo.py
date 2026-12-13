#!/usr/bin/env python3
"""
HARUNEXA — coleta somente metadados do catálogo BC-TEXTO (UEL).
Não baixa PDFs, não extrai conteúdo e não autoriza treinamento/embeddings.
A licença e os direitos de cada obra devem ser verificados separadamente.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

CATALOG_URL = "https://projetos.uel.br/bibliotecacomum/bc-texto/"
FIELDS = (
    "tags", "author", "title", "filename", "pdf_url",
    "license_status", "training_allowed", "embedding_allowed", "notes",
)


def clean(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


class CatalogParser(HTMLParser):
    """Extrai linhas que contenham um link PDF, sem abrir nem baixar o PDF."""

    def __init__(self, base_url: str):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.in_row = False
        self.in_cell = False
        self.cell_text: list[str] = []
        self.cells: list[str] = []
        self.in_anchor = False
        self.anchor_text: list[str] = []
        self.anchor_href = ""
        self.row_anchor: tuple[str, str] | None = None
        self.records: list[dict] = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "tr":
            self.in_row = True
            self.cells = []
            self.row_anchor = None
        elif self.in_row and tag in ("td", "th"):
            self.in_cell = True
            self.cell_text = []
        elif self.in_row and tag == "a" and attrs.get("href"):
            self.in_anchor = True
            self.anchor_text = []
            self.anchor_href = urljoin(self.base_url, attrs["href"])

    def handle_data(self, data):
        if self.in_cell:
            self.cell_text.append(data)
        if self.in_anchor:
            self.anchor_text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.in_anchor:
            href = self.anchor_href
            label = clean(" ".join(self.anchor_text))
            if urlparse(href).path.lower().endswith(".pdf"):
                self.row_anchor = (label, href)
            self.in_anchor = False
            self.anchor_text = []
        elif tag in ("td", "th") and self.in_cell:
            self.cells.append(clean(" ".join(self.cell_text)))
            self.in_cell = False
            self.cell_text = []
        elif tag == "tr" and self.in_row:
            self._finish_row()
            self.in_row = False

    def _finish_row(self):
        if not self.row_anchor:
            return
        label, href = self.row_anchor
        cells = [value for value in self.cells if value]
        # Estrutura esperada do catálogo: Tags | Autor | Título | Nome/PDF.
        if len(cells) >= 3:
            tags, author, title = cells[0], cells[1], cells[2]
        else:
            tags, author, title = "", "", label
        filename = urlparse(href).path.rsplit("/", 1)[-1]
        self.records.append({
            "tags": tags,
            "author": author,
            "title": title or label or filename,
            "filename": filename,
            "pdf_url": href,
            "license_status": "not_checked",
            "training_allowed": False,
            "embedding_allowed": False,
            "notes": "Licença e condições ainda não verificadas no documento original.",
        })


def fetch_html(url: str) -> str:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "HARUNEXA-BC-Texto-Catalog-Audit/1.0"},
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        if response.status != 200:
            raise RuntimeError(f"Catálogo retornou HTTP {response.status}")
        return response.read().decode("utf-8", errors="replace")


def collect(html: str, base_url: str) -> list[dict]:
    parser = CatalogParser(base_url)
    parser.feed(html)
    unique: dict[str, dict] = {}
    for item in parser.records:
        unique.setdefault(item["pdf_url"], item)
    return list(unique.values())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", help="HTML local; se omitido, consulta o catálogo online.")
    parser.add_argument("--url", default=CATALOG_URL)
    parser.add_argument("--out", default="harunexa_bc_texto_catalogo.json")
    parser.add_argument("--csv", default="harunexa_bc_texto_catalogo.csv")
    args = parser.parse_args()

    html = Path(args.input).read_text(encoding="utf-8") if args.input else fetch_html(args.url)
    records = collect(html, args.url)
    if not records:
        raise SystemExit(
            "Nenhum link PDF foi encontrado. A estrutura do catálogo pode ter mudado; "
            "nenhum arquivo foi baixado."
        )

    payload = {
        "schema_version": 1,
        "catalog": "Biblioteca Comum: Texto — UEL",
        "catalog_url": args.url,
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "record_count": len(records),
        "pdfs_downloaded": 0,
        "training_authorized": 0,
        "important": (
            "Metadados apenas. A presença no catálogo não comprova licença nem autoriza "
            "download em massa, treinamento, embeddings ou redistribuição."
        ),
        "records": records,
    }
    Path(args.out).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with Path(args.csv).open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(records)

    print(json.dumps({
        "status": "metadata_catalogued",
        "records": len(records),
        "json": args.out,
        "csv": args.csv,
        "pdfs_downloaded": 0,
        "training_authorized": 0,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
