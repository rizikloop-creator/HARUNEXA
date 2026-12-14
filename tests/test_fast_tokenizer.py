from __future__ import annotations

import unittest


class FastByteBPETokenizerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from training.fast_tokenizer import FastByteBPETokenizer
        except (ImportError, RuntimeError) as exc:
            raise unittest.SkipTest(f"fast tokenizer dependency unavailable: {exc}")
        cls.tokenizer_class = FastByteBPETokenizer
        cls.texts = [
            "Olá, mundo! A língua portuguesa tem acentos e pontuação.",
            "A língua portuguesa tem muitas palavras e variações.",
            "Harunexa aprende padrões de texto, mas precisa de avaliação.",
            "O coração da cidade parecia bater mais devagar naquela manhã.",
            "A língua portuguesa tem acentos: ação, informação, coração.",
        ]
        cls.tokenizer = cls.tokenizer_class.train(cls.texts, vocab_size=320, min_frequency=2)

    def test_eos_is_zero_and_appended(self):
        encoded = self.tokenizer.encode("Olá, mundo!")
        self.assertEqual(encoded[-1], 0)
        self.assertEqual(self.tokenizer.eos_id, 0)

    def test_round_trip_portuguese_and_utf8_fallback(self):
        value = "Ação, coração, pingüim, emoji 🧠 e símbolos €!"
        self.assertEqual(self.tokenizer.decode(self.tokenizer.encode(value)), value)

    def test_prompt_without_eos(self):
        self.assertNotEqual(self.tokenizer.encode("Olá", add_eos=False)[-1], 0)

    def test_checkpoint_serialization_round_trip(self):
        from training.fast_tokenizer import FastByteBPETokenizer
        restored = FastByteBPETokenizer.from_dict(self.tokenizer.to_dict())
        value = "Português, pontuação, números 123 e acentos."
        self.assertEqual(restored.decode(restored.encode(value)), value)
        self.assertEqual(restored.vocab_size, self.tokenizer.vocab_size)


if __name__ == "__main__":
    unittest.main()
