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
    """Encode a chat prompt, dropping oldest complete turns before truncating text.

    The newest user request is always prioritized. Recent prior turns are retained
    when they fit; older turns are removed as complete user/assistant pairs.
    Truncation operates on Unicode character boundaries, so UTF-8 text is never
    sliced in the middle of a multibyte character.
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
    ) -> str:
        visible = list(history_items)
        if user_item is not None:
            visible.append(user_item)
        return _render_prompt(
            system_text,
            visible,
            explicit_system=explicit_system,
            omitted_history=was_omitted,
        )

    # Retain the latest prior exchange whenever possible. Older exchanges are
    # removed first; never preserve only the beginning of a long conversation.
    while len(history) > 2:
        candidate = render(history, current_user, omitted)
        if len(encode(candidate)) <= max_tokens:
            return encode(candidate)
        history = history[2:]
        omitted = True

    candidate = render(history, current_user, omitted)
    encoded = encode(candidate)
    if len(encoded) <= max_tokens:
        return encoded

    if current_user is None:
        return encoded[-max_tokens:]

    content = current_user["content"]

    def fits_user(candidate_content: str, was_omitted: bool, keep_history: bool) -> bool:
        candidate_user = {"role": "user", "content": candidate_content}
        visible_history = history if keep_history else []
        return len(encode(render(visible_history, candidate_user, was_omitted))) <= max_tokens

    # First try to keep the latest previous exchange while shortening only the
    # newest user message. If that is impossible, retry with the history omitted.
    def fit_latest_user(keep_history: bool) -> list[int] | None:
        marker = TRUNCATED_MESSAGE_MARKER
        history_omitted = omitted or (not keep_history and bool(history))
        if not fits_user(marker.lstrip(), history_omitted, keep_history):
            marker = ""
        low, high = 0, len(content)
        while low < high:
            middle = (low + high + 1) // 2
            candidate_content = content[:middle].rstrip() + marker
            if fits_user(candidate_content, history_omitted, keep_history):
                low = middle
            else:
                high = middle - 1
        fitted_content = content[:low].rstrip() + marker
        while low > 0 and not fits_user(fitted_content, history_omitted, keep_history):
            low -= 1
            fitted_content = content[:low].rstrip() + marker
        if fits_user(fitted_content, history_omitted, keep_history):
            return encode(render(
                history if keep_history else [],
                {"role": "user", "content": fitted_content},
                history_omitted,
            ))
        return None

    with_history = fit_latest_user(keep_history=True)
    if with_history is not None:
        return with_history
    without_history = fit_latest_user(keep_history=False)
    if without_history is not None:
        return without_history

    # Compatibility for tiny smoke-test checkpoints that cannot fit the system
    # prompt and role markers. Such checkpoints remain ineligible for release.
    low, high = 0, len(content)
    while low < high:
        middle = (low + high + 1) // 2
        if len(encode(content[:middle])) <= max_tokens:
            low = middle
        else:
            high = middle - 1
    fallback = encode(content[:low])
    while len(fallback) > max_tokens and low > 0:
        low -= 1
        fallback = encode(content[:low])
    if len(fallback) > max_tokens:
        raise ValueError("could not fit the latest user message into the context window")
    return fallback
