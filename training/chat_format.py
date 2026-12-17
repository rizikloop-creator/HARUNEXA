"""Canonical text template shared by HARUNEXA inference and SFT training."""
from __future__ import annotations

MAX_MESSAGES = 24
SYSTEM_PROMPT = (
    "Você é HARUNEXA, um modelo de linguagem experimental próprio. "
    "Responda em português brasileiro quando adequado. Seja útil e honesto; "
    "não invente fatos e admita quando não souber."
)
ROLE_NAMES = {"system": "INSTRUÇÕES", "user": "USUÁRIO", "assistant": "HARUNEXA"}
OMITTED_HISTORY_MARKER = "[turnos anteriores omitidos]"
TRUNCATED_MESSAGE_MARKER = " …[mensagem truncada]"


def _prepare_messages(
    messages: list[dict[str, str]],
    max_messages: int = MAX_MESSAGES,
) -> tuple[str, list[dict[str, str]], bool, bool]:
    """Validate the conversation and retain recent, complete user/assistant turns."""
    if not isinstance(messages, list):
        raise TypeError("messages must be a list")
    if not isinstance(max_messages, int) or isinstance(max_messages, bool) or max_messages < 1:
        raise ValueError("max_messages must be a positive integer")

    system_text: str | None = None
    conversation: list[dict[str, str]] = []
    for index, item in enumerate(messages):
        if not isinstance(item, dict):
            raise ValueError(f"messages[{index}] must be an object")
        role, content = item.get("role"), item.get("content")
        if role not in ROLE_NAMES:
            raise ValueError(f"messages[{index}].role is unsupported")
        if not isinstance(content, str) or not content.strip():
            raise ValueError(f"messages[{index}].content must be non-empty text")

        if role == "system":
            if index != 0 or system_text is not None:
                raise ValueError("a single system message is allowed, and it must be first")
            system_text = content.strip()
            continue

        expected_role = "user" if not conversation or conversation[-1]["role"] == "assistant" else "assistant"
        if role != expected_role:
            raise ValueError(
                f"messages[{index}].role must be {expected_role} to preserve user/assistant turn order"
            )
        conversation.append({"role": role, "content": content.strip()})

    start = max(0, len(conversation) - max_messages)
    # Conversation indices alternate user/assistant. If the cap cuts at an
    # assistant message, advance to the next user to avoid an orphaned reply.
    if start % 2:
        start += 1
    if start >= len(conversation) and conversation:
        # A cap of one message cannot retain a complete exchange; keep the
        # newest complete pair, even though it uses two messages.
        start = max(0, len(conversation) - 2)
    selected = conversation[start:]
    return (
        system_text or SYSTEM_PROMPT,
        selected,
        start > 0,
        system_text is not None,
    )


def _render_prompt(
    system_text: str,
    conversation: list[dict[str, str]],
    *,
    explicit_system: bool,
    omitted_history: bool = False,
) -> str:
    sections = [f"INSTRUÇÕES:\n{system_text}"] if explicit_system else [system_text]
    if omitted_history:
        sections.append(OMITTED_HISTORY_MARKER)
    for item in conversation:
        sections.append(f"{ROLE_NAMES[item['role']]}:\n{item['content']}")
    sections.append("HARUNEXA:")
    return "\n\n".join(sections)


def format_prompt(messages: list[dict[str, str]], max_messages: int = MAX_MESSAGES) -> str:
    """Format recent complete exchanges and leave the assistant prefix open."""
    system_text, conversation, omitted, explicit_system = _prepare_messages(messages, max_messages)
    return _render_prompt(
        system_text,
        conversation,
        explicit_system=explicit_system,
        omitted_history=omitted,
    )


