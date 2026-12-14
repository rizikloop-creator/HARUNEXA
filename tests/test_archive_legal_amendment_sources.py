import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import call, patch

from scripts.archive_legal_amendment_sources import allowed, archive, fetch_source


class TestLegalAmendmentSourceArchive(unittest.TestCase):
    def test_only_official_hosts_allowed(self):
        self.assertTrue(allowed("https://www.planalto.gov.br/lei.htm"))
        self.assertTrue(allowed("https://www2.camara.leg.br/lei.htm"))
        self.assertTrue(allowed("https://legis.senado.leg.br/norma/123"))
        self.assertFalse(allowed("https://example.com/lei.htm"))
        self.assertFalse(allowed("http://www.planalto.gov.br/lei.htm"))
        self.assertFalse(allowed("https://www2.camara.leg.br:444/lei.htm"))
        self.assertFalse(allowed("https://usuario@legis.senado.leg.br/norma/123"))

    def test_fetch_source_uses_official_fallback_after_first_failure(self):
        good = (b"<html>ok</html>", "text/html; charset=utf-8", "https://www2.camara.leg.br/lei.htm")
        source = {
            "urls": [
                "https://www.planalto.gov.br/lei.htm",
                "https://www2.camara.leg.br/lei.htm",
            ]
        }
        with patch("scripts.archive_legal_amendment_sources.fetch", side_effect=[OSError("connection closed"), OSError("still closed"), good]) as mocked:
            with patch("scripts.archive_legal_amendment_sources.time.sleep"):
                raw, content_type, final_url, successful_url, attempts = fetch_source(source)
        self.assertEqual(raw, good[0])
        self.assertEqual(successful_url, source["urls"][1])
        self.assertEqual(len(attempts), 1)
        self.assertEqual(mocked.call_args_list, [call(source["urls"][0]), call(source["urls"][0]), call(source["urls"][1])])

    def test_archive_writes_raw_source_and_manifest_with_permissions_blocked(self):
        raw = (
            "<html><body><h1>LEI Nº 15.411, DE 20 DE MAIO DE 2026</h1>"
            "<p>Art. 2º Esta Lei entra em vigor.</p></body></html>"
        ).encode("utf-8")
        config = {"sources": [{
            "label": "lei_15411_2026",
            "number": 15411,
            "year": 2026,
            "urls": ["https://www2.camara.leg.br/teste.htm"],
            "devices": ["art-12-c-caput"],
            "publication_date": "2026-05-21",
            "publication_page": "1",
        }]}
        with tempfile.TemporaryDirectory() as temp:
            with patch(
                "scripts.archive_legal_amendment_sources.fetch",
                return_value=(raw, "text/html; charset=utf-8", "https://www2.camara.leg.br/teste.htm"),
            ):
                manifest = archive(config, Path(temp))
            self.assertEqual(manifest["sources_archived"], 1)
            self.assertTrue(manifest["all_permissions_false"])
            entry = manifest["entries"][0]
            self.assertEqual(entry["raw_sha256"], hashlib.sha256(raw).hexdigest())
            self.assertFalse(entry["training_allowed"])
            self.assertFalse(entry["embedding_allowed"])
            self.assertFalse(entry["rag_allowed"])
            self.assertEqual(
                entry["source_archive_kind"],
                "camara_publicacao_original_html_transcription_not_dou_facsimile",
            )
            self.assertTrue((Path(temp) / "lei_15411_2026.source.html").exists())
            self.assertTrue((Path(temp) / "source-archive-manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
