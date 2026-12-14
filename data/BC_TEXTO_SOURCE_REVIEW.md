# BC-TEXTO (UEL): source and rights review

**Review date:** 2026-12-13  
**Purpose:** decide whether BC-TEXTO is a candidate for a small, rights-reviewed HARUNEXA corpus.  
**Decision:** metadata and targeted rights review only. No BC-TEXTO work is approved for training, embeddings, or RAG by this review.

## 1. What the source itself says

The Universidade Estadual de Londrina (UEL) describes Biblioteca Comum as an extension project that selects educational resources which are in the public domain or under Creative Commons licences. Its institutional page says the team checks whether a work is public domain or whether its licence permits redistribution.

The BC-TEXTO 2.6.5 catalogue page states that it selected **9,191 classic and scientific books under open licences**. The catalogue's visible columns are tags, author, title, and filename. The visible record table does not expose a per-record licence field.

These institutional statements make BC-TEXTO a reasonable candidate for further examination. They do **not** identify the precise licence, edition, translation status, or model-training permission for each file.

Official references:
- https://projetos.uel.br/bibliotecacomum/
- https://projetos.uel.br/bibliotecacomum/bc-texto/
- https://projetos.uel.br/bibliotecacomum/bc-texto/sobre/sobre.html

## 2. Local catalogue snapshot and sampled audit

The local catalogue snapshot used for this review contains **9,177 records**. The current official page displays 9,191 records. Treat these as different snapshots; do not silently rewrite one count to match the other.

The local audit artifact harunexa-bc-texto-audit-run16.zip reports:
- Snapshot records: 9,177.
- Generated at: 2026-12-13T23:43:21Z.
- Sampling: 50 records, spread across the catalogue.
- 35 PDFs were downloaded and text-scanned.
- 13 attempts returned HTTP 404.
- 2 PDFs exceeded the configured 20 MB limit and were skipped.
- Evidence classifications: 18 text_only, 4 url_only, 13 unavailable_or_invalid, and 15 none.
- Every one of the 50 entries remained manual_review_required.
- training_allowed and embedding_allowed were False for all 50 entries.

The scanner found a mixture of licence-related text, including CC BY, CC BY-NC-ND, CC BY-NC-SA, CC0, and public-domain claims. These are detection signals only. A text match may be quoted, may refer to a different work, or may not describe the complete edition. A detected URL is not, by itself, proof that the linked licence applies to the exact file.

The sample is useful for identifying evidence that needs human review. It is not statistically or legally sufficient to approve the whole collection, and it does not show that unscanned records are approved or rejected.

## 3. HARUNEXA ingestion decision

Keep BC-TEXTO in the candidate-source list, but do not ingest its files into:
- model pre-training;
- embedding training;
- the RAG knowledge base;
- evaluation or benchmark sets.

A document can be considered only after a reviewer verifies, for that exact file:
1. work title, author, edition, publisher, and publication details;
2. whether it is a translation, and the translator and translation-rights evidence;
3. the exact licence or public-domain basis and a stable evidence URL;
4. that the applicable terms cover the intended reuse, including the specific training use;
5. any attribution, share-alike, non-commercial, no-derivatives, or other conditions that may affect the intended use.

Do not infer training permission merely from the source being downloadable, from the collection-level phrase “licenças abertas,” or from an automated CC/CC0/public-domain text match.

The current scripts/validate_rights_registry.py intentionally has a conservative allowlist (CC0-1.0 and Public-Domain) and also requires explicit training permission, verified work and translation rights, evidence URLs, and a human reviewer. Do not broaden that allowlist merely to increase the number of importable books. Any future licence expansion needs a documented compatibility decision and tests.

## 4. Safe next step

Continue with targeted, per-document evidence collection. Keep the 57 GB archive out of the workflow; use the catalogue and individually selected PDF URLs, with size and request limits. Populate data/rights_registry.template.tsv only after review of primary evidence. Until a row passes the registry validator, it is not an approved training or embedding source.

**Current result:** BC-TEXTO is a promising source to investigate, but the audited sample contains zero approved records. No BC-TEXTO content has been added to the training corpus or RAG index.


## 5. Existing document inventory converted to a per-file review queue — 14/12/2026

A separate export, `bc_texto_author_inventory_snapshot.csv`, contains 188 author groups and 585 distinct PDF filenames. The declared group counts sum to 585. Nine groups have a mismatch between the number of title candidates and filenames; in the other 179 groups the counts match, but the one-to-one association by order has not been independently verified. The queue therefore leaves `work_title` blank, records an `author_group_id`, and preserves candidate titles in a separate group index. It does not silently assign titles to files.

Another separate export, `bc_texto_20_file_download_attempts_snapshot.csv`, records 20 attempts, all with HTTP 404 at the tested route `/bc-texto/obras/{filename}`. All 20 filenames are present in the inventory. This proves failure of that attempted route, not permanent unavailability at the source; the other 565 files were not tested in this 20-file snapshot.

Do not merge these 20 attempts with the 50-record sample described in section 2. They are distinct audit snapshots, and no record-level manifest was supplied to reconcile them.

The preserved inputs are stored separately in `data/bc_texto_author_inventory_snapshot.csv` and `data/bc_texto_20_file_download_attempts_snapshot.csv`; `scripts/build_bc_texto_review_queue.py` generates one TSV row per file, a separate group-title index, and a summary report. The general GitHub Actions test workflow produces the queue as artifact `harunexa-bc-texto-document-review-queue`.

All 585 files remain pending individual review; per-file licences are not verified; `training_allowed=false`, `embedding_allowed=false`, and `rag_allowed=false`. The queue does not download PDFs, extract text, create embeddings, populate RAG, or authorize training.
