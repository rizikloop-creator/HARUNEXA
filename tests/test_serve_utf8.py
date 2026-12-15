from types import SimpleNamespace

import pytest

from training.serve import HarunexaEngine, InvalidGeneratedUtf8


def engine_with_byte_decoder():
    engine = object.__new__(HarunexaEngine)
    engine.tokenizer = None
    return engine


def to_byte_tokens(text):
    return [byte + 1 for byte in text.encode("utf-8")]


def test_byte_decoder_preserves_valid_portuguese_utf8():
    engine = engine_with_byte_decoder()
    assert engine.decode(to_byte_tokens("Olá, ação, coração!")) == "Olá, ação, coração!"


def test_byte_decoder_rejects_incomplete_utf8_instead_of_replacing():
    engine = engine_with_byte_decoder()
    with pytest.raises(InvalidGeneratedUtf8) as caught:
        engine.decode([0xC3 + 1])
    assert caught.value.start == 0
    assert caught.value.end == 1
    assert "unexpected end of data" in caught.value.reason


def test_byte_decoder_stops_at_eos():
    engine = engine_with_byte_decoder()
    assert engine.decode(to_byte_tokens("resposta") + [0, 0xFF]) == "resposta"


def test_byte_decoder_rejects_token_outside_byte_vocabulary():
    engine = engine_with_byte_decoder()
    with pytest.raises(ValueError, match="outside vocabulary"):
        engine.decode([258])
