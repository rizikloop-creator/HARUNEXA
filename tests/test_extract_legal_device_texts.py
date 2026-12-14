import tempfile
import unittest
from pathlib import Path

from scripts.extract_legal_device_texts import (
    canonicalize_device_text,
    extract_device_line,
    strip_amendment_wrappers,
)


class TestExtractLegalDeviceTexts(unittest.TestCase):
    def test_extracts_exact_single_line_and_offsets(self):
        source = (
            "Cabeçalho\n"
            '"Art. 12-D. Texto do caput:' + "\n"
            "I - pela autoridade judicial;\n"
            '"Art. 22. ...\n'
        )
        result = extract_device_line(source, r"^I - pela autoridade judicial;")
        self.assertEqual(result["device_text"], "I - pela autoridade judicial;")
        self.assertEqual(result["source_line_number"], 3)
        self.assertEqual(source[result["source_char_start"]:result["source_char_end"]], result["source_line"])

    def test_removes_only_outer_quotes_and_nr_marker(self):
        line = '§ 5º Exemplo com 1/3 (um terço) e pontuação final." (NR)'
        self.assertEqual(strip_amendment_wrappers(line), "§ 5º Exemplo com 1/3 (um terço) e pontuação final.")

    def test_removes_curly_quote_before_nr_marker(self):
        line = "Parágrafo único. Texto integral do dispositivo.” (NR)"
        self.assertEqual(strip_amendment_wrappers(line), "Parágrafo único. Texto integral do dispositivo.")

    def test_preserves_internal_spacing_and_accents(self):
        value = "Parágrafo único. Ação  imediata e proteção."
        self.assertEqual(canonicalize_device_text(value), value)

    def test_ambiguous_or_missing_anchor_is_rejected(self):
        with self.assertRaises(ValueError):
            extract_device_line("§ 5º Uma linha\n§ 5º Outra linha\n", r"^§ 5º")
        with self.assertRaises(ValueError):
            extract_device_line("Nenhuma correspondência\n", r"^§ 5º")


if __name__ == "__main__":
    unittest.main()
