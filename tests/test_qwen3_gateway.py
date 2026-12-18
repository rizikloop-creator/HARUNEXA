import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "qwen3_server"))

import gateway


class Qwen3GatewayTests(unittest.TestCase):
    def test_accepts_valid_openai_chat_request(self):
        payload = gateway.validate_chat_request({
            "model": "ignored-client-value",
            "messages": [
                {"role": "system", "content": "/no_think Responda em português."},
                {"role": "user", "content": "Explique fotossíntese."},
            ],
            "max_tokens": 500,
            "temperature": 0.7,
            "top_p": 0.8,
            "top_k": 20,
            "repeat_penalty": 1.05,
        })
        self.assertEqual(payload["model"], gateway.MODEL_ID)
        self.assertEqual(payload["max_tokens"], gateway.MAX_OUTPUT_TOKENS)
        self.assertEqual(payload["messages"][-1]["content"], "Explique fotossíntese.")
        self.assertEqual(payload["chat_template_kwargs"], {"enable_thinking": False})
        self.assertFalse(payload["stream"])

    def test_rejects_invalid_roles_and_missing_user(self):
        with self.assertRaises(ValueError):
            gateway.validate_chat_request({"messages": [{"role": "developer", "content": "X"}]})
        with self.assertRaises(ValueError):
            gateway.validate_chat_request({"messages": [{"role": "assistant", "content": "Olá"}]})

    def test_rejects_empty_messages_and_too_many_messages(self):
        with self.assertRaises(ValueError):
            gateway.validate_chat_request({"messages": []})
        messages = [{"role": "user", "content": "Olá"}] * (gateway.MAX_MESSAGES + 1)
        with self.assertRaises(ValueError):
            gateway.validate_chat_request({"messages": messages})

    def test_rejects_oversized_conversation_text(self):
        with self.assertRaises(ValueError):
            gateway.validate_chat_request({
                "messages": [{"role": "user", "content": "x" * (gateway.MAX_CHAT_CHARS + 1)}]
            })

    def test_restricts_browser_origin_to_the_github_pages_site(self):
        self.assertTrue(gateway.is_allowed_origin("https://rizikloop-creator.github.io"))
        self.assertFalse(gateway.is_allowed_origin("https://evil.example"))
        self.assertFalse(gateway.is_allowed_origin(None))
        self.assertFalse(gateway.is_allowed_origin("null"))

    def test_request_id_validation_rejects_untrusted_values(self):
        self.assertTrue(gateway.valid_request_id("chat-abc.123:retry"))
        self.assertFalse(gateway.valid_request_id(""))
        self.assertFalse(gateway.valid_request_id("../other"))
        self.assertFalse(gateway.valid_request_id("x" * 65))

    def test_idempotency_cache_reuses_only_successful_responses(self):
        with gateway.IDEMPOTENCY_CACHE_LOCK:
            gateway.IDEMPOTENCY_CACHE.clear()
        good_body = b'{"choices":[{"message":{"content":"Resposta concluida."}}]}'
        gateway.remember_completion("client-a", "request-1", "digest-a", 200, good_body, now=100)
        self.assertEqual(
            gateway.cached_completion("client-a", "request-1", "digest-a", now=101),
            (200, good_body)
        )
        gateway.remember_completion("client-a", "request-2", "digest-b", 503, b'{"error":"busy"}', now=100)
        gateway.remember_completion("client-a", "request-3", "digest-c", 200, b'{"choices":[]}', now=100)
        self.assertIsNone(gateway.cached_completion("client-a", "request-3", "digest-c", now=101))
        self.assertIsNone(gateway.cached_completion("client-a", "request-2", "digest-b", now=101))
        self.assertIsNone(gateway.cached_completion("client-a", "request-1", "digest-a", now=100 + gateway.IDEMPOTENCY_TTL_SECONDS + 1))
        self.assertIsNone(gateway.cached_completion("client-b", "request-1", "digest-a", now=101))
        with self.assertRaises(ValueError):
            gateway.cached_completion("client-a", "request-1", "different-digest", now=101)

    def test_idempotency_cache_is_bounded(self):
        with gateway.IDEMPOTENCY_CACHE_LOCK:
            gateway.IDEMPOTENCY_CACHE.clear()
        for index in range(gateway.IDEMPOTENCY_CACHE_LIMIT + 3):
            gateway.remember_completion("client-a", f"request-{index}", f"digest-{index}", 200, b'{"choices":[{"message":{"content":"ok"}}]}', now=100)
        self.assertEqual(len(gateway.IDEMPOTENCY_CACHE), gateway.IDEMPOTENCY_CACHE_LIMIT)
        self.assertIsNone(gateway.cached_completion("client-a", "request-0", "digest-0", now=101))
        self.assertIsNotNone(gateway.cached_completion("client-a", f"request-{gateway.IDEMPOTENCY_CACHE_LIMIT + 2}", f"digest-{gateway.IDEMPOTENCY_CACHE_LIMIT + 2}", now=101))

    def test_rate_limiter_enforces_per_key_window(self):
        limiter = gateway.RequestRateLimiter(maximum=2, window_seconds=10)
        self.assertTrue(limiter.allow("client-a", now=100))
        self.assertTrue(limiter.allow("client-a", now=101))
        self.assertFalse(limiter.allow("client-a", now=102))
        self.assertTrue(limiter.allow("client-b", now=102))
        self.assertTrue(limiter.allow("client-a", now=111))


if __name__ == "__main__":
    unittest.main()
