"""Montagem do MP4 paisagem 1920x1080 (Requisito 5): lado a lado por padrao."""

import base64
import html as html_mod
import json
import shutil
import subprocess
from pathlib import Path

from .config import IMAGE_MEDIA_TYPES

WIDTH = 1920
HEIGHT = 1080
FPS = 30
INTRO_SECONDS = 4.0
CLIP_SECONDS = 5.0
ZOOM_MAX = 1.12
FADE_SECONDS = 0.4

# Layout lado a lado: dois paineis de 910x760 sobre fundo escuro, com o nome do
# modelo e a fonte sob cada painel (ou a referencia quando pareada).
PANEL_W = 910
PANEL_H = 760
PANEL_Y = 80
PANEL_XS = (36, 974)
BG_COLOR = "0x0f172a"
REFERENCE_LABEL = "Imagem de referencia"
REFERENCE_SUBLABEL = "Referencia"
REFERENCE_PANEL = {
    "reference": True,
    "label": REFERENCE_LABEL,
    "sublabel": REFERENCE_SUBLABEL,
}


class VideoError(RuntimeError):
    """Falha na montagem do video com o ffmpeg."""


def _bin(name):
    path = shutil.which(name)
    if not path:
        raise VideoError(f"executavel '{name}' nao encontrado no PATH")
    return path


FFMPEG_TIMEOUT = 600


def _run(cmd):
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=FFMPEG_TIMEOUT
        )
    except subprocess.TimeoutExpired as exc:
        raise VideoError(
            f"ffmpeg excedeu {FFMPEG_TIMEOUT}s ({' '.join(cmd[:4])}...)"
        ) from exc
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


def _data_uri(path):
    """Data URI da imagem de referencia para embutir no cartao de abertura."""
    path = Path(path)
    media = IMAGE_MEDIA_TYPES.get(path.suffix.lower(), "image/jpeg")
    raw = path.read_bytes()
    return f"data:{media};base64,{base64.b64encode(raw).decode('ascii')}"


def _intro_style():
    return """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  html, body { margin: 0; padding: 0; width: 1920px; height: 1080px; overflow: hidden; }
  body {
    background: linear-gradient(160deg, #0f2027 0%, #203a43 55%, #2c5364 100%);
    display: flex; align-items: center; justify-content: center;
    font-family: Inter, 'DejaVu Sans', sans-serif; color: #f5f7fa;
  }
  .badge { font-size: 30px; letter-spacing: 8px; text-transform: uppercase; color: #9fd3c7; margin-bottom: 30px; }
  h1 { font-size: 96px; margin: 0 0 44px; font-weight: 700; letter-spacing: 1px; }
  .prompt { font-size: 42px; line-height: 1.5; color: #e8eef2; font-style: italic; }
  .prompt::before { content: '\\201C'; }
  .prompt::after { content: '\\201D'; }
</style>
"""


