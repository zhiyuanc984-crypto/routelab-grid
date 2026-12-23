"""Check chart semantics on small studies with non-default limits and empty cohorts."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest
import xml.etree.ElementTree as ET

PLOTS = runpy.run_path(str(Path(__file__).resolve().parents[1] / "examples" / "plot_figures.py"))
SVG = "{http://www.w3.org/2000/svg}"


def study_fixture():
    paired = dict(n=2, mean_a=2000.0, mean_b=3000.0)
    cell = dict(
        maps=2, stress_full_n=1, first_crossover=2,
        cap_curve_us=[20, 25, 40], dstar_curve_us=[30, 32, 35],
        stress_full_stats=dict(n=1, mean_a=40, mean_b=35),
        stress_all_stats=paired, direct_disconnected_n=1,
        direct_excl_stats=dict(n=2, mean_a=100, mean_b=35),
        direct_incl_stats=dict(n=2, mean_a=110, mean_b=330),
    )
    terrains = list(PLOTS["TERRAIN_LABEL"])
    structured = terrains[1:]
    a = {t: {"29x15": dict(cell)} for t in terrains}
    a["random"]["29x15"].update(stress_full_n=0, first_crossover=None, cap_curve_us=[],
                                   dstar_curve_us=[], stress_full_stats=None)
    scaling = dict(maps=2, full_n=0, full_cap_us=None, full_dstar_us=None,
                   total_cap_us=2000, total_dstar_us=3000, stats=paired)
    c = dict(full_n=0, trips=2, stats=paired)
    return {
        "config": {"limit": 2},
        "exp_a": {"terrains": a},
        "exp_b": {"terrains": {t: {"55x33": scaling} for t in structured},
                  "sizes": ["29x15", "55x33"]},
        "exp_c": {
            "size": "29x15",
            "regimes": {"4conn_single": dict(c, trips=6, mean_closures=1.5)},
            "by_terrain": {t: {"4conn_single": c} for t in structured},
        },
        "exp_d": dict(test_tasks=7, learned_accuracy_pct=71.4, default_accuracy_pct=57.1,
                      learned_picks={"cap0p": 6, "dstar": 1}, median_selector_overhead_us=80,
                      totals_ms=dict(always_cap0p=22, always_dstar=30, default_rule=24,
                                     learned_auto=20, oracle=17)),
    }


def labels(path):
    root = ET.parse(path).getroot()
    return "\n".join(e.text for e in root.iter(SVG + "text"))


class FigureScopeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.summary = study_fixture()

    def test_nondefault_report_distinguishes_all_and_connected(self):
        (self.base / "study_summary.json").write_text(json.dumps(self.summary), encoding="utf8")
        out = PLOTS["render_all"](self.base, self.base / "figures")
        self.assertEqual(len(out), 5)
        curve, scale, cluster, selector, heat = map(labels, out)
        self.assertIn("No complete trips to compare", curve)
        self.assertIn("First D* Lite lead at k = 2", curve)
        self.assertIn("Direct trips at 29×15", scale)
        self.assertIn("0.35×", scale)
        self.assertIn("3.00×", scale)
        self.assertIn("0/6 connected", cluster)
        self.assertIn("7 held-out tasks", selector)
        self.assertIn("-2.00 ms", selector)
        self.assertNotIn("Wilcoxon", selector)
        self.assertIn("1.50×", heat)
        self.assertIn("0.88×   ·   1/2", heat)
        self.assertIn("—   ·   0/2", heat)
        self.assertIn("Not tested", heat)

    def test_no_selector_tasks_and_undefined_ratios(self):
        self.summary["exp_d"]["test_tasks"] = 0
        dest = self.base / "empty.svg"
        PLOTS["fig4"](self.summary, dest)
        self.assertIn("No held-out tasks", labels(dest))
        self.assertIsNone(PLOTS["_ratio"](0, 15))
        self.assertIsNone(PLOTS["_ratio"](None, 15))
        self.assertEqual(PLOTS["_ratio_text"](None), "—")

    def test_truncated_survivor_series_rejected(self):
        self.summary["exp_a"]["terrains"]["rooms"]["29x15"]["cap_curve_us"] = [20, 25]
        with self.assertRaisesRegex(ValueError, "Incomplete experiment A curve"):
            PLOTS["fig1"](self.summary, self.base / "incomplete.svg")
