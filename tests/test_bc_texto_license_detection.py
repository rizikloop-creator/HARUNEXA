import unittest
from urllib.error import HTTPError, URLError

from scripts.harunexa_verificar_licencas import detect, classify_error


class TestCreativeCommonsDetection(unittest.TestCase):
    def test_nc_nd_is_not_also_classified_as_nc(self):
        matches, _, _ = detect("Licença Creative Commons BY-NC-ND 4.0")
        self.assertIn("CC-BY-NC-ND", matches)
        self.assertNotIn("CC-BY-NC", matches)

    def test_nc_sa_is_not_also_classified_as_nc(self):
        matches, _, _ = detect("Licença Creative Commons BY-NC-SA 4.0")
        self.assertIn("CC-BY-NC-SA", matches)
        self.assertNotIn("CC-BY-NC", matches)

    def test_plain_nc_is_detected(self):
        matches, _, _ = detect("Licença Creative Commons BY-NC 4.0")
        self.assertIn("CC-BY-NC", matches)

    def test_canonical_by_url_is_detected(self):
        matches, urls, text_matches = detect("https://creativecommons.org/licenses/by/4.0/")
        self.assertIn("CC-BY", matches)
        self.assertTrue(urls)
        self.assertEqual(text_matches, [])

    def test_text_license_is_separated_from_url_license(self):
        matches, urls, text_matches = detect(
            "Creative Commons BY 4.0 https://creativecommons.org/licenses/by/4.0/"
        )
        self.assertIn("CC-BY", matches)
        self.assertIn("CC-BY", text_matches)
        self.assertTrue(urls)

    def test_url_only_license_has_no_text_match(self):
        matches, urls, text_matches = detect("https://creativecommons.org/licenses/by/4.0/")
        self.assertIn("CC-BY", matches)
        self.assertTrue(urls)
        self.assertEqual(text_matches, [])

    def test_cc0_url_is_detected(self):
        matches, _, _ = detect("https://creativecommons.org/publicdomain/zero/1.0/")
        self.assertIn("CC0", matches)

    def test_http_404_is_classified(self):
        error = HTTPError("https://example.org/file.pdf", 404, "Not Found", None, None)
        self.assertEqual(classify_error(error), "http_404")

    def test_http_server_error_is_classified(self):
        error = HTTPError("https://example.org/file.pdf", 503, "Unavailable", None, None)
        self.assertEqual(classify_error(error), "http_5xx")

    def test_timeout_is_classified(self):
        self.assertEqual(classify_error(TimeoutError("timed out")), "timeout")

    def test_other_url_error_is_classified(self):
        self.assertEqual(classify_error(URLError("connection refused")), "network_or_url_error")


if __name__ == "__main__":
    unittest.main()
