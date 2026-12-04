"""Carregamento do prompt fixo, das listas de modelos e da tabela de precos."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROMPT_PATH = ROOT / "prompts" / "cristo-redentor.txt"
MODELS_DIR = ROOT / "models"

SOURCES = ("openrouter", "commandcode")
SOURCE_LABELS = {"openrouter": "OpenRouter", "commandcode": "Command Code"}


def load_prompt(path=None):
    """Prompt fixo em pt-BR (Requisito 1)."""
    file_path = Path(path) if path else PROMPT_PATH
    prompt = file_path.read_text(encoding="utf-8").strip()
    if not prompt:
        raise ValueError(f"prompt vazio em {file_path}")
    return prompt


def _base_dir(base_dir=None):
    return Path(base_dir) if base_dir else MODELS_DIR


def load_model_list(source, variant, base_dir=None):
    """Lista de modelos de uma fonte ('short' ou 'full') (Requisito 2)."""
    if source not in SOURCES:
        raise ValueError(f"fonte desconhecida: {source!r}")
    if variant not in ("short", "full"):
        raise ValueError(f"variante de lista desconhecida: {variant!r}")
    path = _base_dir(base_dir) / f"{source}.{variant}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("source") != source:
        raise ValueError(f"lista {path} nao corresponde a fonte {source!r}")
    entries = []
    for item in data["models"]:
        if isinstance(item, str):
            entries.append({"id": item, "endpoint": None})
        else:
            entries.append({"id": item["id"], "endpoint": item.get("endpoint")})
    return entries


def load_commandcode_pricing(base_dir=None):
    """Tabela de precos da Command Code (US$ por 1M de tokens)."""
    path = _base_dir(base_dir) / "pricing_commandcode.json"
    return json.loads(path.read_text(encoding="utf-8"))
