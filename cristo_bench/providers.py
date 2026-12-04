"""Clientes das fontes OpenRouter e Command Code (Requisitos 3 e 7)."""

import hashlib
import json
import os
import time
import urllib.error
import urllib.request

OPENROUTER_BASE = "https://openrouter.ai/api/v1"
COMMANDCODE_BASE = "https://api.commandcode.ai/provider/v1"
ANTHROPIC_VERSION = "2023-06-01"
# Teto de tokens de saida por chamada: precisa comportar um SVG completo dos
# modelos (com 8000 os Claude truncavam o SVG no meio de um atributo).
MAX_TOKENS = 32000
# Motivos de parada que indicam corte por limite de tokens de saida:
# "length" no formato OpenAI, "max_tokens" no formato Anthropic Messages.
TRUNCATION_REASONS = frozenset({"length", "max_tokens"})
RETRYABLE_STATUS = (429, 502, 503, 504)
MAX_RETRIES = 3
USER_AGENT = "cristo-redentor-test/1.0"

# Referencia de nivel de modulo para permitir patch nos testes.
_urlopen = urllib.request.urlopen


class ProviderError(RuntimeError):
    """Falha ao chamar uma fonte (sem nunca expor a chave de API)."""


def _redact(text, *secrets):
    for secret in secrets:
        if secret:
            text = text.replace(str(secret), "***")
    return text


def http_json(method, url, headers, payload=None, timeout=180, secrets=()):
    """POST/GET JSON com retry para erros transitorios e redacao de segredos."""
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    attempt = 0
    while True:
        try:
            with _urlopen(req, timeout=timeout) as resp:
                status = getattr(resp, "status", 200) or 200
                body = resp.read().decode("utf-8", errors="replace")
                if status >= 400:
                    # Defensivo: algum double-stub pode devolver o erro sem levantar.
                    message = _redact(body[:2000], *secrets)
                    if status in RETRYABLE_STATUS and attempt < MAX_RETRIES - 1:
                        attempt += 1
                        time.sleep(2 ** attempt)
                        continue
                    raise ProviderError(f"HTTP {status} de {url}: {message}")
                return json.loads(body), status
        except urllib.error.HTTPError as exc:
            try:
                raw = exc.read().decode("utf-8", errors="replace")[:2000]
            except Exception:
                raw = ""
            message = _redact(raw, *secrets)
            if exc.code in RETRYABLE_STATUS and attempt < MAX_RETRIES - 1:
                attempt += 1
                time.sleep(2 ** attempt)
                continue
            raise ProviderError(f"HTTP {exc.code} de {url}: {message}") from exc
        except urllib.error.URLError as exc:
            if attempt < MAX_RETRIES - 1:
                attempt += 1
                time.sleep(2 ** attempt)
                continue
            raise ProviderError(f"erro de rede ao chamar {url}: {exc.reason}") from exc


def anthropic_image_content(prompt, reference):
    """Conteudo no formato Anthropic Messages: bloco de imagem base64 + texto
    quando ha referencia; string simples quando nao ha (comportamento atual)."""
    if reference is None:
        return prompt
    return [
        {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": reference["media_type"],
                "data": reference["data_b64"],
            },
        },
        {"type": "text", "text": prompt},
    ]


def openai_image_content(prompt, reference):
    """Conteudo no formato OpenAI: blocos text + image_url (data URI) quando ha
    referencia; string simples quando nao ha."""
    if reference is None:
        return prompt
    return [
        {"type": "text", "text": prompt},
        {
            "type": "image_url",
            "image_url": {
                "url": f"data:{reference['media_type']};base64,{reference['data_b64']}"
            },
        },
    ]


def _model_supports_images(info):
    """Detecta suporte a entrada de imagem nos metadados do catalogo."""
    if not isinstance(info, dict):
        return False
    arch = info.get("architecture") or {}
    modalities = (
        info.get("input_modalities")
        or arch.get("input_modalities")
        or arch.get("input_modality")
        or info.get("supports_image_input")
    )
    if isinstance(modalities, bool):
        return modalities
    if isinstance(modalities, str):
        modalities = [modalities]
    if not isinstance(modalities, (list, tuple)):
        return False
    return any(str(m).lower() == "image" for m in modalities)


def _content_to_text(content):
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                parts.append(item.get("text") or "")
        return "".join(parts)
    return str(content)


