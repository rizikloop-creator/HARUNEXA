import unittest

from scripts.audit_legislation_versions import (
    VisibleTextParser,
    extract_act_text,
    article_identifiers,
    extract_senado_metadata,
    allowed_url,
    normalize_text,
    privacy_signals,
    count_mojibake_patterns,
    sha256,
)


class TestLegislationVersionAudit(unittest.TestCase):
    def test_visible_text_excludes_scripts_and_navigation(self):
        parser = VisibleTextParser()
        parser.feed("<html><nav><div>menu</div></nav><main><p>Art. 1º texto</p><script>secret</script></main></html>")
        self.assertIn("Art. 1º texto", parser.text())
        self.assertNotIn("menu", parser.text())
        self.assertNotIn("secret", parser.text())

    def test_normalization_and_hash_are_deterministic(self):
        self.assertEqual(normalize_text("A  B\r\n\nC"), "A B\n\nC")
        self.assertEqual(sha256(b"abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

    def test_url_allowlist_and_https(self):
        self.assertTrue(allowed_url("https://www2.camara.leg.br/lei"))
        self.assertTrue(allowed_url("https://legis.senado.leg.br/norma/572125"))
        self.assertFalse(allowed_url("http://legis.senado.leg.br/norma/572125"))
        self.assertFalse(allowed_url("https://legis.senado.leg.br.evil.test/x"))

    def test_privacy_signals_are_counts_not_content(self):
        result = privacy_signals("CPF 123.456.789-09 contato teste@example.com")
        self.assertEqual(result["cpf_like"], 1)
        self.assertEqual(result["email_like"], 1)
        self.assertNotIn("123.456.789-09", str(result))


    def test_extracts_only_the_act_between_heading_and_signature(self):
        page = "Menu\nLEI Nº 11.340, DE 7 DE AGOSTO DE 2006\nArt. 1º texto legal\nBrasília, 7 de agosto de 2006; assinatura\nRodapé"
        act, start_found, end_found = extract_act_text(page)
        self.assertTrue(start_found)
        self.assertTrue(end_found)
        self.assertIn("Art. 1º texto legal", act)
        self.assertNotIn("Menu", act)
        self.assertNotIn("Rodapé", act)

    def test_repeated_page_title_does_not_pollute_act_extraction(self):
        page = (
            "LEI Nº 11.340, DE 7 DE AGOSTO DE 2006 - Publicação Original - Portal Câmara\\n"
            "Legislação Informatizada\\nVeja também: Texto Atualizado\\n"
            "LEI Nº 11.340, DE 7 DE AGOSTO DE 2006\\n"
            "Cria mecanismos legais.\\nArt. 1º texto\\n"
            "Brasília, 7 de agosto de 2006\\nRodapé"
        )
        act, start_found, end_found = extract_act_text(page)
        self.assertTrue(start_found)
        self.assertTrue(end_found)
        self.assertTrue(act.startswith("LEI Nº 11.340, DE 7 DE AGOSTO DE 2006\\n"))
        self.assertNotIn("Publicação Original", act)
        self.assertNotIn("Veja também", act)

    def test_missing_signature_is_flagged(self):
        act, start_found, end_found = extract_act_text("LEI Nº 11.340, DE 7 DE AGOSTO DE 2006 Art. 1º texto")
        self.assertTrue(start_found)
        self.assertFalse(end_found)
        self.assertIn("Art. 1º texto", act)


    def test_article_identifiers_include_inline_articles_and_suffix_articles(self):
        original = "Art. 42. Texto\\n(NR) Art. 43. Texto\\n(NR) Art. 45. Texto\\nArt. 46. Fim"
        current = "Art. 10-A. Novo\\nArt. 12-B. Novo\\nArt. 46. Fim"
        self.assertEqual(article_identifiers(original), ["42", "43", "45", "46"])
        self.assertEqual(article_identifiers(current), ["10-A", "12-B", "46"])

    def test_extracts_senado_norm_metadata_from_official_publication(self):
        page = "LEI Nº 11.340, DE 7 DE AGOSTO DE 2006\nArt. 1º"
        record = extract_senado_metadata(
            page,
            "https://legis.senado.leg.br/norma/572125/publicacao/15732035",
        )
        self.assertEqual(record["norm_id"], "572125")
        self.assertEqual(record["legislation_date"], "2006-08-07")
        self.assertEqual(record["source_portal"], "Senado Federal")

    def test_mojibake_detector_does_not_flag_valid_portuguese_accents(self):
        self.assertEqual(count_mojibake_patterns("SITUAÇÃO, PREVENÇÃO, PROMOÇÃO"), 0)
        self.assertEqual(count_mojibake_patterns("informaÃ§Ã£o"), 2)


if __name__ == "__main__":
    unittest.main()
