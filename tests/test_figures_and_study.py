"""Tests for the Stage 11 study pipeline, SVG figures, and supporting helpers."""
from __future__ import annotations

import importlib.util
import base64
import json
import random
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from routelab import (
    AutoPlannerSelector,
    Grid,
    dijkstra_distance,
    extract_grid_features,
    general_paired_trip,
    make_grid,
    route_cost,
    wilcoxon_signed_rank,
)

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"_rl_{name}", EXAMPLES / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


study = _load("study_environments")
plots = _load("plot_figures")
report = _load("render_stage11")


class StudyPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls._tmp.name) / "study"
        cls.summary = study.run_study(
            cls.folder, per_cell=1, large_per_cell=1, cluster_per_cell=1,
            selector_small=1, selector_large=1, limit=3, rounds=2,
        )
        cls.figs = plots.render_all(cls.folder, Path(cls._tmp.name) / "figs")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_summary_structure_and_optimality(self):
        s = self.summary
        for key in ("exp_a", "exp_b", "exp_c", "exp_d", "files_sha256", "config"):
            self.assertIn(key, s)
        self.assertEqual(s["exp_a"]["extra_steps_total"], 0)
        self.assertEqual(s["exp_b"]["extra_steps_total"], 0)
        self.assertEqual(set(s["exp_a"]["terrains"]), {"random", "warehouse", "rooms", "corridors"})
        self.assertEqual(len(s["exp_c"]["regimes"]), 5)
        self.assertEqual(s["exp_b"]["sizes"][-1], "256x256")

    def test_check_mode_verifies_and_detects_tampering(self):
        again = study.run_study(self.folder, check=True)
        self.assertEqual(again["files_sha256"], self.summary["files_sha256"])
        target = self.folder / "exp_d_selector.csv"
        original = target.read_bytes()
        try:
            target.write_bytes(original + b"tampered\n")
            with self.assertRaises(ValueError):
                study.run_study(self.folder, check=True)
        finally:
            target.write_bytes(original)

    def test_csv_files_are_written_with_headers(self):
        for name in self.summary["files_sha256"]:
            lines = (self.folder / name).read_text(encoding="utf-8").splitlines()
            self.assertGreater(len(lines), 1, name)
            self.assertIn("cap", lines[0])

    def test_report_tracks_custom_run_and_embeds_each_svg(self):
        output = self.folder / "index.html"
        report.render_stage11_html(self.folder, self.figs[0].parent, output)
        html = output.read_text(encoding="utf-8")
        raw = html.split('id="data">')[1].split('</script>')[0]
        model = json.loads(raw)
        self.assertEqual(model["config"]["limit"], 3)
        self.assertEqual(model["selector"]["tasks"], self.summary["exp_d"]["test_tasks"])
        self.assertEqual(model["selector"]["maps"], 18)
        self.assertEqual(model["events"]["all"]["trips"], 24+6+15)
        self.assertEqual(len(model["large"]), 6)
        self.assertNotIn("processor", model)
        self.assertNotIn("@@", html)
        embedded = re.findall('src="data:image/svg\\+xml;base64,([^"]+)"', html)
        self.assertEqual(len(embedded), 5)
        self.assertEqual({base64.b64decode(v).decode("utf-8") for v in embedded},
                         {p.read_text(encoding="utf-8") for p in self.figs})
        template = (EXAMPLES/"stage11_template.html").read_text(encoding="utf-8")
        for literal in ("694", "38.8%", "18.3×", "1,858", "16 次"):
            self.assertNotIn(literal, template)

    def test_report_rejects_stale_chart_and_preserves_previous_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            output = folder/"index.html"
            output.write_text("prior", encoding="utf-8")
            for f in self.figs:
                (folder/f.name).write_bytes(f.read_bytes())
            (folder/self.figs[-1].name).write_text("<svg/>", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Figure"):
                report.render_stage11_html(self.folder, folder, output)
            self.assertEqual(output.read_text(encoding="utf-8"), "prior")

    def test_study_refuses_overwrite(self):
        with self.assertRaises(FileExistsError):
            study.run_study(self.folder, fast=True)

    def test_selector_totals_are_consistent(self):
        d = self.summary["exp_d"]
        tot = d["totals_ms"]
        self.assertLessEqual(tot["oracle"], tot["always_cap0p"] + 1e-6)
        self.assertLessEqual(tot["oracle"], tot["always_dstar"] + 1e-6)
        self.assertEqual(d["learned_picks"]["cap0p"] + d["learned_picks"]["dstar"], d["test_tasks"])
        AutoPlannerSelector.from_dict(d["learned_tree"])

    def test_figures_are_valid_svg_without_nan(self):
        names = {p.name for p in self.figs}
        self.assertEqual(names, {
            "fig1_terrain_crossovers.svg", "fig2_scale_and_disconnect.svg",
            "fig3_octile_and_clusters.svg", "fig4_auto_selector.svg", "overview_benchmark.svg",
        })
        for p in self.figs:
            text = p.read_text(encoding="utf-8")
            root = ET.fromstring(text)
            self.assertTrue(root.tag.endswith("svg"))
            self.assertIsNone(re.search(r"\b(nan|inf|-inf)\b", text.lower().replace("provenance", "")))
            self.assertGreater(len(root.findall("{http://www.w3.org/2000/svg}text")), 5)


class HelperTests(unittest.TestCase):
    def test_odd_rounds_rejected(self):
        with self.assertRaises(ValueError):
            study._time_paired_trips([], rounds=3)

    def test_crossover_detection(self):
        self.assertEqual(study._crossover_info([1, 2, 3, 4], [5, 2.5, 2.9, 3.5]), (2, 2))
        self.assertEqual(study._crossover_info([1, 2, 3], [5, 6, 7]), (None, None))
        self.assertEqual(study._crossover_info([1, 2, 3, 4], [5, 1, 4, 3]), (1, 3))

    def test_nice_ticks_cover_range(self):
        for lo, hi in ((0, 7.3), (0, 0.042), (-35, 35), (0, 12345)):
            ticks = plots.nice_ticks(lo, hi)
            self.assertGreaterEqual(len(ticks), 2)
            self.assertEqual(ticks, sorted(ticks))
            self.assertLessEqual(ticks[0], lo + 1e-9 + (ticks[1] - ticks[0]))
        self.assertEqual(plots.fmt_p(0.0001), "p < 0.001")

    def test_feature_sampling_is_deterministic_and_bounded(self):
        big = make_grid("warehouse", 256, 256, seed=3)
        f1 = extract_grid_features(big, 8)
        f2 = extract_grid_features(big, 8)
        self.assertEqual(f1, f2)
        for v in (f1.free_ratio, f1.corridor_ratio, f1.open_ratio):
            self.assertTrue(0.0 <= v <= 1.0)
        tiny = Grid.parse("S..\n.#.\n..G")
        ft = extract_grid_features(tiny)
        self.assertAlmostEqual(ft.free_ratio, round(8 / 9, 4))

    def test_wilcoxon_degenerate_and_direction(self):
        self.assertEqual(wilcoxon_signed_rank([1, 2, 3], [1, 2, 3])[2], 1.0)
        a = [10.0 + i for i in range(20)]
        b = [x - 3.0 - 0.01 * i for i, x in enumerate(a)]
        _w, z, p, rb, n = wilcoxon_signed_rank(a, b)
        self.assertEqual(n, 20)
        self.assertLess(z, 0)
        self.assertLess(rb, 0)
        self.assertLess(p, 0.001)

    def test_octile_clusters_match_dijkstra_on_random_maps(self):
        rng = random.Random(11)
        for _ in range(6):
            grid = Grid.random(25, 17, rng.choice((0.12, 0.2)), rng.randrange(10**6))
            if dijkstra_distance(grid.walls, grid.width, grid.start, grid.goal, True) is None:
                continue
            trip = general_paired_trip(grid, limit=5, mode="stress", diagonal=True, cluster="box2x2")
            for step in trip.steps[1:]:
                if step.optimum_cost is not None:
                    self.assertEqual(route_cost(step.cap.route, step.walls, grid.width, True), step.optimum_cost)
                    self.assertEqual(route_cost(step.dstar.route, step.walls, grid.width, True), step.optimum_cost)

    def test_selector_fit_validation_and_roundtrip(self):
        with self.assertRaises(ValueError):
            AutoPlannerSelector.fit([])
        g = make_grid("rooms", 61, 39, seed=1)
        samples = [(extract_grid_features(g, k), 10.0 * k, 5.0 * k + 40) for k in (1, 2, 4, 8, 16) for _ in range(4)]
        sel = AutoPlannerSelector.fit(samples, max_depth=2, min_leaf=2)
        clone = AutoPlannerSelector.from_dict(json.loads(json.dumps(sel.to_dict())))
        for k in (1, 16):
            self.assertEqual(sel.recommend(g, k), clone.recommend(g, k))
        self.assertEqual(sel.recommend(g, 1), "cap0p")
        self.assertEqual(sel.recommend(g, 16), "dstar")

    def test_unknown_layout_rejected(self):
        with self.assertRaises(ValueError):
            make_grid("maze", 31, 19)


if __name__ == "__main__":
    unittest.main()
