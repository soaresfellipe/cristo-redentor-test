"""Nenhuma resposta de modelo pode se perder, mesmo com SVG invalido."""

import base64
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cristo_bench import runner
from cristo_bench.cli import main

# SVG estruturalmente quebrado que o reparo seguro nao consegue consertar
# (</G> nao corresponde a <g>).
INVALID_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 4">'
    "<g></G></svg>"
)

# SVG truncado (resposta cortada) que o reparo seguro consegue fechar.
TRUNCATED_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
    '<g><rect width="100" height="100" fill="red"/>'
)


class FakeStaticProvider:
    """Provedor ficticio que devolve sempre o mesmo texto/payload."""

    name = "commandcode"
    label = "Command Code"

    def __init__(self, text, payload):
        self._text = text
        self._payload = payload

    def refresh_catalog(self):
        return True

    def estimate_cost(self, model_id, input_tokens, output_tokens):
        return 0.0

    def chat(self, model_id, prompt, endpoint=None, round_no=1, reference=None):
        return {
            "text": self._text,
            "input_tokens": 11,
            "output_tokens": 22,
            "cost_usd": 0.0,
            "cost_origin": "fake",
            "endpoint": endpoint or "/messages",
            "reference_sent": reference is not None,
            "raw": self._payload,
        }


def _fake_provider_factory(text):
    payload = {
        "content": [{"type": "text", "text": text}],
        "usage": {"input_tokens": 11, "output_tokens": 22},
    }
    wrapped = f"Aqui esta o SVG pedido:\n```svg\n{text}\n```\nEspero que goste!"
    return lambda name, label: FakeStaticProvider(wrapped, payload)


class FakeTokenLimitedProvider(FakeStaticProvider):
    """Provedor que parou por limite de tokens de saida (formato Anthropic)."""

    def chat(self, model_id, prompt, endpoint=None, round_no=1, reference=None):
        out = super().chat(
            model_id, prompt, endpoint=endpoint, round_no=round_no,
            reference=reference,
        )
        out["finish_reason"] = "max_tokens"
        out["input_tokens"] = 11
        out["output_tokens"] = 32000
        return out


def _token_limited_factory(text):
    payload = {
        "content": [{"type": "text", "text": text}],
        "stop_reason": "max_tokens",
        "usage": {"input_tokens": 11, "output_tokens": 32000},
    }
    wrapped = f"Aqui esta o SVG pedido:\n```svg\n{text}\n```\nEspero que goste!"
    return lambda name, label: FakeTokenLimitedProvider(wrapped, payload)


