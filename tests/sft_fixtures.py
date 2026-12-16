"""Synthetic disposable fixtures for unit-testing the private SFT loader.
They are not project training records and contain no private conversation data.
"""
from __future__ import annotations
import json
from pathlib import Path

def make_sft_test_conversations(count: int = 33) -> list[dict]:
    rows = []
    for index in range(1, count + 1):
        messages = []
        for turn in range(1, 4):
            messages.extend([
                {"role": "user", "content": f"Pergunta de teste {index}, turno {turn}: quanto é {index} + {turn}?"},
                {"role": "assistant", "content": f"No fixture de teste, {index} + {turn} = {index + turn}."},
            ])
        rows.append({
            "id": f"unit-test-private-sft-{index:03d}",
            "group_id": f"unit-test-private-sft-group-{index:03d}",
            "language": "pt-BR",
            "messages": messages,
            "source_id": "synthetic-unit-test-fixture",
            "license": "INTERNAL-PRIVATE-TRAINING",
            "rights_status": "user_authorized_synthetic",
            "rights_evidence_url": "user-authorization:unit-test-fixture",
            "training_permission": "yes",
            "commercial_use_permission": "no",
            "checkpoint_distribution_permission": "no",
            "attribution_obligations": "Synthetic test-only fixture; never used for project training.",
            "review_status": "approved",
            "reviewer": "unit-test",
            "reviewed_at": "2026-12-15",
        })
    return rows

def write_sft_test_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )
