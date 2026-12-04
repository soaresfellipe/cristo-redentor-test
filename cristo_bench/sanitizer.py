"""Sanitizacao e extracao do SVG devolvido pelos modelos (Requisito 9)."""

import re
import xml.etree.ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
DEFAULT_VIEWBOX = (800, 600)


class SvgExtractionError(ValueError):
    """A resposta do modelo nao contem um SVG utilizavel."""

    def __init__(self, message, candidate=None):
        super().__init__(message)
        # Bloco <svg> bruto encontrado na resposta (para salvar em disco mesmo
        # quando a sanitizacao falha); None quando nao ha bloco algum.
        self.candidate = candidate


_FENCE_RE = re.compile(r"```[^\n`]*\n(.*?)```", re.DOTALL)
_SVG_BLOCK_RE = re.compile(r"<svg\b.*?</svg\s*>", re.DOTALL | re.IGNORECASE)
_SVG_SELF_CLOSING_RE = re.compile(r"<svg\b[^>]*/>", re.IGNORECASE)
_SVG_UNCLOSED_RE = re.compile(r"<svg\b.*", re.DOTALL | re.IGNORECASE)
_DANGEROUS_RE = re.compile(
    r"<\s*(script|iframe|object|embed|foreignObject)\b[^>]*>.*?<\s*/\s*\1\s*>",
    re.DOTALL | re.IGNORECASE,
)
_DANGEROUS_SELF_CLOSING_RE = re.compile(
    r"<\s*(script|iframe|object|embed|foreignObject)\b[^>]*/\s*>",
    re.IGNORECASE,
)
_EVENT_ATTR_RE = re.compile(
    r"\son[a-zA-Z]+\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", re.IGNORECASE
)
_JS_URL_RE = re.compile(
    r"\s(href|xlink:href|src)\s*=\s*(\"[^\"]*javascript:[^\"]*\"|'[^']*javascript:[^']*')",
    re.IGNORECASE,
)
_EXTERNAL_URL_RE = re.compile(
    r"\s(href|xlink:href|src)\s*=\s*(\"https?:[^\"]*\"|'https?:[^']*')",
    re.IGNORECASE,
)
_STRAY_AMP_RE = re.compile(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)")
_ROOT_TAG_RE = re.compile(r"<svg\b([^>]*)>", re.IGNORECASE | re.DOTALL)
_INVALID_XML_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_STRAY_LT_RE = re.compile(r"<(?![A-Za-z_/!?])")
_TRAILING_OPEN_TAG_RE = re.compile(r"<[A-Za-z/!?][^>]*$", re.DOTALL)
_TAG_RE = re.compile(
    r"<(/?)([A-Za-z_][\w.:-]*)((?:\"[^\"]*\"|'[^']*'|[^>\"'])*)(/?)>",
    re.DOTALL,
)
_SKIP_RE = re.compile(r"<!--.*?-->|<!\[CDATA\[.*?\]\]>|<[?!][^>]*>", re.DOTALL)
_FINAL_SVG_CLOSE_RE = re.compile(r"</svg\s*>\s*$", re.IGNORECASE)
_SVG_CLOSE_RE = re.compile(r"</svg\s*>", re.IGNORECASE)


def extract_svg(text):
    """Extrai o maior bloco <svg>...</svg> da resposta e devolve o SVG sanitizado."""
    if not text or not text.strip():
        raise SvgExtractionError("resposta vazia do modelo")
    candidates = [m.group(1) for m in _FENCE_RE.finditer(text)]
    candidates.append(text)
    best = None
    for candidate in candidates:
        for block in _iter_svg_blocks(candidate):
            if best is None or len(block) > len(best):
                best = block
    if best is None:
        raise SvgExtractionError(
            "nenhum bloco <svg>...</svg> encontrado na resposta do modelo"
        )
    try:
        return clean_svg(best)
    except SvgExtractionError as exc:
        # Preserva o bloco bruto para que o chamador possa salva-lo em disco.
        raise SvgExtractionError(str(exc), candidate=best) from exc


def clean_svg(svg):
    """Limpa um SVG bruto: remove conteudo ativo, normaliza namespaces/viewBox e valida XML."""
    svg = _DANGEROUS_RE.sub("", svg)
    svg = _DANGEROUS_SELF_CLOSING_RE.sub("", svg)
    svg = _EVENT_ATTR_RE.sub("", svg)
    svg = _JS_URL_RE.sub("", svg)
    svg = _EXTERNAL_URL_RE.sub("", svg)
    svg = _STRAY_AMP_RE.sub("&amp;", svg)
    svg = _ensure_namespaces(svg)
    svg = _ensure_viewbox(svg)
    try:
        _validate_xml(svg)
    except SvgExtractionError:
        # Reparo conservador (sem inventar conteudo); se ainda assim falhar,
        # o erro original e reportado e o bloco bruto segue no .candidate.
        repaired = _repair_xml(svg)
        _validate_xml(repaired)
        svg = repaired
    return svg


def _iter_svg_blocks(text):
    blocks = [m.group(0) for m in _SVG_BLOCK_RE.finditer(text)]
    if blocks:
        yield from blocks
        return
    m = _SVG_SELF_CLOSING_RE.search(text)
    if m:
        yield m.group(0)
        return
    m = _SVG_UNCLOSED_RE.search(text)
    if m:
        yield m.group(0).rstrip() + "</svg>"


def _insert_in_root(svg, additions):
    m = _ROOT_TAG_RE.search(svg)
    if not m:
        return svg
    attrs = m.group(1)
    self_closing = attrs.rstrip().endswith("/")
    if self_closing:
        attrs = attrs.rstrip()[:-1]
    new_tag = "<svg" + attrs + additions + ("/>" if self_closing else ">")
    return svg[: m.start()] + new_tag + svg[m.end() :]


def _ensure_namespaces(svg):
    m = _ROOT_TAG_RE.search(svg)
    if not m:
        return svg
    attrs = m.group(1)
    additions = ""
    if not re.search(r"\bxmlns\s*=", attrs):
        additions += f' xmlns="{SVG_NS}"'
    if re.search(r"xlink:", svg, re.IGNORECASE) and "xmlns:xlink" not in attrs:
        additions += f' xmlns:xlink="{XLINK_NS}"'
    if additions:
        svg = _insert_in_root(svg, additions)
    return svg


def _ensure_viewbox(svg):
    m = _ROOT_TAG_RE.search(svg)
    if not m:
        return svg
    attrs = m.group(1)
    if re.search(r"\bviewBox\s*=", attrs, re.IGNORECASE):
        return svg
    width = _positive_number(_attr_value(attrs, "width"))
    height = _positive_number(_attr_value(attrs, "height"))
    if width is None or height is None:
        width, height = DEFAULT_VIEWBOX
    return _insert_in_root(svg, f' viewBox="0 0 {int(width)} {int(height)}"')


def _attr_value(attrs, name):
    m = re.search(
        rf"\b{name}\s*=\s*(\"([^\"]*)\"|'([^']*)')", attrs, re.IGNORECASE
    )
    if not m:
        return None
    return m.group(2) if m.group(2) is not None else m.group(3)


def _positive_number(raw):
    if raw is None:
        return None
    raw = raw.strip()
    if not raw or "%" in raw:
        return None
    m = re.match(r"^([0-9]*\.?[0-9]+)", raw)
    if not m:
        return None
    value = float(m.group(1))
    return value if value > 0 else None


def _repair_xml(svg):
    """Reparo seguro, sem inventar conteudo: remove caracteres de controle
    invalidos em XML, escapa '<' soltos no texto, descarta tag truncada no fim,
    corta lixo depois do fechamento da raiz e fecha tags que ficaram abertas
    em respostas cortadas."""
    svg = _INVALID_XML_CHARS_RE.sub("", svg)
    svg = _STRAY_LT_RE.sub("&lt;", svg)
    svg = _TRAILING_OPEN_TAG_RE.sub("", svg)
    svg = _drop_after_final_svg_close(svg)
    return _balance_tags(svg)


def _drop_after_final_svg_close(svg):
    """Remove texto/lixo depois do ultimo </svg> (a raiz deve ser unica)."""
    last = None
    for last in _SVG_CLOSE_RE.finditer(svg):
        pass
    if last is None:
        return svg
    trailing = svg[last.end():]
    if trailing.strip():
        return svg[: last.end()] + "\n"
    return svg


def _balance_tags(svg):
    """Fecha as tags que ficaram abertas (respostas truncadas), sem tocar no
    conteudo existente."""
    skip_spans = [(m.start(), m.end()) for m in _SKIP_RE.finditer(svg)]

    def in_skip(start):
        return any(s <= start < e for s, e in skip_spans)

    stack = []
    for m in _TAG_RE.finditer(svg):
        if in_skip(m.start()):
            continue
        closing, name = m.group(1), m.group(2)
        # O grupo de atributos e guloso e pode absorver o '/' de '/>';
        # self-closing e detectado pelo casamento completo.
        self_closing = m.group(0).rstrip().endswith("/>")
        if closing:
            if stack and stack[-1] == name:
                stack.pop()
            # Closer sem abertura correspondente no topo: ignorado.
        elif not self_closing:
            stack.append(name)
    if not stack:
        return svg
    m = _FINAL_SVG_CLOSE_RE.search(svg)
    if m and "svg" in stack:
        # O </svg> final fecha a raiz; so as tags internas abertas recebem closer.
        stack = [name for name in stack if name != "svg"]
        if not stack:
            return svg
    closers = "".join(f"</{name}>" for name in reversed(stack))
    if m:
        return svg[: m.start()] + closers + svg[m.start() :]
    return svg.rstrip() + closers


def _validate_xml(svg):
    try:
        ET.fromstring(svg)
    except ET.ParseError as exc:
        raise SvgExtractionError(f"SVG invalido apos sanitizacao: {exc}") from exc
