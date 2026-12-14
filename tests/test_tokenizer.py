import tempfile
import unittest
from pathlib import Path

from training.data import decode_tokens, encode_text
from training.tokenizer import BASE_VOCAB_SIZE, ByteBPETokenizer


class ByteBPETokenizerTests(unittest.TestCase):
    def test_round_trip_portuguese_accents_emoji_and_newlines(self):
        texts = [
            "Olá, mundo! A HARUNEXA está aprendendo português.",
            "ação, coração, inteligência artificial",
            "Roblox 🎮\nNova Esperança — Paraná",
        ]
        tokenizer = ByteBPETokenizer.train(texts * 4, vocab_size=320, min_frequency=2)
        for text in texts:
            self.assertEqual(tokenizer.decode(tokenizer.encode(text)), text)

    def test_bpe_reduces_tokens_on_repeated_portuguese_text(self):
        text = "inteligência artificial em português " * 20
        tokenizer = ByteBPETokenizer.train([text] * 5, vocab_size=400)
        self.assertLess(len(tokenizer.encode(text)), len(encode_text(text)))
        self.assertEqual(tokenizer.decode(tokenizer.encode(text)), text)

    def test_deduplicated_training_preserves_document_weights(self):
        unique_texts = ["casa coração", "ação e educação", "texto repetido " * 4]
        weighted_texts = [unique_texts[0]] * 5 + [unique_texts[1]] * 2 + [unique_texts[2]] * 3
        expanded = ByteBPETokenizer.train(weighted_texts, vocab_size=340, min_frequency=2)
        deduplicated_equivalent = ByteBPETokenizer.train(
            unique_texts * 1 + [unique_texts[0]] * 4 + [unique_texts[1]] + [unique_texts[2]] * 2,
            vocab_size=340,
            min_frequency=2,
        )
        self.assertEqual(expanded.to_dict(), deduplicated_equivalent.to_dict())

    def test_training_is_deterministic(self):
        texts = ["casa casinha coração", "casa coração", "ação e educação"] * 3
        first = ByteBPETokenizer.train(texts, vocab_size=300)
        second = ByteBPETokenizer.train(texts, vocab_size=300)
        self.assertEqual(first.to_dict(), second.to_dict())

    def test_save_and_load_preserve_token_ids_and_text(self):
        tokenizer = ByteBPETokenizer.train(["texto repetido " * 8] * 3, vocab_size=290)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tokenizer.json"
            tokenizer.save(path)
            restored = ByteBPETokenizer.load(path)
        sample = "Português: ação, café e coração."
        self.assertEqual(restored.to_dict(), tokenizer.to_dict())
        self.assertEqual(restored.encode(sample), tokenizer.encode(sample))
        self.assertEqual(restored.decode(restored.encode(sample)), sample)

    def test_legacy_byte_tokenizer_remains_unchanged(self):
        sample = "Olá, HARUNEXA!"
        self.assertEqual(decode_tokens(encode_text(sample)), sample)
        self.assertEqual(BASE_VOCAB_SIZE, 257)

    def test_invalid_token_and_metadata_are_rejected(self):
        tokenizer = ByteBPETokenizer()
        with self.assertRaisesRegex(ValueError, "outside tokenizer"):
            tokenizer.decode([999])
        with self.assertRaisesRegex(ValueError, "unsupported tokenizer"):
            ByteBPETokenizer.from_dict({"type": "unknown", "version": 1})


if __name__ == "__main__":
    unittest.main()
