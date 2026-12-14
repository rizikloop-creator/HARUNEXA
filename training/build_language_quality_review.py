"""Build a blinded, paired human-review packet for two HARUNEXA generations."""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Any

REVIEW_DIMENSIONS = [
    "orthography_and_spelling",
    "grammar_and_agreement",
    "local_coherence",
    "cohesion_and_continuity",
    "portuguese_naturalness",
    "repetition_and_degeneration",
    "prompt_fidelity",
]


def read_report(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("samples"), list) or not data["samples"]:
        raise ValueError(f"{path}: expected a non-empty samples array")
    return data


def sample_index(report: dict[str, Any], path: Path) -> dict[str, dict[str, Any]]:
    indexed = {}
    for row in report["samples"]:
        if not isinstance(row, dict):
            raise ValueError(f"{path}: sample must be an object")
        prompt = row.get("prompt")
        text = row.get("text")
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError(f"{path}: sample prompt is missing")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"{path}: generated text is missing")
        source = row.get("prompt_source") or {}
        document_id = source.get("document_id") if isinstance(source, dict) else None
        identity = str(document_id or prompt)
        if identity in indexed:
            raise ValueError(f"{path}: duplicate sample identity {identity}")
        indexed[identity] = row
    return indexed


def build_packet(
    report_a: dict[str, Any],
    report_b: dict[str, Any],
    *,
    label_a: str,
    label_b: str,
    sha_a: str,
    sha_b: str,
    blind_seed: int,
) -> tuple[dict[str, Any], dict[str, Any]]:
    config_a = report_a.get("generation_config") or {}
    config_b = report_b.get("generation_config") or {}
    for key in ("temperature", "top_k", "base_seed"):
        if config_a.get(key) != config_b.get(key):
            raise ValueError(f"generation configurations differ at {key}")
    a = sample_index(report_a, Path(label_a))
    b = sample_index(report_b, Path(label_b))
    if set(a) != set(b):
        raise ValueError("reports do not contain exactly the same held-out prompts")
    if len(a) < 10:
        raise ValueError("at least 10 paired prompts are required for this review packet")

    rng = random.Random(blind_seed)
    packet_samples = []
    answer_key = {}
    for index, identity in enumerate(sorted(a), start=1):
        left, right = a[identity], b[identity]
        if left["prompt"] != right["prompt"]:
            raise ValueError(f"prompt mismatch for paired sample {identity}")
        sample_id = f"ptbr-literary-{index:03d}"
        swap = bool(rng.getrandbits(1))
        option_a, option_b = (right, left) if swap else (left, right)
        packet_samples.append({
            "sample_id": sample_id,
            "prompt": left["prompt"],
            "option_A": option_a["text"],
            "option_B": option_b["text"],
            "scores_by_option": {
                "A": {name: None for name in REVIEW_DIMENSIONS},
                "B": {name: None for name in REVIEW_DIMENSIONS},
            },
            "critical_errors_by_option": {"A": [], "B": []},
            "review_notes_by_option": {"A": "", "B": ""},
            "preference": None,
        })
        answer_key[sample_id] = {
            "option_A": label_b if swap else label_a,
            "option_B": label_a if swap else label_b,
            "source_document_id": identity,
            "work_title": (left.get("prompt_source") or {}).get("work_title"),
        }

    packet = {
        "project": "HARUNEXA",
        "evaluation": "paired-blind-literary-language-review-v1",
        "blind": True,
        "sample_count": len(packet_samples),
        "generation_conditions": {
            "temperature": config_a.get("temperature"),
            "top_k": config_a.get("top_k"),
            "base_seed": config_a.get("base_seed"),
            "output_budget": "max_new_tokens differs slightly between tokenizers to approximate comparable byte output; exact byte equality is not claimed",
        },
        "scale": {
            "1": "Inaceitável: falhas graves e frequentes",
            "2": "Fraco: compreensível apenas em partes",
            "3": "Parcial: compreensível, mas irregular",
            "4": "Bom: poucos problemas, leitura natural na maior parte",
            "5": "Muito bom: consistente e natural",
        },
        "dimensions": REVIEW_DIMENSIONS,
        "instructions": [
            "Avalie A e B sem tentar adivinhar qual checkpoint produziu cada texto.",
            "Não corrija nem complete as gerações.",
            "Pontue cada dimensão de 1 a 5 e registre erros concretos.",
            "Marque como crítico qualquer trecho ilegível, sequência de pseudo-palavras ou colapso de repetição.",
            "Escolha o melhor texto por amostra, ou empate quando não houver diferença clara.",
        ],
        "limitations": [
            "Este teste mede continuação literária em obras reservadas, não conversa ou seguimento de instruções.",
            "Amostras e métricas automáticas não substituem revisão humana.",
            "Os dois checkpoints usam tokenizadores e contextos diferentes; max_new_tokens foi ajustado apenas para aproximar o orçamento de bytes.",
        ],
        "samples": packet_samples,
    }
    key = {
        "evaluation": packet["evaluation"],
        "blind_seed": blind_seed,
        "candidate_metadata": {
            label_a: {
                "checkpoint_sha256": sha_a,
                "checkpoint_report": report_a.get("checkpoint"),
                "generation_config": config_a,
            },
            label_b: {
                "checkpoint_sha256": sha_b,
                "checkpoint_report": report_b.get("checkpoint"),
                "generation_config": config_b,
            },
        },
        "mapping": answer_key,
    }
    return packet, key


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--a-report", required=True, type=Path)
    parser.add_argument("--b-report", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--answer-key", required=True, type=Path)
    parser.add_argument("--label-a", default="BPE-1024")
    parser.add_argument("--label-b", default="BPE-2048")
    parser.add_argument("--sha-a", required=True)
    parser.add_argument("--sha-b", required=True)
    parser.add_argument("--blind-seed", type=int, default=20261214)
    args = parser.parse_args()

    try:
        report_a = read_report(args.a_report)
        report_b = read_report(args.b_report)
        packet, key = build_packet(
            report_a, report_b,
            label_a=args.label_a, label_b=args.label_b,
            sha_a=args.sha_a, sha_b=args.sha_b,
            blind_seed=args.blind_seed,
        )
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        parser.error(str(exc))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.answer_key.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(packet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.answer_key.write_text(json.dumps(key, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "packet": str(args.output),
        "answer_key": str(args.answer_key),
        "paired_samples": packet["sample_count"],
        "blind": True,
        "decision": "human_review_required",
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
