import json
import tempfile
import unittest
from pathlib import Path

from training.data import EOS_ID, decode_tokens, encode_text, load_token_stream


class ByteTokenizerTests(unittest.TestCase):
    def test_utf8_round_trip_and_eos(self):
        encoded = encode_text("Olá, HARUNEXA!")
        self.assertEqual(encoded[-1], EOS_ID)
        self.assertEqual(decode_tokens(encoded), "Olá, HARUNEXA!")

    def test_decoder_stops_at_eos(self):
        self.assertEqual(decode_tokens([ord("A") + 1, EOS_ID, ord("B") + 1]), "A")

    def test_decoder_rejects_invalid_utf8_instead_of_replacing_bytes(self):
        with self.assertRaises(UnicodeDecodeError):
            decode_tokens([0xC3 + 1])  # incomplete two-byte UTF-8 sequence

    def test_load_token_stream_reads_prepared_jsonl(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "train.jsonl"
            path.write_text(
                json.dumps({"text": "Primeiro texto."}) + "\n" +
                json.dumps({"text": "Segundo texto."}) + "\n",
                encoding="utf-8",
            )
            tokens = load_token_stream(path)
            self.assertEqual(tokens.count(EOS_ID), 2)
            self.assertGreater(len(tokens), 2)

    def test_invalid_json_reports_line_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.jsonl"
            path.write_text('{"text":"ok"}\nnot-json\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "line 2"):
                load_token_stream(path)

    def test_missing_text_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "missing.jsonl"
            path.write_text(json.dumps({"body": "no text field"}) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "line 1"):
                load_token_stream(path)


if __name__ == "__main__":
    unittest.main()
