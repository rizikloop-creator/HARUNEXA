#!/usr/bin/env python3
"""Cross-validate registry, extracted legal text, historical snapshots, source offsets and SHA-256."""
from __future__ import annotations
import argparse, hashlib, json, sys, unicodedata
from pathlib import Path

PERMISSIONS=("training_allowed","embedding_allowed","rag_allowed")

def canon(value):
    return unicodedata.normalize("NFC",value.replace("\r\n","\n").replace("\r","\n")).strip()

def sha(value):
    return hashlib.sha256(canon(value).encode("utf-8")).hexdigest()

def jsonl(path):
    rows={}
    for n,line in enumerate(path.read_text(encoding="utf-8").splitlines(),1):
        if not line.strip(): continue
        obj=json.loads(line); rid=obj.get("record_id")
        if not isinstance(rid,str) or rid in rows: raise ValueError(f"{path}:{n}: record_id ausente/duplicado")
        rows[rid]=obj
    return rows

def permissions(obj,label,errors):
    for key in PERMISSIONS:
        if obj.get(key) is not False: errors.append(f"{label}: {key} não está false")

def check_offsets(source_path,line_no,start,end,source_line,label,errors):
    if not source_path.is_file():
        errors.append(f"{label}: fonte ausente: {source_path}"); return
    text=source_path.read_text(encoding="utf-8")
    if not all(isinstance(x,int) for x in (line_no,start,end)) or line_no<1 or start<0 or end<=start or end>len(text):
        errors.append(f"{label}: offsets/linha inválidos"); return
    lines=text.splitlines(keepends=True)
    if line_no>len(lines):
        errors.append(f"{label}: linha fora da fonte"); return
    offset=sum(len(x) for x in lines[:line_no-1])
    actual=lines[line_no-1].rstrip("\r\n")
    if offset!=start or offset+len(actual)!=end: errors.append(f"{label}: offsets não reproduzem a linha")
    if actual!=source_line or text[start:end]!=source_line: errors.append(f"{label}: conteúdo da linha-fonte diverge")

