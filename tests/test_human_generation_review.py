from __future__ import annotations

import json
import unittest
from pathlib import Path

from training.score_human_generation_review import score_review


def sample(score: int, note: str = "lido") -> dict:
    return {
        "sample_id": "s",
        "generated_text": "texto",
        "notes": note,
        "scores": {name: score for name in (
            "orthography_and_spelling", "grammar", "local_coherence",
            "cohesion_and_continuity", "portuguese_naturalness",
            "repetition_and_degeneration", "prompt_fidelity",
        )},
    }


class HumanGenerationGateTests(unittest.TestCase):
    def test_low_scores_block_even_if_loss_would_look_better(self):
        report = score_review({
            "samples": [sample(1, "sequência ilegível")],
            "decision": {"advance_to_conversational_finetuning": False},
        })
        self.assertFalse(report["gate_pass"])
        self.assertFalse(report["advance_allowed"])
        self.assertTrue(report["loss_is_not_sufficient"])

    def test_strong_review_can_pass(self):
        report = score_review({
            "samples": [sample(5, "leitura natural")],
            "decision": {"advance_to_conversational_finetuning": True},
        })
        self.assertTrue(report["gate_pass"])
        self.assertTrue(report["advance_allowed"])

    def test_known_checkpoints_stay_below_the_gate(self):
        payload = json.loads(
            Path("training/generation_reviews/2026-12-15-known-checkpoints.json").read_text(encoding="utf-8")
        )
        report = score_review(payload)
        self.assertFalse(payload["decision"]["advance_to_conversational_finetuning"])
        self.assertFalse(report["gate_pass"])
        self.assertFalse(report["advance_allowed"])
        self.assertTrue(report["loss_is_not_sufficient"])


if __name__ == "__main__":
    unittest.main()
