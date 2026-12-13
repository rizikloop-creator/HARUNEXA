import unittest

from scripts.harunexa_verificar_licencas import detect


class TestCreativeCommonsDetection(unittest.TestCase):
    def test_nc_nd_is_not_also_classified_as_nc(self):
        matches, _ = detect("Licença Creative Commons BY-NC-ND 4.0")
        self.assertIn("CC-BY-NC-ND", matches)
        self.assertNotIn("CC-BY-NC", matches)

    def test_nc_sa_is_not_also_classified_as_nc(self):
        matches, _ = detect("Licença Creative Commons BY-NC-SA 4.0")
        self.assertIn("CC-BY-NC-SA", matches)
        self.assertNotIn("CC-BY-NC", matches)

    def test_plain_nc_is_detected(self):
        matches, _ = detect("Licença Creative Commons BY-NC 4.0")
        self.assertIn("CC-BY-NC", matches)

    def test_canonical_by_url_is_detected(self):
        matches, urls = detect("https://creativecommons.org/licenses/by/4.0/")
        self.assertIn("CC-BY", matches)
        self.assertTrue(urls)

    def test_cc0_url_is_detected(self):
        matches, _ = detect("https://creativecommons.org/publicdomain/zero/1.0/")
        self.assertIn("CC0", matches)


if __name__ == "__main__":
    unittest.main()
