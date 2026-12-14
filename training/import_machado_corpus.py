"""Download and audit the MachadoGPT corpus with source-level Wikisource mapping.

The dataset publisher declares CC0-1.0 and identifies the underlying texts as
public-domain works by Machado de Assis. The importer verifies the dataset hash,
pins the upstream Wikisource page catalog, preserves exact source URLs, and
keeps all rights decisions pending independent human review.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

DATASET_ID = "ronenfilho/machado-de-assis-corpus"
DATASET_CARD = f"https://huggingface.co/datasets/{DATASET_ID}"
DATASET_FILE = f"{DATASET_CARD}/resolve/main/machado_corpus.jsonl"
EXPECTED_SHA256 = "482c259095423f4baa9e916116ea5a6e41bfe318fa4b35ea6bd7b13ace2061e0"
WIKISOURCE_CATALOG_COMMIT = "0a4370937b390eb9952c8fbd31b0105df1205c4e"
WIKISOURCE_CATALOG_URL = (
    "https://raw.githubusercontent.com/ronenfilho/MachadoGPT/"
    + WIKISOURCE_CATALOG_COMMIT
    + "/corpus/wikisource_pages.json"
)
ALLOWED_HOSTS = {"www.gutenberg.org", "gutenberg.org", "pt.wikisource.org"}
SPLITS = ("train", "validation", "test")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalized_key(value: str) -> str:
    value = urllib.parse.unquote(value).strip().casefold()
    value = value.split("#", 1)[0].split("?", 1)[0]
    value = value.split("/", 1)[0]
    return " ".join(re.sub(r"[^\w]+", " ", value, flags=re.UNICODE).split())


def split_for_work(work_key: str) -> str:
    bucket = int(hashlib.sha256(work_key.encode("utf-8")).hexdigest()[:8], 16) % 100
    return "test" if bucket < 10 else "validation" if bucket < 20 else "train"


def fetch_bytes(url: str, user_agent: str) -> tuple[bytes, str]:
    request = urllib.request.Request(url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(request, timeout=90) as response:
        return response.read(), response.geturl()


def download_dataset(destination: Path) -> dict:
    payload, final_url = fetch_bytes(DATASET_FILE, "HARUNEXA-corpus-audit/1.0")
    host = urllib.parse.urlparse(final_url).hostname or ""
    if not (host == "huggingface.co" or host.endswith(".huggingface.co") or host.endswith(".xethub.hf.co") or host.endswith(".cdn.hf.co")):
        raise ValueError(f"unexpected dataset download host: {host}")
    destination.write_bytes(payload)
    digest = sha256_file(destination)
    if digest != EXPECTED_SHA256:
        raise ValueError(f"dataset SHA-256 mismatch: expected {EXPECTED_SHA256}, got {digest}")
    return {"bytes": len(payload), "sha256": digest, "download_url": DATASET_FILE, "final_host": host}


def load_wikisource_catalog(destination: Path) -> tuple[dict, dict]:
    payload, final_url = fetch_bytes(WIKISOURCE_CATALOG_URL, "HARUNEXA-source-audit/1.0")
    host = urllib.parse.urlparse(final_url).hostname or ""
    if host != "raw.githubusercontent.com":
        raise ValueError(f"unexpected Wikisource catalog host: {host}")
    destination.write_bytes(payload)
    catalog = json.loads(payload.decode("utf-8"))
    if not isinstance(catalog.get("direct_titles"), list) or not isinstance(catalog.get("transclusions"), dict):
        raise ValueError("pinned Wikisource catalog has an unexpected schema")
    direct = set(catalog["direct_titles"])
    transclusions = catalog["transclusions"]
    excluded = set(catalog.get("excluded_translations", []))
    return {"direct": direct, "transclusions": transclusions, "excluded": excluded}, {
        "url": WIKISOURCE_CATALOG_URL,
        "commit": WIKISOURCE_CATALOG_COMMIT,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "bytes": len(payload),
        "direct_title_count": len(direct),
        "transclusion_work_count": len(transclusions),
        "excluded_translation_count": len(excluded),
    }


def wiki_page_url(title: str) -> str:
    encoded = urllib.parse.quote(title.replace(" ", "_"), safe="/:()'!,.-_")
    return "https://pt.wikisource.org/wiki/" + encoded


def wikisource_sources(title: str, catalog: dict) -> tuple[list[str], str] | None:
    if title in catalog["excluded"]:
        return None
    if title in catalog["direct"]:
        urls = [wiki_page_url(title)]
    elif title in catalog["transclusions"]:
        info = catalog["transclusions"][title]
        index = info.get("index")
        pages = info.get("pages")
        if not isinstance(index, str) or not isinstance(pages, list) or not pages:
            return None
        urls = [wiki_page_url(f"Página:{index}/{page}") for page in pages]
    else:
        return None
    # Chapter/subpage records are grouped under the same parent work.
    work_key = "work:" + normalized_key(title)
    return urls, work_key


def prepare(source: Path, output: Path, catalog: dict, catalog_meta: dict) -> dict:
    accepted = {name: [] for name in SPLITS}
    rejects = Counter()
    seen_text = set()
    work_splits: dict[str, str] = {}
    source_counts = Counter()
    total_chars = 0
    total_words = 0

    with source.open("r", encoding="utf-8") as stream:
        for line_no, raw in enumerate(stream, start=1):
            try:
                row = json.loads(raw)
            except json.JSONDecodeError:
                rejects["invalid_json"] += 1
                continue
            if not isinstance(row, dict):
                rejects["not_object"] += 1
                continue
            title = row.get("titulo")
            source_label = row.get("fonte")
            text = row.get("texto")
            if not all(isinstance(v, str) and v.strip() for v in (title, source_label, text)):
                rejects["missing_title_source_or_text"] += 1
                continue

            if "Project Gutenberg" in source_label:
                url = row.get("url")
                if not isinstance(url, str) or not url.strip():
                    rejects["gutenberg_missing_source_url"] += 1
                    continue
                parsed = urllib.parse.urlparse(url)
                if parsed.scheme != "https" or parsed.hostname not in {"www.gutenberg.org", "gutenberg.org"}:
                    rejects["gutenberg_invalid_source_url"] += 1
                    continue
                source_kind = "Project Gutenberg"
                source_urls = [url]
                work_key = "work:" + normalized_key(title)
            elif "Wikisource" in source_label:
                mapped = wikisource_sources(title, catalog)
                if mapped is None:
                    rejects["wikisource_title_not_mapped_or_excluded"] += 1
                    continue
                source_urls, work_key = mapped
                if not source_urls or any(
                    urllib.parse.urlparse(url).scheme != "https"
                    or urllib.parse.urlparse(url).hostname != "pt.wikisource.org"
                    for url in source_urls
                ):
                    rejects["wikisource_invalid_mapped_url"] += 1
                    continue
                source_kind = "Wikisource"
            else:
                rejects["unknown_source_label"] += 1
                continue

            clean_text = "\n".join(
                line.rstrip()
                for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
            ).strip()
            if len(clean_text) < 200:
                rejects["text_too_short"] += 1
                continue
            normalized = " ".join(clean_text.split()).casefold()
            digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
            if digest in seen_text:
                rejects["duplicate_text"] += 1
                continue
            seen_text.add(digest)

            split = split_for_work(work_key)
            prior = work_splits.setdefault(work_key, split)
            if prior != split:
                raise ValueError(f"work split collision for {work_key}")
            source_url = source_urls[0]
            accepted[split].append({
                "text": clean_text,
                "source": source_url,
                "source_urls": source_urls,
                "source_label": source_label,
                "work_title": title,
                "document_id": hashlib.sha256((source_url + "\n" + title).encode("utf-8")).hexdigest(),
                "license": "CC0-1.0 (declared by dataset publisher; underlying work identified as public domain)",
                "license_evidence_url": DATASET_CARD,
                "language": "pt",
                "split": split,
            })
            source_counts[source_kind] += 1
            total_chars += len(clean_text)
            total_words += len(clean_text.split())

    if any(not accepted[name] for name in SPLITS):
        raise ValueError("work-level split produced an empty split; do not train")

    output.mkdir(parents=True, exist_ok=True)
    for split, rows in accepted.items():
        rows.sort(key=lambda item: item["document_id"])
        (output / f"{split}.jsonl").write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )

    manifest = {
        "dataset": DATASET_ID,
        "dataset_card": DATASET_CARD,
        "dataset_file": DATASET_FILE,
        "dataset_file_sha256": EXPECTED_SHA256,
        "publisher_declared_license": "CC0-1.0",
        "underlying_work_claim": "public-domain works by Machado de Assis, according to the publisher",
        "rights_decision": "PENDING_INDEPENDENT_HUMAN_REVIEW",
        "training_note": "Experimental pilot only. This manifest does not constitute legal advice or approval for commercial use or checkpoint distribution.",
        "counts": {
            "accepted_documents": sum(len(rows) for rows in accepted.values()),
            "rejected_documents": sum(rejects.values()),
            "rejection_reasons": dict(sorted(rejects.items())),
            "source_counts": dict(sorted(source_counts.items())),
            "unique_work_groups": len(work_splits),
            "characters": total_chars,
            "words": total_words,
        },
        "splits": {name: len(rows) for name, rows in accepted.items()},
        "split_policy": "deterministic by normalized work title across Gutenberg and Wikisource; a work cannot cross train/validation/test",
        "wikisource_catalog": catalog_meta,
        "provenance_fields": ["work_title", "source", "source_urls", "source_label", "document_id", "license", "license_evidence_url"],
        "source_hosts_allowed": sorted(ALLOWED_HOSTS),
        "manifest_warning": "Dataset card CC0 is a publisher declaration. This audit validates mapped source URLs and file hashes, not the legal correctness of the publisher's rights claims.",
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    raw_path = args.output / "source-machado-corpus.jsonl"
    catalog_path = args.output / "wikisource-pages.json"
    try:
        download = download_dataset(raw_path)
        catalog, catalog_meta = load_wikisource_catalog(catalog_path)
        manifest = prepare(raw_path, args.output, catalog, catalog_meta)
        manifest["download_verification"] = download
        (args.output / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
    except (OSError, ValueError, urllib.error.URLError) as exc:
        parser.error(f"Machado corpus import failed: {exc}")


if __name__ == "__main__":
    main()
