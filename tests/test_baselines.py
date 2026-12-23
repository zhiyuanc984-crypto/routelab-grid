"""MPAA*, the inlined D* Lite and the baseline study against an independent search."""
from collections import deque
from contextlib import redirect_stdout
from copy import deepcopy
import io
from itertools import combinations, permutations
import json
import math
from pathlib import Path
from random import Random
import runpy
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET

from routelab import FastDStarTrip, Grid, MPAATrip, make_grid, paired_trip

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
STUDY = runpy.run_path(str(EXAMPLES / "study_baselines.py"))
PLOT = runpy.run_path(str(EXAMPLES / "plot_baselines.py"))
PLANNERS = (MPAATrip, FastDStarTrip)


def distances(walls, width, goal):
    """Steps to the goal from every reachable cell."""
    found, queue = {goal: 0}, deque([goal])
    while queue:
        u = queue.popleft()
        y, x = divmod(u, width)
        for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= a < width and 0 <= b < len(walls) // width:
                v = b * width + a
                if not walls[v] and v not in found:
                    found[v] = found[u] + 1
                    queue.append(v)
    return found


class PlannerTests(unittest.TestCase):
    def check(self, plan, walls, width, start, goal):
        steps = distances(walls, width, goal).get(start)
        self.assertGreaterEqual(plan.nodes, 0)
        if steps is None:
            self.assertEqual(plan.route, ())
            return
        self.assertEqual((len(plan.route) - 1, plan.route[0], plan.route[-1]), (steps, start, goal))
        for a, b in zip(plan.route, plan.route[1:]):
            self.assertFalse(walls[b])
            self.assertEqual(abs(a % width - b % width) + abs(a // width - b // width), 1)

    def test_every_pair_of_closures_on_small_maps(self):
        width, size, start, goal = 4, 12, 0, 11
        inner = range(1, 11)
        cases = 0
        for count in range(3):
            for blocked in combinations(inner, count):
                walls = tuple(i in blocked for i in range(size))
                grid = Grid(width, 3, walls, start, goal)
                for pair in permutations([i for i in inner if i not in blocked], 2):
                    for planner in PLANNERS:
                        trip, now = planner(grid), list(walls)
                        self.check(trip.initial_plan(), now, width, start, goal)
                        for cell in pair:
                            now[cell] = True
                            self.check(trip.advance(start, cell), now, width, start, goal)
                        cases += 1
        self.assertGreater(cases, 5000)

    def test_arbitrary_positions_and_closures(self):
        rng = Random(77)
        for seed in range(40):
            grid = Grid.random(13, 9, (seed % 5) / 10, seed)
            for planner in PLANNERS:
                trip, walls = planner(grid), list(grid.walls)
                self.check(trip.initial_plan(), walls, 13, grid.start, grid.goal)
                free = [i for i, w in enumerate(walls) if not w and i != grid.goal]
                rng.shuffle(free)
                for _ in range(min(24, len(free) - 1)):
                    blocked = free.pop()
                    start = rng.choice(free)
                    walls[blocked] = True
                    self.check(trip.advance(start, blocked), walls, 13, start, grid.goal)

    def test_closures_on_the_planner_own_route(self):
        for kind in ("random", "warehouse", "rooms", "corridors"):
            for seed in range(4):
                grid = make_grid(kind, 31, 19, seed=seed, density=0.16)
                for planner in PLANNERS:
                    trip, walls = planner(grid), list(grid.walls)
                    plan = trip.initial_plan()
                    for i in range(12):
                        if len(plan.route) < 4:
                            break
                        start = plan.route[1]
                        blocked = plan.route[min(2 + i % 5, len(plan.route) - 2)]
                        walls[blocked] = True
                        plan = trip.advance(start, blocked)
                        self.check(plan, walls, 31, start, grid.goal)

    def test_learned_heuristic_is_admissible_and_consistent(self):
        """Both properties are what make stopping on an old route safe."""
        for seed in range(12):
            grid = make_grid("rooms", 31, 19, seed=seed)
            trip, walls = MPAATrip(grid), list(grid.walls)
            plan = trip.initial_plan()
            for _ in range(8):
                if len(plan.route) < 8:
                    break
                start, blocked = plan.route[1], plan.route[5]
                walls[blocked] = True
                plan = trip.advance(start, blocked)
                exact = distances(walls, 31, grid.goal)
                gy, gx = divmod(grid.goal, 31)
                h = [v if v >= 0 else abs(i % 31 - gx) + abs(i // 31 - gy) for i, v in enumerate(trip._h)]
                for u, steps in exact.items():
                    self.assertLessEqual(h[u], steps)
                    for v in (u + 1, u + 31):
                        if v in exact and (v != u + 1 or v % 31):
                            self.assertLessEqual(abs(h[u] - h[v]), 1)

    def test_memory_reduces_repeated_search(self):
        grid = make_grid("rooms", 121, 79, seed=8_020_004)
        steps = paired_trip(grid, mode="stress").steps
        trip = MPAATrip(grid)
        pops = [trip.advance(s.alert.start, s.alert.blocked_cell).nodes for s in steps[1:]]
        self.assertLess(sum(pops), sum(s.cap.nodes for s in steps[1:]))

    def test_invalid_event_does_not_advance_search(self):
        grid = Grid.parse("S....G\n#.....")
        for planner in PLANNERS:
            with self.assertRaises(ValueError):
                planner(None)
            trip, other = planner(grid), planner(grid)
            before = trip.initial_plan()
            for start, blocked in [(0, 0), (0, 5), (0, 6), (6, 1), (1, -1), (-1, 1),
                                   (12, 1), (1, 12), (True, 2), (0, False), (0, 1.0)]:
                with self.subTest(planner=planner.__name__, start=start, blocked=blocked):
                    with self.assertRaises(ValueError):
                        trip.advance(start, blocked)
                    self.assertEqual(trip.initial_plan(), before)
            self.assertEqual(trip.advance(1, 2), other.advance(1, 2))
            with self.assertRaises(ValueError):
                trip.advance(1, 2)
            with self.assertRaises(ValueError):
                trip.initial_plan()
            self.assertEqual(trip.advance(7, 8), other.advance(7, 8))


class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.folder = cls.root / "study"
        with redirect_stdout(io.StringIO()):
            cls.summary = STUDY["run_study"](cls.folder, per_small=1, per_large=0, limit=4, rounds=2)

    def copy(self, name):
        target = self.root / name
        target.mkdir()
        for p in self.folder.iterdir():
            (target / p.name).write_bytes(p.read_bytes())
        return target

    def test_schedules(self):
        for kind in ("rooms", "warehouse"):
            grid = make_grid(kind, 31, 19, seed=3)
            for mode in ("direct", "stress"):
                steps, stop = STUDY["schedule"](grid, "cap0p", mode, 8)
                trip = paired_trip(grid, limit=8, mode=mode)
                self.assertEqual([(s.alert, s.optimum) for s in trip.steps], [tuple(s) for s in steps])
                self.assertEqual(stop, trip.stop)
                steps, _ = STUDY["schedule"](grid, "mpaa", mode, 8)
                planner = MPAATrip(grid)
                route = planner.initial_plan().route
                for s in steps[1:]:
                    self.assertEqual(s.alert.path, route)
                    self.assertIn(s.alert.blocked_cell, route)
                    route = planner.advance(s.alert.start, s.alert.blocked_cell).route

    def test_saved_run_can_be_checked(self):
        self.assertEqual(len(self.summary["groups"]), 48)
        self.assertEqual(self.summary["rows"], 48 * len(STUDY["PLANNERS"]))
        with redirect_stdout(io.StringIO()) as out:
            STUDY["check_study"](self.folder, everything=True)
        self.assertIn("Replayed 48 of 48 trips", out.getvalue())
        with self.assertRaises(FileExistsError):
            STUDY["run_study"](self.folder, fast=True)
        with self.assertRaises(ValueError):
            STUDY["run_study"](self.root / "odd", rounds=3)

    def test_changed_files_are_rejected(self):
        folder = self.copy("edited_csv")
        path = folder / "baselines.csv"
        path.write_bytes(path.read_bytes().replace(b",mpaa,", b",mpaa ,", 1))
        with self.assertRaisesRegex(ValueError, "Checksum"):
            STUDY["check_study"](folder)
        folder = self.copy("edited_summary")
        path = folder / "baselines_summary.json"
        saved = json.loads(path.read_bytes())
        for change in ("mean", "p_value"):
            data = deepcopy(saved)
            if change == "mean":
                data["groups"][0]["mean_total_ms"]["mpaa"] += 0.0001
            else:
                data["groups"][0]["vs_mpaa"]["cap0p"]["p_value"] *= 1.0001
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not match"):
                STUDY["check_study"](folder)

    def test_check_allows_for_other_math_libraries(self):
        folder = self.copy("other_libm")
        path = folder / "baselines_summary.json"
        data = json.loads(path.read_bytes())
        stats = data["groups"][0]["vs_mpaa"]["cap0p"]
        stats["p_value"] = math.nextafter(stats["p_value"], 0.0)
        path.write_text(json.dumps(data), encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            STUDY["check_study"](folder)

    def test_figure_title_follows_the_data(self):
        def words(summary, name):
            PLOT["render"](summary, self.root / name)
            return [e.text for e in ET.parse(self.root / name).getroot().iter("{http://www.w3.org/2000/svg}text")]

        base = deepcopy(self.summary)
        for g in base["groups"]:
            g["mean_total_ms"].update(mpaa=1.0, cap0p=2.0, dstar_fast=3.0)
        base["groups"] = [g for g in base["groups"] if g["terrain"] != "random" or g["size"] != "121x79"]
        text = words(base, "all.svg")
        self.assertIn("MPAA* plans faster than cap0p and D* Lite on every generated layout and size", text)
        self.assertIn("not run", text)
        first = next(g for g in base["groups"] if g["mode"] == "stress" and g["followed"] == "cap0p")
        first["mean_total_ms"]["cap0p"] = 0.5
        self.assertIn("MPAA* plans faster than cap0p and D* Lite in 10 of 11 groups", words(base, "some.svg"))


if __name__ == "__main__":
    unittest.main()
