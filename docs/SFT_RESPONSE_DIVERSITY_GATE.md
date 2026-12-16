# SFT response-diversity gate

Before private conversational fine-tuning, run:

\`\`\`bash
python scripts/audit_sft_diversity.py --input /path/to/private-dialogues.jsonl --output /tmp/sft-diversity-report.json
\`\`\`

The script reads local JSONL and emits aggregate statistics only. It does not print or copy user prompts or answer text. Its starting guardrails are:

- at least 30% distinct normalized assistant answers across the corpus;
- at least 15% distinct answers in each category with 20 or more assistant responses;
- no single normalized answer above 10% of all responses;
- negative/refusal openings in no more than 25% of answers.

These are deliberately conservative warning thresholds, not a universal scientific standard. Adjust only with written justification and human review. A passing report is not an approval of correctness, safety, rights, or conversational quality.

The model should also be checked for output collapse on a fixed held-out benchmark after every SFT experiment. Lower validation loss alone is never an acceptance criterion.
