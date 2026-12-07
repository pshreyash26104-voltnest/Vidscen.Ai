import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app
from app.store import clear_sessions, get_session, update_session


class BackendSessionsAndTranscriptionTests(unittest.TestCase):
    def setUp(self) -> None:
        clear_sessions()
        get_settings.cache_clear()
        self.tmpdir = tempfile.TemporaryDirectory()
        self.env_patcher = patch.dict(
            "os.environ",
            {
                "UPLOAD_DIR": self.tmpdir.name,
                "MAX_UPLOAD_MB": "1",
                "WHISPER_BACKEND": "faster-whisper",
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

    def test_app_import_does_not_load_pytorch_or_openai_whisper(self) -> None:
        backend_root = str(Path(__file__).resolve().parents[1])
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import sys, app.main; "
                    "assert 'torch' not in sys.modules, 'torch loaded on app.main import'; "
                    "assert 'whisper' not in sys.modules, 'whisper loaded on app.main import'; "
                    "assert 'faster_whisper' not in sys.modules, 'faster_whisper loaded on app.main import'"
                ),
            ],
            cwd=backend_root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr or proc.stdout)

    def test_root_and_health_endpoints(self) -> None:
        root_resp = self.client.get("/")
        self.assertEqual(root_resp.status_code, 200)
        self.assertEqual(root_resp.json()["health"], "/health")

        health_resp = self.client.get("/health")
        self.assertEqual(health_resp.status_code, 200)
        self.assertEqual(health_resp.json()["status"], "ok")

    def test_upload_validation_and_session_listing(self) -> None:
        bad_ext = self.client.post(
            "/api/v1/sessions/upload",
            files={"file": ("notes.txt", b"hello", "text/plain")},
        )
        self.assertEqual(bad_ext.status_code, 415)

        empty = self.client.post(
            "/api/v1/sessions/upload",
            files={"file": ("empty.mp3", b"", "audio/mpeg")},
        )
        self.assertEqual(empty.status_code, 400)

        oversized = self.client.post(
            "/api/v1/sessions/upload",
            files={"file": ("big.mp3", b"a" * (1024 * 1024 + 1), "audio/mpeg")},
        )
        self.assertEqual(oversized.status_code, 413)

        upload = self.client.post(
            "/api/v1/sessions/upload",
            files={"file": ("standup.mp3", b"fake-audio-bytes", "audio/mpeg")},
        )
        self.assertEqual(upload.status_code, 200)
        payload = upload.json()
        self.assertEqual(payload["filename"], "standup.mp3")
        self.assertEqual(payload["status"], "uploaded")
        self.assertNotIn("file_path", payload)
        self.assertNotIn("transcript_vectors", payload)

        listing = self.client.get("/api/v1/sessions")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(len(listing.json()), 1)
        self.assertEqual(listing.json()[0]["session_id"], payload["session_id"])

        detail = self.client.get(f"/api/v1/sessions/{payload['session_id']}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["session_id"], payload["session_id"])

        missing = self.client.get("/api/v1/sessions/does-not-exist")
        self.assertEqual(missing.status_code, 404)

    def test_upload_maximum_size_boundary_and_default_limit(self) -> None:
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("MAX_UPLOAD_MB", None)
            self.assertEqual(Settings(_env_file=None).max_upload_mb, 200)

        max_bytes = 1024 * 1024
        exact_limit = self.client.post(
            "/api/v1/sessions/upload",
            files={"file": ("exact.mp3", b"a" * max_bytes, "audio/mpeg")},
        )
        self.assertEqual(exact_limit.status_code, 200)
        self.assertEqual(len(list(Path(self.tmpdir.name).iterdir())), 1)

        over_limit = self.client.post(
            "/api/v1/sessions/upload",
            files={"file": ("over.mp3", b"a" * (max_bytes + 1), "audio/mpeg")},
        )
        self.assertEqual(over_limit.status_code, 413)
        self.assertIn("1 MB", over_limit.json()["detail"])
        # Rejected oversized upload must be cleaned up and not left in upload_dir.
        self.assertEqual(len(list(Path(self.tmpdir.name).iterdir())), 1)

    @patch("app.services.transcription._model")
    def test_transcribe_formats_faster_whisper_segments_with_timestamps(
        self, model_factory: Mock
    ) -> None:
        upload = self.client.post(
            "/api/v1/sessions/upload",
            files={"file": ("meeting.wav", b"audio", "audio/wav")},
        )
        session_id = upload.json()["session_id"]

        mock_model = Mock()
        mock_model.transcribe.return_value = (
            [
                SimpleNamespace(start=5.0, text=" Let's start the review."),
                SimpleNamespace(start=75.0, text=" Launch date is May 15."),
            ],
            SimpleNamespace(language="en", duration=90.0),
        )
        model_factory.return_value = mock_model

        response = self.client.post(f"/api/v1/sessions/{session_id}/transcribe")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["session_id"], session_id)
        self.assertEqual(data["language"], "en")
        self.assertEqual(
            data["text"],
            "[00:05] Let's start the review.\n[01:15] Launch date is May 15.",
        )

    @patch("app.services.transcription._model")
    def test_transcribe_rejects_empty_speech_and_resets_cached_rag_state(
        self, model_factory: Mock
    ) -> None:
        upload = self.client.post(
            "/api/v1/sessions/upload",
            files={"file": ("meeting.wav", b"audio", "audio/wav")},
        )
        session_id = upload.json()["session_id"]

        update_session(
            session_id,
            transcript="[00:00] Old transcript",
            transcript_chunks=["old"],
            transcript_vectors=[[1.0]],
            qa_history=[{"role": "user", "content": "old?"}],
        )

        mock_model = Mock()
        mock_model.transcribe.return_value = ([], SimpleNamespace(language="en", duration=0.0))
        model_factory.return_value = mock_model

        empty_resp = self.client.post(f"/api/v1/sessions/{session_id}/transcribe")
        self.assertEqual(empty_resp.status_code, 422)

        mock_model.transcribe.return_value = (
            [SimpleNamespace(start=10.0, text=" Fresh transcript.")],
            SimpleNamespace(language="en", duration=15.0),
        )
        ok_resp = self.client.post(f"/api/v1/sessions/{session_id}/transcribe")
        self.assertEqual(ok_resp.status_code, 200)

        stored = get_session(session_id)
        self.assertIsNotNone(stored)
        self.assertIsNone(stored["transcript_chunks"])
        self.assertIsNone(stored["transcript_vectors"])
        self.assertEqual(stored["qa_history"], [])

    @patch("app.services.transcription.transcribe_audio")
    def test_transcribe_supports_openai_whisper_backend(
        self, transcribe_audio_mock: Mock
    ) -> None:
        transcribe_audio_mock.return_value = "[00:02] Whisper core transcript."
        with patch.dict(
            "os.environ",
            {"WHISPER_BACKEND": "openai-whisper", "WHISPER_MODEL": "small"},
            clear=False,
        ):
            get_settings.cache_clear()
            upload = self.client.post(
                "/api/v1/sessions/upload",
                files={"file": ("lecture.m4a", b"audio", "audio/mp4")},
            )
            session_id = upload.json()["session_id"]
            response = self.client.post(f"/api/v1/sessions/{session_id}/transcribe")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["text"], "[00:02] Whisper core transcript.")
        transcribe_audio_mock.assert_called_once()
        called_path, called_model = transcribe_audio_mock.call_args.args
        self.assertIsInstance(called_path, Path)
        self.assertEqual(called_model, "small")

    def test_transcribe_missing_session_returns_404(self) -> None:
        resp = self.client.post("/api/v1/sessions/unknown/transcribe")
        self.assertEqual(resp.status_code, 404)


if __name__ == "__main__":
    unittest.main()
