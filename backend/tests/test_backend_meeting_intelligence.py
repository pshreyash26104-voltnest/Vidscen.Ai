import tempfile
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.store import clear_sessions, update_session
from vidscen_core.meeting_intelligence import (
    ActionItem,
    ActionItemsResult,
    KeyDecision,
    KeyDecisionsResult,
    MeetingInsights,
    MeetingSummary,
    OpenQuestion,
    OpenQuestionsResult,
)

SAMPLE_TRANSCRIPT = (
    "[00:05] Alice: Let's finalize the v2 release date.\n"
    "[00:20] Bob: Agreed, we will ship on May 15.\n"
    "[00:45] Alice: Bob, can you update the release checklist by Wednesday?\n"
    "[01:10] Carol: Do we have final pricing approved by finance yet?"
)


class BackendMeetingIntelligenceTests(unittest.TestCase):
    def setUp(self) -> None:
        clear_sessions()
        get_settings.cache_clear()
        self.tmpdir = tempfile.TemporaryDirectory()
        self.env_patcher = patch.dict(
            "os.environ",
            {
                "UPLOAD_DIR": self.tmpdir.name,
                "MISTRAL_API_KEY": "env-mistral-key",
                "MISTRAL_MODEL": "mistral-small-latest",
            },
            clear=False,
        )
        self.env_patcher.start()
        get_settings.cache_clear()
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.env_patcher.stop()
        get_settings.cache_clear()
        clear_sessions()
        self.tmpdir.cleanup()

    def _create_transcribed_session(self) -> str:
        upload = self.client.post(
            "/api/v1/sessions/upload",
            files={"file": ("sync.wav", b"audio", "audio/wav")},
        )
        session_id = upload.json()["session_id"]
        update_session(
            session_id,
            transcript=SAMPLE_TRANSCRIPT,
            language="en",
            status="transcribed",
        )
        return session_id

    def test_requires_transcribed_session_and_env_api_key(self) -> None:
        upload = self.client.post(
            "/api/v1/sessions/upload",
            files={"file": ("sync.wav", b"audio", "audio/wav")},
        )
        session_id = upload.json()["session_id"]

        for endpoint in (
            "summarize",
            "analyze",
            "summary",
            "decisions",
            "action-items",
            "open-questions",
        ):
            with self.subTest(endpoint=endpoint):
                missing_session = self.client.post(f"/api/v1/sessions/missing/{endpoint}")
                self.assertEqual(missing_session.status_code, 404)

                untranscribed = self.client.post(f"/api/v1/sessions/{session_id}/{endpoint}")
                self.assertEqual(untranscribed.status_code, 409)

        update_session(session_id, transcript=SAMPLE_TRANSCRIPT, status="transcribed")
        with patch.dict("os.environ", {"MISTRAL_API_KEY": ""}, clear=False):
            get_settings.cache_clear()
            no_key = self.client.post(f"/api/v1/sessions/{session_id}/analyze")
            self.assertEqual(no_key.status_code, 503)

    @patch("vidscen_core.meeting_intelligence.base.ChatMistralAI")
    def test_legacy_summarize_route_uses_mistral_meeting_intelligence(
        self, chat_cls: Mock
    ) -> None:
        session_id = self._create_transcribed_session()
        insights = MeetingInsights(
            summary=MeetingSummary(
                overview="Team confirmed the May 15 v2 release.",
                key_points=["Release confirmed for May 15"],
                topics=["Release planning"],
                timestamps=["[00:20]"],
            ),
            decisions=[
                KeyDecision(
                    decision="Ship v2 on May 15",
                    context="Release alignment",
                    owner="Bob",
                    timestamp="[00:20]",
                )
            ],
            action_items=[
                ActionItem(
                    task="Update the release checklist",
                    assignee="Bob",
                    due_date="Wednesday",
                    priority="high",
                    timestamp="[00:45]",
                )
            ],
            open_questions=[
                OpenQuestion(
                    question="Is final pricing approved by finance?",
                    owner="Carol",
                    timestamp="[01:10]",
                )
            ],
        )
        chat_cls.return_value.with_structured_output.return_value.invoke.return_value = insights

        resp = self.client.post(f"/api/v1/sessions/{session_id}/summarize")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["session_id"], session_id)
        self.assertEqual(data["title"], "Release planning")
        self.assertEqual(data["overview"], "Team confirmed the May 15 v2 release.")
        self.assertEqual(data["key_points"], ["Release confirmed for May 15"])
        self.assertIn("Ship v2 on May 15", data["decisions"][0])
        self.assertIn("[00:20]", data["decisions"][0])
        self.assertIn("Update the release checklist", data["action_items"][0])
        self.assertIn("Is final pricing approved by finance?", data["open_questions"][0])
        chat_cls.assert_called_once_with(
            api_key="env-mistral-key",
            model_name="mistral-small-latest",
            temperature=0.1,
        )

    @patch("vidscen_core.meeting_intelligence.base.ChatMistralAI")
    def test_analyze_and_granular_meeting_intelligence_routes(
        self, chat_cls: Mock
    ) -> None:
        session_id = self._create_transcribed_session()

        insights = MeetingInsights(
            summary=MeetingSummary(
                overview="Executive overview",
                key_points=["Point 1"],
                topics=["Release"],
                timestamps=["[00:05]"],
            ),
            decisions=[KeyDecision(decision="Ship May 15", owner="Bob", timestamp="[00:20]")],
            action_items=[
                ActionItem(
                    task="Update checklist",
                    assignee="Bob",
                    due_date="Wednesday",
                    priority="high",
                    timestamp="[00:45]",
                )
            ],
            open_questions=[
                OpenQuestion(
                    question="Pricing approved?",
                    owner="Carol",
                    timestamp="[01:10]",
                )
            ],
        )
        chat_cls.return_value.with_structured_output.return_value.invoke.return_value = insights
        analyze_resp = self.client.post(f"/api/v1/sessions/{session_id}/analyze")
        self.assertEqual(analyze_resp.status_code, 200)
        self.assertEqual(analyze_resp.json()["decisions"][0]["owner"], "Bob")
        self.assertEqual(analyze_resp.json()["action_items"][0]["due_date"], "Wednesday")

        chat_cls.return_value.with_structured_output.return_value.invoke.return_value = insights.summary
        summary_resp = self.client.post(f"/api/v1/sessions/{session_id}/summary")
        self.assertEqual(summary_resp.status_code, 200)
        self.assertEqual(summary_resp.json()["timestamps"], ["[00:05]"])

        chat_cls.return_value.with_structured_output.return_value.invoke.return_value = (
            KeyDecisionsResult(decisions=insights.decisions)
        )
        decisions_resp = self.client.post(f"/api/v1/sessions/{session_id}/decisions")
        self.assertEqual(decisions_resp.status_code, 200)
        self.assertEqual(decisions_resp.json()["decisions"][0]["timestamp"], "[00:20]")

        chat_cls.return_value.with_structured_output.return_value.invoke.return_value = (
            ActionItemsResult(action_items=insights.action_items)
        )
        actions_resp = self.client.post(f"/api/v1/sessions/{session_id}/action-items")
        self.assertEqual(actions_resp.status_code, 200)
        self.assertEqual(actions_resp.json()["action_items"][0]["priority"], "high")

        chat_cls.return_value.with_structured_output.return_value.invoke.return_value = (
            OpenQuestionsResult(open_questions=insights.open_questions)
        )
        questions_resp = self.client.post(f"/api/v1/sessions/{session_id}/open-questions")
        self.assertEqual(questions_resp.status_code, 200)
        self.assertEqual(questions_resp.json()["open_questions"][0]["owner"], "Carol")


if __name__ == "__main__":
    unittest.main()
