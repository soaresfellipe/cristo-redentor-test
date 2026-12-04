"""Montagem do MP4 paisagem 1920x1080 com zoom lento (Requisito 5)."""

import html as html_mod
import json
import shutil
import subprocess
from pathlib import Path

WIDTH = 1920
HEIGHT = 1080
FPS = 30
INTRO_SECONDS = 4.0
CLIP_SECONDS = 5.0
ZOOM_MAX = 1.12
FADE_SECONDS = 0.4


class VideoError(RuntimeError):
    """Falha na montagem do video com o ffmpeg."""


def _bin(name):
    path = shutil.which(name)
    if not path:
        raise VideoError(f"executavel '{name}' nao encontrado no PATH")
    return path


def _run(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise VideoError(
            f"ffmpeg falhou ({' '.join(cmd[:4])}...): {(proc.stderr or '')[-600:]}"
        )
    return proc


def _font_file():
    """Caminho de uma fonte com acentuacao correta para o drawtext."""
    try:
        proc = subprocess.run(
            ["fc-match", "-f", "%{file}", "Inter"],
            capture_output=True, text=True, timeout=10,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def intro_html(prompt):
    """Cartao de abertura 1920x1080 com o titulo e o prompt fixo na tela."""
    esc = html_mod.escape(prompt)
    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  html, body {{ margin: 0; padding: 0; width: 1920px; height: 1080px; overflow: hidden; }}
  body {{
    background: linear-gradient(160deg, #0f2027 0%, #203a43 55%, #2c5364 100%);
    display: flex; align-items: center; justify-content: center;
    font-family: Inter, 'DejaVu Sans', sans-serif; color: #f5f7fa;
  }}
  .card {{ max-width: 1400px; padding: 0 90px; text-align: center; }}
  .badge {{ font-size: 30px; letter-spacing: 8px; text-transform: uppercase; color: #9fd3c7; margin-bottom: 30px; }}
  h1 {{ font-size: 96px; margin: 0 0 44px; font-weight: 700; letter-spacing: 1px; }}
  .prompt {{ font-size: 42px; line-height: 1.5; color: #e8eef2; font-style: italic; }}
  .prompt::before {{ content: '\\201C'; }}
  .prompt::after {{ content: '\\201D'; }}
</style>
</head>
<body>
  <div class="card">
    <div class="badge">Comparativo de modelos</div>
    <h1>Cristo Redentor</h1>
    <p class="prompt">{esc}</p>
  </div>
</body>
</html>
"""


def probe_video(path):
    """Dimensoes, codec e duracao do video via ffprobe."""
    ffprobe = _bin("ffprobe")
    proc = subprocess.run(
        [
            ffprobe, "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height,codec_name",
            "-show_entries", "format=duration",
            "-of", "json", str(path),
        ],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        raise VideoError(f"ffprobe falhou: {(proc.stderr or '')[-400:]}")
    data = json.loads(proc.stdout or "{}")
    stream = (data.get("streams") or [{}])[0]
    fmt = data.get("format") or {}
    return {
        "width": stream.get("width"),
        "height": stream.get("height"),
        "codec": stream.get("codec_name"),
        "duration": float(fmt.get("duration") or 0.0),
    }


def _encode_args():
    return [
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
    ]


def build_video(prompt, clips, out_path, work_dir):
    """Gera o MP4 final: abertura com o prompt + um clipe de zoom lento por resultado.

    clips: lista de {"png": Path, "label": str, "sublabel": str}.
    """
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = _bin("ffmpeg")
    font = _font_file()

    from .renderer import render_html

    intro_png = work_dir / "intro.png"
    render_html(intro_html(prompt), intro_png)

    parts = []
    intro_clip = work_dir / "00-intro.mp4"
    intro_fade_out = INTRO_SECONDS - FADE_SECONDS
    _run([
        ffmpeg, "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(intro_png),
        "-vf",
        f"fade=t=in:st=0:d={FADE_SECONDS},fade=t=out:st={intro_fade_out:.2f}:d={FADE_SECONDS},format=yuv420p",
        "-t", f"{INTRO_SECONDS:.2f}", "-r", str(FPS), "-an", *_encode_args(),
        str(intro_clip),
    ])
    parts.append(intro_clip)

    frames = int(CLIP_SECONDS * FPS)
    zoom_amount = ZOOM_MAX - 1.0
    for idx, clip in enumerate(clips, start=1):
        clip_path = work_dir / f"{idx:02d}-clip.mp4"
        label_file = work_dir / f"{idx:02d}-label.txt"
        sub_file = work_dir / f"{idx:02d}-sub.txt"
        label_file.write_text(str(clip.get("label") or ""), encoding="utf-8")
        sublabel = str(clip.get("sublabel") or "")
        has_sub = bool(sublabel)
        sub_file.write_text(sublabel, encoding="utf-8")
        fade_out_start = CLIP_SECONDS - FADE_SECONDS
        filters = [
            "scale=3840:2160:flags=lanczos",
            (
                f"zoompan=z='1+{zoom_amount:.4f}*on/{frames - 1}'"
                f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                f":d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS}"
            ),
            "drawbox=x=0:y=ih-140:w=iw:h=140:color=black@0.55:t=fill",
        ]
        if has_sub:
            filters.append(
                f"drawtext=fontfile={font}:textfile={label_file}:fontsize=48"
                ":fontcolor=white:x=(w-text_w)/2:y=h-108"
            )
            filters.append(
                f"drawtext=fontfile={font}:textfile={sub_file}:fontsize=34"
                ":fontcolor=0xdfe9ee:x=(w-text_w)/2:y=h-52"
            )
        else:
            filters.append(
                f"drawtext=fontfile={font}:textfile={label_file}:fontsize=48"
                ":fontcolor=white:x=(w-text_w)/2:y=h-82"
            )
        filters.append(
            f"fade=t=in:st=0:d={FADE_SECONDS},fade=t=out:st={fade_out_start:.2f}:d={FADE_SECONDS}"
        )
        filters.append("format=yuv420p")
        _run([
            ffmpeg, "-y", "-loop", "1", "-i", str(clip["png"]),
            "-vf", ",".join(filters),
            "-t", f"{CLIP_SECONDS:.2f}", "-r", str(FPS), "-an", *_encode_args(),
            str(clip_path),
        ])
        parts.append(clip_path)

    list_file = work_dir / "concat.txt"
    list_file.write_text(
        "".join(f"file '{p.resolve()}'\n" for p in parts), encoding="utf-8"
    )
    _run([
        ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
        "-c", "copy", "-movflags", "+faststart", str(out_path),
    ])
    info = probe_video(out_path)
    if info.get("width") != WIDTH or info.get("height") != HEIGHT:
        raise VideoError(f"video final com dimensoes inesperadas: {info}")
    return out_path
