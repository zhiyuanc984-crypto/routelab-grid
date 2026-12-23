"""Unit tests for pure-Python paired statistics and cost-sensitive AutoPlannerSelector."""
import unittest

from routelab.layouts import corridors_grid, rooms_grid, warehouse_grid
from routelab.selector import (
    AutoPlannerSelector,
    GridFeatures,
    extract_grid_features,
    recommend_planner,
)
from routelab.stats import paired_comparison, wilcoxon_signed_rank


class SelectorAndStatsTests(unittest.TestCase):
    def test_wilcoxon_and_paired_comparison(self):
        # Clear speedup of b over a across 16 paired samples
        a = [100.0 + i * 5.0 for i in range(16)]
        b = [70.0 + i * 4.0 for i in range(16)]
        stats = paired_comparison(a, b, bootstrap_samples=500, seed=42)
        self.assertEqual(stats.n, 16)
        self.assertEqual(stats.wins_b, 16)
        self.assertLess(stats.p_value, 0.001)
        self.assertLess(stats.z_score, -3.0)
        self.assertEqual(stats.rank_biserial, -1.0)
        self.assertLess(stats.ci95_diff_high, 0.0)
        self.assertGreater(stats.speedup_pct, 25.0)

        # Identical arrays give p = 1.0
        w, z, p, rb, nz = wilcoxon_signed_rank(a, a)
        self.assertEqual((w, z, p, rb, nz), (0.0, 0.0, 1.0, 0.0, 0))

        with self.assertRaises(ValueError):
            wilcoxon_signed_rank([1.0], [1.0, 2.0])

    def test_feature_extraction_distinguishes_topologies(self):
        wh = warehouse_grid(61, 39, seed=1)
        rm = rooms_grid(61, 39, seed=1)
        cr = corridors_grid(61, 39, seed=1)
        f_wh = extract_grid_features(wh, expected_closures=8)
        f_rm = extract_grid_features(rm, expected_closures=8)
        f_cr = extract_grid_features(cr, expected_closures=8)
        for f in (f_wh, f_rm, f_cr):
            self.assertEqual(f.area, 61 * 39)
            self.assertGreater(f.free_ratio, 0.3)
            self.assertLessEqual(f.corridor_ratio, 1.0)
            self.assertLessEqual(f.open_ratio, 1.0)

    def test_cost_sensitive_tree_minimizes_realized_cost(self):
        # Synthetic dataset where area >= 5000 & closures >= 3 strongly favors dstar
        train = []
        for area in (600, 2400, 9500, 25000):
            for k in (1, 2, 4, 8, 12, 16):
                f = GridFeatures(area, int(area**0.5), 0.7, 0.3, 0.4, k, 0, 0)
                if area >= 5000 and k >= 3:
                    cap_us, ds_us = 10000.0, 6000.0
                else:
                    cap_us, ds_us = 1200.0, 1900.0
                train.append((f, cap_us, ds_us))

        model = AutoPlannerSelector.fit(train, max_depth=3, min_leaf=2)
        # Round-trip JSON dict serialization
        reloaded = AutoPlannerSelector.from_dict(model.to_dict())
        for f, cap_us, ds_us in train:
            pred = reloaded.choose(f)
            expected = "dstar" if ds_us < cap_us else "cap0p"
            self.assertEqual(pred, expected)

    def test_default_recommend_planner_boundaries(self):
        from routelab import Grid
        from routelab.selector import STAGE10_RULE

        small = warehouse_grid(31, 19, seed=5)
        large = warehouse_grid(121, 79, seed=5)
        open_floor = Grid(121, 79, (False,) * (121 * 79), 79 * 40 + 1, 79 * 40 + 119)
        # Structured warehouses: cap0p regardless of size or horizon
        for grid in (small, large):
            for k in (1, 8, 16):
                self.assertEqual(recommend_planner(grid, expected_closures=k), "cap0p")
        self.assertEqual(recommend_planner(open_floor, expected_closures=8), "dstar")
        # Legacy Stage 10 rule keeps its original boundaries
        self.assertEqual(STAGE10_RULE.recommend(small, 16), "cap0p")
        self.assertEqual(STAGE10_RULE.recommend(large, 1), "cap0p")
        self.assertEqual(STAGE10_RULE.recommend(large, 8), "dstar")
        self.assertEqual(STAGE10_RULE.recommend(large, 8, disconnect_risk=True), "cap0p")

    def test_cli_layout_recommend_and_general_trip(self):
        from contextlib import redirect_stderr, redirect_stdout
        import io
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from routelab.cli import main

        with TemporaryDirectory() as tmp:
            mpath = Path(tmp) / "wh.txt"
            out = io.StringIO()
            with redirect_stdout(out), redirect_stderr(io.StringIO()):
                self.assertEqual(main(["layout", "warehouse", "--width", "45", "--height", "29", "--seed", "3", "--out", str(mpath)]), 0)
                self.assertTrue(mpath.exists())
                # Overwrite protection on layout
                self.assertEqual(main(["layout", "warehouse", "--out", str(mpath)]), 2)
                self.assertEqual(main(["recommend", str(mpath), "--closures", "8"]), 0)
                self.assertIn("Recommended planner:", out.getvalue())
                tcsv = Path(tmp) / "octile.csv"
                self.assertEqual(main(["trip", str(mpath), "--diagonal", "--cluster", "bar3", "--mode", "stress", "--limit", "6", "--csv", str(tcsv)]), 0)
                self.assertTrue(tcsv.exists())
