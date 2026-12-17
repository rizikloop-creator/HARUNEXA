import unittest

from training.chat_format import (
    OMITTED_HISTORY_MARKER,
    TRUNCATED_MESSAGE_MARKER,
    encode_bounded_prompt,
    format_prompt,
)


def encode_utf8(text: str) -> list[int]:
    return list(text.encode("utf-8"))


def decode_utf8(tokens: list[int]) -> str:
    return bytes(tokens).decode("utf-8")


class ChatFormatTests(unittest.TestCase):
    def test_format_keeps_system_and_recent_complete_exchanges(self):
        messages = [{"role": "system", "content": "Lembre das regras."}]
        for index in range(15):
            messages.extend([
                {"role": "user", "content": f"Pergunta {index}"},
                {"role": "assistant", "content": f"Resposta {index}"},
            ])
        prompt = format_prompt(messages, max_messages=4)
        self.assertIn("INSTRUÇÕES:\nLembre das regras.", prompt)
        self.assertNotIn("Pergunta 0", prompt)
        self.assertIn("Pergunta 13", prompt)
        self.assertIn("Resposta 14", prompt)
        self.assertTrue(prompt.endswith("HARUNEXA:"))

    def test_format_never_starts_with_orphaned_assistant(self):
        messages = [
            {"role": "user", "content": "Antiga"},
            {"role": "assistant", "content": "Resposta antiga"},
            {"role": "user", "content": "Nova"},
            {"role": "assistant", "content": "Resposta nova"},
            {"role": "user", "content": "Atual"},
        ]
        prompt = format_prompt(messages, max_messages=2)
        self.assertIn("USUÁRIO:\nAtual", prompt)
        self.assertNotIn("HARUNEXA:\nResposta antiga", prompt)

    def test_rejects_invalid_turn_order_and_nonleading_system(self):
        with self.assertRaisesRegex(ValueError, "must be assistant"):
            format_prompt([
                {"role": "user", "content": "Oi"},
                {"role": "user", "content": "Tudo bem?"},
            ])
        with self.assertRaisesRegex(ValueError, "must be first"):
            format_prompt([
                {"role": "user", "content": "Oi"},
                {"role": "system", "content": "Regra"},
            ])

    def test_bounded_prompt_preserves_recent_context_not_old_prefix(self):
        messages = [
            {"role": "user", "content": "Meu protocolo é AB-12345 e eu gosto de documentar tudo."},
            {"role": "assistant", "content": "Entendi: seu protocolo é AB-12345 e você gosta de documentar tudo."},
            {"role": "user", "content": "A atualização mais recente foi feita na versão 2.1."},
            {"role": "assistant", "content": "Entendido: a versão mais recente é a 2.1."},
            {"role": "user", "content": "Qual protocolo eu informei?"},
        ]
        tokens = encode_bounded_prompt(messages, encode_utf8, 390)
        prompt = decode_utf8(tokens)
        self.assertLessEqual(len(tokens), 390)
        self.assertIn("AB-12345", prompt)
        self.assertIn("Qual protocolo eu informei?", prompt)
        self.assertNotIn("documentar tudo", prompt)
        self.assertIn(TRUNCATED_MESSAGE_MARKER, prompt)

    def test_long_portuguese_user_text_truncates_without_breaking_utf8(self):
        messages = [{"role": "user", "content": "Árvore de ação: " + "ação " * 200}]
        tokens = encode_bounded_prompt(messages, encode_utf8, 300)
        prompt = decode_utf8(tokens)
        self.assertLessEqual(len(tokens), 300)
        self.assertTrue(prompt.startswith("Você é HARUNEXA"))
        self.assertIn("Árvore de ação:", prompt)
        self.assertIn(TRUNCATED_MESSAGE_MARKER, prompt)


if __name__ == "__main__":
    unittest.main()
