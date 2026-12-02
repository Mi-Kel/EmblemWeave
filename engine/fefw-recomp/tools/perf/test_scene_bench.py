# SPDX-License-Identifier: GPL-3.0-or-later
"""Focused tests for scene_bench.py. Run: python -m unittest discover tools/perf -p 'test_scene_bench.py'"""
import csv
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scene_bench as bench


FRAME_HEADER = [
    "present", "start_ms", "end_ms", "wait_ms", "game_fps", "present_call_ms", "reflex_sleep_ms",
]
RENDERER_HEADER = [
    "rt_frames", "rt_frame_cpu_ms", "rt_replay_ms", "rt_pipeline_ms", "rt_present_ms",
    "rt_gpu_wait_ms", "rt_limiter_ms", "gpu_total_mb", "gpu_dev_local_mb", "gpu_host_vis_mb",
    "gpu_peak_mb", "gpu_allocs", "pipe_cache_hits", "pipe_cache_misses", "pipe_gfx_created",
    "pipe_gfx_failed", "pipe_linked_parts", "pipe_prewarm_taken", "pipe_prewarm_waited",
]


def write_fixture(root: Path, *, markers=True):
    log = root / "benchmark.log"
    log.write_text(
        "\n".join([
            "[  0.000000 I t1 nvn] frame csv frames.csv: its time 0 is the time of this line",
            "[  1.000000 I t1 test] BENCH start" if markers else "[  1.000000 I t1 test] something else",
            "[  1.100000 I t1 hitch] budget: 60 frames, median 16.67 ms | render thread ms: work p50 2.0 p95 3.0 p99 4.0 max 9.0; "
            "cpu p50 2.5 p95 3.5 p99 4.5 max 10.0; GPU/swapchain waits p50 0.1 p95 0.1 p99 0.1 max 0.2; limiter p50 14.2; idle p50 0.0",
            "[  1.200000 I t1 nvn.gpustats] 60 frames: GPU ms/frame avg 8.00 p50 7.00 p90 9.00 p99 10.00 max 12.00 | "
            "per frame: draws 100.0, passes 4.0, pass breaks 0.0, dispatches 0.0, clears 0.0, copies 0.0, submits 1.0, "
            "full barriers 1.0 (game barriers 1.0, of them left out 0.0), image barriers 0.0, texture uploads 0.0, "
            "dispatch barriers left out 0.0",
            "[  1.200000 I t1 nvn.rstats] 60 frames: replay 2.50 ms/frame = draw setup 1.00 + call 1.00 + out 0.50 + "
            "dispatch 0.00 + rest 0.00 | 100 draws/frame",
            "[  2.500000 I t1 test] BENCH end" if markers else "[  2.500000 I t1 test] something else",
            "[  3.000000 I t1 nvn.pipe] pipelines, last 30 s (session): draws deferred 1 (2), linked at the draw 3 (4), "
            "built whole at the draw 5 (6); background builds 7 (8): whole 1, parts 2, upgrades 3; "
            "keys known 10 (8 from the file, 2 new), 0 still to build",
            "[  3.000000 I t1 nvn.pipe] pipeline cache loaded: 4096 bytes from pipeline_cache.bin in 1.2 ms",
            "[  3.100000 I t1 nvn.pipe] prewarm so far: 10 recorded, 8 loaded, 2 queued (1 moved ahead), "
            "1 built ahead (0 failed), 3 taken by draws (1 waited 2.5 ms)",
        ]) + "\n",
        encoding="utf-8",
    )

    (root / "pipeline_cache.bin").write_bytes(b"x" * 4096)

    frames = root / "frames.csv"
    with frames.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(FRAME_HEADER)
        start = 1000.0
        for i in range(100):
            if i == 50:
                start += 100.0  # one slow frame inside the marker window
            w.writerow([100 + i, f"{start:.3f}", f"{start + 5:.3f}", "11.000", "60.00", "5.000", "0.000"])
            start += 16.667

    renderer = root / "renderer.csv"
    with renderer.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(RENDERER_HEADER)
        w.writerow([100, 0, 0, 0, 0, 0, 0, 200, 150, 50, 250, 10, 0, 0, 0, 0, 0, 0, 0])
        w.writerow([200, 1000, 500, 100, 50, 20, 10, 300, 220, 80, 450, 20, 10, 2, 3, 0, 4, 5, 2])
    return log, frames, renderer


