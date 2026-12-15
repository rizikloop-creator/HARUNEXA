"""Build a compact Portuguese science-and-knowledge graph from Wikidata CC0 data.

Only structured Wikidata entity labels, descriptions, aliases and claims are kept.
No Wikipedia article text, abstracts or copyrighted prose pages are downloaded.
The query-term -> QID match is exact-label only; unresolved terms are reported.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API = "https://www.wikidata.org/w/api.php"
TERMS = [
    "Brasil", "língua portuguesa", "matemática", "física", "química",
    "biologia", "astronomia", "medicina", "ciência da computação",
    "geografia", "história", "filosofia", "economia", "climatologia",
    "ecologia", "estatística", "álgebra", "geometria", "mecânica quântica",
    "inteligência artificial", "educação", "saúde pública",
    "energia renovável", "sistema solar", "evolução", "internet",
    "literatura brasileira", "método científico", "biodiversidade",
    "mudança climática",
]


def normalize(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.casefold())
    return "".join(ch for ch in text if not unicodedata.combining(ch)).strip()


def request_json(params: dict, timeout: int, max_retries: int = 6) -> dict:
    request_params = {"maxlag": 5, "formatversion": 2, **params}
    url = API + "?" + urlencode(request_params)
    req = Request(url, headers={
        "Accept": "application/json",
        "Api-User-Agent": "HARUNEXA-structured-knowledge-catalog/1.0 (https://github.com/rizikloop-creator/HARUNEXA; research catalog)",
        "User-Agent": "HARUNEXA-structured-knowledge-catalog/1.0 (https://github.com/rizikloop-creator/HARUNEXA; research catalog)",
    })
    last_error = None
    for attempt in range(max_retries + 1):
        try:
            with urlopen(req, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            last_error = exc
            if exc.code not in {429, 500, 502, 503, 504} or attempt >= max_retries:
                raise
            retry_header = exc.headers.get("Retry-After", "0")
            try:
                retry_after = max(0.0, float(retry_header))
            except (TypeError, ValueError):
                retry_after = 0.0
            backoff = min(60.0, 2.0 ** attempt)
            time.sleep(max(retry_after, backoff))
        except (URLError, TimeoutError) as exc:
            last_error = exc
            if attempt >= max_retries:
                raise
            time.sleep(min(60.0, 2.0 ** attempt))
    raise RuntimeError(f"Wikidata request failed after retries: {last_error}")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--max-entities", type=int, default=30)
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--delay-seconds", type=float, default=0.15)
    args = parser.parse_args()
    if not 1 <= args.max_entities <= 50 or args.timeout < 5 or args.delay_seconds < 0.1:
        parser.error("max-entities must be 1..50, timeout >=5 and delay-seconds >=0.1")

    matches, unresolved = [], []
    seen = set()
    for term in TERMS:
        payload = request_json({
            "action": "wbsearchentities",
            "search": term,
            "language": "pt",
            "uselang": "pt",
            "limit": 5,
            "format": "json",
            "maxlag": 5,
        }, args.timeout)
        results = payload.get("search") or []
        exact = [
            row for row in results
            if isinstance(row.get("label"), str) and normalize(row["label"]) == normalize(term)
            and re.fullmatch(r"Q[1-9][0-9]*", str(row.get("id", "")))
        ]
        if not exact:
            unresolved.append({"query": term, "top_candidates": [
                {"id": row.get("id"), "label": row.get("label"), "description": row.get("description")}
                for row in results[:3]
            ]})
        else:
            for row in exact[:1]:
                qid = row["id"]
                if qid not in seen and len(matches) < args.max_entities:
                    seen.add(qid)
                    matches.append({"query": term, "qid": qid})
        time.sleep(args.delay_seconds)
        if len(matches) >= args.max_entities:
            break

    if not matches:
        raise SystemExit("No exact-label Wikidata entities found; no catalog written.")

    entities = {}
    # Wikidata Action API accepts multiple IDs; keep batches conservative.
    for offset in range(0, len(matches), 20):
        ids = "|".join(row["qid"] for row in matches[offset:offset + 20])
        payload = request_json({
            "action": "wbgetentities",
            "ids": ids,
            "props": "labels|descriptions|aliases|claims",
            "languages": "pt|en",
            "format": "json",
        }, args.timeout)
        entities.update(payload.get("entities") or {})
        time.sleep(args.delay_seconds)

    records = []
    for match in matches:
        entity = entities.get(match["qid"], {})
        if entity.get("missing") is not None:
            unresolved.append({"query": match["query"], "qid": match["qid"], "reason": "entity_missing"})
            continue
        records.append({
            "query_term": match["query"],
            "wikidata_id": match["qid"],
            "entity_uri": f"https://www.wikidata.org/entity/{match['qid']}",
            "labels": entity.get("labels", {}),
            "descriptions": entity.get("descriptions", {}),
            "aliases": entity.get("aliases", {}),
            # Keep claim objects intact, including qualifiers and references.
            "claims": entity.get("claims", {}),
            "license": "CC0-1.0",
            "source": "Wikidata structured data",
            "review_status": "STRUCTURED_DATA_CATALOG_ONLY",
            "text_generation_permission": False,
        })

    if not records:
        raise SystemExit("Wikidata lookup returned no entity records; no catalog written.")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = args.output_dir / "wikidata_pt_core_knowledge_graph.jsonl"
    with jsonl_path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in records:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    unresolved_path = args.output_dir / "wikidata_unresolved_terms.json"
    unresolved_path.write_text(json.dumps(unresolved, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    manifest = {
        "catalog": "HARUNEXA Portuguese core knowledge graph (Wikidata structured data)",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "api": API,
        "requested_terms": TERMS,
        "matched_entities": len(records),
        "unresolved_terms": len(unresolved),
        "entities": [{"query": row["query_term"], "qid": row["wikidata_id"]} for row in records],
        "license": "CC0-1.0, Wikidata structured data",
        "data_sha256": sha256_file(jsonl_path),
        "unresolved_sha256": sha256_file(unresolved_path),
        "scope": "Entity labels/descriptions/aliases and structured statements with qualifiers and references; no Wikipedia/Wikisource prose, abstracts, PDFs or full-text books.",
        "policy": [
            "Wikidata structured data is CC0; do not apply that license to prose text from other Wikimedia namespaces.",
            "Preserve entity IDs, statement rank, qualifiers and references for provenance.",
            "Review claims and references before relying on them; CC0 does not mean every statement is factually correct.",
            "Catalog entries are not automatically training data or approved factual answers.",
            "No RAG, embeddings, tokenizer fitting, pretraining or SFT ingestion is activated by this script.",
        ],
    }
    manifest_path = args.output_dir / "wikidata_pt_core_knowledge_graph_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
