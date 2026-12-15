from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from training.compare_generations import compare, stats


class PairedGenerationComparisonTests(unittest.TestCase):
    def write_report(self, path: Path, prompt: str, text: str, seed: int = 42) -> None:
        report = {
            "prompt_mode": "fixed-literary-prompts",
            "generation_config": {"base_seed": 42, "max_new_tokens": 10, "temperature": 0.8, "top_k": 50},
            "checkpoint_sha256": "a" * 64,
            "samples": [{"seed": seed, "prompt": prompt, "text": text}],
        }
        path.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")

    def test_compares_identical_prompts_and_keeps_human_scores_unfilled(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            left, right, output = root / "a.json", root / "b.json", root / "out.json"
            prompt = "A língua portuguesa é rica."
            self.write_report(left, prompt, prompt + " O coração guarda memória.")
            self.write_report(right, prompt, prompt + " A ciência busca respostas.")
            result = compare(left, right, output)
            self.assertTrue(result["comparability"]["identical_prompts"])
            self.assertEqual(result["decision"]["status"], "WAITING_FOR_BLIND_HUMAN_REVIEW")
            self.assertIsNone(result["samples"][0]["human_review"]["grammar_1_to_5"])
            self.assertGreater(result["samples"][0]["bpe1024"]["statistics"]["utf8_bytes"], 0)

    def test_rejects_different_prompts(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            left, right = root / "a.json", root / "b.json"
            self.write_report(left, "A língua portuguesa.", "A língua portuguesa. Bom dia.")
            self.write_report(right, "Outro prompt.", "Outro prompt. Boa tarde.")
            with self.assertRaisesRegex(ValueError, "prompts differ"):
                compare(left, right, root / "out.json")

    def test_repeated_fourgram_signal_is_descriptive(self):
        result = stats("Casa azul casa azul casa azul casa azul.")
        self.assertGreater(result["repeated_fourgram_ratio"], 0)
        self.assertIn("do not score", result["note"])


if __name__ == "__main__":
    unittest.main()
