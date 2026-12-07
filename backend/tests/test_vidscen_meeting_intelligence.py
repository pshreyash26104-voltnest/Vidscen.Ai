import unittest
from unittest.mock import Mock, patch

from vidscen_core.meeting_intelligence import (
    ActionItem,
    ActionItemsResult,
    KeyDecision,
    KeyDecisionsResult,
    MeetingInsights,
    MeetingSummary,
    OpenQuestion,
    OpenQuestionsResult,
    analyze_meeting,
    extract_action_items,
    extract_key_decisions,
    extract_open_questions,
    generate_summary,
)

SAMPLE_TRANSCRIPT = (
    "[00:05] Alice: Let's finalize the v2 release date.\n"
    "[00:20] Bob: Agreed, we will ship on May 15.\n"
    "[00:45] Alice: Bob, can you update the release checklist by Wednesday?\n"
    "[01:10] Carol: Do we have final pricing approved by finance yet?"
)


class MeetingIntelligenceTests(unittest.TestCase):
    def test_rejects_empty_api_key_or_transcript(self) -> None:
        with self.assertRaises(ValueError):
            generate_summary("  ", SAMPLE_TRANSCRIPT)
        with self.assertRaises(ValueError):
            generate_summary("test-key", "   ")

    @patch("vidscen_core.meeting_intelligence.base.ChatMistralAI")
    def test_generate_summary_returns_meeting_summary(self, chat_cls: Mock) -> None:
        expected = MeetingSummary(
            overview="Team aligned on the May 15 v2 release date.",
            key_points=["Release date confirmed for May 15"],
            topics=["Release planning"],
            timestamps=["[00:20]"],
        )
        chat_cls.return_value.with_structured_output.return_value.invoke.return_value = (
            expected
        )

        result = generate_summary("test-key", SAMPLE_TRANSCRIPT)
        self.assertEqual(result, expected)
        chat_cls.return_value.with_structured_output.assert_called_once_with(
            MeetingSummary
        )

    @patch("vidscen_core.meeting_intelligence.base.ChatMistralAI")
    def test_extract_key_decisions_supports_dict_output(self, chat_cls: Mock) -> None:
        chat_cls.return_value.with_structured_output.return_value.invoke.return_value = {
            "decisions": [
                {
                    "decision": "Ship v2 on May 15",
                    "context": "Team aligned during release review",
                    "owner": "Bob",
                    "timestamp": "[00:20]",
                }
            ]
        }

        decisions = extract_key_decisions("test-key", SAMPLE_TRANSCRIPT)
        self.assertEqual(len(decisions), 1)
        self.assertIsInstance(decisions[0], KeyDecision)
        self.assertEqual(decisions[0].decision, "Ship v2 on May 15")
        self.assertEqual(decisions[0].timestamp, "[00:20]")

    @patch("vidscen_core.meeting_intelligence.base.ChatMistralAI")
    def test_extract_action_items_returns_items(self, chat_cls: Mock) -> None:
        expected = ActionItemsResult(
            action_items=[
                ActionItem(
                    task="Update the release checklist",
                    assignee="Bob",
                    due_date="Wednesday",
                    priority="high",
                    timestamp="[00:45]",
                )
            ]
        )
        chat_cls.return_value.with_structured_output.return_value.invoke.return_value = (
            expected
        )

        items = extract_action_items("test-key", SAMPLE_TRANSCRIPT)
        self.assertEqual(items, expected.action_items)

    @patch("vidscen_core.meeting_intelligence.base.ChatMistralAI")
    def test_extract_open_questions_returns_questions(self, chat_cls: Mock) -> None:
        expected = OpenQuestionsResult(
            open_questions=[
                OpenQuestion(
                    question="Is final pricing approved by finance?",
                    context="Raised before release sign-off",
                    owner="Carol",
                    timestamp="[01:10]",
                )
            ]
        )
        chat_cls.return_value.with_structured_output.return_value.invoke.return_value = (
            expected
        )

        questions = extract_open_questions("test-key", SAMPLE_TRANSCRIPT)
        self.assertEqual(questions, expected.open_questions)

    @patch("vidscen_core.meeting_intelligence.base.ChatMistralAI")
    def test_analyze_meeting_returns_complete_insights(self, chat_cls: Mock) -> None:
        expected = MeetingInsights(
            summary=MeetingSummary(overview="Summary", key_points=["Point 1"]),
            decisions=[KeyDecision(decision="Ship May 15")],
            action_items=[ActionItem(task="Update checklist", assignee="Bob")],
            open_questions=[OpenQuestion(question="Pricing approved?")],
        )
        chat_cls.return_value.with_structured_output.return_value.invoke.return_value = (
            expected
        )

        insights = analyze_meeting("test-key", SAMPLE_TRANSCRIPT)
        self.assertEqual(insights, expected)
        chat_cls.return_value.with_structured_output.assert_called_once_with(
            MeetingInsights
        )

    @patch("vidscen_core.meeting_intelligence.base.ChatMistralAI")
    def test_rejects_unexpected_structured_output_type(self, chat_cls: Mock) -> None:
        chat_cls.return_value.with_structured_output.return_value.invoke.return_value = (
            "raw string"
        )
        with self.assertRaises(TypeError):
            generate_summary("test-key", SAMPLE_TRANSCRIPT)


if __name__ == "__main__":
    unittest.main()
