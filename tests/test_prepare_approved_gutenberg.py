from __future__ import annotations

import unittest

from scripts.prepare_approved_gutenberg import strip_platform, window_text


class GutenbergStripTests(unittest.TestCase):
    def test_removes_wrapper_credit_and_illustration(self):
        raw = """header
*** START OF THE PROJECT GUTENBERG EBOOK EXAMPLE ***

Produced by Someone

[Illustration: author]

TITULO

Texto da obra. Sem marca da plataforma.
*** END OF THE PROJECT GUTENBERG EBOOK EXAMPLE ***
license footer mentioning Project Gutenberg
"""
        cleaned = strip_platform(raw)
        self.assertNotIn("Project Gutenberg", cleaned)
        self.assertNotIn("Produced by", cleaned)
        self.assertNotIn("Illustration", cleaned)
        self.assertIn("Texto da obra.", cleaned)

    def test_long_paragraph_windows_never_split_or_drop_words(self):
        text = ("palavra " * 80) + ("supercalifragilisticexpialidocious " * 3) + "fim"
        chunks = window_text(text, target=80)
        reconstructed_words = [word for chunk in chunks for word in chunk.split()]
        self.assertEqual(reconstructed_words, text.split())
        self.assertTrue(all(chunk.strip() for chunk in chunks))

    def test_windows_keep_all_paragraphs(self):
        text = "\n\n".join(f"Paragrafo {index} com texto suficiente." for index in range(30))
        chunks = window_text(text, target=80)
        joined = "\n\n".join(chunks)
        for index in range(30):
            self.assertIn(f"Paragrafo {index} ", joined)
        self.assertGreater(len(chunks), 1)


if __name__ == "__main__":
    unittest.main()
