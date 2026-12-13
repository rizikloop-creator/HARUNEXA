#!/usr/bin/env python3
"""HARUNEXA — auditoria preliminar de licenças do BC-TEXTO.

Baixa somente uma amostra limitada de PDFs individuais, procura declarações
explícitas de licença e gera relatórios. Nunca concede autorização automática:
todo resultado exige revisão humana antes de RAG, embeddings ou treinamento.
"""
from __future__ import annotations
import argparse, csv, json, re, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

USER_AGENT = "HARUNEXA-license-audit/1.0 (metadata and license review)"
LICENSE_PATTERNS = [
    ("CC-BY-NC-ND", r"creative\s+commons.{0,80}(?:by[-\s]?nc[-\s]?nd|atribui[cç][aã]o.{0,50}n[aã]o\s+comercial.{0,50}sem\s+deriva[cç][oõ]es)"),
    ("CC-BY-NC-SA", r"creative\s+commons.{0,80}(?:by[-\s]?nc[-\s]?sa|atribui[cç][aã]o.{0,50}n[aã]o\s+comercial.{0,50}compartilha)"),
    ("CC-BY-NC", r"creative\s+commons.{0,80}by[-\s]?nc(?![-\s]?(?:nd|sa)\b)(?:\b|[-\s])"),
    ("CC-BY-ND", r"creative\s+commons.{0,80}by[-\s]?nd"),
    ("CC-BY-SA", r"creative\s+commons.{0,80}by[-\s]?sa"),
    ("CC-BY", r"creative\s+commons.{0,80}by(?![-\s]?(?:nc|nd|sa)\b)(?:\b|[-\s])"),
    ("CC0", r"\bcc0\b"),
    ("PUBLIC-DOMAIN-CLAIM", r"\b(public\s+domain|dom[ií]nio\s+p[uú]blico)\b"),
    ("ALL-RIGHTS-RESERVED", r"(todos\s+os\s+direitos\s+reservados|all\s+rights\s+reserved)"),
]
def detect(text):
    t = re.sub(r"\s+", " ", text or "").lower()
    found=[]
    for label, pattern in LICENSE_PATTERNS:
        if re.search(pattern, t, re.I):
            found.append(label)
    text_found = list(found)
    urls = sorted(set(re.findall(r"https?://creativecommons\.org/(?:licenses/\S+|publicdomain/zero/\S+)", t)))
    # Canonical license URLs are evidence even if surrounding text is absent.
    url_labels = {
        "by": "CC-BY", "by-nc": "CC-BY-NC",
        "by-nc-nd": "CC-BY-NC-ND", "by-nc-sa": "CC-BY-NC-SA",
        "by-nd": "CC-BY-ND", "by-sa": "CC-BY-SA",
        "zero": "CC0"
    }
    for url in urls:
        path = url.split("creativecommons.org/", 1)[-1].strip(".,;")
        parts = path.split("/")
        if len(parts) >= 2 and parts[0] == "licenses":
            license_key = parts[1].lower()
        elif len(parts) >= 2 and parts[0:2] == ["publicdomain", "zero"]:
            license_key = "zero"
        else:
            continue
        label = url_labels.get(license_key)
        if label and label not in found:
            found.append(label)
    return found, urls, text_found

def classify_error(error):
    """Classifica falhas de rede e leitura sem confundir indisponibilidade com licença."""
    if isinstance(error, HTTPError):
        if error.code == 404:
            return "http_404"
        if 400 <= error.code < 500:
            return "http_4xx"
        if 500 <= error.code < 600:
            return "http_5xx"
    if isinstance(error, TimeoutError):
        return "timeout"
    if isinstance(error, URLError):
        reason = getattr(error, "reason", None)
        if isinstance(reason, TimeoutError):
            return "timeout"
        return "network_or_url_error"
    return "pdf_parse_or_unclassified_error"