def encode_bounded_prompt(
    messages: list[dict[str, str]],
    encode,
    max_tokens: int,
    *,
    byte_level: bool = False,
) -> list[int]:
    """Fit a conversation without discarding useful context prematurely.

    Old exchanges are shortened first, then removed as complete user/assistant
    pairs only when necessary. The current user request is kept whole whenever
    possible; if the total prompt still cannot fit, the system text is shortened
    explicitly before the current request itself is truncated.
    """
    if not isinstance(max_tokens, int) or isinstance(max_tokens, bool) or max_tokens < 1:
        raise ValueError("max_tokens must be a positive integer")

    system_text, selected, omitted, explicit_system = _prepare_messages(messages, MAX_MESSAGES)
    has_current_user = bool(selected and selected[-1]["role"] == "user")
    current_user = selected[-1] if has_current_user else None
    history = selected[:-1] if has_current_user else selected[:]

    def render(
        history_items: list[dict[str, str]],
        user_item: dict[str, str] | None,
        was_omitted: bool,
        selected_system: str = system_text,
    ) -> str:
        visible = list(history_items)
        if user_item is not None:
            visible.append(user_item)
        return _render_prompt(
            selected_system,
            visible,
            explicit_system=explicit_system,
            omitted_history=was_omitted,
        )

    if current_user is None:
        encoded = encode(render(history, None, omitted))
        return encoded if len(encoded) <= max_tokens else encoded[-max_tokens:]

    def shrink_history(items: list[dict[str, str]], char_limit: int) -> list[dict[str, str]]:
        shortened = []
        recent_pair_start = max(0, len(items) - 2)
        for index, item in enumerate(items):
            text = item["content"]
            # Keep the latest prior exchange intact. In older exchanges, user
            # statements are the primary source of facts; shorten assistant
            # replies more aggressively because they often restate that input.
            if index < recent_pair_start:
                item_limit = char_limit if item["role"] == "user" else max(8, char_limit // 3)
                if len(text) > item_limit:
                    prefix = text[:item_limit].rstrip()
                    text = (prefix + TRUNCATED_MESSAGE_MARKER) if prefix else "[trecho anterior omitido]"
            shortened.append({"role": item["role"], "content": text})
        return shortened

    # Preserve every available exchange while possible, shortening only old
    # message text. This retains facts from older turns that may answer the
    # current question instead of dropping them merely because the prompt is long.
    while history:
        full = encode(render(history, current_user, omitted))
        if len(full) <= max_tokens:
            return full

        largest_message = max((len(item["content"]) for item in history), default=0)
        low, high = 1, largest_message
        best_tokens: list[int] | None = None
        while low <= high:
            middle = (low + high) // 2
            candidate_history = shrink_history(history, middle)
            candidate = encode(render(candidate_history, current_user, omitted))
            if len(candidate) <= max_tokens:
                best_tokens = candidate
                low = middle + 1
            else:
                high = middle - 1
        if best_tokens is not None:
            return best_tokens

        if len(history) >= 2:
            history = history[2:]
            omitted = True
        else:
            history = []
            omitted = True

    # Keep the current question whole whenever possible. Shorten system text
    # only as much as needed to make room, and mark that reduction explicitly.
    full_prompt = encode(render([], current_user, omitted))
    if len(full_prompt) <= max_tokens:
        return full_prompt

    def system_variant(char_limit: int) -> str:
        if char_limit >= len(system_text):
            return system_text
        if char_limit <= 0:
            return "HARUNEXA"
        prefix = system_text[:char_limit].rstrip()
        return prefix + " …[instruções reduzidas]"

    low, high = 0, len(system_text)
    best_tokens: list[int] | None = None
    while low <= high:
        middle = (low + high) // 2
        candidate = encode(render([], current_user, omitted, system_variant(middle)))
        if len(candidate) <= max_tokens:
            best_tokens = candidate
            low = middle + 1
        else:
            high = middle - 1
    if best_tokens is not None:
        return best_tokens

    # Tiny experimental windows may not fit the whole user message even after
    # system reduction. Preserve the role envelope and end-of-prompt marker,
    # truncating only at Unicode character boundaries.
    min_system = system_text[:min(16, len(system_text))].rstrip()
    user_text = current_user["content"]
    marker = TRUNCATED_MESSAGE_MARKER

    def candidate_prompt(prefix: str, with_marker: bool) -> str:
        text = prefix.rstrip() + (marker if with_marker else "")
        return render([], {"role": "user", "content": text}, omitted, min_system)

    with_marker = len(encode(candidate_prompt("", True))) <= max_tokens
    low, high = 0, len(user_text)
    while low < high:
        middle = (low + high + 1) // 2
        if len(encode(candidate_prompt(user_text[:middle], with_marker))) <= max_tokens:
            low = middle
        else:
            high = middle - 1
    fitted = encode(candidate_prompt(user_text[:low], with_marker))
    if fitted and len(fitted) <= max_tokens:
        return fitted

    # Last-resort compatibility for diagnostic checkpoints too small for the
    # ordinary chat envelope. These checkpoints are not eligible for release.
    return encode(user_text[:max_tokens])[:max_tokens]
