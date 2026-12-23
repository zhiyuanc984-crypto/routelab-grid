"""Draw mean planning time by layout and size from baselines_summary.json (stdlib only).

    python examples/plot_baselines.py RESULTS OUTPUT.svg
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import runpy

STYLE = runpy.run_path(str(Path(__file__).with_name("plot_figures.py")))
Svg, TEXT, GRID = STYLE["Svg"], STYLE["TEXT"], STYLE["GRID"]
# Colour, marker and dash all differ, so the lines can be told apart without colour.
SERIES = (("dstar_fast", "D* Lite", STYLE["DST"], "square", "7 4"),
          ("cap0p", "cap0p", STYLE["CAP"], "circle", None),
          ("mpaa", "MPAA*", "#222222", "triangle", None))
WIDTH, HEIGHT, LEFT, TOP, PANEL_W, PANEL_H, GAP = 980, 412, 74, 104, 206, 222, 16


def mark(svg, shape, x, y, color):
    if shape == "circle":
        svg.circle(x, y, 4.2, color)
    elif shape == "square":
        svg.rect(x - 4, y - 4, 8, 8, color)
    else:
        svg.add(f"<polygon points='{x:.1f},{y - 5.4:.1f} {x - 5:.1f},{y + 3.8:.1f} {x + 5:.1f},{y + 3.8:.1f}' fill='{color}'/>")


def render(summary, output, mode="stress", followed="cap0p"):
    groups = [g for g in summary["groups"] if g["mode"] == mode and g["followed"] == followed]
    if not groups:
        raise ValueError(f"No {mode} groups that follow {followed}")
    terrains = [t for t in STYLE["TERRAIN_LABEL"] if any(g["terrain"] == t for g in groups)]
    sizes = sorted({g["size"] for g in groups}, key=lambda s: math.prod(map(int, s.split("x"))))
    values = [g["mean_total_ms"][k] for g in groups for k, *_ in SERIES]
    low, high = math.floor(math.log10(min(values))), math.ceil(math.log10(max(values)))
    lowest = sum(min(g["mean_total_ms"][k] for k, *_ in SERIES) == g["mean_total_ms"]["mpaa"] for g in groups)

    svg = Svg(WIDTH, HEIGHT)
    title = "MPAA* plans faster than cap0p and D* Lite " + (
        "on every generated layout and size" if lowest == len(groups) else f"in {lowest} of {len(groups)} groups")
    svg.text(LEFT, 28, title, 17)
    x = LEFT
    for _, label, color, shape, dash in SERIES:
        svg.line(x, 53, x + 34, 53, color, 2.4, dash)
        mark(svg, shape, x + 17, 53, color)
        svg.text(x + 42, 58, label, 14)
        x += 62 + 8.6 * len(label)

    def sy(v):
        return TOP + PANEL_H * (high - math.log10(v)) / (high - low)

    for i, terrain in enumerate(terrains):
        x0 = LEFT + i * (PANEL_W + GAP)

        def sx(size):
            return x0 + 18 + (PANEL_W - 36) * sizes.index(size) / max(1, len(sizes) - 1)

        svg.text(x0, TOP - 12, STYLE["TERRAIN_LABEL"][terrain], 15)
        for power in range(low, high + 1):
            y = sy(10.0 ** power)
            svg.line(x0, y, x0 + PANEL_W, y, GRID, 0.9)
            if i == 0:
                svg.text(x0 - 8, y + 5, f"{10.0 ** power:g}", 13, "end")
        svg.line(x0, TOP + PANEL_H, x0 + PANEL_W, TOP + PANEL_H, TEXT, 1)
        rows = {g["size"]: g for g in groups if g["terrain"] == terrain}
        for size in sizes:
            svg.line(sx(size), TOP + PANEL_H, sx(size), TOP + PANEL_H + 5, TEXT, 1)
            svg.text(sx(size) + 4, TOP + PANEL_H + 19, size.replace("x", "×"), 13, "end", rotate=-35,
                     color=TEXT if size in rows else "#6b6b6b")
        if len(rows) < len(sizes):
            svg.text(sx(sizes[len(rows)]) - 14, sy(10.0 ** low) - 9, "not run", 13, color="#6b6b6b")
        for key, _, color, shape, dash in SERIES:
            pts = [(sx(s), sy(rows[s]["mean_total_ms"][key])) for s in sizes if s in rows]
            if len(pts) > 1:
                svg.polyline(pts, color, 2.4, dash)
            for x, y in pts:
                mark(svg, shape, x, y, color)
    svg.text(22, TOP + PANEL_H / 2, "Mean planning time per trip (ms)", 14, "middle", rotate=-90)
    svg.text(LEFT + (len(terrains) * (PANEL_W + GAP) - GAP) / 2, HEIGHT - 12, "Grid size (cells)", 14, "middle")
    output.parent.mkdir(parents=True, exist_ok=True)
    svg.save(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("results", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    render(json.loads((args.results / "baselines_summary.json").read_bytes()), args.output)
    print("Wrote", args.output)


if __name__ == "__main__":
    main()
