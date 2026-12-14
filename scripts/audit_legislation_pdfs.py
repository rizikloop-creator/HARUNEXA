#!/usr/bin/env python3
"""Download and audit official PDF sources for Lei 11.340/2006."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from pypdf import PdfReader, PdfWriter

ALLOWED_HOSTS = {"bibliotecadigital.mj.gov.br", "www2.camara.leg.br"}
USER_AGENT = "HARUNEXA-LegislationPDFAudit/0.1"
MAX_BYTES = 12_000_000


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def allowed_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme == "https" and parsed.hostname in ALLOWED_HOSTS and parsed.port in (None, 443) and not parsed.username and not parsed.password


def fetch_pdf(url: str) -> tuple[bytes, str]:
    if not allowed_url(url):
        raise ValueError("URL fora da lista de hosts oficiais permitidos")
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/pdf"})
    with urlopen(request, timeout=25) as response:
        final_url = response.geturl()
        if not allowed_url(final_url):
            raise ValueError("Redirecionamento para host não autorizado")
        content_type = response.headers.get("Content-Type", "").lower()
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("PDF excedeu limite de 12 MB")
    if not raw.startswith(b"%PDF-"):
        raise ValueError("Resposta não possui assinatura PDF")
    if "pdf" not in content_type and not raw.startswith(b"%PDF-"):
        raise ValueError("Resposta não é PDF")
    return raw, final_url


def normalize_text(text: str) -> str:
    text = text.replace("\u00a0", " ").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def token_multiset_jaccard(left: str, right: str) -> float:
    from collections import Counter
    left_counts = Counter(re.findall(r"\w+", left.lower(), re.UNICODE))
    right_counts = Counter(re.findall(r"\w+", right.lower(), re.UNICODE))
    union = sum((left_counts | right_counts).values())
    return sum((left_counts & right_counts).values()) / union if union else 1.0


def extract_act_text(text: str) -> tuple[str, bool, bool]:
    start = re.search(
        r"LEI\s*N[º°o]\s*[-–.]?\s*11\.340\s*,?\s*DE\s*7\s*DE\s*AGOSTO\s*DE\s*2006",
        text,
        re.IGNORECASE,
    )
    if not start:
        return "", False, False
    tail = text[start.start():]
    end = re.search(r"Bras[ií]lia,\s*7\s*de\s*agosto\s*de\s*2006", tail, re.IGNORECASE)
    if end:
        return normalize_text(tail[:end.end()]), True, True
    # Some PDF text layers split or omit the date line while retaining the
    # official signature block. Use the named signatory as a conservative
    # fallback boundary and include the second signatory when present.
    signer = re.search(r"LUIZ\s+IN[AÁ]CIO\s+LULA\s+DA\s+SILVA", tail, re.IGNORECASE)
    if signer:
        end_pos = signer.end()
        second_signer = re.search(r"Dilma\s+Rousseff", tail[end_pos:], re.IGNORECASE)
        if second_signer:
            end_pos += second_signer.end()
        return normalize_text(tail[:end_pos]), True, True
    return normalize_text(tail), True, False


def extract_pdf_pages_text(raw: bytes, reader: PdfReader, item: dict) -> tuple[list[str], dict]:
    if item.get("extraction_method") == "tesseract_por":
        import fitz
        import pytesseract
        from PIL import Image

        document = fitz.open(stream=raw, filetype="pdf")
        page_texts = []
        for page in document:
            pixmap = page.get_pixmap(matrix=fitz.Matrix(2.5, 2.5), alpha=False)
            image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
            page_texts.append(pytesseract.image_to_string(image, lang="por", config="--psm 3"))
        return page_texts, {
            "method": "tesseract_ocr",
            "language": "por",
            "render_scale": 2.5,
            "engine_version": str(pytesseract.get_tesseract_version()),
        }
    return [page.extract_text() or "" for page in reader.pages], {
        "method": "pypdf_text_layer",
        "engine_version": "pypdf",
    }


def audit(config: dict, output_dir: Path, html_dir: Path | None = None) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    entries, errors = [], []
    for item in config.get("pdf_versions", []):
        label = item["label"]
        try:
            raw, final_url = fetch_pdf(item["url"])
            reader = PdfReader(BytesIO(raw), strict=True)
            pages_text, extraction_info = extract_pdf_pages_text(raw, reader, item)
            full_text = "\n".join(pages_text)
            act_text, start_found, end_found = extract_act_text(full_text)
            source_path = output_dir / f"{label}.source.pdf"
            source_path.write_bytes(raw)
            is_ocr_source = extraction_info["method"] == "tesseract_ocr"
            start_page = next((i for i, page in enumerate(pages_text) if re.search(r"LEI\s*N[º°o]?\s*[-–.]?\s*11\.340", page, re.I)), None)
            end_page = next((i for i, page in enumerate(pages_text) if re.search(r"Bras[ií]lia,\s*7\s*de\s*agosto\s*de\s*2006", page, re.I)), None)
            if is_ocr_source:
                # The DOU scan has a three-column layout. OCR interleaves the
                # statute with ads and colophon; keep this as source evidence,
                # never label it as clean act-only text.
                (output_dir / f"{label}.ocr.txt").write_text(full_text + "\n", encoding="utf-8")
                act_text = ""
                privacy_text = full_text
                privacy_scope = "all_source_pages_including_editorial_and_adjacent_publication_content"
                act_text_isolated = False
            else:
                (output_dir / f"{label}.act.txt").write_text(act_text + "\n", encoding="utf-8")
                privacy_text = act_text
                privacy_scope = "isolated_act_text"
                act_text_isolated = True
                writer = PdfWriter()
                if start_page is not None and end_page is not None and end_page >= start_page:
                    for page in reader.pages[start_page:end_page + 1]:
                        writer.add_page(page)
                    with (output_dir / f"{label}.act_pages.pdf").open("wb") as output:
                        writer.write(output)
            entries.append({
                "label": label,
                "version_kind": item["version_kind"],
                "source_portal": item["source_portal"],
                "source_url": item["url"],
                "final_url": final_url,
                "http_content_type": "application/pdf",
                "text_extraction": extraction_info,
                "source_bytes": len(raw),
                "source_sha256": sha256(raw),
                "page_count": len(reader.pages),
                "act_text_isolated": act_text_isolated,
                "act_text_characters": len(act_text) if act_text_isolated else None,
                "act_text_sha256": sha256(act_text.encode("utf-8")) if act_text_isolated else None,
                "ocr_text_characters": len(full_text) if is_ocr_source else None,
                "ocr_text_sha256": sha256(full_text.encode("utf-8")) if is_ocr_source else None,
                "document_start_found": start_found,
                "document_end_found": end_found,
                "start_page_zero_based": start_page,
                "end_page_zero_based": end_page,
                "act_pages_pdf_created": act_text_isolated and start_page is not None and end_page is not None and end_page >= start_page,
                "replacement_character_count": (full_text if is_ocr_source else act_text).count("\ufffd"),
                "control_character_count": sum(1 for c in (full_text if is_ocr_source else act_text) if ord(c) < 32 and c not in "\n\t"),
                "privacy_scan_scope": privacy_scope,
                "privacy_signals": {
                    "cpf_like": len(re.findall(r"(?<!\d)\d{3}[. ]?\d{3}[. ]?\d{3}[- ]?\d{2}(?!\d)", privacy_text)),
                    "cnpj_like": len(re.findall(r"(?<!\d)\d{2}[. ]?\d{3}[ /]?\d{4}[- ]?\d{2}(?!\d)", privacy_text)),
                    "email_like": len(re.findall(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", privacy_text)),
                    "phone_like": len(re.findall(r"(?<!\d)(?:\+?55[ .-]?)?(?:\(?\d{2}\)?[ .-]?)?9?\d{4}[ .-]?\d{4}(?!\d)", privacy_text)),
                },
                "training_allowed": False,
                "embedding_allowed": False,
                "rag_allowed": False,
            })
        except Exception as exc:
            errors.append({"label": label, "error": type(exc).__name__ + ": " + str(exc)})
    pairs = []
    for i, left in enumerate(entries):
        for right in entries[i + 1:]:
            if not left.get("act_text_isolated") or not right.get("act_text_isolated"):
                continue
            a = (output_dir / f"{left['label']}.act.txt").read_text(encoding="utf-8").strip()
            b = (output_dir / f"{right['label']}.act.txt").read_text(encoding="utf-8").strip()
            at = re.findall(r"\w+", a.lower(), re.UNICODE)
            bt = re.findall(r"\w+", b.lower(), re.UNICODE)
            from collections import Counter
            ca, cb = Counter(at), Counter(bt)
            union = sum((ca | cb).values())
            pairs.append({
                "left": left["label"],
                "right": right["label"],
                "exact_text_match": left["act_text_sha256"] == right["act_text_sha256"],
                "token_multiset_jaccard_similarity": round(sum((ca & cb).values()) / union, 6) if union else 1.0,
            })
    cross_format_comparisons = []
    if html_dir is not None:
        html_labels_by_pdf = {
            "updated_camara_current_pdf": "updated_camara_current",
            "original_dou_2006_pdf": "original_senado_copy",
        }
        for entry in entries:
            html_label = html_labels_by_pdf.get(entry["label"])
            if not html_label or not entry.get("act_text_isolated"):
                continue
            html_path = html_dir / f"{html_label}.extracted.txt"
            if html_path.exists():
                html_text = html_path.read_text(encoding="utf-8").strip()
                pdf_text = (output_dir / f"{entry['label']}.act.txt").read_text(encoding="utf-8").strip()
                cross_format_comparisons.append({
                    "html_label": html_label,
                    "pdf_label": entry["label"],
                    "html_normalized_text_sha256": sha256(html_text.encode("utf-8")),
                    "pdf_normalized_text_sha256": entry["act_text_sha256"],
                    "exact_text_match": html_text == pdf_text,
                    "token_multiset_jaccard_similarity": round(token_multiset_jaccard(html_text, pdf_text), 6),
                })
    report = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "entries": entries,
        "errors": errors,
        "pairwise_comparisons": pairs,
        "cross_format_comparisons": cross_format_comparisons,
        "integrity_summary": {
            "sources_requested": len(config.get("pdf_versions", [])),
            "sources_fetched": len(entries),
            "sources_failed": len(errors),
            "all_document_headings_found": bool(entries) and all(x["document_start_found"] for x in entries),
            "all_enactment_signatures_found": bool(entries) and all(x["document_end_found"] for x in entries),
            "all_permissions_false": all(not x["training_allowed"] and not x["embedding_allowed"] and not x["rag_allowed"] for x in entries),
        },
        "decision": "pending_manual_pdf_integrity_privacy_and_rights_review",
    }
    (output_dir / "pdf-audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--html-dir")
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    report = audit(config, Path(args.output_dir), Path(args.html_dir) if args.html_dir else None)
    print(json.dumps({"integrity_summary": report["integrity_summary"], "errors": report["errors"], "entries": [{"label": x["label"], "page_count": x["page_count"], "start": x["document_start_found"], "end": x["document_end_found"]} for x in report["entries"]]}, ensure_ascii=False))
    return 0 if report["integrity_summary"]["sources_failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
