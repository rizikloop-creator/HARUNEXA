"""Conservative Portuguese output sanity checks; never an automatic quality approval."""
from __future__ import annotations

import re
import unicodedata

_WORD_RE = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*", re.UNICODE)
_VOWELS = set("aeiou")
_ARCHAIC_LITERARY_MARKERS = {"elle", "ella", "flor", "pode", "pae", "annos", "cousa"}
_SPEAKER_LABEL_RE = re.compile(r"(?m)^\s*(?:CLEON|LYSIAS|MYSIAS|MYRTO|LYRTO)\.?\s*$", re.IGNORECASE)
_FUNCTION_WORDS = {
    "a", "à", "ao", "aos", "as", "às", "com", "como", "da", "das", "de",
    "do", "dos", "e", "é", "em", "entre", "era", "essa", "esse", "esta",
    "este", "eu", "foi", "for", "ha", "isso", "isto", "ja", "lhe", "mais",
    "mas", "me", "mesmo", "na", "nas", "nao", "nem", "no", "nos", "o",
    "os", "ou", "para", "pela", "pelas", "pelo", "pelos", "por", "que",
    "se", "sem", "ser", "seu", "sua", "suas", "seus", "também", "te",
    "tem", "um", "uma", "umas", "uns", "voce", "voces",
}


def _fold(value: str) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFD", value.casefold())
        if unicodedata.category(char) != "Mn"
    )


def analyze_portuguese_sanity(text: str) -> dict:
    """Flag obvious corruption/pseudo-language for review, without claiming fluency."""
    if not isinstance(text, str):
        raise TypeError("response must be a string")

    stripped = text.strip()
    flags: list[str] = []
    if not stripped:
        flags.append("empty_response")

    replacement_count = text.count("\ufffd")
    if replacement_count:
        flags.append("unicode_replacement_character")

    visible = [char for char in text if not char.isspace()]
    letters = [char for char in visible if unicodedata.category(char).startswith("L")]
    letter_ratio = len(letters) / len(visible) if visible else 0.0

    normalized_words = [_fold(word) for word in _WORD_RE.findall(text)]
    word_count = len(normalized_words)
    vowel_word_count = sum(any(char in _VOWELS for char in word) for word in normalized_words)
    vowel_word_ratio = vowel_word_count / word_count if word_count else 0.0
    function_word_count = sum(word in _FUNCTION_WORDS for word in normalized_words)
    function_word_ratio = function_word_count / word_count if word_count else 0.0
    unique_word_ratio = len(set(normalized_words)) / word_count if word_count else 0.0
    archaic_marker_count = sum(word in _ARCHAIC_LITERARY_MARKERS for word in normalized_words)
    dialogue_line_count = len(re.findall(r"(?m)^\s*--", text))
    has_speaker_labels = bool(_SPEAKER_LABEL_RE.search(text))

    max_consonant_run = 0
    for word in normalized_words:
        run = 0
        for char in word:
            if char.isalpha() and char not in _VOWELS and char not in "y":
                run += 1
                max_consonant_run = max(max_consonant_run, run)
            else:
                run = 0

    if len(visible) >= 24 and letter_ratio < 0.45:
        flags.append("low_letter_ratio")
    if word_count >= 12 and vowel_word_ratio < 0.70:
        flags.append("low_vowel_word_ratio")
    if word_count >= 20 and function_word_ratio < 0.015:
        flags.append("few_portuguese_function_words")
    if word_count >= 20 and unique_word_ratio < 0.25:
        flags.append("extreme_word_repetition")
    if max_consonant_run >= 6:
        flags.append("long_consonant_run")
    # Modern instruction tasks should not be answered with copied 19th-century play/dialogue style.
    # This contextual signal is not a general Portuguese grammar test.
    if (("«" in text or "»" in text) and archaic_marker_count >= 1) or (has_speaker_labels and (archaic_marker_count >= 1 or dialogue_line_count >= 2)):
        flags.append("literary_corpus_style_intrusion")

    severe = {
        "empty_response", "unicode_replacement_character", "low_letter_ratio",
        "low_vowel_word_ratio", "few_portuguese_function_words", "long_consonant_run", "literary_corpus_style_intrusion",
    }
    severe_count = sum(flag in severe for flag in flags)
    status = "likely_corrupt" if "empty_response" in flags or "literary_corpus_style_intrusion" in flags or severe_count >= 2 else (
        "human_review_required" if flags else "no_obvious_corruption"
    )
    return {
        "status": status,
        "flags": flags,
        "characters": len(text),
        "words": word_count,
        "letter_ratio": round(letter_ratio, 4),
        "vowel_word_ratio": round(vowel_word_ratio, 4),
        "portuguese_function_word_ratio": round(function_word_ratio, 4),
        "unique_word_ratio": round(unique_word_ratio, 4),
        "max_consonant_run": max_consonant_run,
        "replacement_characters": replacement_count,
        "note": "Heuristic only: absence of flags is not proof of Portuguese fluency, correctness, or instruction following.",
    }
