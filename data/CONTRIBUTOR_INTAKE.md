# Independent contributor intake

This intake is for original material voluntarily submitted by independent
contributors. It is separate from the document-level rights registry and does
not approve content for training.

## Privacy and storage

- Keep the actual contributor identity, contact details, signed consent, and
  any unredacted evidence in a private, access-controlled location.
- In the repository TSV, use a stable pseudonymous `contributor_id` and a
  private evidence reference. Never commit names, email addresses, signatures,
  identity documents, private messages, or the contributed text itself.
- Calculate SHA-256 from the exact submitted content bytes and from the consent
  evidence file. Preserve the original submission unchanged in private storage.
- One record describes one contribution/version. A changed submission receives
  a new record and hash; do not overwrite the earlier evidence.

## Required contributor declaration

Before intake can be considered complete, the contributor must affirm that the
submission is their original work, identify any third-party material, and
explicitly grant the intended permissions: model training, commercial use,
checkpoint distribution, embeddings, and RAG. Record the exact licence,
attribution duties, and a durable reference plus SHA-256 for the consent
evidence. A yes/no declaration is evidence to review, not a legal conclusion.

Do not accept a contribution containing third-party text, images, code, data,
personal information, confidential material, or generated content with unclear
rights as clean original material. Exclude it or route each component through
the separate rights process.

## Review and gates

1. Receive into private quarantine; do not add it to a corpus, RAG index,
   tokenizer data, embeddings, evaluation set, or training run.
2. Verify the contributor's authority and identity privately; confirm that the
   grant covers the exact material and intended uses.
3. Review third-party material, privacy, confidentiality, provenance, licence,
   attribution, quality, and any revocation/withdrawal terms.
4. Run the intake validator:
   `python scripts/validate_contributor_intake.py --intake data/contributor_intake.tsv --report reports/contributor_intake_audit.json`
5. For a human-approved record, complete the separate document-level
   `data/rights_registry.template.tsv` workflow. The existing rights validator
   remains the only route to its allowlist, and its conservative compatibility
   rules remain unchanged.
6. Only after rights approval, run the existing source-family, diversity,
   privacy, quality, and split-isolation gates. Training still requires its
   separate authorization.

An intake record marked `approve` means only that a named reviewer completed
this intake review and the item may proceed to separate rights review. It does
not mean training, embeddings, RAG, or checkpoint distribution are authorized.

## Licence handling

Do not infer permissions from a repository, website, public URL, or the fact
that a file was downloadable. Record the exact licence and its evidence URL.
Do not normalize different licences into CC0 or Public Domain. Any licence
outside the existing importer's allowlist remains blocked until a documented
compatibility decision and code review change that policy.

## Output guarantees

The validator preserves every input row in its report, detects duplicate
record IDs and incomplete evidence, and always sets
`training_allowed=false`, `embedding_allowed=false`, and `rag_allowed=false`.
It does not export training data or an allowlist.