def intro_html(prompt, reference_uri=None):
    """Cartao de abertura 1920x1080 com o titulo, o prompt fixo e, quando ha
    imagem de referencia, a foto ao lado do prompt."""
    esc = html_mod.escape(prompt)
    if reference_uri:
        return _intro_style() + f"""<style>
  .cols {{ display: flex; align-items: center; gap: 70px; padding: 0 80px; }}
  .card {{ max-width: 820px; }}
  .card .prompt {{ font-size: 34px; }}
  .refbox {{ text-align: center; }}
  .refbox img {{
    max-width: 800px; max-height: 720px; display: block; margin: 0 auto;
    border-radius: 14px; box-shadow: 0 18px 60px rgba(0, 0, 0, 0.45);
  }}
  .refcap {{ margin-top: 18px; font-size: 28px; color: #9fd3c7; letter-spacing: 2px; }}
</style>
</head>
<body>
  <div class="cols">
    <div class="card">
      <div class="badge">Comparativo de modelos</div>
      <h1>Cristo Redentor</h1>
      <p class="prompt">{esc}</p>
    </div>
    <div class="refbox">
      <img src="{reference_uri}" alt="Imagem de referencia">
      <div class="refcap">Imagem de referencia</div>
    </div>
  </div>
</body>
</html>
"""
    return _intro_style() + f"""<style>
  .card {{ max-width: 1400px; padding: 0 90px; text-align: center; }}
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


def plan_side_by_side_screens(clips, has_reference=False):
    """Planeja as telas do layout lado a lado.

    Com 2 ou mais resultados, pareia os resultados 2 a 2; se sobrar um impar,
    pareia com a referencia (quando houver) ou renderiza em painel unico.
    Com 1 resultado, pareia com a referencia ou fica em painel unico.
    """
    screens = []
    i = 0
    while i < len(clips):
        if i + 1 < len(clips):
            screens.append([clips[i], clips[i + 1]])
            i += 2
        elif has_reference:
            screens.append([clips[i], REFERENCE_PANEL])
            i += 1
        else:
            screens.append([clips[i]])
            i += 1
    return screens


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


def _build_single_clip(ffmpeg, font, work_dir, idx, clip, frames):
    """Comportamento anterior: um resultado em tela cheia com zoom lento."""
    clip_path = work_dir / f"{idx:02d}-clip.mp4"
    label_file = work_dir / f"{idx:02d}-label.txt"
    sub_file = work_dir / f"{idx:02d}-sub.txt"
    label_file.write_text(str(clip.get("label") or ""), encoding="utf-8")
    sublabel = str(clip.get("sublabel") or "")
    has_sub = bool(sublabel)
    sub_file.write_text(sublabel, encoding="utf-8")
    fade_out_start = CLIP_SECONDS - FADE_SECONDS
    zoom_amount = ZOOM_MAX - 1.0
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
    return clip_path


def _build_paired_clip(ffmpeg, font, work_dir, idx, panels, frames):
    """Tela com dois paineis lado a lado (resultados ou resultado + referencia),
    cada um com zoom lento sincronizado e nome/fonte sob o painel."""
    clip_path = work_dir / f"{idx:02d}-clip.mp4"
    zoom_amount = ZOOM_MAX - 1.0
    fade_out_start = CLIP_SECONDS - FADE_SECONDS
    text_files = []
    for pos in range(2):
        label_file = work_dir / f"{idx:02d}-{pos}-label.txt"
        sub_file = work_dir / f"{idx:02d}-{pos}-sub.txt"
        label_file.write_text(str(panels[pos].get("label") or ""), encoding="utf-8")
        sub_file.write_text(str(panels[pos].get("sublabel") or ""), encoding="utf-8")
        text_files.append((label_file, sub_file))
    filters = []
    for pos in range(2):
        filters.append(
            f"[{pos}:v]scale={PANEL_W}:{PANEL_H}:force_original_aspect_ratio=decrease"
            f":flags=lanczos,setsar=1,"
            f"pad={PANEL_W}:{PANEL_H}:(ow-iw)/2:(oh-ih)/2:color={BG_COLOR},"
            f"scale={PANEL_W * 3}:{PANEL_H * 3}:flags=lanczos,"
            f"zoompan=z='1+{zoom_amount:.4f}*on/{frames - 1}'"
            f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={frames}:s={PANEL_W}x{PANEL_H}:fps={FPS},setsar=1[p{pos}]"
        )
    filters.append(
        f"color=c={BG_COLOR}:s={WIDTH}x{HEIGHT}:r={FPS}:d={CLIP_SECONDS:.2f}[bg]"
    )
    filters.append(f"[bg][p0]overlay={PANEL_XS[0]}:{PANEL_Y}[t0]")
    filters.append(f"[t0][p1]overlay={PANEL_XS[1]}:{PANEL_Y}[t1]")
    prev = "t1"
    for pos, (label_file, sub_file) in enumerate(text_files):
        center = PANEL_XS[pos] + PANEL_W // 2
        out = f"l{pos}a"
        filters.append(
            f"[{prev}]drawtext=fontfile={font}:textfile={label_file}:fontsize=38"
            f":fontcolor=white:x={center}-text_w/2:y=872[{out}]"
        )
        prev = out
        out = f"l{pos}b"
        filters.append(
            f"[{prev}]drawtext=fontfile={font}:textfile={sub_file}:fontsize=27"
            f":fontcolor=0xdfe9ee:x={center}-text_w/2:y=926[{out}]"
        )
        prev = out
    filters.append(
        f"[{prev}]fade=t=in:st=0:d={FADE_SECONDS},"
        f"fade=t=out:st={fade_out_start:.2f}:d={FADE_SECONDS},format=yuv420p[vout]"
    )
    _run([
        ffmpeg, "-y",
        "-loop", "1", "-i", str(panels[0]["png"]),
        "-loop", "1", "-i", str(panels[1]["png"]),
        "-filter_complex", ";".join(filters),
        "-map", "[vout]",
        "-t", f"{CLIP_SECONDS:.2f}", "-r", str(FPS), "-an", *_encode_args(),
        str(clip_path),
    ])
    return clip_path


def build_video(prompt, clips, out_path, work_dir, layout="side-by-side",
                reference_path=None):
    """Gera o MP4 final: abertura com o prompt (e a referencia, quando houver)
    + telas de zoom lento.

    layout "side-by-side" (padrao): cada tela traz dois paineis lado a lado
    (dois resultados, ou resultado + referencia). layout "single" mantem o
    comportamento anterior: um resultado por tela.
    """
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = _bin("ffmpeg")
    font = _font_file()

    from .renderer import render_html

    ref_uri = _data_uri(reference_path) if reference_path else None
    intro_png = work_dir / "intro.png"
    render_html(intro_html(prompt, ref_uri), intro_png)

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
    if layout == "side-by-side":
        screens = plan_side_by_side_screens(
            clips, has_reference=reference_path is not None
        )
    elif layout == "single":
        screens = [[clip] for clip in clips]
    else:
        raise VideoError(f"layout de video desconhecido: {layout!r}")
    for idx, screen in enumerate(screens, start=1):
        panels = [
            {**panel, "png": Path(reference_path)} if panel.get("reference")
            else panel
            for panel in screen
        ]
        if len(panels) == 2:
            parts.append(
                _build_paired_clip(ffmpeg, font, work_dir, idx, panels, frames)
            )
        else:
            parts.append(
                _build_single_clip(ffmpeg, font, work_dir, idx, panels[0], frames)
            )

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
