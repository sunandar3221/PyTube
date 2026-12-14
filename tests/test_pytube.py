import unittest
from unittest.mock import patch

import pytube
import pytube_gui


class FakeYDL:
    def __init__(self, options):
        self.options = options

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class PyTubeTests(unittest.TestCase):
    def test_video_format_selector_fallbacks(self):
        selector = pytube.video_format_selector(1080)
        self.assertIn("bv*[height<=1080][vcodec^=avc1]+ba[acodec^=mp4a]", selector)
        self.assertTrue(selector.endswith("bv*+ba/b/bv*/ba/best"))

    def test_audio_format_selector(self):
        self.assertEqual(pytube.audio_format_selector(), "ba/ba*/b/best")

    def test_detect_js_runtimes_keys(self):
        runtimes = pytube.detect_js_runtimes()
        for name in ("deno", "node", "bun", "quickjs"):
            self.assertIn(name, runtimes)
            self.assertIsInstance(runtimes[name], dict)

    def test_base_ytdlp_options(self):
        opts = pytube.base_ytdlp_options(
            r"C:\ffmpeg\bin", cookies="cookies.txt", proxy="http://127.0.0.1:8080"
        )
        self.assertEqual(opts["ffmpeg_location"], r"C:\ffmpeg\bin")
        self.assertEqual(opts["remote_components"], ["ejs:github"])
        self.assertEqual(opts["cookiefile"], "cookies.txt")
        self.assertEqual(opts["proxy"], "http://127.0.0.1:8080")
        self.assertIn("js_runtimes", opts)

    def test_is_format_unavailable_and_friendly_error(self):
        err = Exception("ERROR: [youtube] abc: Requested format is not available")
        self.assertTrue(pytube.is_format_unavailable(err))
        msg = pytube.friendly_error(err)
        self.assertIn("Format yang diminta tidak tersedia", msg)
        self.assertIn("--list-formats", msg)

    def test_extract_with_fallback_succeeds_first_try(self):
        seen_clients = []

        class FirstSuccessYDL(FakeYDL):
            def extract_info(self, url, download=False):
                seen_clients.append(
                    (self.options.get("extractor_args") or {})
                    .get("youtube", {})
                    .get("player_client")
                )
                return {"id": "ok"}

        with patch("yt_dlp.YoutubeDL", FirstSuccessYDL):
            res = pytube.extract_with_fallback(
                {"format": pytube.video_format_selector(1080)},
                "https://youtu.be/dQw4w9WgXcQ",
                download=True,
            )
        self.assertEqual(res, {"id": "ok"})
        self.assertEqual(seen_clients, [None])

    def test_extract_with_fallback_retries_on_format_error(self):
        calls = []

        class RetryYDL(FakeYDL):
            def extract_info(self, url, download=False):
                clients = (
                    (self.options.get("extractor_args") or {})
                    .get("youtube", {})
                    .get("player_client")
                )
                calls.append(clients)
                if len(calls) == 1:
                    raise Exception(
                        "ERROR: [youtube] xyz: Requested format is not available"
                    )
                return {"id": "recovered"}

        with patch("yt_dlp.YoutubeDL", RetryYDL):
            res = pytube.extract_with_fallback(
                {"format": pytube.video_format_selector(1080)},
                "https://youtu.be/dQw4w9WgXcQ",
                download=True,
            )
        self.assertEqual(res, {"id": "recovered"})
        self.assertEqual(len(calls), 2)
        self.assertIsNone(calls[0])
        self.assertEqual(calls[1], ["android_vr", "tv", "web"])

    def test_extract_with_fallback_does_not_retry_unrelated_error(self):
        calls = 0

        class CancelledYDL(FakeYDL):
            def extract_info(self, url, download=False):
                nonlocal calls
                calls += 1
                raise RuntimeError("cancelled")

        with patch("yt_dlp.YoutubeDL", CancelledYDL):
            with self.assertRaises(RuntimeError):
                pytube.extract_with_fallback(
                    {"format": pytube.video_format_selector(1080)},
                    "https://youtu.be/dQw4w9WgXcQ",
                    download=True,
                )
        self.assertEqual(calls, 1)

    def test_gui_module_loaded(self):
        self.assertTrue(hasattr(pytube_gui, "PyTubeGUI"))


if __name__ == "__main__":
    unittest.main()