def validate(a):
    errors=[]
    reg=jsonl(a.registry); post=jsonl(a.post_texts); prior_saved=jsonl(a.prior_registry)
    pm=json.loads(a.post_manifest.read_text(encoding="utf-8"))
    pr=json.loads(a.prior_manifest.read_text(encoding="utf-8"))
    postm={x["record_id"]:x for x in pm["entries"]}
    priorm={x["record_id"]:x for x in pr["entries"]}
    expected=set(reg)
    for name,ids in (("extração posterior",set(post)),("manifesto posterior",set(postm)),
                     ("manifesto histórico",set(priorm))):
        if ids!=expected: errors.append(f"{name}: IDs divergentes; faltam={sorted(expected-ids)} extras={sorted(ids-expected)}")
    expected_saved={rid for rid,row in priorm.items() if row.get("prior_text_status")=="prior_snapshot_extracted"}
    if set(prior_saved)!=expected_saved: errors.append(f"snapshots históricos persistidos: IDs divergentes; faltam={sorted(expected_saved-set(prior_saved))} extras={sorted(set(prior_saved)-expected_saved)}")
    counts={"records":len(reg),"post_verified":0,"prior_verified":0,"prior_not_applicable":0,"repeal_markers_verified":0}
    for rid,r in reg.items():
        permissions(r.get("permissions",{}),rid+" registro",errors)
        h=r.get("hashes",{}); e=r.get("event",{}); typ=e.get("event_type")
        x=post.get(rid); m=postm.get(rid); q=priorm.get(rid); saved=prior_saved.get(rid)
        if not all((x,m,q)): continue
        saved=prior_saved.get(rid)
        permissions(x,rid+" texto posterior",errors); permissions(m,rid+" manifesto posterior",errors)
        permissions(q,rid+" manifesto anterior",errors)
        if saved is not None: permissions(saved,rid+" snapshot salvo",errors)
        text=x.get("device_text")
        if x.get("extraction_status")!="exact_source_line_extracted" or m.get("extraction_status")!="exact_source_line_extracted":
            errors.append(f"{rid}: extração posterior incompleta")
        if not isinstance(text,str) or not text: errors.append(f"{rid}: texto posterior ausente")
        else:
            actual=sha(text)
            for label,value in (("JSONL",x.get("extracted_text_sha256")),("manifesto",m.get("extracted_text_sha256")),("registro",r.get("extraction",{}).get("extracted_text_sha256"))):
                if value!=actual: errors.append(f"{rid}: SHA posterior diverge ({label})")
            if x.get("device_text")!=m.get("device_text"): errors.append(f"{rid}: textos posteriores divergem")
            if typ=="repeal":
                if h.get("source_disposition_text_sha256")!=actual or x.get("source_disposition_text_sha256")!=actual: errors.append(f"{rid}: SHA do marcador de revogação diverge")
                if h.get("resulting_device_text_sha256") is not None or x.get("resulting_device_text_sha256") is not None: errors.append(f"{rid}: revogação tem texto resultante indevido")
                counts["repeal_markers_verified"]+=1
            else:
                if h.get("resulting_device_text_sha256")!=actual or x.get("resulting_device_text_sha256")!=actual or m.get("resulting_device_text_sha256")!=actual: errors.append(f"{rid}: SHA do texto resultante diverge")
            if x.get("prior_device_text_sha256") is not None: errors.append(f"{rid}: JSONL posterior contém SHA anterior indevido")
            source_name=x.get("source_file") or {13827:"lei_13827_2019.visible.txt",15125:"lei_15125_2025.visible.txt",15383:"lei_15383_2026.visible.txt",15411:"lei_15411_2026.visible.txt",15412:"lei_15412_2026.visible.txt",15438:"lei_15438_2026.visible.txt",15455:"lei_15455_2026.visible.txt"}.get(x.get("amending_law_number"),"")
            source=a.amending_sources/source_name
            check_offsets(source,x.get("source_line_number",x.get("line_number")),x.get("source_char_start",x.get("start_offset")),x.get("source_char_end",x.get("end_offset")),x.get("source_line"),rid+" posterior",errors)
            counts["post_verified"]+=1
        status=q.get("prior_text_status")
        if status=="device_absent_before_event":
            counts["prior_not_applicable"]+=1
            if typ!="addition" or saved is not None or h.get("prior_device_text_sha256") is not None:
                errors.append(f"{rid}: ausência histórica de inclusão inconsistente")
        elif status=="prior_snapshot_extracted":
            t=q.get("prior_device_text"); src=q.get("prior_source") or {}
            if not isinstance(t,str) or not t: errors.append(f"{rid}: texto anterior ausente")
            else:
                actual=sha(t)
                for label,value in (("manifesto",q.get("prior_device_text_sha256")),("proveniência",src.get("extracted_text_sha256")),("arquivo persistido",saved.get("prior_device_text_sha256")),("registro principal",h.get("prior_device_text_sha256"))):
                    if value!=actual: errors.append(f"{rid}: SHA anterior diverge ({label})")
                if saved is None or saved.get("prior_device_text")!=t or saved.get("prior_source")!=src: errors.append(f"{rid}: snapshot/proveniência persistidos divergem")
                source_path=(a.amending_sources if src.get("source_file","").endswith(".visible.txt") else a.versions_sources)/src.get("source_file","")
                check_offsets(source_path,src.get("source_line_number"),src.get("source_char_start"),src.get("source_char_end"),src.get("source_line"),rid+" anterior",errors)
                counts["prior_verified"]+=1
        else:
            errors.append(f"{rid}: estado histórico pendente ou inválido ({status})")
        if saved is not None and any(saved.get(k) is not False for k in PERMISSIONS): errors.append(f"{rid}: permissões do snapshot não estão bloqueadas")
    if pm.get("records_failed")!=0 or pm.get("records_extracted")!=len(reg): errors.append("manifesto posterior relata falhas/contagem divergente")
    if pr.get("records_failed")!=0 or pr.get("prior_snapshots_pending")!=0 or pr.get("records_total")!=len(reg): errors.append("manifesto histórico relata falhas/pendências/contagem divergente")
    if pm.get("all_permissions_false") is not True or pr.get("all_permissions_false") is not True: errors.append("manifestos não confirmam permissões bloqueadas")
    return errors,counts

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--registry",type=Path,default=Path("data/lei_11340_device_events.jsonl"))
    p.add_argument("--prior-registry",type=Path,default=Path("data/lei_11340_prior_device_snapshots.jsonl"))
    p.add_argument("--post-manifest",type=Path,default=Path("reports/lei-11340-devices/device-extraction-manifest.json"))
    p.add_argument("--post-texts",type=Path,default=Path("reports/lei-11340-devices/device-extracted-texts.jsonl"))
    p.add_argument("--prior-manifest",type=Path,default=Path("reports/lei-11340-devices/prior-device-snapshots.json"))
    p.add_argument("--amending-sources",type=Path,default=Path("reports/lei-11340-amending-sources"))
    p.add_argument("--versions-sources",type=Path,default=Path("reports/lei-11340"))
    p.add_argument("--output",type=Path,default=Path("reports/lei-11340-devices/cross-validation.json"))
    a=p.parse_args()
    try: errors,counts=validate(a)
    except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:
        print(f"ERRO: {type(exc).__name__}: {exc}",file=sys.stderr); return 2
    result={**counts,"validation_status":"failed" if errors else "passed","all_permissions_false":True,"errors":errors}
    a.output.parent.mkdir(parents=True,exist_ok=True); a.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:result[k] for k in ("validation_status","records","post_verified","prior_verified","prior_not_applicable","repeal_markers_verified")},ensure_ascii=False))
    for error in errors: print("ERRO: "+error,file=sys.stderr)
    return 1 if errors else 0

if __name__=="__main__": raise SystemExit(main())