class TestRunnerResponsePersistence(unittest.TestCase):
    def _run(self, results, text):
        with mock.patch.object(
            runner, "DryRunProvider", _fake_provider_factory(text)
        ):
            return main([
                "--dry-run", "--models", "short", "--rounds", "1",
                "--results-dir", str(results),
            ])

    def _single_attempt(self, results):
        run_dir = next(results.iterdir())
        metas = list((run_dir / "attempts").rglob("metadata.json"))
        # Padrao novo: Command Code, 1 modelo (Opus, baseline) x 1 rodada.
        self.assertEqual(len(metas), 1)
        return run_dir, json.loads(metas[0].read_text(encoding="utf-8")), metas[0]

    def test_invalid_svg_keeps_raw_response_and_marks_error(self):
        with tempfile.TemporaryDirectory(prefix="cristo-invalid-") as tmp:
            results = Path(tmp) / "results"
            exit_code = self._run(results, INVALID_SVG)
            self.assertEqual(exit_code, 1)

            run_dir, meta, meta_path = self._single_attempt(results)
            self.assertEqual(meta["status"], "erro")
            self.assertIn("SVG invalido apos sanitizacao", meta["erro"])
            # Texto bruto e payload bruto da API preservados no metadata.
            self.assertIn(INVALID_SVG, meta["resposta_texto"])
            self.assertEqual(meta["resposta_bruta"]["usage"],
                             {"input_tokens": 11, "output_tokens": 22})
            # E tambem em disco, para nenhuma resposta se perder.
            self.assertEqual(
                (meta_path.parent / "resposta_texto.txt").read_text(encoding="utf-8"),
                meta["resposta_texto"],
            )
            payload_on_disk = json.loads(
                (meta_path.parent / "resposta_bruta.json").read_text(encoding="utf-8")
            )
            self.assertEqual(payload_on_disk, meta["resposta_bruta"])
            # SVG invalido salvo com nome explicito; sem SVG valido e sem PNG.
            invalid_path = meta_path.parent / "result.invalid.svg"
            self.assertTrue(invalid_path.exists())
            self.assertIn(INVALID_SVG, invalid_path.read_text(encoding="utf-8"))
            self.assertFalse((meta_path.parent / "result.svg").exists())
            self.assertFalse((meta_path.parent / "result.png").exists())

            summary = json.loads(
                (run_dir / "summary.json").read_text(encoding="utf-8")
            )
            self.assertEqual(summary["status"], "ok")  # corrida nao abortada
            self.assertEqual(list(summary["totais_por_fonte"].keys()), ["Command Code"])
            totals = summary["totais_por_fonte"]["Command Code"]
            self.assertEqual(totals["erros"], 1)
            self.assertEqual(totals["sucessos"], 0)

    def test_truncated_svg_is_repaired_and_renders(self):
        with tempfile.TemporaryDirectory(prefix="cristo-repair-") as tmp:
            results = Path(tmp) / "results"
            exit_code = self._run(results, TRUNCATED_SVG)
            self.assertEqual(exit_code, 0)

            run_dir, meta, meta_path = self._single_attempt(results)
            self.assertEqual(meta["status"], "ok")
            self.assertIn("</g></svg>", (meta_path.parent / "result.svg")
                          .read_text(encoding="utf-8"))
            self.assertIn('<rect width="100" height="100" fill="red"/>',
                          (meta_path.parent / "result.svg").read_text(encoding="utf-8"))
            self.assertTrue((meta_path.parent / "result.png").exists())
            self.assertFalse((meta_path.parent / "result.invalid.svg").exists())
            # Resposta bruta continua guardada mesmo no sucesso.
            self.assertIn(TRUNCATED_SVG, meta["resposta_texto"])
            self.assertEqual(meta["resposta_bruta"]["usage"]["input_tokens"], 11)
            self.assertTrue((meta_path.parent / "resposta_texto.txt").exists())
            self.assertTrue((meta_path.parent / "resposta_bruta.json").exists())

    def test_truncated_stop_marks_attempt_as_truncated_not_invalid(self):
        with tempfile.TemporaryDirectory(prefix="cristo-trunc-") as tmp:
            results = Path(tmp) / "results"
            with mock.patch.object(
                runner, "DryRunProvider", _token_limited_factory(INVALID_SVG)
            ):
                exit_code = main([
                    "--dry-run", "--models", "short", "--rounds", "1",
                    "--results-dir", str(results),
                ])
            self.assertEqual(exit_code, 1)

            run_dir, meta, meta_path = self._single_attempt(results)
            # Status explicito de truncagem, em vez de "erro"/"SVG invalido".
            self.assertEqual(meta["status"], "truncado")
            self.assertIn("limite de tokens", meta["erro"])
            self.assertIn("max_tokens", meta["erro"])
            self.assertTrue(meta["truncada"])
            self.assertEqual(meta["motivo_parada"], "max_tokens")
            # Tokens e custo capturados mesmo com a chamada truncada.
            self.assertEqual(meta["tokens_entrada"], 11)
            self.assertEqual(meta["tokens_saida"], 32000)
            self.assertEqual(meta["origem_custo"], "dry-run")
            # Resposta bruta segue preservada (Requisito 4).
            self.assertIn(INVALID_SVG, meta["resposta_texto"])
            self.assertEqual(
                meta["resposta_bruta"]["stop_reason"], "max_tokens"
            )
            self.assertTrue((meta_path.parent / "resposta_texto.txt").exists())
            self.assertTrue((meta_path.parent / "resposta_bruta.json").exists())
            self.assertTrue((meta_path.parent / "result.invalid.svg").exists())
            self.assertFalse((meta_path.parent / "result.svg").exists())
            self.assertFalse((meta_path.parent / "result.png").exists())

            summary = json.loads(
                (run_dir / "summary.json").read_text(encoding="utf-8")
            )
            self.assertEqual(summary["status"], "ok")  # corrida nao abortada
            for label, totals in summary["totais_por_fonte"].items():
                self.assertEqual(totals["truncados"], 1, label)
                self.assertEqual(totals["erros"], 0, label)
                self.assertEqual(totals["sucessos"], 0, label)
            self.assertIn("Truncados", (run_dir / "summary.md").read_text(encoding="utf-8"))

    def test_truncated_stop_with_valid_svg_still_succeeds_but_records_reason(self):
        with tempfile.TemporaryDirectory(prefix="cristo-trunc-ok-") as tmp:
            results = Path(tmp) / "results"
            with mock.patch.object(
                runner, "DryRunProvider", _token_limited_factory(TRUNCATED_SVG)
            ):
                exit_code = main([
                    "--dry-run", "--models", "short", "--rounds", "1",
                    "--results-dir", str(results),
                ])
            self.assertEqual(exit_code, 0)

            run_dir, meta, meta_path = self._single_attempt(results)
            self.assertEqual(meta["status"], "ok")
            self.assertTrue(meta["truncada"])
            self.assertEqual(meta["motivo_parada"], "max_tokens")
            self.assertEqual(meta["tokens_saida"], 32000)
            self.assertTrue((meta_path.parent / "result.png").exists())

    def test_reference_metadata_recorded_even_on_invalid_svg(self):
        with tempfile.TemporaryDirectory(prefix="cristo-refmeta-") as tmp:
            fake_ref = Path(tmp) / "ref.jpg"
            # PNG 1x1 valido (decodavel): a corrida valida a imagem antes de gastar.
            fake_ref.write_bytes(
                base64.b64decode(
                    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJ"
                    "AAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
                )
            )
            results = Path(tmp) / "results"
            with mock.patch.object(
                runner, "DryRunProvider", _fake_provider_factory(INVALID_SVG)
            ):
                exit_code = main([
                    "--dry-run", "--models", "short", "--results-dir", str(results),
                    "--reference", str(fake_ref),
                ])
            self.assertEqual(exit_code, 1)

            run_dir, meta, meta_path = self._single_attempt(results)
            self.assertEqual(meta["status"], "erro")
            # Caminho e sha256 da referencia ficam no metadata mesmo no erro.
            self.assertEqual(meta["referencia_caminho"], str(fake_ref))
            self.assertEqual(
                meta["referencia_sha256"],
                hashlib.sha256(
                    base64.b64decode(
                        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJ"
                        "AAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
                    )
                ).hexdigest(),
            )
            self.assertTrue(meta["referencia_enviada"])
            self.assertEqual(meta["papel"], "baseline")
            summary = json.loads(
                (run_dir / "summary.json").read_text(encoding="utf-8")
            )
            self.assertEqual(summary["referencia_sha256"], meta["referencia_sha256"])

    def test_provider_failure_records_error_without_files(self):
        class FailingProvider(FakeStaticProvider):
            def chat(self, model_id, prompt, endpoint=None, round_no=1,
                     reference=None):
                from cristo_bench.providers import ProviderError
                raise ProviderError("HTTP 500 de https://api.test: boom")

        with tempfile.TemporaryDirectory(prefix="cristo-fail-") as tmp:
            results = Path(tmp) / "results"
            with mock.patch.object(
                runner, "DryRunProvider",
                lambda name, label: FailingProvider("", {}),
            ):
                exit_code = main([
                    "--dry-run", "--models", "short", "--rounds", "1",
                    "--results-dir", str(results),
                ])
            self.assertEqual(exit_code, 1)

            run_dir, meta, meta_path = self._single_attempt(results)
            self.assertEqual(meta["status"], "erro")
            self.assertIn("HTTP 500", meta["erro"])
            self.assertIsNone(meta["resposta_bruta"])
            self.assertIsNone(meta["resposta_texto"])
            self.assertFalse((meta_path.parent / "resposta_texto.txt").exists())
            self.assertFalse((meta_path.parent / "resposta_bruta.json").exists())


if __name__ == "__main__":
    unittest.main()
