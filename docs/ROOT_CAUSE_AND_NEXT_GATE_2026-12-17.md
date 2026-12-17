# HARUNEXA — root cause, corpus intake and next gate
**Date:** 2026-12-17  
**State:** no new model training started; no candidate promoted.

## Decision

Do not repeat the V4, V5 or V6 SFT experiments. All three completed and failed conversational-quality evaluation. Changes to sampling alone did not solve the collapse. The next work is a data-family audit, provenance-aware corpus intake, and diagnostic instrumentation for EOS/stop behavior. Training remains blocked until a more diverse and properly family-isolated training set is approved.

## Recorded experiment results — do not rerun

| Run | Method | Result | Decision |
|---|---|---|---|
| V4, run 50141010813 | 1,000 SFT steps; exact-answer cap | 6 distinct responses / 30; mean 7 characters | Rejected |
| V5, run 50143809258 | 800 SFT steps; inverse-frequency global answer-prefix weighting | 16 distinct responses / 30; mean about 9 characters; the “Não” opening share only moved from 38.1% to 36.7% | Rejected |
| V6, run 50144789607 | 800 SFT steps; equal category mass, then inverse-frequency prefix weighting | SFT evaluation: 12 distinct responses / 30; mean 12.1 characters; median 4; 19 exact “Não.” responses | Rejected |

V6 finished successfully from a workflow/CI perspective, but its output still collapsed. The lower validation response loss (3.706113 at step 800) did not correspond to better answer quality. The paired Qwen3 comparison is only a technical reference: Qwen produced longer text but also made factual/calculation errors, and its blind run did not set a matching deterministic sampling seed on both servers. It is not a gold-standard teacher and must not be used as automatic training data.

The V6 artifact and blind-review artifacts are recorded in docs/SFT_V6_CATEGORY_AWARE_EVALUATION_2026-12-17.md; see that file for hashes and generation parameters.

## Model capacity — corrected parameter count

The BPE-2048 architecture is configured with vocab 2,048, context 220, 4 layers, 4 heads and width 128. With tied token embedding/output weights, the implementation has **1,311,872 parameters** (recomputed from the HarunexaGPT module shapes). This corrects the earlier rough 1.05M estimate.

A future architecture proposal of 8 layers, width 512, 8 heads, vocabulary 8,192 and context 512 would be approximately **46.1M parameters** under the current attention/SwiGLU design. This is a sizing estimate only, not an approved training configuration. The current 45-minute CPU workflow is not a credible way to train that model. The gradient-accumulation/resume/AMP changes in PR #30 are still separate and CUDA AMP has not been validated on a GPU runner.

## V3 SFT dataset — quality and family metadata

The manually reviewed V3 batch contains 1,200 conversations and 3,600 assistant turns. Its SHA-256 and private-only permission scope remain pinned in data/authorizations/ptbr_instruction_candidates_v3.authorization.json.

The new corpus audit found:

- 907 unique exact assistant answers across 3,600 turns.
- 1,370/3,600 answers (38.06%) start with “Não”.
- 344 answers are 10 characters or shorter; 220 are one word.
- Distinct answer counts by category are highly uneven: lingua 60, matematica 257, programacao 63, raciocinio 152, incerteza 3, ciencias 21, dados 25, seguranca 7, instrucao 5, dialogo 220, planejamento 9, verificacao 98.
- Multiple exact question/answer templates repeat 100 times across different conversation IDs (for example, the uncertainty, data, security and instruction categories).
- The rows have group_id, but no explicit family_id. Each conversation has its own group, so group-level split isolation does not prove that a whole task/template family is held out. The family-level independence of the V3 validation set is therefore **not established**.

These findings do not revoke the user's completed manual review. They show that the reviewed batch is not diverse enough to support another general conversational SFT run and lacks the metadata needed for a family-isolated holdout. Do not edit or silently discard the reviewed source. Create a new version with explicit family identifiers, re-review that new version, and split by whole families before training.

The scripts/audit_sft_corpus.py tool reports per-category uniqueness/repetition and requires family_id; it can also assert family disjointness between train and validation. Run it in strict mode before future SFT.

## Prompt, loss mask and EOS investigation

Code inspection did not find a confirmed prompt-format mismatch: SFT and serving both use training.chat_format.format_prompt and encode_bounded_prompt. prepare_examples masks prompt tokens and supervises answer tokens; the preflight checks complete window coverage. This does not prove that the corpus is suitable or that every generation path behaves correctly.

