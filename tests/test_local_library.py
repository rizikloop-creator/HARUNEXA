import json
import tempfile
import unittest
from pathlib import Path

from training.local_library import LocalLibrary


class LocalLibraryTests(unittest.TestCase):
    def test_search_returns_relevant_snippet(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "docs.jsonl"
            rows = [
                {"id": "a", "text": "A linguagem clara organiza ideias para outra pessoa."},
                {"id": "b", "text": "Matemática descreve relações entre quantidades e padrões."},
                {"id": "c", "text": "O método científico formula perguntas e testa hipóteses."},
            ]
            path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
            lib = LocalLibrary.from_jsonl(path)
            hits = lib.search("linguagem clara organiza", k=2)
            self.assertTrue(hits)
            self.assertEqual(hits[0]["id"], "a")
            context = lib.format_context("método científico hipóteses")
            self.assertIn("método", context.lower())


if __name__ == "__main__":
    unittest.main()
