"""Canonical text template shared by HARUNEXA inference and SFT training."""
from __future__ import annotations

MAX_MESSAGES = 24
SYSTEM_PROMPT = (
    "Você é HARUNEXA, um modelo de linguagem experimental próprio. "
    "Responda em português brasileiro quando adequado. Seja útil e honesto; "
    "não invente fatos e admita quando não souber."
)
ROLE_NAMES = {"system": "INSTRUÇÕES", "user": "USUÁRIO", "assistant": "HARUNEXA"}


def format_prompt(messages: list[dict[str, str]], max_messages: int = MAX_MESSAGES) -> str:
    """Format prior turns and leave the assistant prefix open for generation."""
    if not isinstance(messages, list):
        raise TypeError("messages must be a list")
    if max_messages < 1:
        raise ValueError("max_messages must be positive")
    selected = messages[-max_messages:]
    # Explicit system instructions supersede the default prompt instead of duplicating it.
    has_system = any(isinstance(item, dict) and item.get("role") == "system" for item in selected)
    sections = [] if has_system else [SYSTEM_PROMPT]
    for index, item in enumerate(selected):
        if not isinstance(item, dict):
            raise ValueError(f"messages[{index}] must be an object")
        role, content = item.get("role"), item.get("content")
        if role not in ROLE_NAMES:
            raise ValueError(f"messages[{index}].role is unsupported")
        if not isinstance(content, str) or not content.strip():
            raise ValueError(f"messages[{index}].content must be non-empty text")
        sections.append(f"{ROLE_NAMES[role]}:\n{content.strip()}")
    sections.append("HARUNEXA:")
    return "\n\n".join(sections)


def encode_bounded_prompt(
    messages: list[dict[str, str]],
    encode,
    max_tokens: int,
    *,
    byte_level: bool = False,
) -> list[int]:
    """Encode the canonical chat prompt and trim it consistently for training/inference.

    The truncation preserves an instruction prefix and the most recent conversation
    tail. Byte-level prompts are clipped only on Unicode code-point boundaries.
    """
    if max_tokens < 1:
        raise ValueError("max_tokens must be positive")
    serialized = format_prompt(messages)
    token_ids = encode(serialized)
    if len(token_ids) <= max_tokens:
        return token_ids

    marker = "\\n[contexto anterior omitido]\\n"
    marker_ids = encode(marker)
    remaining = max_tokens - len(marker_ids)
    if remaining < 2:
        if byte_level:
            tail = serialized
            while tail and len(encode(tail)) > max_tokens:
                tail = tail[1:]
            return encode(tail)
        return token_ids[-max_tokens:]

    head_budget = max(1, remaining // 3)
    tail_budget = remaining - head_budget

    if byte_level:
        head_text = serialized
        while head_text and len(encode(head_text)) > head_budget:
            head_text = head_text[:-1]
        tail_text = serialized
        while tail_text and len(encode(tail_text)) > tail_budget:
            tail_text = tail_text[1:]
        result = encode(head_text + marker + tail_text)
        while len(result) > max_tokens and (head_text or tail_text):
            if len(head_text) > len(tail_text):
                head_text = head_text[:-1]
            else:
                tail_text = tail_text[1:]
            result = encode(head_text + marker + tail_text)
        return result

    head = token_ids[:head_budget]
    tail = token_ids[-tail_budget:]
    result = head + marker_ids + tail
    while len(result) > max_tokens:
        if len(head) > len(tail):
            head = head[:-1]
        else:
            tail = tail[1:]
        result = head + marker_ids + tail
    return result
