import json
import unittest
from pathlib import Path


class ColabNotebookTests(unittest.TestCase):
    def test_notebook_uses_current_document_rights_registry(self):
        path = Path(__file__).parents[1] / "notebooks" / "harunexa_colab_training.ipynb"
        notebook = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(notebook["nbformat"], 4)
        cells = notebook["cells"]
        all_source = "\n".join(
            "".join(cell.get("source", [])) for cell in cells
        )
        self.assertIn("rights_registry.tsv", all_source)
        self.assertIn("--registry rights_registry.tsv --export-allowlist allowlist.tsv", all_source)
        self.assertIn("--allowlist allowlist.tsv", all_source)
        self.assertIn("--manifest data/processed/import_manifest.json", all_source)
        self.assertNotIn("três colunas", all_source.lower())
        self.assertNotIn("three columns", all_source.lower())


if __name__ == "__main__":
    unittest.main()
