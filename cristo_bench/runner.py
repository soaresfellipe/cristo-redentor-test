"""Orquestracao das rodadas, persistencia dos artefatos e resumo (Requisito 3)."""

import json
import re
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from . import config
from .budget import BudgetExceededError, CommandCodeBudget
from .providers import (
    MAX_TOKENS,
    TRUNCATION_REASONS,
    CommandCodeProvider,
    DryRunProvider,
    OpenRouterProvider,
    ProviderError,
)
from .renderer import RenderError, render_png
from .sanitizer import SvgExtractionError, extract_svg
from .video import VideoError, build_video

CC_SAFETY_BUFFER_USD = 1.5
CC_DEFAULT_MAX_USD = 30.0


def _slug(model_id):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", model_id)


def _utc_now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _persist_raw_response(attempt_dir, raw_payload, raw_text):
    """Guarda o texto e o payload brutos da API em disco, para nenhuma resposta
    de modelo se perder (mesmo quando o SVG for invalido)."""
    if raw_text is not None:
        (attempt_dir / "resposta_texto.txt").write_text(raw_text, encoding="utf-8")
    if raw_payload is not None:
        (attempt_dir / "resposta_bruta.json").write_text(
            json.dumps(raw_payload, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )


def _save_invalid_svg(attempt_dir, exc):
    """Salva o bloco <svg> bruto rejeitado pela sanitizacao com nome explicito."""
    candidate = getattr(exc, "candidate", None)
    if not candidate:
        return None
    path = attempt_dir / "result.invalid.svg"
    path.write_text(candidate, encoding="utf-8")
    return path


def _new_call(src, model_id, round_no):
    return {
        "source": src,
        "fonte": config.SOURCE_LABELS[src],
        "modelo": model_id,
        "rodada": round_no,
        "status": "erro",
        "endpoint": None,
        "tokens_entrada": 0,
        "tokens_saida": 0,
        "custo_usd": 0.0,
        "origem_custo": None,
        "tempo_s": None,
        "motivo_parada": None,
        "truncada": False,
        "erro": None,
    }


def _base_metadata(src, model_id, prompt, round_no, endpoint, reference=None,
                   papel=None):
    return {
        "fonte": config.SOURCE_LABELS[src],
        "source": src,
        "modelo": model_id,
        "prompt": prompt,
        "rodada": round_no,
        "data": _utc_now_iso(),
        "referencia_caminho": reference["path"] if reference else None,
        "referencia_sha256": reference["sha256"] if reference else None,
        "referencia_enviada": False,
        "papel": papel,
        "tokens_entrada": 0,
        "tokens_saida": 0,
        "custo_usd": 0.0,
        "origem_custo": None,
        "tempo_s": None,
        "endpoint": endpoint,
        "motivo_parada": None,
        "truncada": False,
        "status": "erro",
        "erro": None,
        "resposta_bruta": None,
        "resposta_texto": None,
    }


def _summary_md(summary):
    lines = [
        "# Comparativo Cristo Redentor",
        "",
        f"- Corrida: `{summary['run_id']}`",
        f"- Inicio: {summary['data_inicio']} - Fim: {summary['data_fim']}",
        f"- Modo: {'dry-run (sem chamadas de API)' if summary['dry_run'] else 'real'}",
        f"- Modelos: lista `{summary['variant_modelos']}` - Rodadas: {summary['rounds']}",
        f"- Layout do video: {summary['video_layout']}",
        f"- Status: **{summary['status']}**",
    ]
    if summary.get("referencia_caminho"):
        lines.append(
            f"- Imagem de referencia: `{summary['referencia_caminho']}` "
            f"(sha256 `{summary['referencia_sha256']}`)"
        )
    if summary.get("motivo_aborto"):
        lines.append(f"- Motivo do aborto: {summary['motivo_aborto']}")
    lines += [
        "",
        "## Chamadas",
        "",
        "| Fonte | Modelo | Rodada | Status | Motivo parada | Tokens entrada | Tokens saida | Custo (USD) |",
        "|---|---|---:|---|---|---:|---:|---:|",
    ]
    for call in summary["chamadas"]:
        lines.append(
            f"| {call['fonte']} | `{call['modelo']}` | {call['rodada']} | "
            f"{call['status']} | {call.get('motivo_parada') or '-'} | "
            f"{call['tokens_entrada']} | {call['tokens_saida']} | "
            f"{call['custo_usd']:.6f} |"
        )
    lines += [
        "",
        "## Totais por fonte",
        "",
        "| Fonte | Chamadas | Sucessos | Truncados | Erros | Custo (USD) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    total_calls = 0
    total_ok = 0
    total_trunc = 0
    total_err = 0
    for label, totals in summary["totais_por_fonte"].items():
        total_calls += totals["chamadas"]
        total_ok += totals["sucessos"]
        total_trunc += totals.get("truncados", 0)
        total_err += totals["erros"]
        lines.append(
            f"| {label} | {totals['chamadas']} | {totals['sucessos']} | "
            f"{totals.get('truncados', 0)} | {totals['erros']} | "
            f"{totals['custo_usd']:.6f} |"
        )
    lines.append(
        f"| **Total** | {total_calls} | {total_ok} | {total_trunc} | {total_err} | "
        f"{summary['custo_total_usd']:.6f} |"
    )
    lines += ["", f"**Custo total: US$ {summary['custo_total_usd']:.6f}**"]
    if summary.get("commandcode_gasto_acumulado_usd") is not None:
        lines.append(
            f"Gasto acumulado Command Code (inclui corridas anteriores): "
            f"US$ {summary['commandcode_gasto_acumulado_usd']:.2f} de um teto de "
            f"US$ {summary['teto_commandcode_usd']:.2f}"
        )
    if summary.get("video"):
        lines.append(f"Video: `{summary['video']}`")
    if summary.get("video_erro"):
        lines.append(f"Erro no video: {summary['video_erro']}")
    return "\n".join(lines) + "\n"


def run_benchmark(
    *,
    source="commandcode",
    models_variant="short",
    rounds=1,
    dry_run=False,
    results_dir="results",
    commandcode_max_usd=CC_DEFAULT_MAX_USD,
    commandcode_prior_spend=0.0,
    prompt_path=None,
    models_dir=None,
    reference_path=None,
    video_layout="side-by-side",
    build_mp4=True,
):
    """Executa a corrida e devolve (codigo_de_saida, resumo)."""
    if rounds < 1:
        raise ValueError("--rounds deve ser >= 1")
    prompt = config.load_prompt(prompt_path)
    reference = config.load_reference_image(reference_path)
    run_id = time.strftime("%Y%m%d-%H%M%S")
    out_root = Path(results_dir) / run_id
    attempts_root = out_root / "attempts"
    attempts_root.mkdir(parents=True, exist_ok=True)

    if source in (None, "both"):
        selected = list(config.SOURCES)
    elif source in config.SOURCES:
        selected = [source]
    else:
        raise ValueError(f"fonte invalida: {source!r}")

    providers = {}
    budget = None
    for src in selected:
        if dry_run:
            providers[src] = DryRunProvider(src, config.SOURCE_LABELS[src])
            if src == "commandcode":
                budget = CommandCodeBudget(
                    config.load_commandcode_pricing(models_dir),
                    max_usd=commandcode_max_usd,
                    safety_buffer_usd=CC_SAFETY_BUFFER_USD,
                    prior_spend=commandcode_prior_spend,
                )
        elif src == "openrouter":
            providers[src] = OpenRouterProvider()
        else:
            provider = CommandCodeProvider()
            provider.refresh_catalog()
            providers[src] = provider
            budget = CommandCodeBudget(
                config.load_commandcode_pricing(models_dir),
                max_usd=commandcode_max_usd,
                safety_buffer_usd=CC_SAFETY_BUFFER_USD,
                prior_spend=commandcode_prior_spend,
            )

    calls = []
    aborted_reason = None
    started_at = _utc_now_iso()
    # Margem conservadora de tokens de entrada quando ha imagem de referencia
    # (bytes base64 em excesso de 4/3, ~1 token por 4 caracteres).
    reference_extra_tokens = (
        max(1, reference["size_bytes"] // 3) if reference else 0
    )

    for src in selected:
        provider = providers[src]
        models = config.load_model_list(src, models_variant, models_dir)
        for entry in models:
            model_id = entry["id"]
            for round_no in range(1, rounds + 1):
                if aborted_reason:
                    break
                call = _new_call(src, model_id, round_no)
                attempt_dir = (
                    attempts_root / src / _slug(model_id) / f"round-{round_no:02d}"
                )
                attempt_dir.mkdir(parents=True, exist_ok=True)
                papel = "baseline" if entry.get("role") == "baseline" else None
                metadata = _base_metadata(
                    src, model_id, prompt, round_no, entry.get("endpoint"),
                    reference=reference, papel=papel,
                )

                # Teto da Command Code: verificacao antes de cada chamada (Requisito 8).
                if budget is not None and src == "commandcode" and not dry_run:
                    try:
                        budget.check_before_call(
                            model_id, len(prompt), MAX_TOKENS,
                            extra_input_tokens=reference_extra_tokens,
                        )
                    except BudgetExceededError as exc:
                        metadata.update(status="abortado", erro=str(exc))
                        _write_json(attempt_dir / "metadata.json", metadata)
                        call.update(status="abortado", erro=str(exc))
                        calls.append(call)
                        aborted_reason = str(exc)
                        break

                t0 = time.monotonic()
                post_budget_abort = None
                raw_payload = None
                raw_text = None
                resultado = {}
                try:
                    result = provider.chat(
                        model_id, prompt, endpoint=entry.get("endpoint"),
                        round_no=round_no, reference=reference,
                    )
                    # Persistencia imediata: nenhuma resposta de modelo pode se
                    # perder, mesmo que a sanitizacao ou o render falhem depois.
                    raw_payload = result.get("raw")
                    raw_text = result.get("text")
                    _persist_raw_response(attempt_dir, raw_payload, raw_text)
                    elapsed = round(time.monotonic() - t0, 3)
                    in_tokens = int(result.get("input_tokens") or 0)
                    out_tokens = int(result.get("output_tokens") or 0)
                    cost = result.get("cost_usd")
                    origin = result.get("cost_origin")
                    if src == "openrouter" and cost is None:
                        estimate = provider.estimate_cost(
                            model_id, in_tokens, out_tokens
                        )
                        if estimate is not None:
                            cost, origin = estimate, "tabela-openrouter"
                    if src == "commandcode":
                        if dry_run:
                            cost, origin = 0.0, "dry-run"
                        else:
                            cost = budget.cost_from_usage(
                                model_id, in_tokens, out_tokens
                            )
                            origin = "tabela-commandcode"
                            try:
                                budget.record_actual_spend(cost)
                            except BudgetExceededError as exc:
                                post_budget_abort = str(exc)
                    finish_reason = result.get("finish_reason")
                    truncada = finish_reason in TRUNCATION_REASONS
                    resultado = {
                        "tokens_entrada": in_tokens,
                        "tokens_saida": out_tokens,
                        "custo_usd": round(float(cost or 0.0), 6),
                        "origem_custo": origin,
                        "tempo_s": elapsed,
                        "endpoint": result.get("endpoint") or entry.get("endpoint"),
                        "motivo_parada": finish_reason,
                        "truncada": truncada,
                        "referencia_enviada": bool(result.get("reference_sent")),
                    }
                    try:
                        svg = extract_svg(raw_text or "")
                    except SvgExtractionError as exc:
                        # Salva o SVG invalido com nome explicito; o PNG so e
                        # gerado quando o SVG sanitizado e valido e renderiza.
                        _save_invalid_svg(attempt_dir, exc)
                        if truncada:
                            # Parada por limite de tokens: o motivo real e a
                            # truncagem, nao um SVG generico invalido.
                            erro = (
                                f"resposta truncada por limite de tokens de saida "
                                f"(motivo_parada={finish_reason}); o modelo nao "
                                f"terminou o SVG ({exc})"
                            )
                            metadata.update(
                                resultado,
                                status="truncado",
                                erro=erro[:800],
                                resposta_bruta=raw_payload,
                                resposta_texto=raw_text,
                            )
                            call.update(
                                resultado,
                                status="truncado",
                                erro=erro[:300],
                            )
                        else:
                            raise
                    else:
                        (attempt_dir / "result.svg").write_text(svg, encoding="utf-8")
                        render_png(svg, attempt_dir / "result.png")
                        metadata.update(
                            resultado,
                            status="ok",
                            resposta_bruta=raw_payload,
                            resposta_texto=raw_text,
                        )
                        call.update(resultado, status="ok")
                except (ProviderError, SvgExtractionError, RenderError, OSError,
                        ValueError, KeyError) as exc:
                    metadata.update({
                        "tempo_s": round(time.monotonic() - t0, 3),
                        "status": "erro",
                        "erro": str(exc)[:800],
                        "resposta_bruta": raw_payload,
                        "resposta_texto": raw_text,
                        # Tokens e custo capturados mesmo quando a chamada ou a
                        # sanitizacao falham depois da resposta da API.
                        "tokens_entrada": resultado.get("tokens_entrada", 0),
                        "tokens_saida": resultado.get("tokens_saida", 0),
                        "custo_usd": resultado.get("custo_usd", 0.0),
                        "origem_custo": resultado.get("origem_custo"),
                        "endpoint": resultado.get(
                            "endpoint", metadata.get("endpoint")
                        ),
                        "motivo_parada": resultado.get("motivo_parada"),
                        "truncada": resultado.get("truncada", False),
                        "referencia_enviada": resultado.get(
                            "referencia_enviada", False
                        ),
                    })
                    call.update({
                        "status": "erro",
                        "erro": str(exc)[:300],
                        "tempo_s": metadata["tempo_s"],
                        "tokens_entrada": resultado.get("tokens_entrada", 0),
                        "tokens_saida": resultado.get("tokens_saida", 0),
                        "custo_usd": metadata["custo_usd"],
                        "origem_custo": resultado.get("origem_custo"),
                        "motivo_parada": resultado.get("motivo_parada"),
                        "truncada": resultado.get("truncada", False),
                    })
                _write_json(attempt_dir / "metadata.json", metadata)
                calls.append(call)
                if post_budget_abort:
                    aborted_reason = post_budget_abort
                    break

    totals = {}
    for src in selected:
        src_calls = [c for c in calls if c["source"] == src]
        totals[config.SOURCE_LABELS[src]] = {
            "chamadas": len(src_calls),
            "sucessos": sum(1 for c in src_calls if c["status"] == "ok"),
            "truncados": sum(1 for c in src_calls if c["status"] == "truncado"),
            "erros": sum(
                1 for c in src_calls if c["status"] in ("erro", "abortado")
            ),
            "custo_usd": round(sum(c["custo_usd"] for c in src_calls), 6),
        }
    grand_total = round(sum(t["custo_usd"] for t in totals.values()), 6)

    # Video MP4 paisagem com zoom lento (Requisito 5).
    video_rel = None
    video_error = None
    clips = []
    for call in calls:
        if call["status"] != "ok":
            continue
        png = (
            attempts_root / call["source"] / _slug(call["modelo"])
            / f"round-{call['rodada']:02d}" / "result.png"
        )
        if not png.exists():
            continue
        sublabel = config.SOURCE_LABELS[call["source"]]
        if rounds > 1:
            sublabel = f"{sublabel} - Rodada {call['rodada']}"
        clips.append({"png": png, "label": call["modelo"], "sublabel": sublabel})
    if build_mp4 and clips:
        try:
            build_video(
                prompt, clips, out_root / "video.mp4", out_root / "video_tmp",
                layout=video_layout,
                reference_path=reference["resolved_path"] if reference else None,
            )
            video_rel = "video.mp4"
        except VideoError as exc:
            video_error = str(exc)[:500]
        finally:
            shutil.rmtree(out_root / "video_tmp", ignore_errors=True)

    summary = {
        "run_id": run_id,
        "data_inicio": started_at,
        "data_fim": _utc_now_iso(),
        "dry_run": dry_run,
        "prompt": prompt,
        "variant_modelos": models_variant,
        "rounds": rounds,
        "video_layout": video_layout,
        "referencia_caminho": reference["path"] if reference else None,
        "referencia_sha256": reference["sha256"] if reference else None,
        "status": "abortado" if aborted_reason else "ok",
        "motivo_aborto": aborted_reason,
        "teto_commandcode_usd": commandcode_max_usd,
        "commandcode_gasto_acumulado_usd": (
            round(budget.spent_usd, 6) if budget else None
        ),
        "video": video_rel,
        "video_erro": video_error,
        "resultados_dir": str(out_root),
        "totais_por_fonte": totals,
        "custo_total_usd": grand_total,
        "chamadas": calls,
    }
    _write_json(out_root / "summary.json", summary)
    (out_root / "summary.md").write_text(_summary_md(summary), encoding="utf-8")

    exit_code = 0
    if aborted_reason:
        exit_code = 3
    elif video_error:
        exit_code = 2
    elif any(c["status"] in ("erro", "truncado") for c in calls):
        exit_code = 1
    return exit_code, summary
