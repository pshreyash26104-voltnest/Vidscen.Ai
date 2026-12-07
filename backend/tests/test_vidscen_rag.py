import unittest
from unittest.mock import Mock, patch

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from vidscen_core.rag import (
    answer_question,
    build_qa_messages,
    chunk_transcript,
    create_embeddings,
    retrieve_relevant_chunks,
)


class RagTests(unittest.TestCase):
    def test_chunk_transcript_empty_and_invalid_inputs(self) -> None:
        self.assertEqual(chunk_transcript("   "), [])
        with self.assertRaises(ValueError):
            chunk_transcript("abc", size=0, overlap=0)
        with self.assertRaises(ValueError):
            chunk_transcript("abc", size=10, overlap=10)

    def test_chunk_transcript_prefers_newline_boundary(self) -> None:
        text = "line one\nline two\nline three\nline four"
        chunks = chunk_transcript(text, size=20, overlap=4)
        self.assertGreaterEqual(len(chunks), 2)
        self.assertTrue(chunks[0].endswith("line two"))

    def test_retrieve_relevant_chunks_validates_inputs(self) -> None:
        with self.assertRaises(ValueError):
            retrieve_relevant_chunks([1.0, 0.0], ["a"], [[1.0, 0.0]], top_k=0)
        with self.assertRaises(ValueError):
            retrieve_relevant_chunks([1.0, 0.0], ["a"], [[1.0, 0.0, 0.0]])

    def test_create_embeddings_handles_empty_and_valid_chunks(self) -> None:
        self.assertEqual(create_embeddings("test-key", []), [])
        with self.assertRaises(ValueError):
            create_embeddings("   ", ["chunk 1"])

    @patch("vidscen_core.rag.MistralAIEmbeddings")
    def test_create_embeddings_calls_mistral(self, embeddings_cls: Mock) -> None:
        embeddings_cls.return_value.embed_documents.return_value = [[0.1, 0.2]]
        vectors = create_embeddings("test-key", ["hello"])
        self.assertEqual(vectors, [[0.1, 0.2]])
        embeddings_cls.assert_called_once_with(api_key="test-key", model="mistral-embed")

    def test_build_qa_messages_limits_history_and_preserves_roles(self) -> None:
        history = [
            {"role": "user" if i % 2 == 0 else "assistant", "content": f"msg-{i}"}
            for i in range(10)
        ]
        messages = build_qa_messages(
            "What was decided?",
            ["[00:10] We decided to ship Friday."],
            history,
            max_history=4,
        )
        self.assertIsInstance(messages[0], SystemMessage)
        self.assertIn("[00:10] We decided to ship Friday.", messages[0].content)
        self.assertEqual([m.content for m in messages[1:-1]], ["msg-6", "msg-7", "msg-8", "msg-9"])
        self.assertIsInstance(messages[1], HumanMessage)
        self.assertIsInstance(messages[2], AIMessage)
        self.assertEqual(messages[-1].content, "What was decided?")

    @patch("vidscen_core.rag.ChatMistralAI")
    @patch("vidscen_core.rag.MistralAIEmbeddings")
    def test_answer_question_retrieves_context_and_returns_response(
        self, embeddings_cls: Mock, chat_cls: Mock
    ) -> None:
        embeddings_cls.return_value.embed_query.return_value = [1.0, 0.0]
        chat_cls.return_value.invoke.return_value = Mock(content="Launch is Friday [00:10].")

        answer = answer_question(
            api_key="test-key",
            question="When is launch?",
            transcript_chunks=["[00:10] Launch is Friday.", "[01:00] Lunch order."],
            transcript_vectors=[[1.0, 0.0], [0.0, 1.0]],
            history=[],
        )

        self.assertEqual(answer, "Launch is Friday [00:10].")
        invoked_messages = chat_cls.return_value.invoke.call_args.args[0]
        self.assertIn("[00:10] Launch is Friday.", invoked_messages[0].content)

    @patch("vidscen_core.rag.ChatMistralAI")
    @patch("vidscen_core.rag.MistralAIEmbeddings")
    def test_answer_question_rejects_non_text_response(
        self, embeddings_cls: Mock, chat_cls: Mock
    ) -> None:
        embeddings_cls.return_value.embed_query.return_value = [1.0, 0.0]
        chat_cls.return_value.invoke.return_value = Mock(content=[{"type": "text"}])

        with self.assertRaises(TypeError):
            answer_question(
                api_key="test-key",
                question="Summary?",
                transcript_chunks=["chunk"],
                transcript_vectors=[[1.0, 0.0]],
            )


if __name__ == "__main__":
    unittest.main()
