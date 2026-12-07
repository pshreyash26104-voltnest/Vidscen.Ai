import tempfile
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.store import clear_sessions, update_session

SAMPLE_TRANSCRIPT = (
    "[00:05] Alice: Let's finalize the v2 release date.\n"
    "[00:20] Bob: Agreed, we will ship on May 15.\n"
    "[01:10] Carol: Do we have final pricing approved by finance yet?"
)


class BackendQATests(unittest.TestCase):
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
                "MISTRAL_EMBED_MODEL": "mistral-embed",
                "RAG_CHUNK_SIZE": "60",
                "RAG_CHUNK_OVERLAP": "10",
                "RAG_TOP_K": "2",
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
            files={"file": ("qa.wav", b"audio", "audio/wav")},
        )
        session_id = upload.json()["session_id"]
        update_session(
            session_id,
            transcript=SAMPLE_TRANSCRIPT,
            language="en",
            status="transcribed",
        )
        return session_id

    def test_qa_error_states(self) -> None:
        missing = self.client.post("/api/v1/sessions/unknown/qa", json={"question": "When?"})
        self.assertEqual(missing.status_code, 404)

        upload = self.client.post(
            "/api/v1/sessions/upload",
            files={"file": ("qa.wav", b"audio", "audio/wav")},
        )
        session_id = upload.json()["session_id"]
        untranscribed = self.client.post(
            f"/api/v1/sessions/{session_id}/qa",
            json={"question": "When do we ship?"},
        )
        self.assertEqual(untranscribed.status_code, 409)

        update_session(session_id, transcript=SAMPLE_TRANSCRIPT, status="transcribed")
        blank_question = self.client.post(
            f"/api/v1/sessions/{session_id}/qa",
            json={"question": "   "},
        )
        self.assertEqual(blank_question.status_code, 422)

        with patch.dict("os.environ", {"MISTRAL_API_KEY": ""}, clear=False):
            get_settings.cache_clear()
            no_key = self.client.post(
                f"/api/v1/sessions/{session_id}/qa",
                json={"question": "When do we ship?"},
            )
            self.assertEqual(no_key.status_code, 503)

    @patch("vidscen_core.rag.ChatMistralAI")
    @patch("vidscen_core.rag.MistralAIEmbeddings")
    def test_qa_returns_timestamp_grounded_answer_and_caches_embeddings(
        self, embeddings_cls: Mock, chat_cls: Mock
    ) -> None:
        session_id = self._create_transcribed_session()

        def fake_embed_docs(chunks: list[str]) -> list[list[float]]:
            return [
                [1.0, 0.0] if "May 15" in chunk else [0.0, 1.0]
                for chunk in chunks
            ]

        embeddings_cls.return_value.embed_documents.side_effect = fake_embed_docs
        embeddings_cls.return_value.embed_query.side_effect = [
            [1.0, 0.0],
            [0.0, 1.0],
        ]
        chat_cls.return_value.invoke.side_effect = [
            Mock(content="The team agreed to ship v2 on May 15 [00:20]."),
            Mock(content="Carol asked if finance approved final pricing [01:10]."),
        ]

        first = self.client.post(
            f"/api/v1/sessions/{session_id}/qa",
            json={"question": "When is the v2 release date?"},
        )
        self.assertEqual(first.status_code, 200)
        first_data = first.json()
        self.assertEqual(first_data["session_id"], session_id)
        self.assertEqual(first_data["answer"], "The team agreed to ship v2 on May 15 [00:20].")
        self.assertEqual(first_data["timestamps"], ["[00:20]"])
        self.assertTrue(any("[00:20]" in src["timestamps"] for src in first_data["sources"]))
        self.assertEqual(len(first_data["history"]), 2)

        second = self.client.post(
            f"/api/v1/sessions/{session_id}/qa",
            json={"question": "What did Carol ask about?"},
        )
        self.assertEqual(second.status_code, 200)
        second_data = second.json()
        self.assertEqual(second_data["timestamps"], ["[01:10]"])
        self.assertEqual(len(second_data["history"]), 4)

        # Embeddings should be computed once per session transcript and reused.
        embeddings_cls.return_value.embed_documents.assert_called_once()

        # Second call should include prior Q&A turn in chat messages.
        second_messages = chat_cls.return_value.invoke.call_args_list[1].args[0]
        contents = [msg.content for msg in second_messages]
        self.assertIn("When is the v2 release date?", contents)

        history_resp = self.client.get(f"/api/v1/sessions/{session_id}/qa")
        self.assertEqual(history_resp.status_code, 200)
        self.assertEqual(len(history_resp.json()["history"]), 4)


if __name__ == "__main__":
    unittest.main()
