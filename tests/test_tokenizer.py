import tempfile
import unittest
from pathlib import Path

from training.data import decode_tokens, encode_text
from training.tokenizer import BASE_VOCAB_SIZE, ByteBPETokenizer


def legacy_reference_train(texts, vocab_size, min_frequency):
    """Small reference for the pre-dedup BPE algorithm used in regression tests."""
    sequences = [
        [byte + 1 for byte in text.encode("utf-8")]
        for text in texts
        if text
    ]
    merges = []
    while BASE_VOCAB_SIZE + len(merges) < vocab_size:
        counts = {}
        for sequence in sequences:
            for pair in zip(sequence, sequence[1:]):
                counts[pair] = counts.get(pair, 0) + 1
        if not counts:
            break
        best_count = max(counts.values())
        if best_count < min_frequency:
            break
        best_pair = min(pair for pair, count in counts.items() if count == best_count)
        new_id = BASE_VOCAB_SIZE + len(merges)
        merges.append(best_pair)
        updated = []
        for sequence in sequences:
            result = []
            index = 0
            while index < len(sequence):
                if index + 1 < len(sequence) and (sequence[index], sequence[index + 1]) == best_pair:
                    result.append(new_id)
                    index += 2
                else:
                    result.append(sequence[index])
                    index += 1
            updated.append(result)
        sequences = updated
    return ByteBPETokenizer(merges)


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

    def test_weighted_dedup_matches_pre_optimization_training(self):
        texts = [
            "casa coração",
            "casa coração",
            "ação e educação",
            "ação e educação",
            "ação e educação",
            "texto repetido " * 4,
            "texto repetido " * 4,
            "aabababab",
            "aabababab",
            "emoji 🎮",
            "",
        ]
        expected = legacy_reference_train(texts, vocab_size=340, min_frequency=2)
        actual = ByteBPETokenizer.train(texts, vocab_size=340, min_frequency=2)
        self.assertEqual(actual.to_dict(), expected.to_dict())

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
