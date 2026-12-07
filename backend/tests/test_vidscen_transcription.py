import builtins
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

import vidscen_core.transcription as vc_transcription
from vidscen_core.media import (
    build_ytdlp_runtime_options,
    download_youtube_audio,
    resolve_deno_path,
    validate_youtube_url,
)
from vidscen_core.transcription import (
    format_timestamp,
    format_transcript,
    load_whisper_model,
    transcribe_audio,
)


class MediaHelpersTests(unittest.TestCase):
    def test_validate_youtube_url_accepts_supported_hosts(self) -> None:
        for url in (
            "https://youtube.com/watch?v=abc",
            "https://www.youtube.com/watch?v=abc",
            "https://m.youtube.com/watch?v=abc",
            " https://youtu.be/abc ",
        ):
            with self.subTest(url=url):
                self.assertEqual(validate_youtube_url(url), url.strip())

    def test_validate_youtube_url_rejects_invalid_urls(self) -> None:
        for url in (
            "http://youtu.be/abc",
            "https://example.com/video",
            "https://user:pass@youtu.be/abc",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_youtube_url(url)

    @patch("vidscen_core.media.YoutubeDL")
    def test_download_youtube_audio_returns_downloaded_file_path(
        self, ydl_cls: Mock
    ) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            dest = Path(tmpdir)
            expected_file = dest / "source.m4a"
            expected_file.write_bytes(b"audio")

            downloader = ydl_cls.return_value.__enter__.return_value
            downloader.extract_info.return_value = {"id": "abc"}
            downloader.prepare_filename.return_value = str(expected_file)

            result = download_youtube_audio("https://youtu.be/abc", dest)
            self.assertEqual(result, expected_file)
            called_opts = ydl_cls.call_args.args[0]
            self.assertIn("deno", called_opts["js_runtimes"])
            self.assertEqual(called_opts["remote_components"], ["ejs:github"])

    def test_resolve_deno_path_and_runtime_options(self) -> None:
        self.assertEqual(resolve_deno_path(" /custom/deno "), "/custom/deno")
        with patch("vidscen_core.media.shutil.which", return_value="/usr/local/bin/deno"):
            opts = build_ytdlp_runtime_options()
            self.assertEqual(opts["js_runtimes"], {"deno": {"path": "/usr/local/bin/deno"}})
            self.assertEqual(opts["remote_components"], ["ejs:github"])


class TranscriptionTests(unittest.TestCase):
    def test_format_timestamp_supports_mmss_and_hhmmss(self) -> None:
        self.assertEqual(format_timestamp(-5), "[00:00]")
        self.assertEqual(format_timestamp(62.9), "[01:02]")
        self.assertEqual(format_timestamp(3665, include_hours=True), "[01:01:05]")

    def test_format_transcript_formats_segments_and_optional_speakers(self) -> None:
        result = {
            "segments": [
                {"start": 5, "speaker": "Alice", "text": " Let's start."},
                {"start": 70, "text": " Reviewing Q4 goals."},
                {"start": 90, "text": "   "},
            ]
        }
        self.assertEqual(
            format_transcript(result),
            "[00:05] Alice: Let's start.\n[01:10] Reviewing Q4 goals.",
        )

    def test_format_transcript_falls_back_to_plain_text(self) -> None:
        self.assertEqual(format_transcript({"text": " Hello team "}), "Hello team")

    def test_importing_vidscen_core_does_not_eagerly_import_whisper_or_torch(self) -> None:
        backend_root = str(Path(__file__).resolve().parents[1])
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                (
                    "import sys, vidscen_core; "
                    "assert 'whisper' not in sys.modules, 'whisper was eagerly imported'; "
                    "assert 'torch' not in sys.modules, 'torch was eagerly imported'"
                ),
            ],
            cwd=backend_root,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr or proc.stdout)

    def test_load_whisper_model_rejects_unsupported_model(self) -> None:
        with self.assertRaises(ValueError):
            load_whisper_model("large-v99")

    def test_load_whisper_model_raises_helpful_error_when_openai_whisper_missing(self) -> None:
        original_import = builtins.__import__
        cached = vc_transcription.__dict__.pop("whisper", None)

        def fake_import(name, globals=None, locals=None, fromlist=(), level=0):
            if name == "whisper":
                raise ImportError("No module named 'whisper'")
            return original_import(name, globals, locals, fromlist, level)

        try:
            with patch("builtins.__import__", side_effect=fake_import):
                with self.assertRaisesRegex(RuntimeError, "openai-whisper"):
                    load_whisper_model("base")
        finally:
            if cached is not None:
                vc_transcription.__dict__["whisper"] = cached

    def test_load_whisper_model_loads_supported_model(self) -> None:
        sentinel = object()
        fake_whisper = Mock()
        fake_whisper.load_model.return_value = sentinel
        cached = vc_transcription.__dict__.pop("whisper", None)
        try:
            with patch.dict(sys.modules, {"whisper": fake_whisper}):
                self.assertIs(load_whisper_model("base"), sentinel)
                fake_whisper.load_model.assert_called_once_with("base")
        finally:
            vc_transcription.__dict__.pop("whisper", None)
            if cached is not None:
                vc_transcription.__dict__["whisper"] = cached

    def test_transcribe_audio_raises_when_whisper_returns_empty_text(self) -> None:
        model = Mock()
        model.transcribe.return_value = {"segments": [], "text": "  "}
        with self.assertRaisesRegex(RuntimeError, "did not produce a transcript"):
            transcribe_audio(
                Path("meeting.wav"),
                "base",
                model_loader=lambda _: model,
                audio_loader=lambda _: np.ones(100, dtype=np.float32),
            )

    def test_transcribe_audio_supports_hour_timestamps(self) -> None:
        model = Mock()
        model.transcribe.return_value = {
            "segments": [{"start": 3661, "text": " Wrap up."}]
        }
        transcript = transcribe_audio(
            Path("meeting.wav"),
            "small",
            model_loader=lambda _: model,
            audio_loader=lambda _: np.ones(100, dtype=np.float32),
            include_hours=True,
        )
        self.assertEqual(transcript, "[01:01:01] Wrap up.")


if __name__ == "__main__":
    unittest.main()
