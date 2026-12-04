"""Interface de linha de comando do comparativo Cristo Redentor."""

import argparse
import sys

from .runner import run_benchmark


def build_parser():
    parser = argparse.ArgumentParser(
        prog="cristo-redentor",
        description=(
            "Comparativo 'Cristo Redentor': envia um prompt fixo em "
            "pt-BR para modelos da OpenRouter e da Command Code, salva cada tentativa "
            "e gera um MP4 paisagem 1920x1080 com zoom lento sobre cada resultado."
        ),
    )
    parser.add_argument(
        "--source", choices=("both", "openrouter", "commandcode"), default="both",
        help="fonte(s) a executar (padrao: both)",
    )
    parser.add_argument(
        "--models", choices=("short", "full"), default="short",
        help="lista de modelos (padrao: short)",
    )
    parser.add_argument(
        "--rounds", type=int, default=1, help="rodadas por modelo (padrao: 1)"
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="nao chama nenhuma API; gera SVGs ilustrativos e roda todo o pipeline local",
    )
    parser.add_argument(
        "--results-dir", default="results",
        help="diretorio base dos resultados (padrao: results)",
    )
    parser.add_argument(
        "--commandcode-max-usd", type=float, default=30.0,
        help="teto de credito da fonte Command Code em US$ (padrao: 30)",
    )
    parser.add_argument(
        "--commandcode-prior-spend", type=float, default=0.0,
        help=(
            "gasto previo acumulado na Command Code em US$; o teto considera esse "
            "valor para abortar corridas separadas"
        ),
    )
    parser.add_argument(
        "--prompt-file", default=None,
        help="caminho alternativo para o arquivo do prompt",
    )
    parser.add_argument(
        "--models-dir", default=None,
        help="diretorio alternativo para as listas de modelos",
    )
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        exit_code, summary = run_benchmark(
            source=args.source,
            models_variant=args.models,
            rounds=args.rounds,
            dry_run=args.dry_run,
            results_dir=args.results_dir,
            commandcode_max_usd=args.commandcode_max_usd,
            commandcode_prior_spend=args.commandcode_prior_spend,
            prompt_path=args.prompt_file,
            models_dir=args.models_dir,
        )
    except (ValueError, FileNotFoundError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 2
    print()
    print("=== Resumo da corrida ===")
    print(f"Corrida:  {summary['run_id']} ({'dry-run' if summary['dry_run'] else 'real'})")
    print(f"Status:   {summary['status']}")
    for label, totals in summary["totais_por_fonte"].items():
        print(
            f"{label + ':':14s} {totals['sucessos']} ok, {totals['erros']} erros, "
            f"US$ {totals['custo_usd']:.6f}"
        )
    print(f"{'Total:':14s} US$ {summary['custo_total_usd']:.6f}")
    if summary.get("video"):
        print(f"Video:    {summary['resultados_dir']}/{summary['video']}")
    print(f"Resultados em: {summary['resultados_dir']}")
    if summary.get("motivo_aborto"):
        print(f"ABORTADO: {summary['motivo_aborto']}", file=sys.stderr)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
