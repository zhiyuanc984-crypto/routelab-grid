"""Draw the longest waits of the formal experiment from results/formal.csv, with the standard library only.

    python figure.py [OUTPUT.svg]        without a name: docs/figures/answer_first.svg of this repository

Marks are means over the trips. Thin lines are 95 % intervals from drawing whole maps with replacement, as in the tables."""
from __future__ import annotations

from collections import defaultdict
import math
import pathlib
import random
import runpy
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))                                     # python -I leaves it out

from report import HALF, KINDS, MS, NAMES, OURS, SAMPLES, compare, ends, read_rows   # noqa: E402

STYLE = runpy.run_path(str(ROOT / "examples" / "plot_figures.py"))
Svg, TEXT, GRID = STYLE["Svg"], STYLE["TEXT"], STYLE["GRID"]
RIVAL, FOCAL = "#6b6b6b", "#007965"                               # shape differs as well, so colour is not needed
WIDTH, HEIGHT, LEFT, TOP, PANEL_W, ROW, GAP = 980, 342, 152, 112, 180, 32, 32
LOW, HIGH = -2, 2                                                 # powers of ten on the axis, in ms


def mean_and_interval(rows, planner):
    """Mean longest wait in ms and its interval. Trips on one map go together."""
    groups = defaultdict(lambda: [0, 0])
    for r in rows:
        g = groups[r["scene"]]
        g[0] += r["planners"][planner]["longest"]
        g[1] += 1
    waits, trips = zip(*groups.values())
    n, rng, draws = range(len(waits)), random.Random(20261223), []
    for _ in range(SAMPLES):
        pick = rng.choices(n, k=len(n))
        draws.append(sum(map(waits.__getitem__, pick)) / sum(map(trips.__getitem__, pick)))
    return [v / MS for v in (sum(waits) / sum(trips), *ends(draws))]


def rival_mark(svg, x, y):
    svg.rect(x - 4, y - 4, 8, 8, RIVAL)


def our_mark(svg, x, y):
    svg.circle(x, y, 4.8, FOCAL)


def render(rows, output):
    if not all(r["ratio"][2] < HALF for r in compare(rows, ["kind"])):
        raise SystemExit("The title of the figure would not be true.")
    homes = [h for h in NAMES if any(r["home"] == h for r in rows)]
    svg, height = Svg(WIDTH, HEIGHT), ROW * len(homes)
    svg.text(LEFT, 28, "Answer-first waits less than half as long as every rival, on all four map types", 17)
    rival_mark(svg, LEFT + 5, 54)
    svg.text(LEFT + 17, 59, "Rival, on trips that follow its routes", 14)
    our_mark(svg, LEFT + 291, 54)
    svg.text(LEFT + 303, 59, "Answer-first, on the same trips", 14)
    svg.line(LEFT + 535, 54, LEFT + 559, 54, TEXT, 1.6)
    svg.text(LEFT + 567, 59, "95% interval", 14)
    for i, (kind, title) in enumerate(KINDS.items()):
        x0 = LEFT + i * (PANEL_W + GAP)

        def sx(v):
            return x0 + PANEL_W * (math.log10(v) - LOW) / (HIGH - LOW)

        svg.text(x0, TOP - 12, title, 15)
        for power in range(LOW, HIGH + 1):
            x = sx(10.0 ** power)
            svg.line(x, TOP, x, TOP + height, GRID, 0.9)
            svg.line(x, TOP + height, x, TOP + height + 5, TEXT, 1)
            svg.text(x, TOP + height + 20, f"{10.0 ** power:g}", 13, "middle" if power < HIGH else "end")
        svg.line(x0, TOP + height, x0 + PANEL_W, TOP + height, TEXT, 1)
        for j, home in enumerate(homes):
            y, some = TOP + ROW * (j + 0.5), [r for r in rows if r["kind"] == kind and r["home"] == home]
            if i == 0:
                svg.text(x0 - 12, y + 5, NAMES[home], 14, "end")
            for planner, mark, color in ((home, rival_mark, RIVAL), (OURS, our_mark, FOCAL)):
                value, low, high = mean_and_interval(some, planner)
                svg.line(sx(low), y, sx(high), y, color, 1.6)
                mark(svg, sx(value), y)
    svg.text(LEFT + 2 * PANEL_W + 1.5 * GAP, HEIGHT - 12, "Longest wait after a closure, mean over the trips (ms)", 14, "middle")
    output.parent.mkdir(parents=True, exist_ok=True)
    svg.save(output)


if __name__ == "__main__":
    target = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "figures" / "answer_first.svg"
    render(read_rows(HERE / "results" / "formal.csv"), target)
    print("Wrote", target)
