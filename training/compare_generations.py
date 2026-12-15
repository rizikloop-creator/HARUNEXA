"""Compare two generation-suite reports made from identical prompts.

Automatic statistics are descriptive only. Grammar and coherence require blind human review.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def words(text: str) -> list[str]:
    return re.findall(r"[^\W_]+(?:['’][^\W_]+)?", text.casefold(), flags=re.UNICODE)


def stats(text: str) -> dict:
    tokens = words(text)
    fourgrams = [tuple(tokens[i:i + 4]) for i in range(max(0, len(tokens) - 3))]
    letters = [c for c in text if c.isalpha()]
    vowels = set("aeiouáàâãéêíóôõúü")
    replacement = text.count("\uFFFD")
    return {
        "characters": len(text),
        "utf8_bytes": len(text.encode("utf-8")),
        "words": len(tokens),
        "unique_word_ratio": round(len(set(tokens)) / len(tokens), 4) if tokens else 0.0,
        "repeated_fourgram_ratio": round(1 - len(set(fourgrams)) / len(fourgrams), 4) if fourgrams else 0.0,
        "letter_count": len(letters),
        "vowel_ratio": round(sum(c.casefold() in vowels for c in letters) / len(letters), 4) if letters else 0.0,
        "replacement_character_count": replacement,
        "heuristic_legibility_flag": bool(replacement or (len(letters) >= 12 and sum(c.casefold() in vowels for c in letters) / max(1, len(letters)) < 0.22)),
        "note": "Heuristics do not score grammar, meaning, coherence, factuality, or instruction-following.",
    }


def load_report(path: Path) -> dict:
    report = json.loads(path.read_text(encoding="utf-8"))
    if report.get("prompt_mode") != "fixed-literary-prompts":
        raise ValueError(f"{path}: expected fixed-literary-prompts")
    if not isinstance(report.get("samples"), list) or not report["samples"]:
        raise ValueError(f"{path}: samples are missing")
    return report


def continuation(sample: dict) -> str:
    prompt, text = sample.get("prompt"), sample.get("text")
    if not isinstance(prompt, str) or not isinstance(text, str) or not text.startswith(prompt):
        raise ValueError("generated text must begin with the exact prompt")
    return text[len(prompt):].strip()


def compare(a_path: Path, b_path: Path, output: Path) -> dict:
    a, b = load_report(a_path), load_report(b_path)
    expected_hashes = {
        "bpe1024": "a7633f4e78db071cf0531d785339ddab3cd7005f2b3f6ad3b4ae7c3dfcd9d356",
        "bpe2048": "3aace016a29f7e2a257707a99f6dc49ef18171c0a3924b0b01b196e11f938b35",
    }
    expected_tokenizers = {
        "bpe1024": "b38549fde87aed1a91070f9c94873435b760a871c0c3ac1854e6be393cef6b69",
        "bpe2048": "7cda5c5756bc3f6748fb90cdef3bf72e70f7739ad4dfe0edcb1f9a505562f0a1",
    }
    if a.get("checkpoint_sha256") != expected_hashes["bpe1024"]:
        raise ValueError("BPE-1024 generation report does not identify the expected historical checkpoint")
    if b.get("checkpoint_sha256") != expected_hashes["bpe2048"]:
        raise ValueError("BPE-2048 generation report does not identify the expected historical checkpoint")
    if a.get("tokenizer_sha256") != expected_tokenizers["bpe1024"]:
        raise ValueError("BPE-1024 generation report does not identify the expected tokenizer")
    if b.get("tokenizer_sha256") != expected_tokenizers["bpe2048"]:
        raise ValueError("BPE-2048 generation report does not identify the expected tokenizer")
    if not a.get("model_config") or not b.get("model_config"):
        raise ValueError("generation reports must include their model configuration")
    if len(a["samples"]) != len(b["samples"]):
        raise ValueError("the reports contain a different number of prompts")
    paired = []
    for index, (left, right) in enumerate(zip(a["samples"], b["samples"]), start=1):
        if left.get("prompt") != right.get("prompt"):
            raise ValueError(f"sample {index}: prompts differ")
        if left.get("seed") != right.get("seed"):
            raise ValueError(f"sample {index}: seeds differ")
        left_text, right_text = continuation(left), continuation(right)
        paired.append({
            "sample": index,
            "seed": left["seed"],
            "prompt": left["prompt"],
            "bpe1024": {
                "continuation": left_text,
                "statistics": stats(left_text),
            },
            "bpe2048": {
                "continuation": right_text,
                "statistics": stats(right_text),
            },
            "human_review": {
                "reviewer": None,
                "blind_review": None,
                "legibility_1_to_5": None,
                "orthography_1_to_5": None,
                "grammar_1_to_5": None,
                "coherence_1_to_5": None,
                "continuity_1_to_5": None,
                "naturalness_1_to_5": None,
                "repetition_1_to_5": None,
                "prompt_fidelity_1_to_5": None,
                "notes": None,
            },
        })
    conf_a, conf_b = a["generation_config"], b["generation_config"]
    report = {
        "benchmark": "harunexa-paired-legacy-generation-v1",
        "inputs": {
            "bpe1024_report_sha256": sha256_file(a_path),
            "bpe2048_report_sha256": sha256_file(b_path),
            "bpe1024_checkpoint_sha256": a["checkpoint_sha256"],
            "bpe2048_checkpoint_sha256": b["checkpoint_sha256"],
            "bpe1024_tokenizer_sha256": a["tokenizer_sha256"],
            "bpe2048_tokenizer_sha256": b["tokenizer_sha256"],
        },
        "comparability": {
            "identical_prompts": True,
            "identical_seeds": True,
            "temperature_equal": conf_a.get("temperature") == conf_b.get("temperature"),
            "top_k_equal": conf_a.get("top_k") == conf_b.get("top_k"),
            "bpe1024_max_new_tokens": conf_a.get("max_new_tokens"),
            "bpe2048_max_new_tokens": conf_b.get("max_new_tokens"),
            "output_budget_policy": "Approximate UTF-8 byte-budget match using held-out bytes/token estimates; actual continuation bytes are measured per sample.",
        },
        "model_configs": {
            "bpe1024": {
                "vocab_size": a["model_config"]["vocab_size"],
                "context_tokens": a["model_config"]["block_size"],
                "architecture": a["model_architecture"],
                "tokenizer_type": a["tokenizer_type"],
            },
            "bpe2048": {
                "vocab_size": b["model_config"]["vocab_size"],
                "context_tokens": b["model_config"]["block_size"],
                "architecture": b["model_architecture"],
                "tokenizer_type": b["tokenizer_type"],
            },
        },
        "samples": paired,
        "decision": {
            "winner": None,
            "status": "WAITING_FOR_BLIND_HUMAN_REVIEW",
            "reason": "Automatic text statistics cannot determine grammar or coherence. Both checkpoints remain experimental and their corpus-rights review is pending.",
            "eligible_for_sft": False,
        },
        "limitations": [
            "The fixed prompts assess literary continuation, not chat, reasoning, or factuality.",
            "A valid UTF-8 round trip proves tokenizer/decoder integrity, not linguistic quality.",
            "Human reviewers must score all paired samples without seeing the checkpoint label.",
            "Neither checkpoint is cleared for new training, commercial use, or checkpoint distribution by this comparison.",
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bpe1024", type=Path, required=True)
    parser.add_argument("--bpe2048", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = compare(args.bpe1024, args.bpe2048, args.output)
    print(json.dumps({
        "benchmark": result["benchmark"],
        "identical_prompts": result["comparability"]["identical_prompts"],
        "samples": len(result["samples"]),
        "decision": result["decision"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
