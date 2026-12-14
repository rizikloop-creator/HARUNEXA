#!/usr/bin/env python3
"""Cross-check legal device registry, extracted wording manifests and prior snapshots."""
from __future__ import annotations
import argparse, hashlib, json, sys, unicodedata
from pathlib import Path

PERMISSIONS = ("training_allowed", "embedding_allowed", "rag_allowed")

def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def canonical(text: str) -> str:
    return unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n").strip()

def load_jsonl(path: Path) -> dict[str, dict]:
    rows = {}
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip(): continue
        obj = json.loads(line)
        rid = obj.get("record_id")
        if not rid or rid in rows: raise ValueError(f"{path}:{n}: record_id ausente ou duplicado")
        rows[rid] = obj
    return rows

def validate(registry_path: Path, extraction_dir: Path, prior_path: Path) -> list[str]:
    errors = []
    registry = load_jsonl(registry_path)
    extracted = load_jsonl(extraction_dir / "device-extracted-texts.jsonl")
    prior = load_jsonl(prior_path)
    manifest = json.loads((extraction_dir / "device-extraction-manifest.json").read_text(encoding="utf-8"))
    manifest_rows = {x["record_id"]: x for x in manifest["entries"]}
    expected = set(registry)
    for label, rows in (("extração JSONL", extracted), ("manifesto de extração", manifest_rows)):
        if set(rows) != expected:
            errors.append(f"{label}: IDs divergentes; faltam={sorted(expected-set(rows))}, extras={sorted(set(rows)-expected)}")
    if not set(prior).issubset(expected):
        errors.append(f"snapshot anterior contém IDs desconhecidos: {sorted(set(prior)-expected)}")
    for rid, rec in registry.items():
        h = rec["hashes"]; ev = rec["event"]["event_type"]
        for p in PERMISSIONS:
            if rec.get("permissions", {}).get(p) is not False: errors.append(f"{rid}: {p} não está false")
        row = extracted.get(rid); mr = manifest_rows.get(rid)
        if row and mr:
            for p in PERMISSIONS:
                if row.get(p) is not False or mr.get(p) is not False: errors.append(f"{rid}: permissão divergente em artefato")
            if row.get("extraction_status") != "exact_source_line_extracted" or mr.get("extraction_status") != "exact_source_line_extracted":
                errors.append(f"{rid}: extração não concluída")
            text = row.get("device_text")
            if not isinstance(text, str) or not text: errors.append(f"{rid}: texto extraído ausente")
            else:
                actual = digest(canonical(text))
                if actual != row.get("extracted_text_sha256") or actual != mr.get("extracted_text_sha256"):
                    errors.append(f"{rid}: hash do texto extraído não reproduz")
            if row.get("resulting_device_text_sha256") != mr.get("resulting_device_text_sha256"):
                errors.append(f"{rid}: hash resultante diverge entre artefatos")
            if ev == "repeal":
                if row.get("resulting_device_text_sha256") is not None: errors.append(f"{rid}: revogação tem texto resultante indevido")
                if row.get("source_disposition_text_sha256") != h.get("source_disposition_text_sha256"):
                    errors.append(f"{rid}: hash do marcador de revogação diverge do registro")
            else:
                expected_hash = row.get("resulting_device_text_sha256")
                if expected_hash != h.get("resulting_device_text_sha256"):
                    errors.append(f"{rid}: hash resultante diverge do registro principal")
        if ev == "addition":
            if rid in prior: errors.append(f"{rid}: inclusão não deve ter snapshot anterior")
            if rec.get("extraction", {}).get("prior_text_status") != "device_absent_before_event":
                errors.append(f"{rid}: estado anterior da inclusão inconsistente")
        elif rid in prior:
            snap = prior[rid]
            prior_text = snap.get("prior_device_text")
            if not isinstance(prior_text, str) or not prior_text: errors.append(f"{rid}: texto anterior ausente")
            else:
                actual = digest(canonical(prior_text))
                if actual != snap.get("prior_device_text_sha256"): errors.append(f"{rid}: hash do snapshot anterior não reproduz")
                if actual != snap.get("prior_source", {}).get("extracted_text_sha256"): errors.append(f"{rid}: hash do texto difere da proveniência")
                if actual != h.get("prior_device_text_sha256"): errors.append(f"{rid}: hash anterior diverge do registro principal")
            src = snap.get("prior_source", {})
            source_path = next((p for root in (Path("reports/lei-11340-amending-sources"), Path("reports/lei-11340")) for p in root.rglob(src.get("source_file", "__missing__"))), None)
            if source_path is None: errors.append(f"{rid}: arquivo de fonte anterior não encontrado ({src.get('source_file')})")
            else:
                source_text = source_path.read_text(encoding="utf-8")
                lines = source_text.splitlines(keepends=True)
                ln = src.get("source_line_number")
                if not isinstance(ln, int) or ln < 1 or ln > len(lines): errors.append(f"{rid}: número de linha anterior inválido")
                else:
                    offset = sum(len(x) for x in lines[:ln-1]); line = lines[ln-1].rstrip("\r\n")
                    if offset != src.get("source_char_start") or offset+len(line) != src.get("source_char_end"):
                        errors.append(f"{rid}: offsets da fonte anterior não reproduzem")
                    if line != src.get("source_line"): errors.append(f"{rid}: linha-fonte anterior divergente")
        else:
            if ev != "addition" and h.get("prior_device_text_sha256") is not None:
                errors.append(f"{rid}: hash anterior existe sem snapshot arquivado")
    if len(registry) != manifest.get("source_records") or len(registry) != manifest.get("records_extracted"):
        errors.append("contagem de registros do manifesto não corresponde ao registro principal")
    return errors

def main() -> int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--registry", default="data/lei_11340_device_events.jsonl")
    ap.add_argument("--extraction-dir", default="reports/lei-11340-devices")
    ap.add_argument("--prior-snapshots", default="data/lei_11340_prior_device_snapshots.jsonl")
    args=ap.parse_args()
    try: errors=validate(Path(args.registry),Path(args.extraction_dir),Path(args.prior_snapshots))
    except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:
        print(f"ERRO: {type(exc).__name__}: {exc}",file=sys.stderr); return 2
    if errors:
        print("\n".join("ERRO: "+x for x in errors),file=sys.stderr); return 1
    print("OK: registro, extrações, snapshots e hashes cruzados; permissões bloqueadas.")
    return 0
if __name__=="__main__": raise SystemExit(main())
