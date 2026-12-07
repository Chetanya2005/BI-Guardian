import unittest
from unittest.mock import patch, MagicMock
from app import config
from app.models import Alert
from app.ai import explainer


def make_alert():
    return Alert(module="refresh", severity="critical", item_name="Sales Dataset",
                 message="Refresh failed", raw_error="InvalidCredentials")


class TestExplainer(unittest.TestCase):
    def setUp(self):
        explainer._AI_FAILED_AT = 0.0
        explainer._CACHE.clear()

    def test_rules_when_ai_off(self):
        with patch.object(config, "USE_AI", False):
            a = explainer.explain(make_alert())
        self.assertIn("credentials", a.explanation.lower())

    def test_gemini_success(self):
        fake = MagicMock()
        fake.json.return_value = {"candidates": [{"content": {"parts": [
            {"text": '{"explanation": "Login expired.", "action": "Update credentials."}'}]}}]}
        with patch.object(config, "USE_AI", True), \
             patch.object(config, "AI_PROVIDER", "gemini"), \
             patch.object(config, "GEMINI_API_KEY", "x"), \
             patch("app.ai.explainer.requests.post", return_value=fake):
            a = explainer.explain(make_alert())
        self.assertEqual(a.explanation, "Login expired.")

    def test_fallback_when_ai_fails(self):
        with patch.object(config, "USE_AI", True), \
             patch.object(config, "AI_PROVIDER", "gemini"), \
             patch.object(config, "GEMINI_API_KEY", "x"), \
             patch("app.ai.explainer.requests.post", side_effect=Exception("blocked")):
            a = explainer.explain(make_alert())
        self.assertIn("credentials", a.explanation.lower())   # rule-based fallback


if __name__ == "__main__":
    unittest.main()


class TestRetryAndCache(unittest.TestCase):
    def setUp(self):
        explainer._AI_FAILED_AT = 0.0
        explainer._CACHE.clear()

    def test_retry_then_success_and_cache(self):
        busy = MagicMock(status_code=503)
        ok = MagicMock(status_code=200)
        ok.json.return_value = {"candidates": [{"content": {"parts": [
            {"text": '{"explanation": "E", "action": "A"}'}]}}]}
        explainer._CACHE.clear()
        with patch.object(config, "USE_AI", True), \
             patch.object(config, "AI_PROVIDER", "gemini"), \
             patch.object(config, "GEMINI_API_KEY", "x"), \
             patch("app.ai.explainer.time.sleep"), \
             patch("app.ai.explainer.requests.post", side_effect=[busy, ok]) as post:
            a1 = explainer.explain(make_alert())
            a2 = explainer.explain(make_alert())      # should come from cache
        self.assertEqual(a1.explanation, "E")
        self.assertEqual(a2.explanation, "E")
        self.assertEqual(post.call_count, 2)          # 1 busy + 1 ok, no 3rd call


class TestCircuitBreaker(unittest.TestCase):
    def setUp(self):
        explainer._AI_FAILED_AT = 0.0
        explainer._CACHE.clear()

    def test_ai_called_only_once_when_failing(self):
        with patch.object(config, "USE_AI", True), \
             patch.object(config, "AI_PROVIDER", "gemini"), \
             patch.object(config, "GEMINI_API_KEY", "x"), \
             patch("app.ai.explainer.requests.post", side_effect=Exception("timeout")) as post:
            for _ in range(5):
                explainer.explain(make_alert())
        self.assertEqual(post.call_count, 1)   # other 4 alerts skip the AI