class OpenRouterProvider:
    """POST /chat/completions com auth Bearer OPENROUTER_API_KEY."""

    name = "openrouter"
    label = "OpenRouter"

    def __init__(self, api_key=None, base_url=OPENROUTER_BASE):
        self.api_key = api_key if api_key is not None else os.environ.get("OPENROUTER_API_KEY")
        self.base_url = base_url.rstrip("/")
        self._catalog = None

    def require_key(self):
        if not self.api_key:
            raise ProviderError(
                "OPENROUTER_API_KEY nao definida no ambiente; exporte a chave antes de rodar sem --dry-run"
            )

    def _headers(self):
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        }

    def refresh_catalog(self):
        try:
            data, _ = http_json(
                "GET", f"{self.base_url}/models", {"User-Agent": USER_AGENT},
                secrets=(self.api_key,),
            )
        except ProviderError:
            return False
        self._catalog = {m["id"]: m for m in data.get("data", [])}
        return True

    def catalog(self):
        if self._catalog is None:
            self.refresh_catalog()
        return self._catalog or {}

    def supports_image(self, model_id):
        """True quando o catalogo indica entrada de imagem para o modelo."""
        return _model_supports_images(self.catalog().get(model_id))

    def estimate_cost(self, model_id, input_tokens, output_tokens):
        entry = self.catalog().get(model_id) or {}
        pricing = entry.get("pricing") or {}
        try:
            prompt_rate = float(pricing.get("prompt") or 0)
            completion_rate = float(pricing.get("completion") or 0)
        except (TypeError, ValueError):
            return None
        return input_tokens * prompt_rate + output_tokens * completion_rate

    def chat(self, model_id, prompt, endpoint=None, round_no=1, reference=None):
        self.require_key()
        # Formato OpenAI: so envia a imagem quando o provedor suporta.
        send_image = reference is not None and self.supports_image(model_id)
        content = openai_image_content(prompt, reference) if send_image else prompt
        payload = {
            "model": model_id,
            "messages": [{"role": "user", "content": content}],
            "max_tokens": MAX_TOKENS,
            "usage": {"include": True},
        }
        data, _ = http_json(
            "POST", f"{self.base_url}/chat/completions", self._headers(),
            payload=payload, secrets=(self.api_key,),
        )
        try:
            choice = data["choices"][0]
            content = choice["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(
                f"resposta inesperada da OpenRouter para {model_id}"
            ) from exc
        usage = data.get("usage") or {}
        cost = usage.get("cost")
        cost_usd = float(cost) if isinstance(cost, (int, float)) else None
        return {
            "text": _content_to_text(content),
            "input_tokens": int(usage.get("prompt_tokens") or 0),
            "output_tokens": int(usage.get("completion_tokens") or 0),
            "cost_usd": cost_usd,
            "cost_origin": "api" if cost_usd is not None else None,
            "endpoint": "/chat/completions",
            "finish_reason": choice.get("finish_reason"),
            "reference_sent": send_image,
            "raw": data,
        }


class CommandCodeProvider:
    """Fonte Command Code: roteia cada modelo para o endpoint correto.

    Modelos Claude respondem em POST /messages (formato Anthropic Messages); os
    demais em POST /chat/completions (formato OpenAI). O roteamento usa o
    catalogo local (campo supported_endpoints de GET /models) e ha fallback
    automatico quando a API responde 400 pedindo /messages.
    """

    name = "commandcode"
    label = "Command Code"

    def __init__(self, api_key=None, base_url=COMMANDCODE_BASE, catalog_endpoints=None):
        self.api_key = api_key if api_key is not None else os.environ.get("COMMANDCODE_API_KEY")
        self.base_url = base_url.rstrip("/")
        self._endpoints = dict(catalog_endpoints or {})
        self._image_support = {}

    def require_key(self):
        if not self.api_key:
            raise ProviderError(
                "COMMANDCODE_API_KEY nao definida no ambiente; exporte a chave antes de rodar sem --dry-run"
            )

    def _headers(self, anthropic=False):
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        }
        if anthropic:
            headers["anthropic-version"] = ANTHROPIC_VERSION
        return headers

    def refresh_catalog(self):
        try:
            data, _ = http_json(
                "GET", f"{self.base_url}/models", {"User-Agent": USER_AGENT},
                secrets=(self.api_key,),
            )
        except ProviderError:
            return False
        for model in data.get("data", []):
            endpoints = model.get("supported_endpoints") or []
            if endpoints:
                self._endpoints[model["id"]] = endpoints
            self._image_support[model["id"]] = _model_supports_images(model)
        return True

    def supports_image(self, model_id):
        """True quando o catalogo indica entrada de imagem para o modelo.

        Sem informacao no catalogo, o padrao conservador e nao enviar imagem
        (o modelo recebe so o texto, como antes).
        """
        return bool(self._image_support.get(model_id, False))

    def resolve_endpoint(self, model_id, hint=None):
        endpoints = self._endpoints.get(model_id)
        if endpoints:
            if hint and hint in endpoints:
                return hint
            return "/chat/completions" if "/chat/completions" in endpoints else endpoints[0]
        if hint:
            return hint
        # Heuristica local quando o catalogo nao esta disponivel.
        return "/messages" if model_id.lower().startswith("claude") else "/chat/completions"

    def chat(self, model_id, prompt, endpoint=None, round_no=1, reference=None):
        self.require_key()
        chosen = self.resolve_endpoint(model_id, endpoint)
        try:
            return self._chat_on(model_id, prompt, chosen, reference=reference)
        except ProviderError as exc:
            # Fallback defensivo: 400 pedindo o formato Anthropic Messages.
            if chosen == "/chat/completions" and "/messages" in str(exc):
                return self._chat_on(model_id, prompt, "/messages", reference=reference)
            raise

    def _chat_on(self, model_id, prompt, endpoint, reference=None):
        url = f"{self.base_url}{endpoint}"
        if endpoint == "/messages":
            # Formato Anthropic Messages: a imagem vai como bloco base64.
            content = anthropic_image_content(prompt, reference)
            reference_sent = reference is not None
            payload = {
                "model": model_id,
                "max_tokens": MAX_TOKENS,
                "messages": [{"role": "user", "content": content}],
            }
            data, _ = http_json(
                "POST", url, self._headers(anthropic=True), payload=payload,
                secrets=(self.api_key,),
            )
            text = _content_to_text(data.get("content"))
            usage = data.get("usage") or {}
            input_tokens = int(usage.get("input_tokens") or 0)
            output_tokens = int(usage.get("output_tokens") or 0)
            finish_reason = data.get("stop_reason")
        else:
            # Formato OpenAI: so envia a imagem quando o catalogo suporta.
            send_image = reference is not None and self.supports_image(model_id)
            content = openai_image_content(prompt, reference) if send_image else prompt
            reference_sent = send_image
            payload = {
                "model": model_id,
                "messages": [{"role": "user", "content": content}],
                "max_tokens": MAX_TOKENS,
            }
            data, _ = http_json(
                "POST", url, self._headers(), payload=payload,
                secrets=(self.api_key,),
            )
            try:
                choice = data["choices"][0]
                content = choice["message"]["content"]
            except (KeyError, IndexError, TypeError) as exc:
                raise ProviderError(
                    f"resposta inesperada da Command Code para {model_id}"
                ) from exc
            text = _content_to_text(content)
            usage = data.get("usage") or {}
            input_tokens = int(usage.get("prompt_tokens") or 0)
            output_tokens = int(usage.get("completion_tokens") or 0)
            finish_reason = choice.get("finish_reason")
        return {
            "text": text,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": None,
            "cost_origin": None,
            "endpoint": endpoint,
            "finish_reason": finish_reason,
            "reference_sent": reference_sent,
            "raw": data,
        }


