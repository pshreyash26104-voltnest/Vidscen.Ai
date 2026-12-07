import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from yt_dlp.utils import DownloadError

from app.config import Settings, get_settings
from app.main import app
from app.services.youtube import (
    _IN_FLIGHT_URLS,
    SanitizingYtdlpLogger,
    sanitize_log_message,
)
from app.store import clear_sessions, get_session


class BackendYouTubeIngestionTests(unittest.TestCase):
    def setUp(self) -> None:
        clear_sessions()
        _IN_FLIGHT_URLS.clear()
        get_settings.cache_clear()
        self.tmpdir = tempfile.TemporaryDirectory()
        self.env_patcher = patch.dict(
            "os.environ",
            {
                "UPLOAD_DIR": self.tmpdir.name,
                "MAX_YOUTUBE_DOWNLOAD_MB": "1",
                "YOUTUBE_DOWNLOAD_TIMEOUT_SECONDS": "30",
                "YOUTUBE_SOCKET_TIMEOUT_SECONDS": "10",
            },
            clear=False,
        )
        self.env_patcher.start()
        get_settings.cache_clear()
        self.client = TestClient(app)

    def tearDown(self) -> None:
        _IN_FLIGHT_URLS.clear()
        self.env_patcher.stop()
        get_settings.cache_clear()
        clear_sessions()
        self.tmpdir.cleanup()

    def test_rejects_invalid_and_unsupported_youtube_urls(self) -> None:
        invalid_urls = [
            "   ",
            "http://youtu.be/abc123",
            "https://example.com/watch?v=abc123",
            "https://user:pass@youtu.be/abc123",
            "https://youtu.be:8443/abc123",
            "https://www.youtube.com/",
            "https://www.youtube.com/watch",
            "https://www.youtube.com/playlist?list=PL123",
        ]
        for bad_url in invalid_urls:
            with self.subTest(url=bad_url):
                resp = self.client.post("/api/v1/sessions/youtube", json={"url": bad_url})
                self.assertEqual(resp.status_code, 422)

    def test_rejects_unauthorized_submission(self) -> None:
        resp = self.client.post(
            "/api/v1/sessions/youtube",
            json={"url": "https://youtu.be/abc123", "authorized": False},
        )
        self.assertEqual(resp.status_code, 403)

    @patch("app.services.transcription._model")
    @patch("app.services.youtube.download_youtube_audio")
    @patch("app.services.youtube.YoutubeDL")
    def test_valid_youtube_url_creates_session_and_transcribes(
        self, ydl_cls: Mock, download_mock: Mock, model_factory: Mock
    ) -> None:
        ydl_cls.return_value.__enter__.return_value.extract_info.return_value = {
            "title": "  Q4 Architecture Review  ",
            "duration": 185,
            "filesize_approx": 512 * 1024,
            "is_live": False,
        }

        def fake_download(url: str, destination: Path, **kwargs) -> Path:
            audio = destination / "source.m4a"
            audio.write_bytes(b"fake-m4a-audio")
            return audio

        download_mock.side_effect = fake_download

        for valid_url in (
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "https://youtu.be/dQw4w9WgXcQ",
            "https://m.youtube.com/watch?v=dQw4w9WgXcQ",
            "https://www.youtube.com/shorts/abc123",
            "https://www.youtube.com/live/xyz789",
        ):
            with self.subTest(url=valid_url):
                resp = self.client.post(
                    "/api/v1/sessions/youtube",
                    json={"url": valid_url, "authorized": True},
                )
                self.assertEqual(resp.status_code, 200)
                data = resp.json()
                self.assertEqual(data["filename"], "Q4 Architecture Review")
                self.assertEqual(data["duration_seconds"], 185.0)
                self.assertEqual(data["status"], "uploaded")
                stored = get_session(data["session_id"])
                self.assertIsNotNone(stored)
                self.assertTrue(Path(stored["file_path"]).is_file())

        # Verify created session integrates directly with existing transcription flow.
        session_id = self.client.get("/api/v1/sessions").json()[0]["session_id"]
        mock_model = Mock()
        mock_model.transcribe.return_value = (
            [SimpleNamespace(start=4.0, text=" Architecture review started.")],
            SimpleNamespace(language="en", duration=185.0),
        )
        model_factory.return_value = mock_model

        transcribe_resp = self.client.post(f"/api/v1/sessions/{session_id}/transcribe")
        self.assertEqual(transcribe_resp.status_code, 200)
        self.assertEqual(
            transcribe_resp.json()["text"],
            "[00:04] Architecture review started.",
        )

    @patch("app.services.youtube.download_youtube_audio")
    @patch("app.services.youtube.YoutubeDL")
    def test_accepts_long_duration_videos_when_within_download_size_limit(
        self, ydl_cls: Mock, download_mock: Mock
    ) -> None:
        self.assertFalse(hasattr(Settings(_env_file=None), "max_youtube_duration_seconds"))
        ydl_cls.return_value.__enter__.return_value.extract_info.return_value = {
            "title": "5 Hour Deep Dive Lecture",
            "duration": 18000,
            "filesize_approx": 512 * 1024,
            "is_live": False,
        }

        def fake_download(url: str, destination: Path, **kwargs) -> Path:
            audio = destination / "source.webm"
            audio.write_bytes(b"long-lecture-audio")
            return audio

        download_mock.side_effect = fake_download

        resp = self.client.post(
            "/api/v1/sessions/youtube",
            json={"url": "https://youtu.be/longlecture5h", "authorized": True},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["filename"], "5 Hour Deep Dive Lecture")
        self.assertEqual(data["duration_seconds"], 18000.0)

    @patch("app.services.youtube.download_youtube_audio")
    @patch("app.services.youtube.YoutubeDL")
    def test_rejects_live_streams_and_excessive_download_size_with_cleanup(
        self, ydl_cls: Mock, download_mock: Mock
    ) -> None:
        extractor = ydl_cls.return_value.__enter__.return_value

        extractor.extract_info.return_value = {"title": "Live", "is_live": True}
        live_resp = self.client.post(
            "/api/v1/sessions/youtube",
            json={"url": "https://youtu.be/live123"},
        )
        self.assertEqual(live_resp.status_code, 422)
        download_mock.assert_not_called()

        extractor.extract_info.return_value = {
            "title": "Too Big Preflight",
            "duration": 60,
            "filesize": 1024 * 1024 + 1,
            "is_live": False,
        }
        preflight_size_resp = self.client.post(
            "/api/v1/sessions/youtube",
            json={"url": "https://youtu.be/big123"},
        )
        self.assertEqual(preflight_size_resp.status_code, 413)
        download_mock.assert_not_called()

        extractor.extract_info.return_value = {
            "title": "Too Big Mid Stream",
            "duration": 60,
            "is_live": False,
        }

        def midstream_abort(url: str, destination: Path, *, progress_hook=None, **kwargs) -> Path:
            partial = destination / "source.m4a.part"
            partial.write_bytes(b"partial")
            if progress_hook is not None:
                progress_hook({"downloaded_bytes": 1024 * 1024 + 5})
            return partial

        download_mock.side_effect = midstream_abort
        mid_resp = self.client.post(
            "/api/v1/sessions/youtube",
            json={"url": "https://youtu.be/bigmid123"},
        )
        self.assertEqual(mid_resp.status_code, 413)
        self.assertEqual(list(Path(self.tmpdir.name).iterdir()), [])

        extractor.extract_info.return_value = {
            "title": "Too Big Post Download",
            "duration": 60,
            "is_live": False,
        }

        def oversized_download(url: str, destination: Path, **kwargs) -> Path:
            audio = destination / "source.webm"
            audio.write_bytes(b"x" * (1024 * 1024 + 10))
            return audio

        download_mock.side_effect = oversized_download
        post_size_resp = self.client.post(
            "/api/v1/sessions/youtube",
            json={"url": "https://youtu.be/bigpost123"},
        )
        self.assertEqual(post_size_resp.status_code, 413)
        self.assertEqual(list(Path(self.tmpdir.name).iterdir()), [])

    @patch("app.services.youtube.download_youtube_audio")
    @patch("app.services.youtube.YoutubeDL")
    def test_download_timeout_returns_504_and_cleans_temp_files(
        self, ydl_cls: Mock, download_mock: Mock
    ) -> None:
        ydl_cls.return_value.__enter__.return_value.extract_info.return_value = {
            "title": "Slow Stream",
            "duration": 120,
            "is_live": False,
        }
        download_mock.side_effect = DownloadError("The read operation timed out")
        resp = self.client.post(
            "/api/v1/sessions/youtube",
            json={"url": "https://youtu.be/timeout123"},
        )
        self.assertEqual(resp.status_code, 504)
        self.assertEqual(list(Path(self.tmpdir.name).iterdir()), [])

    @patch("app.services.youtube.YoutubeDL")
    def test_handles_unavailable_restricted_and_failed_downloads(
        self, ydl_cls: Mock
    ) -> None:
        extractor = ydl_cls.return_value.__enter__.return_value

        for err_msg in (
            "Video unavailable",
            "Private video. Sign in if you've been granted access",
            "This video contains DRM protected content",
        ):
            with self.subTest(error=err_msg):
                extractor.extract_info.side_effect = DownloadError(err_msg)
                resp = self.client.post(
                    "/api/v1/sessions/youtube",
                    json={"url": "https://youtu.be/unavail123"},
                )
                self.assertEqual(resp.status_code, 422)
                self.assertIn("unavailable, private, or restricted", resp.json()["detail"])

        extractor.extract_info.side_effect = DownloadError("HTTP Error 500: Internal Server Error")
        fail_resp = self.client.post(
            "/api/v1/sessions/youtube",
            json={"url": "https://youtu.be/err123"},
        )
        self.assertEqual(fail_resp.status_code, 502)

    @patch("app.services.youtube.download_youtube_audio")
    @patch("app.services.youtube.YoutubeDL")
    def test_downloader_configures_deno_ejs_and_handles_player_response_errors(
        self, ydl_cls: Mock, download_mock: Mock
    ) -> None:
        import deno
        import yt_dlp_ejs

        self.assertTrue(callable(deno.find_deno_bin))
        self.assertTrue(hasattr(yt_dlp_ejs, "__file__"))

        reqs = (Path(__file__).resolve().parents[1] / "requirements.txt").read_text(
            encoding="utf-8"
        )
        self.assertIn("yt-dlp[default,deno]>=2026.12.06", reqs)

        extractor = ydl_cls.return_value.__enter__.return_value
        extractor.extract_info.return_value = {
            "title": "Runtime Config Check",
            "duration": 90,
            "is_live": False,
        }

        def fake_download(url: str, destination: Path, **kwargs) -> Path:
            audio = destination / "source.m4a"
            audio.write_bytes(b"audio")
            return audio

        download_mock.side_effect = fake_download

        with patch.dict(
            "os.environ",
            {
                "YOUTUBE_JS_RUNTIME": "deno",
                "YOUTUBE_DENO_PATH": "/opt/deno/bin/deno",
                "YOUTUBE_REMOTE_COMPONENTS": "ejs:github",
                "YOUTUBE_VERBOSE_LOGS": "true",
            },
            clear=False,
        ):
            get_settings.cache_clear()
            ok_resp = self.client.post(
                "/api/v1/sessions/youtube",
                json={"url": "https://youtu.be/runtime123"},
            )

        self.assertEqual(ok_resp.status_code, 200)
        metadata_opts = ydl_cls.call_args.args[0]
        self.assertEqual(
            metadata_opts["js_runtimes"],
            {"deno": {"path": "/opt/deno/bin/deno"}},
        )
        self.assertEqual(metadata_opts["remote_components"], ["ejs:github"])
        self.assertTrue(metadata_opts["verbose"])
        self.assertIsInstance(metadata_opts["logger"], SanitizingYtdlpLogger)
        self.assertEqual(
            download_mock.call_args.kwargs["js_runtimes"],
            {"deno": {"path": "/opt/deno/bin/deno"}},
        )
        self.assertEqual(
            download_mock.call_args.kwargs["remote_components"],
            ["ejs:github"],
        )

        existing_files = set(Path(self.tmpdir.name).iterdir())
        self.assertEqual(len(existing_files), 1)

        # Simulate yt-dlp capturing player-client HTTP 403/429 warnings before failing
        def player_fail_with_warnings(*args, **kwargs):
            opts = ydl_cls.call_args.args[0]
            yt_logger = opts["logger"]
            yt_logger.warning("[youtube] tv client failed: HTTP Error 403: Forbidden")
            yt_logger.warning("[youtube] web client failed: HTTP Error 429: Too Many Requests")
            raise DownloadError("ERROR: [youtube] abc: Failed to extract any player response")

        extractor.extract_info.side_effect = player_fail_with_warnings
        pr_resp = self.client.post(
            "/api/v1/sessions/youtube",
            json={"url": "https://youtu.be/playerfail"},
        )
        self.assertEqual(pr_resp.status_code, 502)
        self.assertIn("playable player response", pr_resp.json()["detail"])
        self.assertIn("403, 429", pr_resp.json()["detail"])
        self.assertEqual(set(Path(self.tmpdir.name).iterdir()), existing_files)

        for err_msg, expected_status, expected_fragment in (
            (
                "No supported JavaScript runtime could be found",
                503,
                "JavaScript runtime/EJS challenge solver failed",
            ),
            (
                "Unable to download webpage: <urlopen error [Errno 11001] getaddrinfo failed>",
                502,
                "Network failure while contacting YouTube",
            ),
            (
                "Requested format is not available. GVS PO Token required",
                422,
                "PO Token",
            ),
            (
                "Sign in to confirm you're not a bot",
                422,
                "unavailable, private, or restricted",
            ),
        ):
            with self.subTest(err=err_msg):
                extractor.extract_info.side_effect = DownloadError(err_msg)
                err_resp = self.client.post(
                    "/api/v1/sessions/youtube",
                    json={"url": "https://youtu.be/classified"},
                )
                self.assertEqual(err_resp.status_code, expected_status)
                self.assertIn(expected_fragment, err_resp.json()["detail"])
                self.assertEqual(set(Path(self.tmpdir.name).iterdir()), existing_files)

    def test_youtube_diagnostics_endpoint_and_log_sanitization(self) -> None:
        with patch.dict(
            "os.environ",
            {
                "MISTRAL_API_KEY": "super-secret-mistral-key",
                "SARVAM_API_KEY": "super-secret-sarvam-key",
            },
            clear=False,
        ):
            get_settings.cache_clear()
            raw_line = (
                "Authorization: Bearer abc123token | Cookie: SID=xyz; HSID=123 | "
                "https://user:pass@youtube.com/watch?v=1&po_token=secretpot&api_key=k99 "
                "super-secret-mistral-key super-secret-sarvam-key"
            )
            cleaned = sanitize_log_message(raw_line)
            self.assertNotIn("abc123token", cleaned)
            self.assertNotIn("SID=xyz", cleaned)
            self.assertNotIn("user:pass", cleaned)
            self.assertNotIn("secretpot", cleaned)
            self.assertNotIn("k99", cleaned)
            self.assertNotIn("super-secret-mistral-key", cleaned)
            self.assertNotIn("super-secret-sarvam-key", cleaned)
            self.assertIn("[REDACTED]", cleaned)

            diag_resp = self.client.get("/api/v1/sessions/youtube/diagnostics")
            self.assertEqual(diag_resp.status_code, 200)
            payload = diag_resp.json()
            self.assertTrue(payload["deno_executable"])
            self.assertIn("deno", (payload["deno_version"] or "").lower())
            self.assertTrue(payload["ejs_loaded"])
            self.assertTrue(payload["yt_dlp_runtime_supported"])
            self.assertNotIn("super-secret-mistral-key", str(payload))
            self.assertNotIn("super-secret-sarvam-key", str(payload))

    @patch("app.services.youtube.download_youtube_audio")
    @patch("app.services.youtube.YoutubeDL")
    def test_handles_download_stage_failure_gracefully(
        self, ydl_cls: Mock, download_mock: Mock
    ) -> None:
        ydl_cls.return_value.__enter__.return_value.extract_info.return_value = {
            "title": "Failing Download",
            "duration": 30,
            "is_live": False,
        }
        download_mock.side_effect = FileNotFoundError("The downloaded audio file could not be found.")
        resp = self.client.post(
            "/api/v1/sessions/youtube",
            json={"url": "https://youtu.be/missingfile"},
        )
        self.assertEqual(resp.status_code, 502)
        self.assertEqual(list(Path(self.tmpdir.name).iterdir()), [])

    def test_rejects_concurrent_duplicate_submission(self) -> None:
        target_url = "https://youtu.be/dup123"
        _IN_FLIGHT_URLS.add(target_url)
        try:
            resp = self.client.post(
                "/api/v1/sessions/youtube",
                json={"url": target_url},
            )
            self.assertEqual(resp.status_code, 409)
        finally:
            _IN_FLIGHT_URLS.discard(target_url)


if __name__ == "__main__":
    unittest.main()
