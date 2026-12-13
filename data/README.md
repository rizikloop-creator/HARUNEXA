# Dataset policy and schema

Place original, reviewed corpora in `raw/`; processed output is generated and should not be hand-edited. Do not commit large datasets or model weights to Git. Use a dataset registry with version, checksum, origin, access date, license, permitted purpose, language, and exclusions.

Each JSONL record:
```json
{"text":"Texto em português...","source":"URL ou identificador verificável","license":"CC-BY-4.0","language":"pt-BR","split":"train"}
```

Allowed split values: `train`, `validation`, `test`. Keep splits grouped by source/document to reduce leakage. The validator checks presence and format of metadata, not legal validity of a license or language identity. Human review is mandatory. Never add credentials, private messages, sensitive personal data, or copyrighted material without permission.
