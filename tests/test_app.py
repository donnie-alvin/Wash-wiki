import os
import unittest
from unittest.mock import patch

from api import app as api_app
from api import runtime as api_runtime


class AppTests(unittest.TestCase):
    def setUp(self):
        self.client = api_app.app.test_client()
        api_runtime.known_sessions.clear()

    def test_index_endpoint_renders_template_from_repo_root_import(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Wash Wiki Chat", response.data)
        self.assertIn(b"quick-reply-btn", response.data)

    @patch.object(api_app, "ensure_session_started")
    @patch.object(api_app, "log_event")
    @patch.object(api_app.flow_manager, "process_message")
    def test_message_endpoint_returns_is_ai_for_ai_handled_reply(
        self,
        mock_process_message,
        mock_log_event,
        mock_ensure_session_started,
    ):
        del mock_ensure_session_started
        mock_process_message.return_value = {
            "short": "AI reply",
            "steps": None,
            "warning": None,
            "follow_up": None,
            "language": "en",
            "intent_id": None,
            "is_fallback": False,
            "is_escalation": False,
            "is_ai": True,
            "topic_menu": None,
        }

        response = self.client.post(
            "/message",
            json={"session_id": "session-ai-api-2", "user_message": "something unrelated"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.get_json()["is_ai"])
        mock_log_event.assert_any_call("intent_not_matched", "session-ai-api-2")
        mock_log_event.assert_any_call("ai_response", "session-ai-api-2", language="en")

    def test_index_route_renders_from_api_templates_directory(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(os.path.isabs(api_app.app.template_folder))
        self.assertTrue(api_app.app.template_folder.endswith("api/templates"))

    def test_favicon_route_serves_static_icon(self):
        response = self.client.get("/favicon.ico")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "image/svg+xml")
        self.assertIn(b"<svg", response.data)

    @patch("api.app.get_language_suggestion", return_value={"language": "en"})
    def test_eligible_prediction_adds_optional_suggestion_only(self, mock_suggestion):
        response = self.client.post(
            "/message",
            json={
                "session_id": "session-langid-different",
                "user_message": "What is sanitation?",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["language"], "shona")
        self.assertEqual(response.get_json()["language_suggestion"], {"language": "en"})

    @patch("api.app.get_language_suggestion", return_value={"language": "shona"})
    def test_eligible_prediction_same_language_is_silent(self, mock_suggestion):
        response = self.client.post(
            "/message",
            json={
                "session_id": "session-langid-same",
                "user_message": "What is sanitation?",
            },
        )

        self.assertNotIn("language_suggestion", response.get_json())

    @patch("api.app.get_language_suggestion")
    def test_suppressed_turn_does_not_invoke_predictor(self, mock_suggestion):
        for user_message in ("Hello!!!", "speak English", "Water Safety", "I am in an emergency"):
            self.client.post(
                "/message",
                json={"session_id": "session-langid-suppressed", "user_message": user_message},
            )

        mock_suggestion.assert_not_called()

    @patch("api.app.get_language_suggestion")
    def test_pending_followup_does_not_invoke_predictor(self, mock_suggestion):
        first = self.client.post(
            "/message",
            json={
                "session_id": "session-langid-followup",
                "user_message": "Can I drink river water?",
            },
        )
        second = self.client.post(
            "/message",
            json={
                "session_id": "session-langid-followup",
                "user_message": "clear",
            },
        )

        self.assertTrue(first.status_code == 200)
        self.assertTrue(second.status_code == 200)
        mock_suggestion.assert_not_called()

    def test_disabled_or_absent_model_keeps_old_response_contract(self):
        with patch.dict(
            "os.environ",
            {"WASHWIKI_LANGID_ENABLED": "0", "WASHWIKI_LANGID_MODEL_DIR": "/missing"},
            clear=False,
        ):
            response = self.client.post(
                "/message",
                json={
                    "session_id": "session-langid-disabled",
                    "user_message": "What is sanitation?",
                },
            )

        body = response.get_json()
        self.assertNotIn("language_suggestion", body)
        self.assertEqual(body["language"], "shona")


if __name__ == "__main__":
    unittest.main()
