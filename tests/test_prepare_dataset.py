import json, tempfile, unittest
from pathlib import Path
from scripts.prepare_dataset import prepare

class DatasetPreparationTests(unittest.TestCase):
    def test_validates_deduplicates_and_keeps_splits_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); source = root / "input.jsonl"; out = root / "out"
            rows = [
                {"text":"Este é um texto de treinamento suficientemente longo.","source":"src-a","license":"CC0-1.0","language":"pt-BR","split":"train"},
                {"text":"Este é um texto de treinamento suficientemente longo.","source":"src-a","license":"CC0-1.0","language":"pt-BR","split":"train"},
                {"text":"Outro conteúdo válido para avaliar o modelo com cuidado.","source":"src-b","license":"CC-BY-4.0","language":"pt-BR","split":"validation"},
                {"text":"curto","source":"src-c","license":"CC0-1.0","language":"pt-BR","split":"test"}
            ]
            source.write_text("\n".join(json.dumps(x,ensure_ascii=False) for x in rows),encoding="utf-8")
            report=prepare(source,out,40)
            self.assertEqual(report["counts"]["accepted"],2)
            self.assertEqual(report["counts"]["duplicates"],1)
            self.assertEqual(report["counts"]["rejected"],1)
            self.assertEqual(len((out/"train.jsonl").read_text().splitlines()),1)
            self.assertEqual(len((out/"validation.jsonl").read_text().splitlines()),1)
            self.assertEqual((out/"test.jsonl").read_text(),"")
    def test_rejects_invalid_split(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/"in.jsonl"; out=root/"out"
            row={"text":"Um texto que possui tamanho suficiente para passar.","source":"s","license":"L","language":"pt-BR","split":"dev"}
            source.write_text(json.dumps(row),encoding="utf-8")
            report=prepare(source,out,10)
            self.assertEqual(report["counts"]["rejected"],1)

if __name__ == "__main__": unittest.main()
