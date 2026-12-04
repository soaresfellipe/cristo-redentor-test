"""Testes reais de renderizacao (Chrome) e video (ffmpeg) — Requisitos 4 e 5."""

import tempfile
import unittest
from pathlib import Path

from cristo_bench.renderer import _validate_png, render_png
from cristo_bench.video import (
    CLIP_SECONDS,
    INTRO_SECONDS,
    REFERENCE_PANEL,
    build_video,
    intro_html,
    plan_side_by_side_screens,
    probe_video,
)

SMALL_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">'
    '<rect width="400" height="300" fill="#3b82f6"/>'
    '<circle cx="200" cy="150" r="90" fill="#fbbf24"/></svg>'
)

ROOT = Path(__file__).resolve().parent.parent
REFERENCE_JPG = ROOT / "references" / "cristo-referencia.jpg"


class TestPlanSideBySide(unittest.TestCase):
    def test_one_attempt_with_reference_pairs_with_reference(self):
        screens = plan_side_by_side_screens([{"png": "a"}], has_reference=True)
        self.assertEqual(screens, [[{"png": "a"}, REFERENCE_PANEL]])

    def test_one_attempt_without_reference_is_single_panel(self):
        screens = plan_side_by_side_screens([{"png": "a"}], has_reference=False)
        self.assertEqual(screens, [[{"png": "a"}]])

    def test_two_attempts_share_one_screen(self):
        clips = [{"png": "a"}, {"png": "b"}]
        self.assertEqual(
            plan_side_by_side_screens(clips, has_reference=True), [clips]
        )

    def test_three_attempts_pair_and_last_with_reference(self):
        clips = [{"png": "a"}, {"png": "b"}, {"png": "c"}]
        screens = plan_side_by_side_screens(clips, has_reference=True)
        self.assertEqual(
            screens, [[clips[0], clips[1]], [clips[2], REFERENCE_PANEL]]
        )

    def test_three_attempts_without_reference_last_is_single(self):
        clips = [{"png": "a"}, {"png": "b"}, {"png": "c"}]
        screens = plan_side_by_side_screens(clips, has_reference=False)
        self.assertEqual(screens, [[clips[0], clips[1]], [clips[2]]])


class TestIntroHtml(unittest.TestCase):
    def test_intro_without_reference_has_no_image(self):
        html = intro_html("Prompt de teste")
        self.assertNotIn("<img", html)
        self.assertIn("Prompt de teste", html)

    def test_intro_with_reference_embeds_image(self):
        html = intro_html("Prompt de teste", reference_uri="data:image/jpeg;base64,QUJD")
        self.assertIn("<img", html)
        self.assertIn("data:image/jpeg;base64,QUJD", html)
        self.assertIn("Imagem de referencia", html)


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

    def test_side_by_side_default_pairs_two_attempts(self):
        out = self.base / "video-2.mp4"
        clips = [
            {"png": self.png_a, "label": "claude-opus-5-5", "sublabel": "Command Code"},
            {"png": self.png_b, "label": "gpt-6.2-sol", "sublabel": "Command Code"},
        ]
        build_video(
            "Prompt de teste com acentuacao: Corcovado", clips, out,
            self.base / "vtmp2",
        )
        self.assertTrue(out.exists())
        info = probe_video(out)
        self.assertEqual(info["width"], 1920)
        self.assertEqual(info["height"], 1080)
        self.assertEqual(info["codec"], "h264")
        self.assertAlmostEqual(info["duration"], INTRO_SECONDS + CLIP_SECONDS, delta=1.5)

    def test_side_by_side_one_attempt_with_reference(self):
        out = self.base / "video-1ref.mp4"
        clips = [
            {"png": self.png_a, "label": "claude-opus-5-5", "sublabel": "Command Code"},
        ]
        build_video(
            "Prompt de teste", clips, out, self.base / "vtmp1ref",
            reference_path=REFERENCE_JPG,
        )
        self.assertTrue(out.exists())
        info = probe_video(out)
        self.assertEqual((info["width"], info["height"]), (1920, 1080))
        self.assertEqual(info["codec"], "h264")
        self.assertAlmostEqual(info["duration"], INTRO_SECONDS + CLIP_SECONDS, delta=1.5)

    def test_side_by_side_two_attempts_with_reference(self):
        out = self.base / "video-2ref.mp4"
        clips = [
            {"png": self.png_a, "label": "claude-opus-5-5", "sublabel": "Command Code"},
            {"png": self.png_b, "label": "gpt-6.2-sol", "sublabel": "Command Code"},
        ]
        build_video(
            "Prompt de teste", clips, out, self.base / "vtmp2ref",
            reference_path=REFERENCE_JPG,
        )
        info = probe_video(out)
        self.assertEqual((info["width"], info["height"]), (1920, 1080))
        # A referencia vai na abertura; 2 resultados ficam lado a lado.
        self.assertAlmostEqual(info["duration"], INTRO_SECONDS + CLIP_SECONDS, delta=1.5)

    def test_single_layout_keeps_one_attempt_per_screen(self):
        out = self.base / "video-single.mp4"
        clips = [
            {"png": self.png_a, "label": "claude-opus-5-5", "sublabel": "Command Code"},
            {"png": self.png_b, "label": "gpt-6.2-sol", "sublabel": "Command Code"},
        ]
        build_video(
            "Prompt de teste", clips, out, self.base / "vtmpsingle",
            layout="single",
        )
        info = probe_video(out)
        self.assertEqual((info["width"], info["height"]), (1920, 1080))
        self.assertAlmostEqual(
            info["duration"], INTRO_SECONDS + CLIP_SECONDS * 2, delta=1.5
        )


if __name__ == "__main__":
    unittest.main()
