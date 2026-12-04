"""Testes do sanitizador de SVG (Requisito 9)."""

import unittest

from cristo_bench.sanitizer import SvgExtractionError, extract_svg

SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50">'
    '<rect width="100" height="50" fill="red"/></svg>'
)


class TestSanitizer(unittest.TestCase):
    def test_plain_svg_passes_unchanged(self):
        self.assertEqual(extract_svg(SVG), SVG)

    def test_fenced_code_block(self):
        text = f"Aqui esta o SVG pedido:\n```svg\n{SVG}\n```\nQualquer duvida, me avise!"
        self.assertEqual(extract_svg(text), SVG)

    def test_html_wrapper(self):
        wrapped = f"<!DOCTYPE html><html><body><div class='x'>{SVG}</div></body></html>"
        self.assertEqual(extract_svg(wrapped), SVG)

    def test_garbage_before_and_after(self):
        text = f"Claro! Aqui vai:\n\nlixo !!! {SVG}\n\nEspero que goste :)"
        self.assertEqual(extract_svg(text), SVG)

    def test_largest_of_multiple_svgs(self):
        small = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2 2"><rect width="2" height="2"/></svg>'
        text = f" Primeiro: {small} Depois: {SVG}"
        self.assertEqual(extract_svg(text), SVG)

    def test_removes_script_and_event_handlers(self):
        dirty = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" onload="alert(1)">'
            "<script>alert('x')</script>"
            '<rect width="10" height="10" onclick="evil()" fill="blue"/></svg>'
        )
        cleaned = extract_svg(dirty)
        self.assertNotIn("<script", cleaned.lower())
        self.assertNotIn("onload", cleaned.lower())
        self.assertNotIn("onclick", cleaned.lower())
        self.assertIn("<rect", cleaned)

    def test_removes_javascript_and_external_urls(self):
        dirty = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
            '<a href="javascript:alert(1)"><rect width="10" height="10"/></a>'
            '<image href="https://evil.example/pixel.png" width="1" height="1"/></svg>'
        )
        cleaned = extract_svg(dirty)
        self.assertNotIn("javascript:", cleaned)
        self.assertNotIn("https://evil.example", cleaned)

    def test_escapes_stray_ampersand(self):
        dirty = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
            "<text>R &amp; D &amp; C</text></svg>"
        )
        cleaned = extract_svg(dirty)
        self.assertIn("&amp;", cleaned)

    def test_synthesizes_viewbox_from_width_height(self):
        dirty = '<svg xmlns="http://www.w3.org/2000/svg" width="400" height="200"><rect width="400" height="200"/></svg>'
        cleaned = extract_svg(dirty)
        self.assertIn('viewBox="0 0 400 200"', cleaned)

    def test_viewbox_fallback_when_no_dimensions(self):
        dirty = '<svg xmlns="http://www.w3.org/2000/svg"><rect width="10" height="10"/></svg>'
        cleaned = extract_svg(dirty)
        self.assertIn('viewBox="0 0 800 600"', cleaned)

    def test_percentage_width_uses_fallback(self):
        dirty = '<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%"><rect width="10" height="10"/></svg>'
        cleaned = extract_svg(dirty)
        self.assertIn('viewBox="0 0 800 600"', cleaned)

    def test_unclosed_svg_recovered(self):
        dirty = SVG.replace("</svg>", "")
        cleaned = extract_svg(dirty)
        self.assertTrue(cleaned.rstrip().endswith("</svg>"))

    def test_adds_missing_xmlns(self):
        dirty = '<svg viewBox="0 0 10 10"><rect width="10" height="10"/></svg>'
        cleaned = extract_svg(dirty)
        self.assertIn('xmlns="http://www.w3.org/2000/svg"', cleaned)

    def test_adds_xlink_namespace_when_used(self):
        dirty = (
            '<svg viewBox="0 0 10 10"><defs><rect id="r" width="10" height="10"/></defs>'
            '<use xlink:href="#r"/></svg>'
        )
        cleaned = extract_svg(dirty)
        self.assertIn("xmlns:xlink=", cleaned)

    def test_no_svg_raises(self):
        with self.assertRaises(SvgExtractionError):
            extract_svg("Nao tenho nenhum svg aqui, desculpe!")

    def test_empty_raises(self):
        with self.assertRaises(SvgExtractionError):
            extract_svg("")
        with self.assertRaises(SvgExtractionError):
            extract_svg("   \n  ")

    def test_repairs_truncated_svg_by_closing_open_tags(self):
        dirty = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
            '<g><text>Ola mundo</text>'
        )
        cleaned = extract_svg(dirty)
        self.assertIn("<text>Ola mundo</text>", cleaned)
        self.assertTrue(cleaned.rstrip().endswith("</g></svg>"))

    def test_repairs_stray_less_than_in_text(self):
        dirty = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
            "<text>altura < 100</text></svg>"
        )
        cleaned = extract_svg(dirty)
        self.assertIn("&lt; 100", cleaned)

    def test_repairs_by_removing_control_characters(self):
        dirty = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
            "<text>a\x07b</text></svg>"
        )
        cleaned = extract_svg(dirty)
        self.assertIn("<text>ab</text>", cleaned)

    def test_repair_never_invents_content(self):
        dirty = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
            '<g><rect width="10" height="10"/></g>'
        )
        cleaned = extract_svg(dirty)
        self.assertIn('<rect width="10" height="10"/>', cleaned)
        self.assertNotIn("<rect", cleaned.replace('<rect width="10" height="10"/>', ""))

    def test_unrepairable_svg_raises_with_candidate(self):
        dirty = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 4">'
            "<g></G></svg>"
        )
        with self.assertRaises(SvgExtractionError) as ctx:
            extract_svg(dirty)
        self.assertIn("SVG invalido apos sanitizacao", str(ctx.exception))
        self.assertEqual(ctx.exception.candidate, dirty)

    def test_no_svg_block_has_no_candidate(self):
        with self.assertRaises(SvgExtractionError) as ctx:
            extract_svg("sem svg algum")
        self.assertIsNone(ctx.exception.candidate)


if __name__ == "__main__":
    unittest.main()
