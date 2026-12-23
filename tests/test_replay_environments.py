"""Deterministic route audit independent of the timing harness."""
import csv
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest

from routelab import Grid, general_paired_trip, make_grid, paired_trip


SCRIPT = Path(__file__).resolve().parents[1] / "examples" / "replay_environments.py"
audit = runpy.run_path(str(SCRIPT))
replay = audit["replay"]


class ReplayTests(unittest.TestCase):
    def _fixture(self, root):
        config = {"limit": 3, "lead": 4}
        summary = {"config": config}
        for group, file in audit["FILES"].items():
            rows = []
            for seed in (11, 12):
                grid = make_grid("warehouse", 31, 19, seed=seed)
                row = {"terrain": "warehouse", "size": "31x19", "seed": seed}
                if group == "exp_c":
                    row.update(regime="8conn_bar3", cluster="bar3", diagonal=1)
                    trip = general_paired_trip(grid, mode="stress", diagonal=True,
                                               cluster="bar3", **config)
                else:
                    mode = "direct" if group == "exp_a" else "stress"
                    if group == "exp_a":
                        row.update(mode=mode, density=0.2)
                    trip = paired_trip(grid, mode=mode, **config)
                row.update(closures=trip.closures, stop=trip.stop)
                for planner in ("cap", "dstar"):
                    row[planner + "_nodes_init"] = getattr(trip.steps[0], planner).nodes
                    row[planner + "_nodes_replan"] = sum(
                        getattr(step, planner).nodes for step in trip.steps[1:]
                    )
                rows.append(row)
            count = "large_maps_total" if group == "exp_b" else "trips_total"
            summary[group] = {count: len(rows), "events_total": sum(r["closures"] for r in rows)}
            with (root / file).open("w", encoding="utf8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=rows[0])
                writer.writeheader()
                writer.writerows(rows)
        (root / "study_summary.json").write_text(json.dumps(summary), encoding="utf8")

    def test_complete_replay_and_sample_leave_files_intact(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            before = {p.name: p.read_bytes() for p in root.iterdir()}
            result = replay(root)
            sample = replay(root, sample=True)
            for key in ("exp_a", "exp_b", "exp_c"):
                self.assertEqual(result[key]["trips"], 2)
                self.assertEqual(sample[key]["trips"], 1)
            sizes = result["exp_c"]["blocked_cells_per_event"]["8conn_bar3"]
            self.assertEqual(sum(sizes.values()), result["exp_c"]["events"])
            self.assertTrue(set(sizes) <= {1, 2, 3})
            self.assertEqual(before, {p.name: p.read_bytes() for p in root.iterdir()})

    def test_bad_counts_outside_sample(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._fixture(root)
            path = root / audit["FILES"]["exp_b"]
            lines = path.read_text(encoding="utf8").splitlines()
            lines[-1] = lines[-1].rsplit(",", 1)[0] + ",-1"
            path.write_text("\n".join(lines) + "\n", encoding="utf8")
            replay(root, sample=True)
            with self.assertRaisesRegex(ValueError, r"exp_b_scaling.csv row 3 .*search counts"):
                replay(root)

    def test_diagonal_rejects_either_wall(self):
        for text in ["S#\n.G", "S.\n#G"]:
            grid = Grid.parse(text)
            self.assertEqual(audit["_octile_cost"](grid.walls, 2, 0, 3), 2000)
            with self.assertRaisesRegex(ValueError, "blocked corner"):
                audit["_check_path"]((0, 3), grid.walls, 2, 0, 3, True, 1414)
        self.assertEqual(audit["_octile_cost"](Grid.parse("S.\n.G").walls, 2, 0, 3), 1414)
        self.assertIsNone(audit["_octile_cost"](Grid.parse("S#\n#G").walls, 2, 0, 3))

    def test_disconnected_and_wraparound(self):
        walls = Grid.parse("S#\n#G").walls
        audit["_check_path"]((), walls, 2, 0, 3, True, None)
        with self.assertRaisesRegex(ValueError, "disconnected"):
            audit["_check_path"]((0, 3), walls, 2, 0, 3, True, None)
        with self.assertRaisesRegex(ValueError, "Illegal move"):
            audit["_check_path"]((2, 3), (False,) * 6, 3, 2, 3, False, 1)
