"""The study of answer-first: recorded files, programs without official maps, and the numbers quoted in the documents."""
import gzip
import hashlib
import importlib
import json
from pathlib import Path
import re
import sys
import unittest

from routelab import dijkstra_distance, make_grid

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "studies" / "answer_first"
INTERVAL = re.compile(r"\d[\d.]* \(\d[\d.]* to \d[\d.]*\)")


def program(name):
    """Import a program of the study. Its folder is on the path only for this moment."""
    sys.path.insert(0, str(STUDY))
    try:
        return importlib.import_module(name)
    finally:
        sys.path.remove(str(STUDY))


def sha256(data):
    return hashlib.sha256(data).hexdigest()


@unittest.skipUnless(STUDY.is_dir(), "the source distribution does not contain the studies")
class AnswerFirstStudyTests(unittest.TestCase):
    def test_timed_programs_and_trips_are_the_recorded_ones(self):
        runs = json.loads((STUDY / "results" / "runs.json").read_text(encoding="ascii"))
        here = {n: (ROOT / "src/routelab" / n if n == "planners.py" else STUDY / n).read_bytes()
                for n in ("planners.py", "improved.py", "replay.py", "maps.py")}
        for name in ("formal", "improved_rivals"):
            self.assertEqual({n: sha256(here[n]) for n in runs[name]["programs"]}, runs[name]["programs"], name)
        self.assertEqual(sha256(here["planners.py"]), runs["many_closures"]["programs"]["planners.py"])
        for name in ("formal", "many_closures"):
            trips = (STUDY / "data" / f"{name}_trips.json.gz").read_bytes()
            self.assertEqual(sha256(trips), runs[name]["trips"]["sha256"], name)
            self.assertEqual(sha256(gzip.decompress(trips)), runs[name]["trips"]["content_sha256"], name)
            if name == "formal":
                everything = trips + b"".join(here[n] for n in runs[name]["programs"])
                self.assertEqual(sha256(everything), runs[name]["fingerprint"])

    def test_every_trip_has_its_rows(self):
        report, load = program("report"), program("run").load_plan
        for name in report.TABLES:
            trips = {t["id"]: t for t in load(name)[0]["trips"]}
            rows = {r["trip"]: r for r in report.read_rows(STUDY / "results" / f"{name}.csv") if r.get("part") != "many"}
            self.assertEqual(list(trips), list(rows), name)
            for key, trip in trips.items():
                self.assertEqual(int(rows[key]["closures"]), sum(bool(e[2]) for e in trip["events"]), key)

    def test_short_tables_follow_from_the_rows(self):
        report = program("report")                               # the long one takes half a minute: python report.py --check
        for name in ("many_closures", "improved_rivals"):
            text = "\n".join(report.TABLES[name](report.read_rows(STUDY / "results" / f"{name}.csv"))).rstrip() + "\n"
            self.assertEqual(text, (STUDY / "results" / f"{name}.md").read_text(encoding="ascii"), name)

    def test_quoted_intervals_stand_in_a_table(self):
        tables = "".join(p.read_text(encoding="ascii") for p in (STUDY / "results").glob("*.md"))
        front = (ROOT / "README.md").read_text(encoding="utf-8").split("## Answer-first", 1)[1].split("\n## ", 1)[0]
        for name, text in (("front page", front), ("study", (STUDY / "README.md").read_text(encoding="utf-8"))):
            quoted = INTERVAL.findall(text)
            self.assertTrue(quoted, name)
            self.assertEqual([q for q in quoted if q not in tables], [], name)

    def test_replay_of_all_planners_on_generated_maps(self):
        run, trips, planners = program("run"), program("trips"), program("planners")
        for kind, diagonal in (("rooms", False), ("warehouse", True)):
            grid = make_grid(kind, 41, 41, seed=5)
            walls, board, seen = bytes(grid.walls), planners.Board(41, 41, bytes(grid.walls), diagonal), set()
            for home in (*planners.RIVALS, *run.IMPROVED):
                trip = trips.make_trip(run.ALL[home], board, walls, grid.start, grid.goal, rhythm="near", reopen=3)
                trip.update(id=home, home=home, start=grid.start, goal=grid.goal, diagonal=diagonal)
                self.assertTrue(any(e[3] for e in trip["events"]), "nothing reopens")
                run.certify(trip, walls, 41)
                times = run.measure(trip, walls, 41, 41, 0.001, 1)  # raises if an answer is not a shortest route
                self.assertEqual({len(rows) for _, rows in times.values()}, {len(trip["events"])})
                seen |= set(times)
            self.assertEqual(seen, {*planners.RIVALS, *run.IMPROVED, "answer_first", "no_repair"})

    def test_replay_notices_a_longer_route_and_a_wrong_length(self):
        run, trips, planners = program("run"), program("trips"), program("planners")
        grid = make_grid("rooms", 41, 41, seed=5)
        walls = bytes(grid.walls)
        trip = trips.make_trip(planners.AnswerFirst, planners.Board(41, 41, walls), walls, grid.start, grid.goal, rhythm="near")
        trip.update(id="changed", start=grid.start, goal=grid.goal)
        self.assertEqual(trip["first"], dijkstra_distance(walls, 41, grid.start, grid.goal))
        trip["events"][-1][4] -= 1
        with self.assertRaises(AssertionError):
            run.measure(trip, walls, 41, 41, None, 0)
        with self.assertRaises(AssertionError):
            run.certify(trip, walls, 41)


if __name__ == "__main__":
    unittest.main()