def dry_run_svg(source, model_id, round_no):
    """SVG ilustrativo e deterministico do Cristo Redentor (so para --dry-run)."""
    seed = hashlib.sha256(f"{source}|{model_id}|{round_no}".encode("utf-8")).hexdigest()
    hue = int(seed[:4], 16) % 360
    hue2 = (hue + 40) % 360
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 600">\n'
        '  <defs>\n'
        f'    <linearGradient id="ceu" x1="0" y1="0" x2="0" y2="1">\n'
        f'      <stop offset="0" stop-color="hsl({hue},70%,70%)"/>\n'
        f'      <stop offset="1" stop-color="hsl({hue2},65%,88%)"/>\n'
        '    </linearGradient>\n'
        '  </defs>\n'
        '  <rect width="800" height="600" fill="url(#ceu)"/>\n'
        '  <circle cx="650" cy="110" r="55" fill="hsl(45,90%,72%)" opacity="0.9"/>\n'
        '  <ellipse cx="170" cy="110" rx="95" ry="26" fill="#ffffff" opacity="0.75"/>\n'
        '  <ellipse cx="260" cy="145" rx="75" ry="20" fill="#ffffff" opacity="0.6"/>\n'
        '  <path d="M110 600 L355 250 L400 225 L445 250 L690 600 Z" fill="#2f6b3a"/>\n'
        '  <path d="M295 600 L400 305 L470 345 L565 600 Z" fill="#25552e" opacity="0.85"/>\n'
        '  <rect x="366" y="192" width="68" height="62" fill="#b9b2a4"/>\n'
        '  <rect x="352" y="248" width="96" height="26" fill="#a49c8d"/>\n'
        '  <path d="M372 196 L400 118 L428 196 Z" fill="#d8d3c8"/>\n'
        '  <rect x="286" y="126" width="228" height="20" rx="10" fill="#d8d3c8"/>\n'
        '  <ellipse cx="400" cy="106" rx="14" ry="18" fill="#cfc9bd"/>\n'
        '</svg>'
    )


class DryRunProvider:
    """Provedor ficticio do modo --dry-run: nao chama nenhuma API (Requisito 7)."""

    def __init__(self, name, label):
        self.name = name
        self.label = label

    def refresh_catalog(self):
        return True

    def estimate_cost(self, model_id, input_tokens, output_tokens):
        return 0.0

    def chat(self, model_id, prompt, endpoint=None, round_no=1, reference=None):
        svg = dry_run_svg(self.name, model_id, round_no)
        raw_text = (
            f"Aqui esta o SVG gerado (dry-run, variacao {round_no}):\n"
            f"```svg\n{svg}\n```\n"
            "Qualquer ajuste, e so pedir!"
        )
        return {
            "text": raw_text,
            "input_tokens": max(1, len(prompt) // 4),
            "output_tokens": max(1, len(svg) // 4),
            "cost_usd": 0.0,
            "cost_origin": "dry-run",
            "endpoint": endpoint or "/dry-run",
            "finish_reason": "stop",
            "reference_sent": reference is not None,
            "raw": {"dry_run": True, "content": raw_text},
        }
