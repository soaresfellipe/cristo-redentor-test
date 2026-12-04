"""Testes reais de renderizacao (Chrome) e video (ffmpeg) — Requisitos 4 e 5."""

import tempfile
import unittest
from pathlib import Path

from cristo_bench.renderer import _validate_png, render_png
from cristo_bench.video import INTRO_SECONDS, CLIP_SECONDS, build_video, probe_video

SMALL_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">'
    '<rect width="400" height="300" fill="#3b82f6"/>'
    '<circle cx="200" cy="150" r="90" fill="#fbbf24"/></svg>'
)


class TestRendererAndVideo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(prefix="cristo-tests-")
        cls.base = Path(cls._tmp.name)
        cls.png_a = render_png(SMALL_SVG, cls.base / "a.png")
        cls.png_b = render_png(SMALL_SVG, cls.base / "b.png")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_render_png_is_1920x1080(self):
        _validate_png(self.png_a, 1920, 1080)
        _validate_png(self.png_b, 1920, 1080)

    def test_build_video_produces_landscape_h264(self):
        out = self.base / "video.mp4"
        clips = [
            {
                "png": self.png_a,
                "label": "anthropic/claude-sonnet-5.5",
                "sublabel": "OpenRouter - Rodada 1",
            },
            {"png": self.png_b, "label": "gpt-6.2-sol", "sublabel": "Command Code"},
        ]
        build_video("Prompt de teste com acentuacao: Corcovado", clips, out, self.base / "vtmp")
        self.assertTrue(out.exists())
        info = probe_video(out)
        self.assertEqual(info["width"], 1920)
        self.assertEqual(info["height"], 1080)
        self.assertEqual(info["codec"], "h264")
        expected = INTRO_SECONDS + CLIP_SECONDS * len(clips)
        self.assertAlmostEqual(info["duration"], expected, delta=1.5)


if __name__ == "__main__":
    unittest.main()
