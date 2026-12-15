"""Download a bounded OpenAlex Portuguese/Brazil-affiliated research metadata index.

Only OpenAlex's CC0 metadata is retained. No abstracts, PDFs, article body text,
or full-text copies are fetched. A location license is a discovery clue, not
permission for HARUNEXA to ingest that article's text.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


BASE_URL = "https://api.openalex.org/works"
FILTER = "language:pt,type:article,is_oa:true,authorships.countries:br"
SELECT = ",".join([
    "id", "doi", "display_name", "publication_year", "publication_date",
    "language", "type", "cited_by_count", "primary_location", "locations",
    "authorships", "topics",
])


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def location_record(location: dict | None) -> dict | None:
    if not isinstance(location, dict):
        return None
    source = location.get("source") or {}
    return {
        "landing_page_url": location.get("landing_page_url"),
        "pdf_url": location.get("pdf_url"),
        "license": location.get("license"),
        "is_oa": location.get("is_oa"),
        "version": location.get("version"),
        "source": {
            "id": source.get("id"),
            "display_name": source.get("display_name"),
            "type": source.get("type"),
            "issn_l": source.get("issn_l"),
        } if source else None,
    }


def normalize_work(work: dict) -> dict:
    authors = []
    for authorship in work.get("authorships") or []:
        author = authorship.get("author") or {}
        institutions = []
        for institution in authorship.get("institutions") or []:
            institutions.append({
                "id": institution.get("id"),
                "display_name": institution.get("display_name"),
                "ror": institution.get("ror"),
                "country_code": institution.get("country_code"),
            })
        authors.append({
            "author_id": author.get("id"),
            "author_name": author.get("display_name"),
            "institutions": institutions,
        })
    topics = []
    for topic in work.get("topics") or []:
        topics.append({
            "id": topic.get("id"),
            "display_name": topic.get("display_name"),
            "subfield": (topic.get("subfield") or {}).get("display_name"),
            "field": (topic.get("field") or {}).get("display_name"),
            "domain": (topic.get("domain") or {}).get("display_name"),
        })
    return {
        "openalex_id": work.get("id"),
        "doi": work.get("doi"),
        "title": work.get("display_name"),
        "publication_year": work.get("publication_year"),
        "publication_date": work.get("publication_date"),
        "language": work.get("language"),
        "work_type": work.get("type"),
        "cited_by_count": work.get("cited_by_count"),
        "primary_location": location_record(work.get("primary_location")),
        "locations": [
            item for item in (location_record(row) for row in (work.get("locations") or []))
            if item is not None
        ],
        "authors": authors,
        "topics": topics,
        "metadata_license": "CC0-1.0",
        "text_reuse_status": "NOT_AUTHORIZED_BY_THIS_RECORD",
        "required_next_step": "Verify the exact article version and license at its primary source before downloading or using any full text.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()
    if not 1 <= args.limit <= 100:
        parser.error("--limit must be between 1 and 100")

    params = {
        "filter": FILTER,
        "sort": "cited_by_count:desc",
        "per_page": args.limit,
        "select": SELECT,
    }
    url = BASE_URL + "?" + urlencode(params)
    request = Request(url, headers={
        "Accept": "application/json",
        "User-Agent": "HARUNEXA-research-catalog/1.0 (metadata-only; contact: repository maintainers)",
    })
    try:
        with urlopen(request, timeout=args.timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise SystemExit(f"OpenAlex metadata download failed: {type(exc).__name__}: {exc}") from exc

    results = payload.get("results")
    if not isinstance(results, list) or not results:
        raise SystemExit("OpenAlex returned no work records; no index was written.")

    normalized = []
    for work in results:
        # Preserve the stated search filter, but fail closed if API data is inconsistent.
        if work.get("language") != "pt":
            continue
        if not isinstance(work.get("display_name"), str) or not work["display_name"].strip():
            continue
        normalized.append(normalize_work(work))
    if not normalized:
        raise SystemExit("OpenAlex results contained no valid Portuguese work metadata.")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = args.output_dir / "openalex_pt_brazil_research_metadata.jsonl"
    with jsonl_path.open("w", encoding="utf-8", newline="\n") as stream:
        for item in normalized:
            stream.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n")

    manifest = {
        "catalog": "HARUNEXA OpenAlex Portuguese research metadata index",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "api": BASE_URL,
        "query": params,
        "returned_records": len(normalized),
        "api_total_matching_records": (payload.get("meta") or {}).get("count"),
        "api_cost_usd_reported": (payload.get("meta") or {}).get("cost_usd"),
        "metadata_license": "CC0-1.0, as documented by OpenAlex",
        "metadata_file": jsonl_path.name,
        "metadata_sha256": sha256_file(jsonl_path),
        "scope": "Discovery/catalog metadata only; abstracts and article body/full text intentionally excluded.",
        "rights_policy": [
            "OpenAlex's CC0 applies to the OpenAlex metadata record.",
            "PDFs and article full text retain their original copyright; OpenAlex grants no additional rights to that content.",
            "Each location's license is a lead for manual source verification, not an HARUNEXA training approval.",
            "No record from this catalog enters RAG, embeddings, tokenizer fitting, pretraining, or SFT automatically.",
            "Do not infer Brazilian Portuguese from language=pt; this index is Portuguese-language works with at least one Brazilian-affiliated authorship.",
        ],
    }
    manifest_path = args.output_dir / "openalex_pt_brazil_research_metadata_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
