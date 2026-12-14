import unittest

from scripts.audit_legislation_pdfs import allowed_url, extract_act_text, token_multiset_jaccard


class TestLegislationPDFAudit(unittest.TestCase):
    def test_extracts_act_from_official_dou_issue(self):
        source = "Sumário\nLEI No - 11.340, DE 7 DE AGOSTO DE 2006\nArt. 1o texto\nBrasília, 7 de agosto de 2006\nRodapé"
        act, start, end = extract_act_text(source)
        self.assertTrue(start)
        self.assertTrue(end)
        self.assertIn("Art. 1o texto", act)
        self.assertNotIn("Sumário", act)
        self.assertNotIn("Rodapé", act)

    def test_flags_missing_signature(self):
        act, start, end = extract_act_text("LEI Nº 11.340, DE 7 DE AGOSTO DE 2006\nArt. 1º texto")
        self.assertTrue(start)
        self.assertFalse(end)

    def test_pdf_hosts_are_allowlisted(self):
        self.assertTrue(allowed_url("https://bibliotecadigital.mj.gov.br/bitstream/1/1399/1/LEI_2006_11340.pdf"))
        self.assertTrue(allowed_url("https://www2.camara.leg.br/a.pdf"))
        self.assertFalse(allowed_url("https://bibliotecadigital.mj.gov.br:8443/a.pdf"))
        self.assertFalse(allowed_url("https://example.org/a.pdf"))
        self.assertFalse(allowed_url("http://bibliotecadigital.mj.gov.br/a.pdf"))

    def test_pdf_and_html_text_can_match_token_frequency_despite_layout_changes(self):
        self.assertEqual(token_multiset_jaccard("Art. 1º texto legal", "Art. 1º\ntexto legal"), 1.0)


if __name__ == "__main__":
    unittest.main()
