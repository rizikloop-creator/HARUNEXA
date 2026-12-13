#!/usr/bin/env python3
"""
BACH — coleta somente metadados do catálogo BC-TEXTO (UEL).
Não baixa PDFs, não extrai conteúdo e NÃO libera documentos para treinamento.
Cada licença deve ser verificada no próprio PDF antes de qualquer ingestão.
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
FIELDS = ("tags", "author", "title", "filename", "pdf_url")


def clean(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


class CatalogParser(HTMLParser):
    def __init__(self, base_url: str):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.in_row = False
        self.in_cell = False
        self.cell_text = []
        self.cells = []
        self.in_anchor = False
        self.anchor_text = []
        self.anchor_href = ""
        self.row_anchor = None
        self.records = []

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
        cells = [x for x in self.cells if x]
        # O catálogo apresenta: Tags | Autor | Título | Nome/PDF.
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
            "notes": "Verificar a licença e as condições da obra no próprio PDF.",
        })


def fetch_html(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "BACH-BC-Texto-Catalog-Audit/1.0"}
    )
    with urllib.request.urlopen(req, timeout=45) as response:
        if response.status != 200:
            raise RuntimeError(f"Catálogo retornou HTTP {response.status}")
        raw = response.read()
    return raw.decode("utf-8", errors="replace")


def collect(html: str, base_url: str):
    parser = CatalogParser(base_url)
    parser.feed(html)
    # Deduplicação por URL, mantendo a primeira ocorrência.
    unique = {}
    for item in parser.records:
        unique.setdefault(item["pdf_url"], item)
    return list(unique.values())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", help="HTML salvo localmente; se omitido, consulta o catálogo online.")
    ap.add_argument("--url", default=CATALOG_URL, help="URL do catálogo BC-TEXTO.")
    ap.add_argument("--out", default="bc_texto_catalogo.json")
    ap.add_argument("--csv", default="bc_texto_catalogo.csv")
    args = ap.parse_args()

    html = Path(args.input).read_text(encoding="utf-8") if args.input else fetch_html(args.url)
    records = collect(html, args.url)
    if not records:
        raise SystemExit("Nenhum PDF foi encontrado. O catálogo pode ter mudado de estrutura.")

    payload = {
        "schema_version": 1,
        "catalog": "Biblioteca Comum: Texto — UEL",
        "catalog_url": args.url,
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "record_count": len(records),
        "important": (
            "Este arquivo contém apenas metadados. Não comprova licença, "
            "não autoriza download em massa, treinamento, embeddings ou redistribuição."
        ),
        "records": records,
    }
    Path(args.out).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with Path(args.csv).open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS + (
            "license_status", "training_allowed", "embedding_allowed", "notes"
        ))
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
