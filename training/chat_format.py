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
