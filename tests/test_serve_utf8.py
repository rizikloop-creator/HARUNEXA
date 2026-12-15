import unittest

from training.serve import HarunexaEngine, InvalidGeneratedUtf8


def engine_with_byte_decoder():
    engine = object.__new__(HarunexaEngine)
    engine.tokenizer = None
    return engine


def to_byte_tokens(text):
    return [byte + 1 for byte in text.encode("utf-8")]


class GeneratedUtf8Tests(unittest.TestCase):
    def test_byte_decoder_preserves_valid_portuguese_utf8(self):
        engine = engine_with_byte_decoder()
        self.assertEqual(engine.decode(to_byte_tokens("Olá, ação, coração!")), "Olá, ação, coração!")

    def test_byte_decoder_rejects_incomplete_utf8_instead_of_replacing(self):
        engine = engine_with_byte_decoder()
        with self.assertRaises(InvalidGeneratedUtf8) as caught:
            engine.decode([0xC3 + 1])
        self.assertEqual(caught.exception.start, 0)
        self.assertEqual(caught.exception.end, 1)
        self.assertIn("unexpected end of data", caught.exception.reason)

    def test_byte_decoder_stops_at_eos(self):
        engine = engine_with_byte_decoder()
        self.assertEqual(engine.decode(to_byte_tokens("resposta") + [0, 0xFF]), "resposta")

    def test_byte_decoder_rejects_token_outside_byte_vocabulary(self):
        engine = engine_with_byte_decoder()
        with self.assertRaisesRegex(ValueError, "outside vocabulary"):
            engine.decode([258])


if __name__ == "__main__":
    unittest.main()
