"""Carregamento do prompt fixo, da imagem de referencia, das listas de modelos e da tabela de precos."""

import base64
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROMPT_PATH = ROOT / "prompts" / "cristo-redentor.txt"
MODELS_DIR = ROOT / "models"

SOURCES = ("openrouter", "commandcode")
SOURCE_LABELS = {"openrouter": "OpenRouter", "commandcode": "Command Code"}

# Formatos de imagem de referencia aceitos e o media type correspondente.
IMAGE_MEDIA_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


def load_prompt(path=None):
    """Prompt fixo em pt-BR (Requisito 1)."""
    file_path = Path(path) if path else PROMPT_PATH
    prompt = file_path.read_text(encoding="utf-8").strip()
    if not prompt:
        raise ValueError(f"prompt vazio em {file_path}")
    return prompt


def _probe_image_readable(file_path):
    """Verifica que a imagem realmente decodifica (1 frame com o ffmpeg).

    Um probe de cabecalho (ffprobe) aceita arquivos corrompidos que depois
    travam o ffmpeg; decodificar um frame e o teste real. Evita uma corrida
    inteira gastando credito com uma referencia ilegivel.
    """
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return  # ambiente sem ffmpeg: nao bloqueia
    try:
        proc = subprocess.run(
            [
                ffmpeg, "-v", "error", "-i", str(file_path),
                "-frames:v", "1", "-f", "null", "-",
            ],
            capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return
    if proc.returncode != 0:
        detail = (proc.stderr or "").strip().splitlines()
        detail = detail[-1] if detail else "sem detalhes"
        raise ValueError(
            f"imagem de referencia invalida ou ilegivel: {file_path} ({detail})"
        )


def load_reference_image(path=None):
    """Imagem de referencia opcional: caminho, sha256 e media type (Requisito 1).

    Devolve None quando nenhum caminho e informado (comportamento atual).
    O sha256 e calculado sobre os bytes brutos do arquivo e registrado no
    metadata de cada tentativa e no resumo da corrida.
    """
    if path is None:
        return None
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"imagem de referencia nao encontrada: {file_path}")
    media_type = IMAGE_MEDIA_TYPES.get(file_path.suffix.lower())
    if media_type is None:
        supported = ", ".join(sorted(IMAGE_MEDIA_TYPES))
        raise ValueError(
            f"formato de imagem de referencia nao suportado: {file_path.suffix!r} "
            f"(use um de: {supported})"
        )
    raw = file_path.read_bytes()
    if not raw:
        raise ValueError(f"imagem de referencia vazia: {file_path}")
    _probe_image_readable(file_path)
    return {
        "path": str(file_path),
        "resolved_path": str(file_path.resolve()),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "media_type": media_type,
        "data_b64": base64.b64encode(raw).decode("ascii"),
        "size_bytes": len(raw),
    }


def _base_dir(base_dir=None):
    return Path(base_dir) if base_dir else MODELS_DIR


def load_model_list(source, variant, base_dir=None):
    """Lista de modelos de uma fonte ('short' ou 'full') (Requisito 2).

    Cada entrada traz 'id', 'endpoint' e 'role' ('baseline' quando o item e o
    modelo de comparacao da corrida, pelo campo 'role' do item ou pelo
    'baseline_model' da lista).
    """
    if source not in SOURCES:
        raise ValueError(f"fonte desconhecida: {source!r}")
    if variant not in ("short", "full"):
        raise ValueError(f"variante de lista desconhecida: {variant!r}")
    path = _base_dir(base_dir) / f"{source}.{variant}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("source") != source:
        raise ValueError(f"lista {path} nao corresponde a fonte {source!r}")
    baseline_model = data.get("baseline_model")
    entries = []
    for item in data["models"]:
        if isinstance(item, str):
            entry = {"id": item, "endpoint": None, "role": None}
        else:
            entry = {
                "id": item["id"],
                "endpoint": item.get("endpoint"),
                "role": item.get("role"),
            }
        if entry["role"] is None and baseline_model and entry["id"] == baseline_model:
            entry["role"] = "baseline"
        entries.append(entry)
    return entries


def load_commandcode_pricing(base_dir=None):
    """Tabela de precos da Command Code (US$ por 1M de tokens)."""
    path = _base_dir(base_dir) / "pricing_commandcode.json"
    return json.loads(path.read_text(encoding="utf-8"))