class SceneBenchTests(unittest.TestCase):
    def test_frame_stats_lows_use_the_slowest_frames(self):
        values = [16.0] * 999 + [1000.0]
        stats = bench.frame_stats(values)
        self.assertEqual(stats["frames_1pct_low"], 10)
        self.assertEqual(stats["frames_0_1pct_low"], 1)
        self.assertAlmostEqual(stats["frame_ms_0_1pct_low"], 1000.0)
        self.assertAlmostEqual(stats["fps_0_1pct_low"], 1.0)
        self.assertLess(stats["fps_1pct_low"], 10.0)
        self.assertAlmostEqual(stats["frame_ms"]["max"], 1000.0)
        self.assertGreaterEqual(stats["frame_ms"]["p99.9"], 16.0)

    def test_report_reads_every_instrumentation_source(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            log, frames, renderer = write_fixture(root)
            report = bench.build_report(root, log, frames, renderer, "fixture", "BENCH start", "BENCH end")
            self.assertEqual(report["tag"], "fixture")
            self.assertGreater(report["frame"]["intervals"], 50)
            self.assertLess(report["frame"]["fps_1pct_low"], 20.0)
            self.assertGreater(report["frame"]["fps_1pct_low"], 0.0)
            self.assertEqual(report["gpu"]["windows"], 1)
            self.assertAlmostEqual(report["gpu"]["avg_ms"], 8.0)
            self.assertAlmostEqual(report["gpu"]["draws_per_frame"], 100.0)
            self.assertAlmostEqual(report["cpu"]["render_thread"]["work_p50_ms"], 2.0)
            self.assertAlmostEqual(report["cpu"]["renderer"]["render_cpu_ms_per_frame"], 10.0)
            self.assertAlmostEqual(report["cpu"]["nvn_replay"]["replay_ms"], 2.5)
            self.assertAlmostEqual(report["vram"]["total_mb_peak"], 300.0)
            self.assertAlmostEqual(report["vram"]["total_mb_last"], 300.0)
            self.assertEqual(report["pipeline_cache"]["hits"], 10)
            self.assertEqual(report["pipeline_cache"]["misses"], 2)
            self.assertAlmostEqual(report["pipeline_cache"]["hit_rate"], 10 / 12, places=3)
            self.assertEqual(report["pipeline_cache"]["created"], 3)
            self.assertEqual(report["pipeline_cache"]["keys"]["known"], 10)
            self.assertEqual(report["pipeline_cache"]["background_builds"]["upgrades"], 3)
            self.assertEqual(report["pipeline_cache"]["prewarm_log"]["taken"], 3)
            self.assertEqual(report["pipeline_cache"]["loaded_bytes"], 4096)
            self.assertEqual(report["pipeline_cache"]["status"], "loaded")
            self.assertGreater(report["pipeline_cache"]["file_bytes"], 0)

    def test_report_writes_json_and_markdown(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            log, frames, renderer = write_fixture(root)
            report = bench.build_report(root, log, frames, renderer, "fixture", "BENCH start", "BENCH end")
            jp, mp = bench.write_report(report, root, None, None)
            self.assertTrue(jp.exists())
            self.assertTrue(mp.exists())
            loaded = json.loads(jp.read_text(encoding="utf-8"))
            self.assertEqual(loaded["schema"], bench.SCHEMA)
            text = mp.read_text(encoding="utf-8")
            self.assertIn("1% low FPS", text)
            self.assertIn("Pipeline cache", text)

    def test_patch_controls_uses_the_current_file_on_a_second_run(self):
        with tempfile.TemporaryDirectory() as td:
            controls = Path(td) / "controls.ini"
            controls.write_text("[display]\nfps_cap = 60\nvsync = 0\n", encoding="utf-8")
            bench._patch_controls(controls, 0, None, "1920x1080")
            self.assertIn("fps_cap = 0", controls.read_text(encoding="utf-8"))
            bench._patch_controls(controls, 30, 1, "1280x720")
            text = controls.read_text(encoding="utf-8")
            self.assertIn("fps_cap = 30", text)
            self.assertIn("vsync = 1", text)
            self.assertIn("width = 1280", text)
            self.assertIn("height = 720", text)
            backup = Path(td) / "controls.ini.scene-bench-orig"
            self.assertIn("fps_cap = 60", backup.read_text(encoding="utf-8"))

    def test_missing_marker_is_named(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            log, frames, renderer = write_fixture(root, markers=False)
            with self.assertRaises(bench.BenchError) as caught:
                bench.build_report(root, log, frames, renderer, "fixture", "BENCH start", "BENCH end")
            self.assertIn("BENCH start", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
