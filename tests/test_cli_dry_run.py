"""Teste ponta a ponta do modo --dry-run (Requisito 7)."""

import json
import tempfile
import unittest
from pathlib import Path

from cristo_bench.cli import main
from cristo_bench.video import INTRO_SECONDS, CLIP_SECONDS, probe_video

EXPECTED_PROMPT = (
    "Gere um SVG da estatua do Cristo Redentor no topo do Corcovado, "
    "vista de baixo e um pouco de lado."
)


class TestCliDryRun(unittest.TestCase):
    def test_dry_run_end_to_end(self):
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

            summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["status"], "ok")
            self.assertTrue(summary["dry_run"])
            self.assertEqual(len(summary["chamadas"]), 8)  # 2 fontes x 2 modelos x 2 rodadas
            self.assertEqual(summary["custo_total_usd"], 0.0)
            self.assertEqual(summary["prompt"], EXPECTED_PROMPT)
            self.assertTrue((run_dir / "summary.md").exists())

            attempts = run_dir / "attempts"
            self.assertEqual(len(list(attempts.rglob("result.svg"))), 8)
            self.assertEqual(len(list(attempts.rglob("result.png"))), 8)
            metas = list(attempts.rglob("metadata.json"))
            self.assertEqual(len(metas), 8)
            meta = json.loads(metas[0].read_text(encoding="utf-8"))
            for field in ("fonte", "modelo", "prompt", "rodada", "data", "tokens_entrada",
                          "tokens_saida", "custo_usd", "tempo_s", "endpoint", "status",
                          "resposta_bruta"):
                self.assertIn(field, meta)
            self.assertEqual(meta["prompt"], EXPECTED_PROMPT)
            self.assertEqual(meta["status"], "ok")

            video = run_dir / "video.mp4"
            self.assertTrue(video.exists())
            info = probe_video(video)
            self.assertEqual(info["width"], 1920)
            self.assertEqual(info["height"], 1080)
            self.assertEqual(info["codec"], "h264")
            expected_duration = INTRO_SECONDS + CLIP_SECONDS * 8
            self.assertAlmostEqual(info["duration"], expected_duration, delta=2.0)



if __name__ == "__main__":
    unittest.main()
