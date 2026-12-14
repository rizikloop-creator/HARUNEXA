import json
import unittest

from scripts.harvest_legislation_metadata import (
    extract_legislation_metadata,
    is_allowed_url,
)


class TestLegislationMetadataHarvest(unittest.TestCase):
    def test_extracts_only_legislation_jsonld(self):
        html = """<html><script type="application/ld+json">
        {"@context":"https://schema.org","@type":"Legislation",
         "identifier":"urn:lex:br:federal:lei:2006-08-07;11340",
         "name":"Lei nº 11.340/2006","legislationDate":"2006-08-07",
         "legislationType":"Lei","url":"https://www.lexml.gov.br/urn/test"}
        </script><script type="application/ld+json">
        {"@type":"Book","name":"Comentário jurídico"}
        </script></html>"""
        rows = extract_legislation_metadata(html, "https://www.lexml.gov.br/urn/test")
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["identifier"], "urn:lex:br:federal:lei:2006-08-07;11340")
        self.assertEqual(row["name"], "Lei nº 11.340/2006")
        self.assertFalse(row["training_allowed"])
        self.assertFalse(row["embedding_allowed"])
        self.assertFalse(row["rag_allowed"])
        self.assertFalse(row["text_collected"])
        self.assertEqual(len(row["metadata_sha256"]), 64)

    def test_supports_graph_and_type_arrays(self):
        html = '<script type="application/ld+json">' + json.dumps({
            "@graph": [{"@type": ["http://schema.org/Legislation"], "name": "Lei de teste"}]
        }) + "</script>"
        rows = extract_legislation_metadata(html, "https://www.lexml.gov.br/urn/test")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "Lei de teste")

    def test_ignores_invalid_jsonld_and_non_legislation(self):
        html = """<script type="application/ld+json">{bad json}</script>
        <script type="application/ld+json">{"@type":"Book","name":"Livro"}</script>"""
        self.assertEqual(extract_legislation_metadata(html, "https://www.lexml.gov.br/x"), [])

    def test_url_allowlist_requires_https_and_official_host(self):
        self.assertTrue(is_allowed_url("https://www.lexml.gov.br/urn/test"))
        self.assertTrue(is_allowed_url("https://www.planalto.gov.br/ccivil_03/leis/l11340.htm"))
        self.assertFalse(is_allowed_url("http://www.lexml.gov.br/urn/test"))
        self.assertFalse(is_allowed_url("https://example.com/urn/test"))
        self.assertFalse(is_allowed_url("https://lexml.gov.br.evil.example/urn/test"))

    def test_metadata_never_contains_document_text_or_permissions(self):
        html = """<script type="application/ld+json">
        {"@type":"Legislation","name":"Lei teste","text":"CORPO INTEGRAL NÃO DEVE SER COPIADO"}
        </script>"""
        row = extract_legislation_metadata(html, "https://www.lexml.gov.br/urn/test")[0]
        self.assertNotIn("text", row)
        self.assertNotIn("CORPO INTEGRAL", json.dumps(row, ensure_ascii=False))
        self.assertEqual(
            (row["training_allowed"], row["embedding_allowed"], row["rag_allowed"]),
            (False, False, False),
        )


    def test_uses_labeled_lexml_html_fallback_when_jsonld_is_missing(self):
        html = """<html><head><title>Lei nº 11.340, de 7 de Agosto de 2006 - Lei Maria da Penha :: Legislação</title>
        <meta name="description" content="Norma federal brasileira"></head>
        <body><div>Localidade Brasil Autoridade Federal Título Lei nº 11.340</div>
        <div>Data 07/08/2006 Nome Uniforme urn:lex:br:federal:lei:2006-08-07;11340</div>
        </body></html>"""
        rows = extract_legislation_metadata(
            html,
            "https://www.lexml.gov.br/urn/urn:lex:br:federal:lei:2006-08-07;11340",
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["identifier"], "urn:lex:br:federal:lei:2006-08-07;11340")
        self.assertEqual(rows[0]["legislation_date"], "07/08/2006")
        self.assertEqual(rows[0]["extraction_method"], "html_title_and_visible_metadata_fallback")
        self.assertFalse(rows[0]["training_allowed"])
        self.assertFalse(rows[0]["embedding_allowed"])
        self.assertFalse(rows[0]["rag_allowed"])


    def test_extracts_senado_metadata_from_official_page_without_jsonld(self):
        html = """<html><head><title>Legislação Federal - Senado Federal</title></head>
        <body><div>Lei nº 11.340 de 07/08/2006 Ementa Brasil Federal</div></body></html>"""
        rows = extract_legislation_metadata(html, "https://legis.senado.leg.br/norma/572125/publicacao/15732035")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["identifier"], "senado:572125")
        self.assertEqual(rows[0]["legislation_date"], "07/08/2006")
        self.assertEqual(rows[0]["source_portal"], "Senado Federal")
        self.assertFalse(rows[0]["training_allowed"])
        self.assertFalse(rows[0]["embedding_allowed"])
        self.assertFalse(rows[0]["rag_allowed"])


if __name__ == "__main__":
    unittest.main()
