from __future__ import annotations

import unittest

from training.build_language_quality_review import build_packet


def report(prefix: str, samples: list[dict], temperature: float = 0.8) -> dict:
    return {
        "checkpoint": prefix + ".pt",
        "generation_config": {
            "temperature": temperature,
            "top_k": 50,
            "base_seed": 42,
            "max_new_tokens": 350 if prefix == "a" else 300,
        },
        "samples": samples,
    }


def sample(doc_id: str, prompt: str, text: str, work: str) -> dict:
    return {
        "prompt": prompt,
        "text": text,
        "prompt_source": {"document_id": doc_id, "work_title": work},
    }


class BlindedReviewTests(unittest.TestCase):
    def test_builds_paired_blind_packet_and_answer_key(self):
        prompts_a = [
            sample(f"doc-{i}", f"Prompt {i}", f"Texto do modelo A {i}", f"Obra {i}")
            for i in range(12)
        ]
        prompts_b = [
            sample(f"doc-{i}", f"Prompt {i}", f"Texto do modelo B {i}", f"Obra {i}")
            for i in range(12)
        ]
        packet, key = build_packet(
            report("a", prompts_a), report("b", prompts_b),
            label_a="A1024", label_b="B2048",
            sha_a="sha-a", sha_b="sha-b", blind_seed=99,
        )
        self.assertEqual(packet["sample_count"], 12)
        self.assertTrue(packet["blind"])
        self.assertNotIn("A1024", json_text(packet))
        self.assertNotIn("max_new_tokens_by_candidate", packet["generation_conditions"])
        self.assertTrue(all(row["preference"] is None for row in packet["samples"]))
        self.assertTrue(all(set(row["scores_by_option"]) == {"A", "B"} for row in packet["samples"]))
        self.assertTrue(all(set(row["critical_errors_by_option"]) == {"A", "B"} for row in packet["samples"]))
        self.assertEqual(set(key["mapping"]), {s["sample_id"] for s in packet["samples"]})
        for row in packet["samples"]:
            self.assertIn("Texto do modelo", row["option_A"] + row["option_B"])
            self.assertNotEqual(row["option_A"], row["option_B"])
        packet_2, key_2 = build_packet(
            report("a", prompts_a), report("b", prompts_b),
            label_a="A1024", label_b="B2048",
            sha_a="sha-a", sha_b="sha-b", blind_seed=99,
        )
        self.assertEqual(packet, packet_2)
        self.assertEqual(key, key_2)

    def test_rejects_different_prompt_sets(self):
        left = [sample(f"doc-{i}", f"Prompt {i}", f"A{i}", f"Obra {i}") for i in range(10)]
        right = [sample(f"doc-{i}", f"Outro {i}", f"B{i}", f"Obra {i}") for i in range(10)]
        with self.assertRaises(ValueError):
            build_packet(
                report("a", left), report("b", right),
                label_a="A1024", label_b="B2048",
                sha_a="sha-a", sha_b="sha-b", blind_seed=99,
            )


def json_text(value) -> str:
    import json
    return json.dumps(value, ensure_ascii=False)


if __name__ == "__main__":
    unittest.main()
