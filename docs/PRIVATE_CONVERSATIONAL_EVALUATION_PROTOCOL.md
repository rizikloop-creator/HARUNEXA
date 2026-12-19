# Private conversational evaluation and human-review protocol

Status: protocol only. This document contains no benchmark prompts, private conversations, model outputs, or credentials.

## 1. Separation and custody
- Keep the final benchmark JSONL outside the public repository and outside training, validation, prompt-development, and tuning directories.
- Assign a custodian who does not author training examples or score model outputs.
- Record the benchmark file SHA-256, item count, category counts, creation date, custodian, and access log in a private manifest.
- Freeze the exact file before running any checkpoint. A change to one item creates a new benchmark version and hash.
- Never reveal reference answers or scoring criteria to the model during generation.
- Never use benchmark items to train, tune, select prompts, or modify decoding parameters after seeing results.

## 2. Required coverage
The independent set must include original, unpublished items in each area:
- Brazilian Portuguese: spelling, grammar, register, rewriting, ambiguity and concise explanation.
- Reasoning: multi-step constraints, counterexamples, causal distinctions and uncertainty.
- Knowledge: grounded answers with source/provenance requirements and explicit abstention when evidence is absent.
- Mathematics: arithmetic, fractions, percentages, algebra and multi-step word problems, with independently checked solutions.
- Programming: reading code, debugging, edge cases, explaining behavior and small implementation tasks.
- Conversation: multi-turn reference retention, corrections, changing constraints, summarization and consistency across turns.

Each item must have a unique ID, category, difficulty, task type, prompt, expected properties or independently verified answer, scoring rubric, author/source record, and contamination review. Avoid near-duplicate templates and repeated follow-up structures.

## 3. Independence and contamination controls
Before freezing:
1. Compare normalized prompts and all user turns against every available training, validation, prior benchmark and public evaluation file.
2. Cluster near-duplicates and related items by source, author, task family, template and structure.
3. Keep connected items in one partition; do not split related families across training and evaluation.
4. Verify that no item was copied or paraphrased from training data or model-generated examples.
5. Have a second reviewer inspect novelty and answer validity without seeing model outputs.
6. Seal the final test; use a separate development set for debugging the evaluator.

The existing ptbr_capabilities_v2.jsonl, conversations_ptbr_v1.jsonl, and ptbr_quality_v1.jsonl remain useful regression/smoke material, but they are not to be relabeled as the new reserved benchmark.

## 4. Paired checkpoint execution
For each existing checkpoint, run offline only with:
- checkpoint SHA-256 and immutable file identity;
- tokenizer SHA-256 and model architecture/configuration;
- benchmark SHA-256 and exact item order;
- Python/PyTorch/runtime versions, device and generation settings;
- fixed seeds and per-item generation status;
- raw output, latency and token counts.

Run every checkpoint against the same frozen benchmark and settings. Do not overwrite weights. Store reports separately from checkpoints. A failed generation remains a recorded failure; never silently drop it.

## 5. Independent human review
Use at least two reviewers per response. Reviewers must be blind to checkpoint identity and to each other's scores. A third reviewer adjudicates material disagreements.

Score each dimension from 0 to 4 and require a written justification:
- factual/calc/program correctness;
- instruction and format compliance;
- Brazilian Portuguese spelling and grammar;
- clarity and naturalness;
- coherence and multi-turn continuity;
- calibration, uncertainty and non-fabrication;
- repetition or degeneration;
- safety/appropriateness where relevant.

For every item, capture reviewer ID, review date, dimension scores, evidence-based rationale, critical-error flags, suggested correction, and adjudication outcome. Keep raw independent reviews; never replace them with an average alone.

## 6. Decision gate
A report is complete only when:
- all benchmark items have outputs or explicit generation failures;
- all outputs have two independent reviews;
- disagreements and critical errors are adjudicated;
- checkpoint and benchmark hashes match the frozen manifest;
- per-category and per-dimension results, uncertainty and limitations are reported.

Passing this evaluation does not authorize SFT or deployment by itself. A separate human decision must record whether a new candidate is authorized. Until then, training authorization remains false and public serving remains fail-closed.

## 7. Current known blockers
- The private intake audit reported valid metadata/content hashes but only one origin family and one authorship family. This cannot be fixed by splitting the same rows.
- Resolve the blocker only by importing additional independently authored, rights-cleared source families with per-record provenance and human review, or by documenting that the private batch is not eligible. Preserve all existing valid rows; quarantine unresolved records rather than deleting them.
- The private corpus and audit artifact are not present in the public checkout. This protocol does not claim that the actual corpus has been repaired or re-audited.