def select_sample(records, limit, mode="spread"):
    """Select a reproducible sample across the full catalog, not only its first rows."""
    if limit <= 0:
        return []
    if mode == "first" or len(records) <= limit:
        return records[:limit]
    if limit == 1:
        return [records[len(records) // 2]]
    indexes = [(i * (len(records) - 1)) // (limit - 1) for i in range(limit)]
    return [records[index] for index in indexes]


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input", default="harunexa_bc_texto_catalogo.json")
    ap.add_argument("--out", default="harunexa_license_audit")
    ap.add_argument("--limit", type=int, default=20, help="máximo de PDFs por execução")
    ap.add_argument("--sample-mode", choices=("spread", "first"), default="spread", help="distribui a amostra pelo catálogo inteiro")
    ap.add_argument("--max-mb", type=int, default=20, help="tamanho máximo por PDF")
    ap.add_argument("--timeout", type=int, default=25)
    ap.add_argument("--delay", type=float, default=1.0)
    args=ap.parse_args()
    src=Path(args.input); out=Path(args.out); out.mkdir(parents=True,exist_ok=True)
    data=json.loads(src.read_text(encoding="utf-8"))
    records=data.get("records",[])
    try:
        from pypdf import PdfReader
    except ImportError:
        raise SystemExit("Dependência ausente: instale com `python -m pip install pypdf`.")
    if args.limit < 1:
        ap.error("--limit precisa ser pelo menos 1")
    sample = select_sample(records, args.limit, args.sample_mode)
    results=[]
    for row in sample:
        item={k:row.get(k,"") for k in ("title","author","filename","pdf_url")}
        item.update({"license_matches":[],"license_urls":[],"review_status":"manual_review_required",
                     "training_allowed":False,"embedding_allowed":False,"download_status":"not_started",
                     "evidence_type":"not_assessed","text_license_matches":[],"url_license_matches":[],"evidence_excerpt":"","error_category":"","pages_total":0,"pages_text_extracted":0,"text_extraction_status":"not_attempted"})
        url=row.get("pdf_url","")
        if not url.startswith("https://projetos.uel.br/bibliotecacomum/bc-texto/obras/"):
            item["download_status"]="blocked_untrusted_url"; item["evidence_type"]="unavailable_or_invalid"; results.append(item); continue
        try:
            req=Request(url,headers={"User-Agent":USER_AGENT,"Accept":"application/pdf"})
            with urlopen(req,timeout=args.timeout) as resp:
                ctype=resp.headers.get("Content-Type","").lower()
                length=int(resp.headers.get("Content-Length") or 0)
                if length and length > args.max_mb*1024*1024:
                    item["download_status"]="skipped_too_large"; item["error_category"]="file_too_large"; item["evidence_type"]="unavailable_or_invalid"; results.append(item); continue
                payload=resp.read(args.max_mb*1024*1024+1)
            if len(payload)>args.max_mb*1024*1024:
                item["download_status"]="skipped_too_large"; item["error_category"]="file_too_large"; item["evidence_type"]="unavailable_or_invalid"; results.append(item); continue
            if not payload.startswith(b"%PDF"):
                item["download_status"]="not_a_pdf"; item["error_category"]="invalid_content_type_or_signature"; item["evidence_type"]="unavailable_or_invalid"; results.append(item); continue
            from io import BytesIO
            reader=PdfReader(BytesIO(payload), strict=False)
            chunks=[]
            item["pages_total"]=len(reader.pages)
            extraction_errors=0
            for page in reader.pages:
                try:
                    page_text=page.extract_text() or ""
                    chunks.append(page_text)
                    if page_text.strip():
                        item["pages_text_extracted"] += 1
                except Exception:
                    extraction_errors += 1
            full="\n".join(chunks)
            item["text_extraction_status"]=("partial" if extraction_errors else "complete" if full.strip() else "empty")
            if extraction_errors and not full.strip():
                item["error_category"]="text_extraction_failed"
            matches, urls, text_matches=detect(full)
            url_matches=sorted(set(matches)-set(text_matches))
            item["license_matches"]=matches
            item["license_urls"]=urls
            item["text_license_matches"]=text_matches
            item["url_license_matches"]=url_matches
            item["evidence_type"]=("text_and_url" if text_matches and url_matches else "text_only" if text_matches else "url_only" if url_matches else "none")
            item["download_status"]="scanned"
            if matches:
                # License statement may be quoted or refer to another work;
                # this is evidence for review, not a legal conclusion.
                normalized = re.sub(r"\s+", " ", full)
                for label in matches:
                    pattern = dict(LICENSE_PATTERNS).get(label)
                    m = re.search(pattern, normalized, re.I) if pattern else None
                    if m:
                        item["evidence_excerpt"] = normalized[max(0, m.start()-100):m.end()+180][:400]
                        break
                if not item["evidence_excerpt"] and urls:
                    item["evidence_excerpt"] = "URL de licença encontrada: " + urls[0].rstrip(".,;")
            else:
                item["evidence_excerpt"]="Nenhuma declaração reconhecida foi encontrada no texto extraído; pode estar em imagem/scan ou fora do texto pesquisável."
        except Exception as e:
            item["download_status"]="error"
            item["evidence_type"]="unavailable_or_invalid"
            item["error_category"]=classify_error(e)
            item["error"]=f"{type(e).__name__}: {str(e)[:240]}"
        results.append(item)
        time.sleep(max(0,args.delay))
    report={"schema_version":1,"generated_at":datetime.now(timezone.utc).isoformat(),
            "source_catalog":str(src),"catalog_records":len(records),"sample_limit":args.limit,"sample_mode":args.sample_mode,
            "scanned_or_attempted":len(results),"important":"Resultados são indícios, não parecer jurídico. Nenhuma obra é aprovada automaticamente para treinamento, embeddings ou RAG.",
            "results":results}
    (out/"harunexa_license_audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    with (out/"harunexa_license_audit.csv").open("w",newline="",encoding="utf-8-sig") as f:
        cols=["title","author","filename","pdf_url","download_status","evidence_type","text_license_matches","url_license_matches","license_matches","license_urls","review_status","training_allowed","embedding_allowed","evidence_excerpt","error_category","pages_total","pages_text_extracted","text_extraction_status","error"]
        w=csv.DictWriter(f,fieldnames=cols); w.writeheader()
        for r in results:
            x=r.copy()
            for key in ("text_license_matches","url_license_matches","license_matches","license_urls"):
                x[key]="; ".join(x.get(key,[]))
            w.writerow({k:x.get(k,"") for k in cols})
    print(f"Registros no catálogo: {len(records)}")
    print(f"Modo de amostragem: {args.sample_mode}")
    print(f"PDFs tentados (limite configurado): {len(results)}")
    print(f"Relatórios: {out/'harunexa_license_audit.json'} e .csv")
    print("ATENÇÃO: treinamento_allowed e embedding_allowed permanecem false em todos os casos.")
if __name__=="__main__": main()
