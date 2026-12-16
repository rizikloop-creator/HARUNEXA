"""Security regression tests for the personal evaluation endpoint."""
import json
import os
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from training.serve import EngineConfigurationError, make_handler


class FakeEngine:
    quality_status = "not_conversation_validated"

    def health(self):
        return {"ready": True, "quality_status": self.quality_status, "generation_enabled": False}

    def generate(self, messages, options=None, *, allow_unvalidated_for_evaluation=False):
        if not allow_unvalidated_for_evaluation:
            raise EngineConfigurationError("public generation must not bypass the release gate")
        return {"response": "resposta de teste", "quality_status": self.quality_status}


class PersonalEndpointTests(unittest.TestCase):
    def setUp(self):
        self.old_token = os.environ.get("HARUNEXA_PERSONAL_TEST_TOKEN")
        os.environ["HARUNEXA_PERSONAL_TEST_TOKEN"] = "test-token-that-is-long-enough-123456"
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(
            FakeEngine(), {"*"}, rate_limit_per_minute=20
        ))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        if self.old_token is None:
            os.environ.pop("HARUNEXA_PERSONAL_TEST_TOKEN", None)
        else:
            os.environ["HARUNEXA_PERSONAL_TEST_TOKEN"] = self.old_token

    def post(self, path, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(self.url + path, data=json.dumps({
            "messages": [{"role": "user", "content": "Teste"}]
        }).encode(), headers=headers, method="POST")
        return urlopen(request)

    def test_personal_route_requires_token(self):
        with self.assertRaises(HTTPError) as caught:
            self.post("/personal-test")
        self.assertEqual(caught.exception.code, 404)

    def test_personal_route_marks_output_experimental(self):
        with self.post("/personal-test", "test-token-that-is-long-enough-123456") as response:
            body = json.loads(response.read())
        self.assertTrue(body["experimental"])
        self.assertTrue(body["personal_evaluation_only"])
        self.assertEqual(body["quality_status"], "not_conversation_validated")

    def test_public_route_does_not_enable_unvalidated_generation(self):
        with self.assertRaises(HTTPError) as caught:
            self.post("/generate")
        self.assertEqual(caught.exception.code, 503)


if __name__ == "__main__":
    unittest.main()
