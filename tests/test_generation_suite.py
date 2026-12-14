from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from training.generation_suite import load_heldout_prompts


class HeldoutPromptTests(unittest.TestCase):
    def test_selects_distinct_work_prefixes_and_preserves_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.jsonl"
            rows = [{
                "text": f"Capítulo {i}. " + "A personagem caminhava pela cidade e observava as pessoas. " * 20,
                "work_title": f"Obra {i}",
                "source_urls": [f"https://pt.wikisource.org/wiki/Obra_{i}"],
                "document_id": f"id-{i}",
            } for i in range(8)]
            path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
            prompts = load_heldout_prompts(path, count=3, prefix_chars=100)
            self.assertEqual(len(prompts), 3)
            self.assertEqual(len({item["work_title"] for item in prompts}), 3)
            self.assertTrue(all(len(item["prompt"]) <= 100 for item in prompts))
            self.assertTrue(all(item["source_urls"][0].startswith("https://") for item in prompts))
            self.assertTrue(all("text" not in item for item in prompts))

    def test_rejects_too_few_eligible_documents(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.jsonl"
            row = {"text": "Texto curto", "work_title": "Obra", "source_urls": ["https://example.org"]}
            path.write_text(json.dumps(row) + "\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_heldout_prompts(path, count=2, prefix_chars=100)


if __name__ == "__main__":
    unittest.main()
