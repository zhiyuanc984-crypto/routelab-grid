"""Saved reports must reflect the observations in their CSV files."""
from contextlib import redirect_stdout
from copy import deepcopy
from dataclasses import asdict
import io
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from routelab.study_metrics import _events, _selector, summarize
from routelab.stats import paired_comparison


class ReportMetricsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name) / "test"
        run = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                                 "examples" / "study_environments.py"))["run_study"]
        # Exercise the ordinary CSV writer with small groups to keep tests fast.
        with patch.dict(run.__globals__, SMALL_MED_SIZES=((31, 19),),
                        LARGE_SIZES=((61, 39),), STRUCTURED_TERRAINS=("warehouse",)), \
                redirect_stdout(io.StringIO()):
            cls.summary = run(cls.folder, per_cell=1, large_per_cell=1, cluster_per_cell=1,
                              selector_small=1, selector_large=1, limit=3, rounds=2)

    def test_custom_run_and_counts(self):
        metrics = summarize(self.folder, self.summary)
        json.dumps(metrics, allow_nan=False)
        self.assertEqual(metrics["selector"]["maps"], 5)
        self.assertEqual(metrics["selector"]["tasks"], self.summary["exp_d"]["test_tasks"])
        counts = metrics["events"]["all"]
        self.assertEqual(counts["trips"], 14)
        self.assertEqual(counts["events"], counts["reachable"] + counts["unreachable"])

    def test_unreachable_terminal_event_only(self):
        rows = [dict(stop=stop, closures=n, cap_init_us=1, dstar_init_us=1,
                     cap_total_us=5, dstar_total_us=5)
                for stop, n in [("limit", 4), ("disconnected", 4), ("too_short", 1)]]
        result = _events(rows, {"events_total": 9}, 4)
        self.assertEqual(result, dict(trips=3, events=9, reachable=8, unreachable=1, too_short=1))

    def test_reject_mismatched_hash_and_stale_totals(self):
        saved = deepcopy(self.summary)
        saved["files_sha256"]["exp_a_terrains.csv"] = "0"*64
        with self.assertRaisesRegex(ValueError, "Checksum"):
            summarize(self.folder, saved)
        for key in ("full_n", "full_cap_us", "full_dstar_us", "total_cap_us", "total_dstar_us"):
            with self.subTest(field=key):
                saved = deepcopy(self.summary)
                cell = saved["exp_b"]["terrains"]["warehouse"]["61x39"]
                cell[key] = (cell[key] or 0) + 5
                with self.assertRaisesRegex(ValueError, key):
                    summarize(self.folder, saved)
        saved = deepcopy(self.summary)
        saved["exp_d"]["totals_ms"]["learned_auto"] += 1
        with self.assertRaisesRegex(ValueError, "learned_auto"):
            summarize(self.folder, saved)

    def test_map_weighting_and_selector_overhead(self):
        # Three tasks on one map and two on another. The raw task averages
        # favor the selector, while giving every map equal weight yields a tie.
        rows = []
        for seed, mode, k, cap, ds in [(1, "stress", 1, 10, 4), (1, "stress", 4, 12, 16),
                                       (1, "direct", 4, 14, 18), (2, "stress", 1, 40, 80),
                                       (2, "direct", 4, 50, 90)]:
            choice = "dstar" if ds < cap else "cap0p"
            rows.append(dict(seed=seed, terrain="rooms", size="31x19", mode=mode,
                             expected_closures=k, disconnect_risk=int(mode == "direct"),
                             cap_us=cap, dstar_us=ds, selector_overhead_us=1,
                             learned_choice=choice, learned_us=min(ds, cap)+1,
                             default_choice="cap0p", default_us=cap+1,
                             oracle_choice=choice, oracle_us=min(ds, cap)))
        saved = dict(test_tasks=5, learned_picks=dict(dstar=1, cap0p=4),
                     mean_selector_overhead_us=1, median_selector_overhead_us=1,
                     learned_accuracy_pct=100.0, default_accuracy_pct=80.0,
                     totals_ms=dict(always_cap0p=.13, always_dstar=.21,
                                    learned_auto=.12, default_rule=.13, oracle=.12),
                     regret_ms=dict(always_cap0p=.01, always_dstar=.09,
                                    learned_auto=.01, default_rule=.01))
        for key, name in [("always_cap0p", "cap_us"), ("always_dstar", "dstar_us"),
                          ("default_rule", "default_us")]:
            saved["vs_"+key] = asdict(paired_comparison([r[name] for r in rows],
                                                        [r["learned_us"] for r in rows]))
        result = _selector(rows, saved, 4)
        self.assertEqual(result["maps"], 2)
        self.assertEqual(result["cap_accuracy_pct"], 80)
        self.assertEqual(result["overhead_ms"], .005)
        self.assertEqual(result["choice_delta_ms"], -.006)
        self.assertEqual(result["total_delta_ms"], -.001)
        stats = result["map_stats"]
        self.assertEqual((stats["wins_a"], stats["wins_b"]), (1, 1))
        self.assertEqual(stats["mean_a"], 28.5)
        self.assertEqual(stats["mean_b"], 28.5)
        rows[0]["selector_overhead_us"] += 5
        with self.assertRaisesRegex(ValueError, "learned_us"):
            _selector(rows, saved, 4)
