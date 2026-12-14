"""Read-only audit of the pretraining corpus and checkpoint sensitivity."""
from __future__ import annotations
import argparse, hashlib, json, math, re, time, platform
from collections import Counter
from pathlib import Path
import torch
import torch.nn.functional as F
from training.import_machado_corpus import normalized_key
from training.model import HarunexaGPT, ModelConfig
from training.tokenizer import load_tokenizer

EXPECTED_SHA = "3aace016a29f7e2a257707a99f6dc49ef18171c0a3924b0b01b196e11f938b35"
MARKERS = ("elle","elles","dous","cousa","cousas","pharmacia","annos","anno","cavalleiro","cavalleiros","ahi","commigo","comvosco","descripção","descripto","acção","affeiçoado","affecto","officio","optimismo","orthographia","theatro","creança","creanças","flôr","n'elle","d'aquelle","d'aquella","d'aqui","ellas","sahir","sahiria")
WORD_RE = re.compile(r"[^\W_]+(?:['’][^\W_]+)?", re.UNICODE)

def sha256_file(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def rows(path):
    out=[]
    with path.open(encoding="utf-8") as f:
        for n,line in enumerate(f,1):
            if not line.strip(): continue
            row=json.loads(line)
            if not isinstance(row,dict) or not isinstance(row.get("text"),str):
                raise ValueError(f"invalid corpus row {path}:{n}")
            for k in ("work_title","source","source_label","document_id","split"):
                if not isinstance(row.get(k),str) or not row[k]: raise ValueError(f"missing {k} at {path}:{n}")
            out.append(row)
    if not out: raise ValueError(f"empty split: {path}")
    return out

def words(text): return [w.casefold() for w in WORD_RE.findall(text)]

def corpus_stats(items, tok, contexts):
    src=Counter(r["source_label"] for r in items)
    lengths=[]; word_counts=[]; token_counts=[]; uniq=set()
    chars=byte_count=word_count=token_count=0
    dash=paragraphs=dialogue_docs=poem_docs=0
    marker_counts=Counter(); marker_docs=Counter(); dup=set(); duplicates=0
    for r in items:
        t=r["text"]; ws=words(t); ids=tok.encode(t,add_eos=False)
        lengths.append(len(t)); word_counts.append(len(ws)); token_counts.append(len(ids))
        chars+=len(t); byte_count+=len(t.encode("utf-8")); word_count+=len(ws); token_count+=len(ids); uniq.update(ws)
        dashes=t.count("—")+t.count("–"); dash+=dashes
        paragraphs+=sum(bool(p.strip()) for p in re.split(r"\n\s*\n",t))
        if dashes>=3: dialogue_docs+=1
        lines=[x for x in t.splitlines() if x.strip()]
        if len(lines)>=4 and sum(len(x.split())<12 for x in lines)>=3: poem_docs+=1
        h=hashlib.sha256(" ".join(t.split()).casefold().encode()).hexdigest()
        if h in dup: duplicates+=1
        dup.add(h)
        folded=t.casefold()
        for m in MARKERS:
            c=len(re.findall(r"(?<!\w)"+re.escape(m)+r"(?!\w)",folded))
            if c: marker_counts[m]+=c; marker_docs[m]+=1
    def pct(v,q): return sorted(v)[min(len(v)-1,max(0,math.ceil(q*len(v))-1))]
    return {
      "documents":len(items),"source_label_counts":dict(sorted(src.items())),
      "characters":chars,"utf8_bytes":byte_count,"whitespace_words":sum(len(r["text"].split()) for r in items),
      "lexical_words":word_count,"unique_lexical_words":len(uniq),
      "global_unique_word_ratio":round(len(uniq)/word_count,6) if word_count else None,
      "bpe_tokens_without_eos":token_count,"bytes_per_token":round(byte_count/token_count,6) if token_count else None,
      "tokens_per_word":round(token_count/word_count,6) if word_count else None,
      "document_characters":{"p50":pct(lengths,.5),"p90":pct(lengths,.9),"p95":pct(lengths,.95),"max":max(lengths)},
      "document_words":{"p50":pct(word_counts,.5),"p90":pct(word_counts,.9),"max":max(word_counts)},
      "document_bpe_tokens":{"p50":pct(token_counts,.5),"p90":pct(token_counts,.9),"p95":pct(token_counts,.95),"max":max(token_counts)},
      "documents_longer_than_context":{"context_"+str(c):sum(x>c for x in token_counts) for c in contexts},
      "documents_with_3plus_em_or_en_dashes":dialogue_docs,"poem_layout_heuristic_documents":poem_docs,
      "dash_count":dash,"paragraph_count":paragraphs,"duplicate_normalized_texts":duplicates,
      "historical_spelling_marker_counts":dict(marker_counts.most_common()),
      "historical_spelling_marker_document_counts":dict(marker_docs.most_common()),
      "heuristic_note":"Orthographic and layout markers are signals only, not a full linguistic or genre classification."
    }

def corpus_audit(root,tok,contexts):
    manifest=json.loads((root/"manifest.json").read_text(encoding="utf-8"))
    if manifest.get("rights_decision")!="PENDING_INDEPENDENT_HUMAN_REVIEW": raise ValueError("unexpected rights status")
    if manifest.get("dataset_file_sha256")!="482c259095423f4baa9e916116ea5a6e41bfe318fa4b35ea6bd7b13ace2061e0": raise ValueError("unexpected raw corpus hash")
    split={s:rows(root/(s+".jsonl")) for s in ("train","validation","test")}
    group={s:{normalized_key(r["work_title"]) for r in rs} for s,rs in split.items()}
    texts={s:{hashlib.sha256(" ".join(r["text"].split()).casefold().encode()).hexdigest() for r in rs} for s,rs in split.items()}
    leak={}
    names=list(split)
    for i,a in enumerate(names):
        for b in names[i+1:]:
            leak[a+"_vs_"+b]={"work_group_overlap":len(group[a]&group[b]),"normalized_text_overlap":len(texts[a]&texts[b])}
    if any(v["work_group_overlap"] or v["normalized_text_overlap"] for v in leak.values()): raise ValueError("cross-split leakage: "+str(leak))
    titles=Counter(r["work_title"] for r in split["train"])
    return {
      "source":{"dataset":manifest["dataset"],"dataset_card":manifest["dataset_card"],"raw_file":manifest["dataset_file"],
        "raw_sha256":manifest["dataset_file_sha256"],"publisher_declared_license":manifest["publisher_declared_license"],
        "rights_decision":manifest["rights_decision"],"underlying_work_claim":manifest["underlying_work_claim"],
        "wikisource_catalog":manifest["wikisource_catalog"],"download_verification":manifest.get("download_verification")},
      "import_manifest_counts":manifest["counts"],"split_counts":manifest["splits"],
      "work_and_exact_text_leakage_check":leak,
      "content_by_split":{s:corpus_stats(rs,tok,contexts) for s,rs in split.items()},
      "top_20_training_titles":[{"title":t,"documents":c} for t,c in titles.most_common(20)],
      "scope_warning":"This is a narrow Machado de Assis literary corpus, mostly mapped Wikisource records; it is not a broad contemporary Brazilian Portuguese, conversational, or instruction corpus.",
      "rights_warning":"The dataset card's CC0-1.0 claim is publisher-declared; this audit does not independently approve each underlying text, transcription, translation, or edition."
    }

def make_model(ck,context,device):
    base=dict(ck["model_config"]); old=int(base["block_size"])
    if context<8 or context>old: raise ValueError("requested context outside checkpoint position table")
    cfg=dict(base); cfg["block_size"]=context
    model=HarunexaGPT(ModelConfig(**cfg)).to(device)
    state=dict(ck["model_state_dict"])
    if context<old: state["position_embedding.weight"]=state["position_embedding.weight"][:context].clone()
    model.load_state_dict(state,strict=True); model.eval()
    return model

@torch.inference_mode()
def score_context(model, test_rows, tok, device):
    loss_sum=0.; target_count=0; byte_count=0; ctx=model.config.block_size
    start=time.perf_counter()
    for row in test_rows:
        text=row["text"]; byte_count+=len(text.encode("utf-8")); ids=tok.encode(text,add_eos=True)
        for i in range(0,len(ids)-1,ctx):
            part=ids[i:i+ctx+1]
            if len(part)<2: continue
            x=torch.tensor([part[:-1]],dtype=torch.long,device=device)
            y=torch.tensor(part[1:],dtype=torch.long,device=device)
            logits,_=model(x)
            loss=F.cross_entropy(logits.reshape(-1,logits.size(-1)),y.reshape(-1),reduction="sum")
            loss_sum+=float(loss.item()); target_count+=len(part)-1
    elapsed=time.perf_counter()-start; mean=loss_sum/target_count
    return {"context_tokens":ctx,"targets_scored":target_count,"mean_nats_per_token":mean,
      "bits_per_byte":loss_sum/math.log(2)/byte_count,"utf8_bytes":byte_count,
      "perplexity_same_tokenizer_diagnostic":math.exp(min(mean,20)),
      "elapsed_seconds":round(elapsed,4),"targets_per_second":round(target_count/elapsed,2) if elapsed else None,
      "policy":"same held-out documents and BPE tokenizer; all next-token targets counted once in non-overlapping chunks; first target of each chunk has one-token left context"}

def generation_stats(text):
    ws=words(text); grams=list(zip(ws,ws[1:],ws[2:],ws[3:]))
    try: text.encode("utf-8",errors="strict"); valid=True
    except UnicodeError: valid=False
    return {"characters":len(text),"words":len(ws),"unique_word_ratio":round(len(set(ws))/len(ws),5) if ws else 0.,
      "repeated_fourgram_ratio":round((len(grams)-len(set(grams)))/len(grams),5) if grams else 0.,"valid_utf8":valid}

@torch.inference_mode()
def context_generations(ck,test_rows,tok,contexts,device):
    base=int(ck["model_config"]["block_size"]); eligible=[]
    for row in test_rows:
        ids=tok.encode(row["text"],add_eos=False)
        if len(ids)>=base+32: eligible.append((row,ids))
    eligible.sort(key=lambda pair:hashlib.sha256(pair[0]["document_id"].encode()).hexdigest())
    if len(eligible)<3: raise ValueError("test split lacks three sufficiently long documents")
    out=[]
    for index,(row,ids) in enumerate(eligible[:3],1):
        prompt=ids[:min(len(ids),base+20)]
        for ctx in contexts:
            model=make_model(ck,ctx,device); torch.manual_seed(1000+index)
            gen=model.generate(torch.tensor([prompt],dtype=torch.long,device=device),max_new_tokens=96,temperature=.8,top_k=40)
            completion=tok.decode(gen[0,len(prompt):].tolist())
            out.append({"sample":index,"work_title":row["work_title"],"context_tokens":ctx,
              "prompt_prefix":tok.decode(prompt),"generated_text":completion,"surface_metrics":generation_stats(completion)})
    return {"purpose":"same held-out prefixes, weights, tokenizer and seed; only context window changes",
      "generation":{"max_new_tokens":96,"temperature":.8,"top_k":40,"seed_by_sample":"1000 + sample index"},
      "samples":out,"caution":"Surface metrics are not semantic, factuality, grammar, or instruction-following scores; human review is required."}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--checkpoint",required=True,type=Path); ap.add_argument("--data-dir",required=True,type=Path)
    ap.add_argument("--report",required=True,type=Path); ap.add_argument("--generation-report",required=True,type=Path)
    ap.add_argument("--metrics",type=Path); ap.add_argument("--contexts",nargs="+",type=int,default=[110,220]); ap.add_argument("--device",default="cpu")
    a=ap.parse_args()
    sha=sha256_file(a.checkpoint)
    if sha!=EXPECTED_SHA: ap.error("checkpoint SHA mismatch: "+sha)
    ck=torch.load(a.checkpoint,map_location=a.device,weights_only=True)
    if not isinstance(ck,dict) or not {"model_state_dict","model_config","training_args"}.issubset(ck): ap.error("checkpoint missing config/training args")
    cfg=ModelConfig(**ck["model_config"]); tok=load_tokenizer(ck.get("tokenizer",{"type":"utf8-byte"}))
    if tok is None or tok.vocab_size!=cfg.vocab_size: ap.error("checkpoint BPE tokenizer/config mismatch")
    contexts=sorted(set(a.contexts))
    if any(x<8 or x>cfg.block_size for x in contexts): ap.error("context must be 8..checkpoint block_size")
    device=torch.device(a.device); torch.set_num_threads(2)
    audit=corpus_audit(a.data_dir,tok,contexts); test=rows(a.data_dir/"test.jsonl")
    scores=[score_context(make_model(ck,c,device),test,tok,device) for c in contexts]
    generations=context_generations(ck,test,tok,contexts,device)
    curve=[]
    if a.metrics and a.metrics.is_file():
        curve=[json.loads(x) for x in a.metrics.read_text(encoding="utf-8").splitlines() if x.strip()]
    params=sum(x.numel() for x in ck["model_state_dict"].values())
    report={"audit":"harunexa-pretraining-corpus-and-checkpoint-diagnostics-v1",
      "checkpoint":{"sha256":sha,"bytes":a.checkpoint.stat().st_size,"step":ck.get("step"),
        "parameter_count":params,"config":cfg.to_dict(),"tokenizer":{"type":ck.get("tokenizer",{}).get("type"),
        "vocabulary_size":tok.vocab_size,"eos_id":ck.get("tokenizer",{}).get("eos_id")},
        "training_args":ck["training_args"],"best_validation_loss":ck.get("best_validation_loss")},
      "training_curve":{"records":len(curve),"first":curve[0] if curve else None,"last":curve[-1] if curve else None,
        "best_validation":min(curve,key=lambda x:x["validation_loss"]) if curve else None,
        "note":"Loss is next-token optimization on literary text, not conversational quality."},
      "corpus":audit,"held_out_context_comparison":scores,
      "methodology":["No new training or weight updates were performed.","Original checkpoint SHA-256 was verified before loading.",
        "The 110-token variant reuses learned weights and the first 110 positional embeddings; no parameters were optimized.",
        "Both context variants score the same held-out test documents with the same BPE tokenizer and UTF-8 byte denominator.",
        "Bits per byte is reported; token perplexity is not used to compare different tokenizers.",
        "The report excludes model weights and full raw corpus text."],
      "environment":{"python":platform.python_version(),"torch":torch.__version__,"device":str(device)},
      "limitations":["A single small model cannot causally separate data quality from capacity limits.",
        "The corpus is a narrow literary domain and does not represent modern conversational pt-BR.",
        "Automatic surface metrics require human review.","Underlying work/edition rights remain pending independent review."]}
    a.report.parent.mkdir(parents=True,exist_ok=True); a.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    a.generation_report.parent.mkdir(parents=True,exist_ok=True); a.generation_report.write_text(json.dumps(generations,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"checkpoint_sha256":sha,"step":ck.get("step"),"parameters":params,"config":cfg.to_dict(),
      "manifest_counts":audit["import_manifest_counts"],"per_split":{k:{"docs":v["documents"],"words":v["lexical_words"],
      "bytes_per_token":v["bytes_per_token"],"historical_markers":v["historical_spelling_marker_counts"]}
      for k,v in audit["content_by_split"].items()},"context_results":scores,
      "report":str(a.report),"generation_report":str(a.generation_report)},ensure_ascii=False,indent=2))

if __name__=="__main__": main()
