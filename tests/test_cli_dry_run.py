"""Teste ponta a ponta do modo --dry-run (Requisito 7 e novos requisitos)."""

import base64
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from cristo_bench.cli import main
from cristo_bench.config import load_prompt
from cristo_bench.video import CLIP_SECONDS, INTRO_SECONDS, probe_video

EXPECTED_PROMPT = load_prompt()

# PNG 1x1 valido, usado como referencia falsa no dry-run.
FAKE_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJ"
    "AAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


class TestCliDryRun(unittest.TestCase):
    def test_dry_run_end_to_end_without_reference(self):
        with tempfile.TemporaryDirectory(prefix="cristo-dry-") as tmp:
            results = Path(tmp) / "results"
            exit_code = main([
                "--dry-run", "--models", "short", "--rounds", "2",
                "--results-dir", str(results),
            ])
            self.assertEqual(exit_code, 0)

            runs = list(results.iterdir())
            self.assertEqual(len(runs), 1)
            run_dir = runs[0]

            summary = json.loads(
                (run_dir / "summary.json").read_text(encoding="utf-8")
            )
            self.assertEqual(summary["status"], "ok")
            self.assertTrue(summary["dry_run"])
            self.assertEqual(summary["video_layout"], "side-by-side")
            self.assertEqual(summary["prompt"], EXPECTED_PROMPT)
            # Padrao novo: Command Code apenas, com o Opus como baseline.
            self.assertEqual(
                [c["modelo"] for c in summary["chamadas"]],
                ["claude-opus-5-5", "claude-opus-5-5"],
            )
            self.assertEqual(summary["custo_total_usd"], 0.0)
            self.assertIsNone(summary["referencia_caminho"])
            self.assertIsNone(summary["referencia_sha256"])
            self.assertTrue((run_dir / "summary.md").exists())

            attempts = run_dir / "attempts"
            self.assertEqual(len(list(attempts.rglob("result.svg"))), 2)
            self.assertEqual(len(list(attempts.rglob("result.png"))), 2)
            metas = list(attempts.rglob("metadata.json"))
            self.assertEqual(len(metas), 2)
            meta = json.loads(metas[0].read_text(encoding="utf-8"))
            for field in ("fonte", "modelo", "prompt", "rodada", "data",
                          "tokens_entrada", "tokens_saida", "custo_usd",
                          "tempo_s", "endpoint", "status", "resposta_bruta",
                          "referencia_caminho", "referencia_sha256",
                          "referencia_enviada", "papel"):
                self.assertIn(field, meta)
            self.assertEqual(meta["prompt"], EXPECTED_PROMPT)
            self.assertEqual(meta["status"], "ok")
            # Ausencia de referencia: campos presentes e vazios.
            self.assertIsNone(meta["referencia_caminho"])
            self.assertIsNone(meta["referencia_sha256"])
            self.assertFalse(meta["referencia_enviada"])
            self.assertEqual(meta["papel"], "baseline")

            # 2 resultados -> 1 tela lado a lado.
            video = run_dir / "video.mp4"
            self.assertTrue(video.exists())
            info = probe_video(video)
            self.assertEqual(info["width"], 1920)
            self.assertEqual(info["height"], 1080)
            self.assertEqual(info["codec"], "h264")
            expected_duration = INTRO_SECONDS + CLIP_SECONDS
            self.assertAlmostEqual(info["duration"], expected_duration, delta=2.0)

    def test_dry_run_with_reference_records_path_and_sha256(self):
        with tempfile.TemporaryDirectory(prefix="cristo-ref-") as tmp:
            fake_ref = Path(tmp) / "referencia.jpg"
            fake_ref.write_bytes(FAKE_PNG)
            results = Path(tmp) / "results"
            exit_code = main([
                "--dry-run", "--models", "short", "--rounds", "1",
                "--results-dir", str(results),
                "--reference", str(fake_ref),
            ])
            self.assertEqual(exit_code, 0)

            run_dir = next(results.iterdir())
            summary = json.loads(
                (run_dir / "summary.json").read_text(encoding="utf-8")
            )
            expected_sha = hashlib.sha256(FAKE_PNG).hexdigest()
            self.assertEqual(summary["referencia_caminho"], str(fake_ref))
            self.assertEqual(summary["referencia_sha256"], expected_sha)

            metas = list((run_dir / "attempts").rglob("metadata.json"))
            self.assertEqual(len(metas), 1)
            meta = json.loads(metas[0].read_text(encoding="utf-8"))
            self.assertEqual(meta["referencia_caminho"], str(fake_ref))
            self.assertEqual(meta["referencia_sha256"], expected_sha)
            self.assertTrue(meta["referencia_enviada"])
            self.assertEqual(meta["papel"], "baseline")
            self.assertIn("referencia", (run_dir / "summary.md").read_text(encoding="utf-8"))

            video = run_dir / "video.mp4"
            self.assertTrue(video.exists())
            info = probe_video(video)
            self.assertEqual((info["width"], info["height"]), (1920, 1080))
            # 1 resultado + referencia -> 1 tela lado a lado.
            self.assertAlmostEqual(
                info["duration"], INTRO_SECONDS + CLIP_SECONDS, delta=2.0
            )

    def test_missing_reference_file_fails_cleanly(self):
        with tempfile.TemporaryDirectory(prefix="cristo-missing-") as tmp:
            results = Path(tmp) / "results"
            exit_code = main([
                "--dry-run", "--models", "short",
                "--results-dir", str(results),
                "--reference", str(Path(tmp) / "nao-existe.jpg"),
            ])
            self.assertEqual(exit_code, 2)
            self.assertFalse(results.exists())

    def test_openrouter_source_still_supported(self):
        with tempfile.TemporaryDirectory(prefix="cristo-both-") as tmp:
            results = Path(tmp) / "results"
            exit_code = main([
                "--dry-run", "--models", "short", "--source", "both",
                "--results-dir", str(results),
            ])
            self.assertEqual(exit_code, 0)
            summary = json.loads(
                (next(results.iterdir()) / "summary.json").read_text(encoding="utf-8")
            )
            self.assertEqual(len(summary["chamadas"]), 2)  # 1 modelo por fonte
            self.assertEqual(summary["totais_por_fonte"]["OpenRouter"]["sucessos"], 1)
            self.assertEqual(summary["totais_por_fonte"]["Command Code"]["sucessos"], 1)


if __name__ == "__main__":
    unittest.main()
