"""Persistent motion, CLI safety and repeatable experiments."""
from collections import Counter
from contextlib import redirect_stdout, redirect_stderr
import csv
import io
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest

from routelab import Grid, paired_trip
from routelab.cli import main


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
STUDY = runpy.run_path(str(EXAMPLES / "study_trips.py"))


class TripTests(unittest.TestCase):
    def test_corridor_keeps_failure(self):
        for mode in ("direct", "stress"):
            t = paired_trip(Grid.parse("S.........G"), mode=mode)
            self.assertEqual((t.stop, t.closures), ("disconnected", 1))
            step = t.steps[-1]
            self.assertEqual((step.alert.start, step.alert.blocked_cell), (1, 5))
            self.assertEqual((step.optimum, step.cap.route, step.dstar.route), (None, (), ()))

    def test_short_or_invalid(self):
        t = paired_trip(Grid.parse("S....G"))
        self.assertEqual((t.stop, t.closures), ("too_short", 0))
        for kw in [dict(limit=0), dict(move=1.5), dict(lead=True), dict(mode="random")]:
            with self.assertRaises(ValueError):
                paired_trip(t.grid, **kw)
        with self.assertRaises(ValueError):
            paired_trip(Grid.parse("S#G"))

    def test_persistent_closures_and_fallback_leads(self):
        g = Grid.load(EXAMPLES / "detour.txt")
        s = paired_trip(g, mode="stress")
        d = paired_trip(g)
        self.assertEqual((s.stop, s.closures), ("limit", 16))
        self.assertEqual(d.stop, "disconnected")
        self.assertEqual(d.steps[:-1], s.steps[:d.closures])
        self.assertNotEqual(s.steps[d.closures].alert.lead, 4)
        self.assertEqual(s, paired_trip(g, mode="stress"))
        walls = list(g.walls)
        for prev, step in zip(s.steps, s.steps[1:]):
            e = step.alert
            self.assertEqual(e.start, prev.cap.route[1])
            self.assertEqual(e.blocked_cell, prev.cap.route[1+e.lead])
            self.assertFalse(walls[e.blocked_cell])
            walls[e.blocked_cell] = True
            self.assertEqual(e.walls, tuple(walls))
            self.assertEqual(step.dstar_hit, e.blocked_cell in prev.dstar.route)
            for p in (step.cap, step.dstar):
                self.assertEqual(len(p.route), step.optimum+1)
                self.assertFalse(any(walls[cell] for cell in p.route))

    def test_custom_move_and_lead(self):
        g = Grid.parse("S.........G\n...........")
        t = paired_trip(g, limit=1, move=2, lead=3)
        step = t.steps[1]
        self.assertEqual((step.alert.start, step.alert.blocked_cell, step.optimum), (2, 5, 10))
        self.assertEqual(t.stop, "limit")

    def test_cli_no_overwrite(self):
        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            dest = Path(tmp)/"record.csv"
            args = ["trip", str(EXAMPLES/"detour.txt"), "--mode", "stress", "--csv", str(dest)]
            self.assertEqual(main(args), 0)
            saved = dest.read_bytes()
            rows = list(csv.DictReader(saved.decode().splitlines()))
            self.assertEqual((len(rows), rows[-1]["terminal"]), (17, "limit"))
            self.assertEqual(main(args), 2)
            self.assertEqual(dest.read_bytes(), saved)
            self.assertEqual(main(args[:2]+["--lead", "0"]), 2)

    def test_study_order_and_replay(self):
        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            dest = Path(tmp)/"study"
            process = STUDY["process"]
            process(dest, per_group=1, limit=2, rounds=2)
            process(dest, check=True)
            with (dest/"times.csv").open(encoding="utf8") as f:
                counts = Counter((r["case"], r["mode"], r["first"]) for r in csv.DictReader(f)
                                 if r["k"] == "0")
            self.assertEqual(len(counts), 36)
            self.assertEqual(set(counts.values()), {1})
            with self.assertRaises(FileExistsError):
                process(dest)
            with (dest/"events.csv").open("ab") as f:
                f.write(b"unexpected")
            with self.assertRaisesRegex(ValueError, "event records"):
                process(dest, check=True)