The old evaluation report did not preserve the exact generated token count or EOS position, so the cause of short outputs could not be separated from early EOS. training.evaluate_tasks now records whether EOS was emitted, its token index, the number of generated tokens and whether the generation limit was reached. The new tests cover each stop case. Do not change EOS suppression/minimum-token behavior blindly; first use this diagnostic on a future new candidate.

## Modern PT-BR corpus intake — Carolina

The Corpus Carolina is a promising source for contemporary written Brazilian Portuguese, but it is not a blanket training license:

- The Hugging Face dataset card describes contemporary Brazilian Portuguese (1970 onward), version 2.0.1, 2,108,999 documents and seven taxonomies (dat, jud, leg, pub, soc, uni, wik). Records expose meta and text, with TEI metadata carrying provenance and document-level license information.
- The raw Hub tree stores files under corpus/<taxonomy>/. The dataset viewer reports that its legacy Python loading script is no longer supported by the current viewer; use the raw TEI files or a controlled export of meta/text, not the obsolete dataset script.
- The official USP download page lists v1.3 Ada (last updated 26 Nov 2024), while the Hugging Face card identifies v2.0.1 as current. Pin an exact revision and record its repository commit and hashes before importing; do not mix versions.
- The official USP terms say the Carolina headers are CC BY-NC-SA 4.0 and the documents have multiple per-document licenses. The Hugging Face card describes the headers as CC BY 4.0. Treat this discrepancy conservatively: do not infer a license from the repository badge or corpus header; require the individual document's TEI license and source.
- The existing scripts/audit_carolina_metadata.py is metadata-only: it does not copy document text into the report and marks all training_allowed/embedding_allowed values false. It only creates candidates for CC0/Public-Domain claims, still requiring human review; restricted, unknown, incomplete or non-HTTPS provenance stays on hold.

Useful taxonomy leads, not automatic approvals:
- jud and leg may include official acts/decisions, but those taxonomies can also contain news or other non-official content. Check every document's source and content type.
- pub is a small public-domain-works taxonomy; verify the individual item and edition.
- dat and uni are heterogeneous and require per-document license checks.
- Keep soc and wik out of the initial intake until privacy, source and license review is complete.

The `scripts/export_carolina_tei_metadata.py` exporter now streams the raw `.xml.gz` taxonomy folders, writes only TEI headers plus raw-file/document hashes, and requires a full 40-character source commit SHA. Synthetic fixtures verify that document body text never enters the queue. It does not approve training.

The new metadata intake is a candidate-review queue only. It does not authorize training, embeddings, RAG or derived weights. Every accepted document must be entered in the repository rights registry with its own title, author, source URL, license target, attribution obligation, SHA-256 and explicit training permission.

## Common Voice

Mozilla announced Scripted Speech 28.0 and Spontaneous Speech 6.0 on 15 December 2026, including the first Spontaneous Speech Brazilian Portuguese collection. Common Voice is primarily an ASR/speech corpus, not a general written-conversation corpus. Treat it as a separate future speech-language project; review its exact dataset card and do not infer speaker identity or automatically use speech prompts as conversational SFT.

## Promotion and rights

- No V4/V5/V6 checkpoint is eligible for promotion.
- The deployed Render services remain on the old synthetic 120-step checkpoint with generation disabled; no candidate was deployed.
- The V3 authorization permits internal private training and validation only; it prohibits commercial use, checkpoint distribution and public release of derived weights. Do not publish or publicly activate V3-derived weights without a separate compatible permission review.
- Preserve the original BPE-2048 checkpoint and all experimental artifacts. Rollback has not been exercised for a new candidate because none has been deployed.

## Next gate — in order

1. Complete the Carolina raw-file-to-TEI metadata export and generate a metadata-only rights-review queue.
2. Have every candidate document individually approved and registered; exclude unknown/restricted licenses from training.
3. Author a new, broader Portuguese conversational corpus with original, varied, complete answers and explicit family_id, source/provenance, author and review status.
4. Create family-disjoint train/validation/test splits and require the strict diversity/family audit to pass.
5. Decide a larger architecture and a GPU execution plan; verify PR #30's resume/AMP path on the intended GPU before full training.
6. Train one new candidate only after all prior gates pass; evaluate EOS/stop telemetry, Portuguese quality and the untouched test set.
7. Compare against Qwen3 using identical prompts/options and deterministic seeds where supported; keep human scores and the blind identity key separate.
8. Promote only if it passes the quality gates and rights permit the intended deployment; first deploy privately, test health/rollback, then decide on public generation.

No new training is started by this change.
