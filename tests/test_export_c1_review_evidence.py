from __future__ import annotations
import json, tempfile, unittest
from pathlib import Path
from training.export_c1_review_evidence import collect_occurrences

class C1EvidenceTests(unittest.TestCase):
    def test_exports_context_and_exact_offsets(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); paths={}
            rows={
                "train":[{"document_id":"doc-a","work_title":"Obra A","source_label":"Wikisource",
                    "source_urls":["https://pt.wikisource.org/wiki/Obra/A"],
                    "text":"ação «antes "+chr(0x0093)+"frase"+chr(0x0094)+" depois», restante"}],
                "validation":[{"document_id":"doc-b","work_title":"Obra B","source_label":"Wikisource","source_urls":[],"text":"sem controle aqui"}],
                "test":[{"document_id":"doc-c","work_title":"Obra C","source_label":"Gutenberg","source_urls":[],"text":"também sem controle"}],
            }
            for split,values in rows.items():
                paths[split]=root/f"{split}.jsonl"
                paths[split].write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in values),encoding="utf-8")
            hits=collect_occurrences(paths,context_chars=20)
            self.assertEqual(len(hits),2)
            self.assertEqual([h["codepoint"] for h in hits],["U+0093","U+0094"])
            self.assertGreater(hits[0]["utf8_byte_offset"],hits[0]["char_offset"])
            self.assertNotIn("restante",hits[0]["excerpt"])
            self.assertEqual(hits[0]["document_id"],"doc-a")

    def test_rejects_duplicate_ids_across_splits(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); paths={}
            row={"document_id":"same","text":"x"+chr(0x0092),"work_title":"X"}
            for split in ("train","validation","test"):
                paths[split]=root/f"{split}.jsonl"
                values=[row] if split in ("train","validation") else []
                paths[split].write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in values),encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"duplicate document_id"): collect_occurrences(paths)

if __name__=="__main__": unittest.main()
