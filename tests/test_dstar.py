"""Unit tests for stateful incremental D* Lite planner, CLI --dstar, and HTML viewer."""
from collections import deque
import contextlib
import io
from pathlib import Path
import runpy
import unittest

from routelab import Alert, DStarLitePlanner, Grid, alerts, benchmark, dstar_planner
from routelab.cli import main as cli_main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
RENDER_MOD = runpy.run_path(str(EXAMPLES / "render_map.py"))
render = RENDER_MOD["render"]


def shortest(event: Alert):
    queue = deque([(event.start, 0)])
    seen = {event.start}
    while queue:
        cell, d = queue.popleft()
        if cell == event.goal:
            return d
        y, x = divmod(cell, event.width)
        for u, v in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= u < event.width and 0 <= v < len(event.walls) // event.width:
                at = v * event.width + u
                if at not in seen and not event.walls[at]:
                    seen.add(at)
                    queue.append((at, d + 1))
    return None


class DStarLiteTests(unittest.TestCase):
    def test_exhaustive_four_by_three_all_leads(self):
        checked = 0
        for mask in range(1 << 10):
            walls = (False,) + tuple(bool(mask & 1 << k) for k in range(10)) + (False,)
            grid = Grid(4, 3, walls, 0, 11)
            try:
                e0, = alerts(grid)
            except ValueError:
                continue
            planner = dstar_planner(grid)
            self.assertIsInstance(planner, DStarLitePlanner)
            self.assertGreater(planner.init_nodes, 0)
            for b in range(1, len(e0.path) - 1):
                leads = tuple(range(1, b + 1))
                rows = benchmark(
                    grid, leads=leads, block=b, policies=("global",), custom={"dstar": planner}
                )
                for r in rows:
                    if r.policy == "dstar":
                        opt = shortest(alerts(grid, leads=(r.lead,), block=b)[0])
                        if opt is None:
                            self.assertFalse(r.reachable)
                            self.assertEqual(r.route, ())
                        else:
                            self.assertTrue(r.reachable)
                            self.assertEqual(r.extra, 0)
                            self.assertEqual(r.steps, opt)
                        checked += 1
        self.assertGreater(checked, 2900)

    def test_lead_order_invariance_no_state_leakage(self):
        grid = Grid.random(31, 19, 0.16, 2_000_004)
        planner = dstar_planner(grid)
        ev1, ev4, ev8 = alerts(grid, leads=(1, 4, 8), block=12)
        first_run = (planner(ev1), planner(ev4), planner(ev8))
        reversed_run = (planner(ev8), planner(ev4), planner(ev1))
        self.assertEqual(first_run[0], reversed_run[2])
        self.assertEqual(first_run[1], reversed_run[1])
        self.assertEqual(first_run[2], reversed_run[0])

    def test_unreachable_and_validation_errors(self):
        sealed = Grid.parse("S...G")
        planner = dstar_planner(sealed)
        rows = benchmark(sealed, block=2, policies=("global",), custom={"dstar": planner})
        dstar_row = [r for r in rows if r.policy == "dstar"][0]
        self.assertFalse(dstar_row.reachable)
        self.assertEqual((dstar_row.route, dstar_row.steps, dstar_row.extra), ((), None, None))

        with self.assertRaises(ValueError):
            dstar_planner("not-a-grid")
        other_ev, = alerts(Grid.parse("S....G"), block=2)
        with self.assertRaises(ValueError):
            planner(other_ev)

    def test_cli_and_render_dstar_integration(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = cli_main(["demo", "--lead", "1", "4", "--max-extra", "0", "--prune", "--dstar"])
        self.assertEqual(code, 0)
        self.assertIn("dstar", out.getvalue())

        aisle = Grid.load(EXAMPLES / "aisle.txt")
        default_html = render(aisle, lead=4)
        self.assertEqual(default_html.count('type="radio"'), 7)
        dstar_html = render(aisle, lead=4, include_dstar=True)
        self.assertEqual(dstar_html.count('type="radio"'), 8)
        self.assertIn('class="route dstar"', dstar_html)
        self.assertIn("D* Lite", dstar_html)


if __name__ == "__main__":
    unittest.main()
