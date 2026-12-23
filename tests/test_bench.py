"""Regression, callback contract, independent distances and cap invariants."""
import csv
from collections import deque
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from routelab import Grid, Plan, alerts, benchmark, limited, repair, solve, write_csv
from routelab.cli import main

CAPS = {"cap0": limited, "cap2": partial(limited, max_extra=2)}


def shortest(e):
    queue = deque([(e.start, 0)])
    seen = {e.start}
    while queue:
        cell, d = queue.popleft()
        if cell == e.goal:
            return d
        y, x = divmod(cell, e.width)
        for u, v in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
            if 0 <= u < e.width and 0 <= v < len(e.walls)//e.width:
                at = v*e.width+u
                if at not in seen and not e.walls[at]:
                    seen.add(at)
                    queue.append((at, d+1))
    return None


class BenchTests(unittest.TestCase):
    def setUp(self):
        self.grid = Grid.random(31, 19, 0.16, 2_000_004)

    def test_example_rechecks_and_both_searches_count(self):
        answers = {r.policy: r for r in benchmark(self.grid, leads=(4,), block=12, custom=CAPS)}
        self.assertEqual(answers["hybrid"].steps, 34)
        for label in CAPS:
            row = answers[label]
            self.assertTrue(row.over_budget and row.fallback)
            self.assertEqual(row.steps, 30)
            self.assertEqual(row.nodes, answers["hybrid"].nodes + answers["global"].nodes)
            self.assertEqual(row.route, answers["global"].route)

    def test_hybrid_does_not_run_model_for_a_certified_bypass(self):
        e, = alerts(Grid.parse(".......\nS.....G\n......."))
        with patch("routelab._model.read_model", side_effect=AssertionError):
            self.assertEqual(solve(e, "hybrid"), solve(e, "rule"))

    def test_hybrid_fallback_counted_once(self):
        e, = alerts(Grid.random(31, 19, .16, 700011))
        plan = limited(e)
        self.assertTrue(plan.fallback)
        self.assertFalse(plan.over_budget)
        self.assertEqual((plan.nodes, plan.model_calls), (51, 1))

    def test_conservative_bound_can_recheck_an_optimal_route(self):
        e, = alerts(Grid.parse(".........\nS.......G"))
        hybrid, cap = solve(e, "hybrid"), limited(e)
        self.assertTrue(cap.over_budget)
        self.assertEqual(len(cap.route), len(hybrid.route))
        self.assertEqual(limited(e, max_extra=2), hybrid)

    def test_unreachable_is_not_zero_distance(self):
        for r in benchmark(Grid.parse("S.G"), custom=CAPS):
            self.assertEqual((r.route, r.steps, r.extra), ((), None, None))

    def test_exhaustive_four_by_three(self):
        count = 0
        for mask in range(1 << 10):
            walls = (False,) + tuple(bool(mask & 1 << k) for k in range(10)) + (False,)
            grid = Grid(4, 3, walls, 0, 11)
            try:
                e, = alerts(grid)
            except ValueError as error:
                self.assertIn("No original path", str(error))
                continue
            for b in range(1, len(e.path)-1):
                ev, = alerts(grid, block=b)
                optimum = shortest(ev)
                for cap in [0, 1, 2]:
                    route = limited(ev, max_extra=cap).route
                    if optimum is None:
                        self.assertFalse(route)
                    else:
                        self.assertLessEqual(optimum, len(route)-1)
                        self.assertLessEqual(len(route)-1, optimum+cap)
                count += 1
        self.assertGreater(count, 500)

    def test_invalid_arguments_and_invalid_callbacks(self):
        for kw in [dict(leads=()), dict(leads=[1, 1]), dict(leads=[True]), dict(block=-1),
                   dict(block=0), dict(policies=["rule", "rule"]), dict(custom={"rule": limited}),
                   dict(custom={"test": None}), dict(policies=[]), dict(policies=["nope"])]:
            with self.assertRaises(ValueError):
                benchmark(self.grid, **kw)
        event, = alerts(self.grid)
        for limit in (-1, True, 1.5):
            with self.assertRaises(ValueError):
                limited(event, max_extra=limit)
        for broken in [lambda e: Plan((e.start, e.goal), 1), lambda e: Plan((), 3),
                       lambda e: Plan(e.path, -1), lambda e: None]:
            with self.assertRaises(ValueError):
                benchmark(self.grid, block=12, policies=(), custom={"broken": broken})

    def test_custom_only_and_csv(self):
        def mine(e):
            return repair(e, local=e.lead < 2)
        rows = benchmark(self.grid, policies=(), leads=(1, 4), custom={"mine": mine}, case="=bad")
        self.assertEqual([r.local for r in rows], [True, False])
        with TemporaryDirectory() as folder:
            target = Path(folder) / "events.csv"
            write_csv(rows, target)
            with self.assertRaises(FileExistsError):
                write_csv(rows, target)
            with target.open(encoding="utf8") as f:
                row = next(csv.DictReader(f))
            self.assertEqual(row["case"], "'=bad")
            self.assertEqual(tuple(map(int, row["route"].split())), rows[0].route)

    def test_cli_caps(self):
        from contextlib import redirect_stdout, redirect_stderr
        import io
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(main(["demo","--max-extra","0","2"]), 0)
            self.assertIn("cap2", out.getvalue())
            self.assertEqual(main(["demo","--max-extra","0","2","--prune"]), 0)
            self.assertIn("cap0p", out.getvalue())
            self.assertEqual(main(["demo","--prune"]), 2)
            self.assertEqual(main(["demo","--max-extra","-1"]), 2)
            self.assertEqual(main(["demo","--max-extra","0","0"]), 2)

    def test_pruned_recheck_preserves_exact_bounds_and_saves_pops(self):
        # Straight corridor certificate: 0 extra pops needed when detour is +2
        e_line, = alerts(Grid.parse(".........\nS.......G"))
        hybrid_line = solve(e_line, "hybrid")
        pruned_line = limited(e_line, max_extra=0, prune=True)
        self.assertEqual(pruned_line, hybrid_line)
        self.assertFalse(pruned_line.over_budget)

        # Aisle map: pruned cap0 proves 17-step bypass optimal with fewer pops than unpruned cap0
        aisle = Grid.load(Path(__file__).resolve().parents[1] / "examples" / "aisle.txt")
        e_aisle, = alerts(aisle, leads=(4,))
        unpruned = limited(e_aisle, max_extra=0, prune=False)
        pruned = limited(e_aisle, max_extra=0, prune=True)
        self.assertEqual(len(pruned.route) - 1, shortest(e_aisle))
        self.assertLess(pruned.nodes, unpruned.nodes)

        # Detour map: pruned cap0 and cap2 still shorten 34 -> 30 steps
        e_detour, = alerts(self.grid, leads=(4,), block=12)
        for cap in (0, 2):
            ans = limited(e_detour, max_extra=cap, prune=True)
            self.assertEqual(len(ans.route) - 1, 30)
            self.assertTrue(ans.over_budget and ans.fallback)

        with self.assertRaises(ValueError):
            limited(e_detour, max_extra=0, prune=1)

    def test_pruned_exhaustive_four_by_three_and_random_grids(self):
        for mask in range(1 << 10):
            walls = (False,) + tuple(bool(mask & 1 << k) for k in range(10)) + (False,)
            grid = Grid(4, 3, walls, 0, 11)
            try:
                e, = alerts(grid)
            except ValueError:
                continue
            for b in range(1, len(e.path) - 1):
                ev, = alerts(grid, block=b)
                optimum = shortest(ev)
                for cap in (0, 1, 2):
                    ans = limited(ev, max_extra=cap, prune=True)
                    if optimum is None:
                        self.assertFalse(ans.route)
                    else:
                        self.assertLessEqual(optimum, len(ans.route) - 1)
                        self.assertLessEqual(len(ans.route) - 1, optimum + cap)
                        self.assertLessEqual(ans.nodes, limited(ev, max_extra=cap, prune=False).nodes)

        for seed in range(5_000_001, 5_000_040):
            grid = Grid.random(31, 19, 0.26, seed)
            try:
                evs = alerts(grid, leads=(1, 3))
            except ValueError:
                continue
            rows = benchmark(
                grid,
                leads=(1, 3),
                policies=("global", "hybrid"),
                custom={
                    "cap0p": partial(limited, max_extra=0, prune=True),
                    "cap2p": partial(limited, max_extra=2, prune=True),
                },
            )
            for row in rows:
                if row.reachable and row.policy == "cap0p":
                    self.assertEqual(row.extra, 0)
                if row.reachable and row.policy == "cap2p":
                    self.assertLessEqual(row.extra, 2)
