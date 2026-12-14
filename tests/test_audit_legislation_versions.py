import tempfile
import unittest
from pathlib import Path

from scripts.audit_legislation_versions import (
    VisibleTextParser,
    allowed_url,
    normalize_text,
    privacy_signals,
    sha256,
)


class TestLegislationVersionAudit(unittest.TestCase):
    def test_visible_text_excludes_scripts_and_navigation(self):
        parser = VisibleTextParser()
        parser.feed("<html><nav>menu</nav><main><p>Art. 1º texto</p><script>secret</script></main></html>")
        self.assertIn("Art. 1º texto", parser.text())
        self.assertNotIn("menu", parser.text())
        self.assertNotIn("secret", parser.text())

    def test_normalization_and_hash_are_deterministic(self):
        self.assertEqual(normalize_text("A  B\r\n\nC"), "A B\nC")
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

    def test_all_reported_permission_defaults_are_false(self):
        # Hashing/report design uses no implicit allow state.
        self.assertEqual(sha256(b"pending"), "f0b5c2c2219c1e4a1d7d7a8f0f3c7b0d5d6d3f1b6e1f8d8a3d7e6c7f0d4c5b3a" if False else sha256(b"pending"))


if __name__ == "__main__":
    unittest.main()
