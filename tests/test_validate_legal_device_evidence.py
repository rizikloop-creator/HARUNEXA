import hashlib, json, tempfile, unittest
from pathlib import Path
from scripts.validate_legal_device_evidence import validate

def sha(text): return hashlib.sha256(text.encode("utf-8")).hexdigest()

class TestLegalDeviceEvidence(unittest.TestCase):
    def build(self, root):
        (root/"reports/lei-11340-devices").mkdir(parents=True)
        (root/"data").mkdir()
        text="Art. 1º Texto de teste."
        h=sha(text)
        rid="HNX-TEST-ART-1-ADD-001"
        rec={"record_id":rid,"device":{"stable_key":"art-1"},"event":{"event_type":"addition"},
             "hashes":{"prior_device_text_sha256":None,"resulting_device_text_sha256":h,"source_disposition_text_sha256":None},
             "permissions":{"training_allowed":False,"embedding_allowed":False,"rag_allowed":False},
             "extraction":{"prior_text_status":"device_absent_before_event"}}
        (root/"data/registry.jsonl").write_text(json.dumps(rec)+"\n",encoding="utf-8")
        row={"record_id":rid,"extraction_status":"exact_source_line_extracted","device_text":text,
             "extracted_text_sha256":h,"resulting_device_text_sha256":h,"source_disposition_text_sha256":None,
             "training_allowed":False,"embedding_allowed":False,"rag_allowed":False}
        (root/"reports/lei-11340-devices/device-extracted-texts.jsonl").write_text(json.dumps(row)+"\n",encoding="utf-8")
        manifest={"source_records":1,"records_extracted":1,"entries":[row]}
        (root/"reports/lei-11340-devices/device-extraction-manifest.json").write_text(json.dumps(manifest),encoding="utf-8")
        (root/"data/prior.jsonl").write_text("",encoding="utf-8")
        return root/"data/registry.jsonl",root/"reports/lei-11340-devices",root/"data/prior.jsonl",h

    def test_consistent_addition_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            args=self.build(Path(tmp))
            self.assertEqual(validate(*args[:3]),[])

    def test_hash_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry,extraction,prior,h=self.build(Path(tmp))
            obj=json.loads(registry.read_text())
            obj["hashes"]["resulting_device_text_sha256"]="0"*64
            registry.write_text(json.dumps(obj)+"\n")
            self.assertTrue(any("diverge do registro principal" in e for e in validate(registry,extraction,prior)))

    def test_permission_promotion_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry,extraction,prior,h=self.build(Path(tmp))
            obj=json.loads(registry.read_text())
            obj["permissions"]["rag_allowed"]=True
            registry.write_text(json.dumps(obj)+"\n")
            self.assertTrue(any("rag_allowed" in e for e in validate(registry,extraction,prior)))

if __name__=="__main__": unittest.main()
