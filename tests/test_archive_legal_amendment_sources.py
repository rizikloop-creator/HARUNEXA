import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.archive_legal_amendment_sources import allowed, archive


class TestLegalAmendmentSourceArchive(unittest.TestCase):
    def test_only_official_planalto_hosts_allowed(self):
        self.assertTrue(allowed("https://www.planalto.gov.br/lei.htm"))
        self.assertTrue(allowed("https://planalto.gov.br/lei.htm"))
        self.assertFalse(allowed("https://example.com/lei.htm"))
        self.assertFalse(allowed("http://www.planalto.gov.br/lei.htm"))

    def test_archive_writes_raw_source_and_manifest_with_permissions_blocked(self):
        raw = "<html><body><h1>LEI Nº 15.411, DE 20 DE MAIO DE 2026</h1><p>Art. 2º Esta Lei entra em vigor.</p></body></html>".encode("utf-8")
        config = {"sources":[{
            "label":"lei_15411_2026","number":15411,"year":2026,
            "url":"https://www.planalto.gov.br/teste.htm",
            "devices":["art-12-c-caput"],"publication_date":"2026-05-21","publication_page":"1"
        }]}
        with tempfile.TemporaryDirectory() as temp:
            with patch("scripts.archive_legal_amendment_sources.fetch", return_value=(raw,"text/html; charset=utf-8","https://www.planalto.gov.br/teste.htm")):
                manifest = archive(config, Path(temp))
            self.assertEqual(manifest["sources_archived"],1)
            entry=manifest["entries"][0]
            self.assertEqual(entry["raw_sha256"],__import__("hashlib").sha256(raw).hexdigest())
            self.assertFalse(entry["training_allowed"])
            self.assertTrue((Path(temp)/"lei_15411_2026.source.html").exists())
            self.assertTrue((Path(temp)/"source-archive-manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
