"""A quick look without any download: every rival and answer-first on one generated map.

    python demo.py [--kind rooms] [--size 129] [--seed 1] [--diagonal]

The robot follows the rival's route, about every tenth cell of the way another cell closes ahead of it, and both planners get
the same closures. This is not an experiment. The recorded one uses official maps and repeats every trip."""
from __future__ import annotations

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # python -I leaves it out

from planners import PLANNERS, RIVALS, Board                      # noqa: E402
from replay import replay                                         # noqa: E402
from report import NAMES                                          # noqa: E402
from routelab import LAYOUT_KINDS, make_grid                      # noqa: E402
from trips import make_trip                                       # noqa: E402


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--kind", choices=LAYOUT_KINDS, default="rooms")
    a.add_argument("--size", type=int, default=129)
    a.add_argument("--seed", type=int, default=1)
    a.add_argument("--diagonal", action="store_true")
    a = a.parse_args()
    grid = make_grid(a.kind, a.size, a.size, seed=a.seed)
    walls = bytes(grid.walls)
    board = Board(a.size, a.size, walls, a.diagonal)
    print(f"{a.kind}, {a.size} x {a.size} cells, seed {a.seed}. Longest wait after a closure, in ms:\n")
    print(f"{'rival':<18}{'closures':>9}{'rival':>10}{'answer-first':>14}")
    for home in RIVALS:
        trip = make_trip(PLANNERS[home], board, walls, grid.start, grid.goal, rhythm="spread")
        if not trip or not trip["events"]:
            print(f"{NAMES[home]:<18}{'no closure is possible':>33}")
            continue
        trip = dict(trip, start=grid.start, goal=grid.goal)
        waits = [max(row[0] for row in replay(PLANNERS[p], board, walls, trip, 0.1, home)[1]) / 1e6 for p in (home, "answer_first")]
        print(f"{NAMES[home]:<18}{len(trip['events']):>9}{waits[0]:>10.3f}{waits[1]:>14.3f}")
    print("\nEvery answer was compared with an independent search and is a shortest route.")


if __name__ == "__main__":
    main()
