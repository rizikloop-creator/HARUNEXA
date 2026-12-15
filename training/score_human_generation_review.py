#!/usr/bin/env python3
"""Score a filled human generation review. Loss and perplexity are not inputs.

A checkpoint may not advance to conversational finetuning on falling loss alone.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

DIMENSIONS = (
    "orthography_and_spelling",
    "grammar",
    "local_coherence",
    "cohesion_and_continuity",
    "portuguese_naturalness",
    "repetition_and_degeneration",
    "prompt_fidelity",
)
HIGH = ("orthography_and_spelling", "grammar", "local_coherence", "portuguese_naturalness")


def _score(value: object) -> float | None:
    if value == "N/A":
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 5:
        raise ValueError(f"score must be an integer 1-5 or N/A, got {value!r}")
    return float(value)


def score_review(payload: dict) -> dict:
    samples = payload.get("samples")
    if not isinstance(samples, list) or not samples:
        raise ValueError("review needs at least one sample")
    reasons: list[str] = []
    means: dict[str, float] = {}
    buckets: dict[str, list[float]] = {name: [] for name in DIMENSIONS}
    for sample in samples:
        if not isinstance(sample, dict):
            raise ValueError("sample must be an object")
        if not str(sample.get("generated_text") or "").strip():
            raise ValueError(f"{sample.get('sample_id')}: empty generated text")
        if not str(sample.get("reviewer_note") or sample.get("notes") or "").strip():
            raise ValueError(f"{sample.get('sample_id')}: missing notes")
        scores = sample.get("scores") or {}
        for name in DIMENSIONS:
            if name not in scores:
                raise ValueError(f"{sample.get('sample_id')}: missing {name}")
            value = _score(scores[name])
            if value is None:
                continue
            buckets[name].append(value)
        repetition = _score(scores["repetition_and_degeneration"])
        naturalness = _score(scores["portuguese_naturalness"])
        if repetition == 1 or naturalness == 1:
            reasons.append(f"{sample.get('sample_id')}: ilegível ou colapso")
    for name, values in buckets.items():
        if not values:
            reasons.append(f"{name}: sem nota aplicável")
            continue
        means[name] = sum(values) / len(values)
        threshold = 4.0 if name in HIGH else 3.5
        if means[name] < threshold:
            reasons.append(f"{name}: média {means[name]:.2f} abaixo de {threshold}")
    decision = payload.get("decision") or {}
    requested = bool(decision.get("advance_to_conversational_finetuning"))
    passed = not reasons
    if requested and not passed:
        reasons.append("a ficha pede avanço, mas o gate humano não passou")
    return {
        "gate": "human-generation-review-v1",
        "samples": len(samples),
        "means": {key: round(value, 3) for key, value in means.items()},
        "advance_allowed": passed and requested,
        "gate_pass": passed,
        "reasons": reasons,
        "loss_is_not_sufficient": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = score_review(json.loads(args.review.read_text(encoding="utf-8")))
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    if report["reasons"] and report["advance_allowed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
