import tempfile
import unittest
from pathlib import Path
from scripts.validate_legal_device_evidence import sha, check_offsets

class TestLegalDeviceEvidence(unittest.TestCase):
    def test_canonical_sha_normalizes_line_endings(self):
        self.assertEqual(sha("ação\r\n"), sha("ação\n"))

    def test_exact_source_offsets_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"source.txt"
            path.write_text("cabeçalho\nArt. 1º texto.\n",encoding="utf-8")
            errors=[]
            check_offsets(path,2,10,24,"Art. 1º texto.","fixture",errors)
            self.assertEqual(errors,[])

    def test_tampered_offsets_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"source.txt"
            path.write_text("cabeçalho\nArt. 1º texto.\n",encoding="utf-8")
            errors=[]
            check_offsets(path,2,11,25,"Art. 1º texto.","fixture",errors)
            self.assertTrue(errors)

    def test_changed_text_changes_sha(self):
        self.assertNotEqual(sha("Art. 1º texto."),sha("Art. 1º texto alterado."))

if __name__=="__main__": unittest.main()
