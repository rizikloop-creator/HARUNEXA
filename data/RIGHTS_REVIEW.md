# Document-level rights review

This registry is a human-review gate, not a legal determination. One row represents one source document/file. Never approve a whole dataset based only on its dataset card.

Required tab-separated header (exact order):

\`\`\`text
filename	work_title	author	translator	publication_year	source_url	work_rights_status	translation_rights_status	license	license_evidence_url	training_permission	decision	reviewed_at	reviewer	rights_note
\`\`\`

Allowed values:
- \`work_rights_status\`: \`verified_public_domain\` or \`verified_license\`.
- \`translation_rights_status\`: the same values, or \`not_applicable\` only when the source is not a translation.
- \`license\`: currently only \`CC0-1.0\` or \`Public-Domain\`, matching the separate importer allowlist.
- \`training_permission\`: must be \`yes\`.
- \`decision\`: must be \`approve\`.
- Both source and license evidence URLs must use HTTPS.
- publication_year must contain digits only.
- \`reviewed_at\` must be an ISO date; reviewer and a substantive rights note are mandatory.

The reviewer must independently verify the exact edition, author, translator (when applicable), publication/source record, and terms that permit the intended model-training use. If any fact is unknown, disputed, or not evidenced, do not approve the row. A public-domain claim for an original work does not automatically clear a later translation, edition, introduction, annotations, or cover.

Run:

\`\`\`bash
python scripts/validate_rights_registry.py --registry data/rights_registry.tsv --export-allowlist data/allowlist.tsv
\`\`\`

Only a fully valid registry exports an allowlist. This tool validates structure and explicit human-review fields; it cannot determine whether the reviewer’s legal conclusion is correct. Do not put personal sensitive data in the registry.
