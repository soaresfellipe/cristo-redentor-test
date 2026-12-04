"""Renderizacao de SVG em PNG 1920x1080 com Google Chrome headless (Requisito 4)."""

import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

WIDTH = 1920
HEIGHT = 1080
CHROME_CANDIDATES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")


class RenderError(RuntimeError):
    """Falha ao renderizar um PNG com o Chrome headless."""


def _find_chrome():
    for name in CHROME_CANDIDATES:
        path = shutil.which(name)
        if path:
            return path
    raise RenderError("Google Chrome nao encontrado no PATH")


def _validate_png(png_path, width, height):
    data = Path(png_path).read_bytes()
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise RenderError(f"arquivo gerado nao e um PNG valido: {png_path}")
    ihdr_width, ihdr_height = struct.unpack(">II", data[16:24])
    if (ihdr_width, ihdr_height) != (width, height):
        raise RenderError(
            f"PNG com dimensoes inesperadas: {ihdr_width}x{ihdr_height} "
            f"(esperado {width}x{height})"
        )


def _screenshot(html, png_path, width, height, chrome=None):
    chrome = chrome or _find_chrome()
    png_path = Path(png_path)
    png_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cristo-render-") as tmp:
        html_path = Path(tmp) / "page.html"
        html_path.write_text(html, encoding="utf-8")
        cmd = [
            chrome,
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--no-first-run",
            "--disable-extensions",
            "--disable-dev-shm-usage",
            "--hide-scrollbars",
            f"--user-data-dir={Path(tmp) / 'profile'}",
            f"--window-size={width},{height}",
            "--force-device-scale-factor=1",
            "--virtual-time-budget=4000",
            f"--screenshot={png_path.resolve()}",
            html_path.resolve().as_uri(),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if not png_path.exists():
            detail = (proc.stderr or proc.stdout or "")[-600:]
            raise RenderError(f"Chrome nao gerou o PNG ({png_path}): {detail}")
    _validate_png(png_path, width, height)
    return png_path


def _page_html(inner_svg, width, height, background):
    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  html, body {{ margin: 0; padding: 0; width: {width}px; height: {height}px; background: {background}; overflow: hidden; }}
  #wrap {{ width: {width}px; height: {height}px; box-sizing: border-box; padding: 48px; display: flex; align-items: center; justify-content: center; }}
  #wrap svg {{ max-width: 100% !important; max-height: 100% !important; width: auto !important; height: auto !important; }}
</style>
</head>
<body><div id="wrap">{inner_svg}</div></body>
</html>
"""


def render_html(html, png_path, width=WIDTH, height=HEIGHT, chrome=None, background="#ffffff"):
    """Faz screenshot de um HTML arbitrario (usado pelo cartao de abertura do video)."""
    return _screenshot(html, png_path, width, height, chrome=chrome)


def render_png(svg, png_path, width=WIDTH, height=HEIGHT, chrome=None, background="#f8fafc"):
    """Renderiza um SVG sanitizado em PNG paisagem 1920x1080."""
    return _screenshot(
        _page_html(svg, width, height, background), png_path, width, height, chrome=chrome
    )
