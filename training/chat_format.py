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
    """Encode the canonical chat prompt, prioritizing the latest user turn.

    When context is short, the current user message and open assistant suffix are
    preserved first. The earlier system/history prefix is shortened before the
    latest request. Byte-level trimming operates on Unicode characters.
    """
    if max_tokens < 1:
        raise ValueError("max_tokens must be positive")
    serialized = format_prompt(messages)
    token_ids = encode(serialized)
    if len(token_ids) <= max_tokens:
        return token_ids

    user_marker = "USUÁRIO:\n"
    assistant_suffix = "\n\nHARUNEXA:"
    user_start = serialized.rfind(user_marker)
    if user_start < 0:
        # Defensive fallback for a future prompt format without a user label.
        return token_ids[-max_tokens:]

    prefix = serialized[:user_start].rstrip()
    user_body = serialized[user_start + len(user_marker):]
    if user_body.endswith(assistant_suffix):
        user_body = user_body[:-len(assistant_suffix)]

    def fit_prefix(value: str, budget: int) -> str:
        if budget <= 0:
            return ""
        if len(encode(value)) <= budget:
            return value
        low, high = 0, len(value)
        while low < high:
            middle = (low + high + 1) // 2
            if len(encode(value[:middle])) <= budget:
                low = middle
            else:
                high = middle - 1
        candidate = value[:low]
        while candidate and len(encode(candidate)) > budget:
            candidate = candidate[:-1]
        return candidate

    # Keep as much of the latest user message as the context allows.
    fixed_tail = user_marker + assistant_suffix
    fixed_cost = len(encode(fixed_tail))
    if fixed_cost >= max_tokens:
        # Tiny smoke-test contexts cannot hold the full role markers. Preserve
        # a UTF-8-safe prefix of the latest user text instead of failing; such
        # checkpoints are not eligible for conversational release.
        return encode(fit_prefix(user_body, max_tokens))
    body_budget = max_tokens - fixed_cost
    fitted_body = fit_prefix(user_body, body_budget)
    tail = user_marker + fitted_body + assistant_suffix

    # Add a compact omission marker only when the latest user turn still fits.
    marker = "\n[contexto anterior omitido]\n" if prefix else ""
    marker_cost = len(encode(marker)) if marker else 0
    while marker and len(encode(tail)) + marker_cost > max_tokens:
        marker = ""
        marker_cost = 0

    prefix_budget = max_tokens - len(encode(tail)) - marker_cost
    fitted_prefix = fit_prefix(prefix, prefix_budget)
    result_text = fitted_prefix + marker + tail
    result = encode(result_text)

    # Token merges at concatenation boundaries can change the count slightly.
    # Trim only earlier context first; if needed, trim the end of the user text.
    while len(result) > max_tokens and fitted_prefix:
        fitted_prefix = fitted_prefix[:-1]
        result_text = fitted_prefix + marker + tail
        result = encode(result_text)
    while len(result) > max_tokens and fitted_body:
        fitted_body = fitted_body[:-1]
        tail = user_marker + fitted_body + assistant_suffix
        result_text = fitted_prefix + marker + tail
        result = encode(result_text)
    if len(result) > max_tokens:
        raise ValueError("could not fit the latest user turn into the context window")
    return result
