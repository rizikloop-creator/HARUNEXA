# Versioned C1 review evidence exporter; triggered by source review workflow.
"""Export only short contexts around C1 control characters for human source review."""
from __future__ import annotations
import argparse, csv, hashlib, json, unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

C1_CODES={0x0092,0x0093,0x0094,0x0096,0x0097}
SPLITS=("train","validation","test")
EXPECTED_DATASET_SHA256="482c259095423f4baa9e916116ea5a6e41bfe318fa4b35ea6bd7b13ace2061e0"
FIELDS=["split","document_id","work_title","source_label","source_urls","char_offset","utf8_byte_offset","codepoint","unicode_name","context_before","character","context_after","excerpt"]

def sha256_file(path: Path) -> str:
    digest=hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""): digest.update(chunk)
    return digest.hexdigest()

def collect_occurrences(paths: dict[str,Path], context_chars: int=72) -> list[dict[str,Any]]:
    if not 10 <= context_chars <= 500: raise ValueError("context_chars must be between 10 and 500")
    occurrences=[]; seen_ids=set()
    for split in SPLITS:
        path=paths[split]
        if not path.is_file(): raise FileNotFoundError(f"missing {split} split: {path}")
        with path.open("r",encoding="utf-8") as stream:
            for line_no,raw in enumerate(stream,start=1):
                if not raw.strip(): continue
                row=json.loads(raw)
                if not isinstance(row,dict) or not isinstance(row.get("text"),str):
                    raise ValueError(f"{path}:{line_no}: expected object with text")
                text=row["text"]; doc_id=str(row.get("document_id","")).strip()
                if not doc_id: raise ValueError(f"{path}:{line_no}: missing document_id")
                if doc_id in seen_ids: raise ValueError(f"duplicate document_id across splits: {doc_id}")
                seen_ids.add(doc_id)
                for pos,char in enumerate(text):
                    if ord(char) not in C1_CODES: continue
                    start=max(0,pos-context_chars); end=min(len(text),pos+context_chars+1)
                    before=text[start:pos]; after=text[pos+1:end]
                    occurrences.append({
                        "split":split,"document_id":doc_id,"work_title":row.get("work_title",""),
                        "source_label":row.get("source_label",""),
                        "source_urls":json.dumps(row.get("source_urls",[]),ensure_ascii=False),
                        "char_offset":pos,"utf8_byte_offset":len(text[:pos].encode("utf-8")),
                        "codepoint":f"U+{ord(char):04X}","unicode_name":unicodedata.name(char,"UNNAMED"),
                        "context_before":before,"character":char,"context_after":after,"excerpt":before+char+after,
                    })
    occurrences.sort(key=lambda r:(r["split"],r["document_id"],r["char_offset"]))
    return occurrences

def write_evidence(paths: dict[str,Path], output_csv: Path, summary_json: Path, manifest_path: Path,
                   expected_docs: int=64, expected_occurrences: int=104) -> dict[str,Any]:
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    dataset_sha=manifest.get("dataset_file_sha256")
    if dataset_sha != EXPECTED_DATASET_SHA256:
        raise ValueError(f"unexpected pinned dataset SHA-256: {dataset_sha}")
    rows=collect_occurrences(paths)
    docs={r["document_id"] for r in rows}
    counts=Counter(r["codepoint"] for r in rows)
    split_docs=Counter(r["split"] for r in rows)
    if len(docs)!=expected_docs: raise ValueError(f"expected {expected_docs} affected documents, found {len(docs)}")
    if len(rows)!=expected_occurrences: raise ValueError(f"expected {expected_occurrences} occurrences, found {len(rows)}")
    output_csv.parent.mkdir(parents=True,exist_ok=True)
    with output_csv.open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=FIELDS); writer.writeheader(); writer.writerows(rows)
    summary={
        "project":"HARUNEXA","artifact":"c1-source-review-evidence-v1",
        "dataset":manifest.get("dataset"),"dataset_file_sha256":dataset_sha,
        "occurrence_rows":len(rows),"affected_documents":len(docs),
        "occurrences_by_codepoint":dict(sorted(counts.items())),
        "affected_documents_by_split":dict(sorted(split_docs.items())),
        "split_file_sha256":{name:sha256_file(paths[name]) for name in SPLITS},
        "contexts_per_occurrence":"at most 72 Unicode characters before and after; no complete document text exported",
        "full_corpus_exported":False,"corpus_modified":False,"checkpoints_modified":False,
        "training_run_started":False,
        "decision":"human_visual_source_comparison_required_no_automatic_replacement",
    }
    summary_json.parent.mkdir(parents=True,exist_ok=True)
    summary_json.write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return summary

def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train",type=Path,required=True); parser.add_argument("--validation",type=Path,required=True)
    parser.add_argument("--test",type=Path,required=True); parser.add_argument("--manifest",type=Path,required=True)
    parser.add_argument("--output-csv",type=Path,required=True); parser.add_argument("--summary-json",type=Path,required=True)
    args=parser.parse_args()
    paths={"train":args.train,"validation":args.validation,"test":args.test}
    try: result=write_evidence(paths,args.output_csv,args.summary_json,args.manifest)
    except (OSError,ValueError,json.JSONDecodeError) as exc: parser.error(str(exc))
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__": main()
