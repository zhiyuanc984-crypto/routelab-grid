"""Render offline SVG figures from a Stage 11 study_summary.json (stdlib only).

Usage:
    python examples/plot_figures.py STUDY_FOLDER OUTPUT_FOLDER

Produces fig1_terrain_crossovers.svg, fig2_scale_and_disconnect.svg,
fig3_octile_and_clusters.svg, fig4_auto_selector.svg and overview_benchmark.svg.
Ratios compare planner times, including initial setup.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from xml.sax.saxutils import escape

CAP = "#0072B2"      # blue  - cap0p
DST = "#D55E00"      # vermillion - D* Lite
ALT = ("#007965", "#955086", "#C06411")
GRID = "#d9d9d9"
TEXT = "#222222"
FONT = "font-family='Helvetica, Arial, sans-serif'"

TERRAIN_LABEL = {"random": "Random", "warehouse": "Warehouse", "rooms": "Rooms", "corridors": "Corridors"}
REGIME_LABEL = {
    "4conn_single": "4-conn, single",
    "4conn_bar3": "4-conn, bar3",
    "4conn_box2x2": "4-conn, box2x2",
    "8conn_single": "8-conn, single",
    "8conn_bar3": "8-conn, bar3",
}


class Svg:
    def __init__(self, width: int, height: int) -> None:
        self.w, self.h = width, height
        self.parts: list[str] = []

    def add(self, s: str) -> None:
        self.parts.append(s)

    def text(self, x, y, s, size=12, anchor="start", weight="normal", color=TEXT, rotate=None):
        tr = f" transform='rotate({rotate} {x:.1f} {y:.1f})'" if rotate is not None else ""
        self.add(
            f"<text x='{x:.1f}' y='{y:.1f}' font-size='{size}' text-anchor='{anchor}' "
            f"font-weight='{weight}' fill='{color}' {FONT}{tr}>{escape(str(s))}</text>"
        )

    def line(self, x1, y1, x2, y2, color=TEXT, width=1.0, dash=None):
        d = f" stroke-dasharray='{dash}'" if dash else ""
        self.add(f"<line x1='{x1:.1f}' y1='{y1:.1f}' x2='{x2:.1f}' y2='{y2:.1f}' stroke='{color}' stroke-width='{width}'{d}/>")

    def rect(self, x, y, w, h, fill, stroke="none", opacity=1.0):
        self.add(f"<rect x='{x:.1f}' y='{y:.1f}' width='{max(0.0, w):.1f}' height='{max(0.0, h):.1f}' fill='{fill}' stroke='{stroke}' fill-opacity='{opacity}'/>")

    def polyline(self, pts, color, width=2.0, dash=None):
        d = f" stroke-dasharray='{dash}'" if dash else ""
        p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.add(f"<polyline points='{p}' fill='none' stroke='{color}' stroke-width='{width}' stroke-linejoin='round'{d}/>")

    def circle(self, x, y, r, fill, stroke="none"):
        self.add(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{r}' fill='{fill}' stroke='{stroke}'/>")

    def save(self, path: Path) -> None:
        body = "\n".join(self.parts)
        path.write_text(
            f"<svg xmlns='http://www.w3.org/2000/svg' width='{self.w}' height='{self.h}' "
            f"viewBox='0 0 {self.w} {self.h}' role='img'>\n"
            f"<rect width='{self.w}' height='{self.h}' fill='white'/>\n{body}\n</svg>\n",
            encoding="utf-8",
        )


def nice_ticks(lo: float, hi: float, n: int = 5) -> list[float]:
    if hi <= lo:
        hi = lo + 1.0
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    step = min((m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw), default=10 * mag)
    start = math.floor(lo / step) * step
    ticks = []
    v = start
    while v <= hi + 1e-9 * step:
        if v >= lo - 1e-9 * step:
            ticks.append(round(v, 10))
        v += step
    return ticks


def fmt(v: float) -> str:
    if abs(v) >= 100:
        return f"{v:.0f}"
    if abs(v) >= 10:
        return f"{v:.1f}".rstrip("0").rstrip(".")
    return f"{v:.2f}".rstrip("0").rstrip(".")


def fmt_p(p: float | None) -> str:
    if p is None:
        return "p = n/a"
    if p < 0.001:
        return "p < 0.001"
    return f"p = {p:.3f}"


def legend(svg: Svg, x, y, items, size=12):
    cx = x
    for label, color, dash in items:
        svg.line(cx, y - 4, cx + 22, y - 4, color, 2.5, dash)
        svg.text(cx + 28, y, label, size)
        cx += 38 + 7.0 * len(label)


def panel_axes(svg, x0, y0, w, h, xlo, xhi, ylo, yhi, xticks, yticks, xlabel, ylabel, title=None, ylog=False):
    def sx(v):
        return x0 + (v - xlo) / (xhi - xlo) * w

    def sy(v):
        if ylog:
            return y0 + h - (math.log10(v) - math.log10(ylo)) / (math.log10(yhi) - math.log10(ylo)) * h
        return y0 + h - (v - ylo) / (yhi - ylo) * h

    for t in yticks:
        yy = sy(t)
        svg.line(x0, yy, x0 + w, yy, GRID, 0.8)
        svg.text(x0 - 6, yy + 4, fmt(t), 11, "end")
    for t, lab in xticks:
        xx = sx(t)
        svg.line(xx, y0 + h, xx, y0 + h + 4, TEXT, 1)
        svg.text(xx, y0 + h + 17, lab, 11, "middle")
    svg.line(x0, y0 + h, x0 + w, y0 + h, TEXT, 1)
    svg.line(x0, y0, x0, y0 + h, TEXT, 1)
    svg.text(x0 + w / 2, y0 + h + 36, xlabel, 12, "middle")
    svg.text(x0 - 46, y0 + h / 2, ylabel, 12, "middle", rotate=-90)
    if title:
        svg.text(x0, y0 - 10, title, 13, "start", "bold")
    return sx, sy


# Shared helpers for the paired timing panels.
MUTED = "#455d70"
PANEL = "#f3f7fa"
RATIO_KEY = "Mean D* Lite time ÷ mean cap0p time    ·    Below 1× favors D* Lite    ·    Above 1× favors cap0p"


def _header(svg: Svg, title: str, subtitle: str) -> None:
    svg.add(f"<title>{escape(title)}</title>")
    svg.add(f"<desc>{escape(subtitle)}</desc>")
    svg.text(32, 34, title, 20, weight="bold")
    svg.text(32, 58, subtitle, 13, color=MUTED)


def _area(size: str) -> int:
    width, height = size.split("x")
    return int(width) * int(height)


def _largest_a(summary: dict) -> str:
    terrains = summary["exp_a"]["terrains"]
    return max(set.intersection(*(set(t) for t in terrains.values())), key=_area)


def _ratio(cap, dstar):
    if cap is None or dstar is None or cap <= 0 or dstar <= 0:
        return None
    return dstar / cap


def _ratio_text(ratio):
    if ratio is None:
        return "—"
    if ratio < .005:
        return "<0.01×"
    if ratio > 999:
        return f"{ratio:.1e}×"
    if ratio != 1 and round(ratio, 2) == 1:
        return "≈1.00×"
    return f"{ratio:.2f}×"


def _heat_color(ratio):
    if ratio is None:
        return PANEL
    # Keep text dark even at the limit of the log-scale palette.
    intensity = min(1.0, abs(math.log2(ratio)) / 3)
    end = (254, 184, 132) if ratio > 1 else (131, 203, 244)
    return "rgb(%d,%d,%d)" % tuple(round(255 + intensity * (x - 255)) for x in end)


# --------------------------------------------------------------------------- Fig 1
def fig1(summary: dict, out: Path, size: str | None = None) -> None:
    terrains = summary["exp_a"]["terrains"]
    size = size or _largest_a(summary)
    limit = summary["config"]["limit"]
    svg = Svg(960, 664)
    _header(svg, f"Planning time through repeated closures   ·   {size.replace('x', '×')}",
            "Experiment A    /    Stress trips still connected at the limit    ·    Each curve uses the same maps from setup to the final alert.")
    legend(svg, 90, 88, [("cap0p", CAP, None), ("D* Lite", DST, "6 4")])
    svg.text(410, 88, "k = 0 includes initial planning. Circles mark the first D* Lite lead.", 12, color=MUTED)
    pw, ph = 354, 167
    stride = max(1, math.ceil(limit / 7))
    ticks = [(k, str(k)) for k in range(0, limit + 1, stride)]
    if ticks[-1][0] != limit:
        if limit - ticks[-1][0] < stride / 2:
            ticks.pop()
        ticks.append((limit, str(limit)))
    for i, terrain in enumerate(TERRAIN_LABEL):
        x, y = 90 + 465 * (i % 2), 143 + 265 * (i // 2)
        cell = terrains[terrain][size]
        n = cell["stress_full_n"]
        title = f"{TERRAIN_LABEL[terrain]}    ·    {n}/{cell['maps']} connected at k = {limit}"
        if not n:
            svg.text(x, y - 10, title, 13, weight="bold")
            svg.rect(x, y, pw, ph, PANEL)
            svg.text(x + pw / 2, y + ph / 2, "No complete trips to compare", 13, "middle", color=MUTED)
            continue
        cap, ds = ([v / 1000 for v in cell[key]] for key in ("cap_curve_us", "dstar_curve_us"))
        if len(cap) != limit + 1 or len(ds) != len(cap):
            raise ValueError(f"Incomplete experiment A curve for {terrain} {size}")
        yhi = max(*cap, *ds, .001) * 1.08
        sx, sy = panel_axes(svg, x, y, pw, ph, 0, limit, 0, yhi, ticks, nice_ticks(0, yhi),
                            "Closures handled (k)", "Mean cumulative time (ms)", title)
        svg.polyline([(sx(k), sy(v)) for k, v in enumerate(cap)], CAP, 2.4)
        svg.polyline([(sx(k), sy(v)) for k, v in enumerate(ds)], DST, 2.4, "6 4")
        first = cell["first_crossover"]
        if first is not None:
            svg.circle(sx(first), sy(ds[first]), 4.5, "white", DST)
        lead = f"First D* Lite lead at k = {first}" if first is not None else "No D* Lite lead observed"
        ratio = _ratio_text(_ratio(cap[-1], ds[-1]))
        svg.text(x + pw / 2, y + ph + 56, f"{lead}    ·    Final D* Lite / cap0p = {ratio}", 12, "middle", color=MUTED)
    svg.save(out)


# --------------------------------------------------------------------------- Fig 2
def fig2(summary: dict, out: Path) -> None:
    svg = Svg(990, 510)
    _header(svg, "Map size and the cost of confirming disconnection",
            "All trips are included through their stopping point. The two panels use different closure rules.")
    scal = summary["exp_b"]["terrains"]
    sizes = summary["exp_b"]["sizes"]
    x0, y0, w, h = 88, 126, 380, 244
    points = [v / 1000 for cells in scal.values() for cell in cells.values()
              for v in (cell["total_cap_us"], cell["total_dstar_us"]) if v and v > 0]
    svg.text(x0, 94, "A + B    /    Stress trips across sizes", 14, weight="bold")
    svg.text(x0, 113, "Mean planner time with setup and any failed replan", 12, color=MUTED)
    if points:
        low = math.floor(math.log10(min(points)))
        high = max(low + 1, math.ceil(math.log10(max(points))))
        areas = [_area(s) for s in sizes]
        xt = [(math.log10(a), s.replace("x", "×")) for a, s in zip(areas, sizes)]
        sx, sy = panel_axes(svg, x0, y0, w, h, math.log10(min(areas)) - .15,
                            math.log10(max(areas)) + .15, 10**low, 10**high, xt,
                            [10**e for e in range(low, high + 1)],
                            "Map size (log area)", "Mean trip time (ms, log)", ylog=True)
        for i, terrain in enumerate(("warehouse", "rooms", "corridors")):
            col = ALT[i]
            for key, dash in (("total_cap_us", None), ("total_dstar_us", "6 4")):
                curve = []
                for a, size in zip(areas, sizes):
                    value = scal[terrain].get(size, {}).get(key)
                    if value and value > 0:
                        curve.append((sx(math.log10(a)), sy(value / 1000)))
                if len(curve) > 1:
                    svg.polyline(curve, col, 2.2, dash)
                for p in curve:
                    svg.circle(*p, 3.2, "white" if dash else col, col)
            svg.rect(x0 + 124 * i, 427, 13, 10, col)
            svg.text(x0 + 124 * i + 19, 436, TERRAIN_LABEL[terrain], 12)
        legend(svg, x0 + 67, 461, [("cap0p", TEXT, None), ("D* Lite", TEXT, "6 4")])
    else:
        svg.text(x0 + w / 2, y0 + h / 2, "No positive timings", 12, "middle")

    # The final failed invocation can only be isolated in A's direct runs.
    size = _largest_a(summary)
    cells = summary["exp_a"]["terrains"]
    svg.line(508, 82, 508, 467, GRID)
    svg.text(536, 94, f"A    /    Direct trips at {size.replace('x', '×')}", 14, weight="bold")
    svg.text(536, 113, "Time ratios without and with the final failed replan", 12, color=MUTED)
    for x, label in [(583, "Terrain"), (681, "Blocked"), (786, "Without"), (900, "With")]:
        svg.text(x, 145, label, 12, "middle", "bold")
    for i, terrain in enumerate(TERRAIN_LABEL):
        cell = cells[terrain][size]
        y = 154 + 53 * i
        svg.rect(536, y, 420, 50, PANEL)
        svg.text(583, y + 30, TERRAIN_LABEL[terrain], 13, "middle")
        svg.text(681, y + 30, f"{cell['direct_disconnected_n']}/{cell['maps']}", 13, "middle")
        for x, key in [(786, "direct_excl_stats"), (900, "direct_incl_stats")]:
            stats = cell[key]
            ratio = _ratio(stats["mean_a"], stats["mean_b"]) if stats["n"] else None
            svg.rect(x - 54, y, 108, 50, _heat_color(ratio), GRID)
            svg.text(x, y + 30, _ratio_text(ratio), 14, "middle", "bold")
    svg.text(536, 397, "Mean D* Lite time ÷ mean cap0p time", 13, weight="bold")
    svg.text(536, 420, "Below 1× favors D* Lite. Above 1× favors cap0p.", 12, color=MUTED)
    svg.text(536, 443, "Blocked counts trips that lost all routes to the goal.", 12, color=MUTED)
    svg.save(out)


# --------------------------------------------------------------------------- Fig 3
def fig3(summary: dict, out: Path) -> None:
    exp = summary["exp_c"]
    regimes = list(exp["regimes"])
    svg = Svg(984, 200 + 62 * len(regimes))
    _header(svg, f"Obstacle patterns and motion rules   ·   {exp['size'].replace('x', '×')}",
            "Experiment C    /    All stress trips, including those that lost their route    ·    Bars and blocks can be clipped by walls or edges.")
    svg.text(32, 94, RATIO_KEY, 13, weight="bold")
    svg.text(32, 127, "Motion and pattern", 12, weight="bold")
    terrains = ("warehouse", "rooms", "corridors")
    for i, label in enumerate([TERRAIN_LABEL[t] for t in terrains] + ["All layouts"]):
        svg.text(300 + i * 164, 127, label, 13, "middle", "bold")
    svg.text(920, 127, "Mean k", 12, "middle", "bold")
    for i, regime in enumerate(regimes):
        y = 136 + 62 * i
        svg.rect(30, y, 934, 58, PANEL)
        svg.text(42, y + 34, REGIME_LABEL.get(regime, regime), 13, weight="bold")
        aggregate = exp["regimes"][regime]
        columns = [exp["by_terrain"][t][regime] for t in terrains] + [aggregate]
        for j, col in enumerate(columns):
            x = 300 + 164 * j
            stats = col["stats"]
            ratio = _ratio(stats["mean_a"], stats["mean_b"]) if col["trips"] else None
            svg.rect(x - 80, y, 160, 58, _heat_color(ratio), GRID)
            svg.text(x, y + 24, _ratio_text(ratio), 15, "middle", "bold")
            svg.text(x, y + 44, f"{col['full_n']}/{col['trips']} connected", 12, "middle")
        k = fmt(aggregate["mean_closures"]) if aggregate["trips"] else "—"
        svg.text(920, y + 34, k, 14, "middle")
    limit = summary["config"]["limit"]
    svg.text(32, svg.h - 28, f"Connected shows trips still reachable at k = {limit}. Mean k counts alerts processed per trip, including any failed attempt.",
             12, color=MUTED)
    svg.save(out)


# --------------------------------------------------------------------------- Fig 4
def fig4(summary: dict, out: Path) -> None:
    d = summary["exp_d"]
    tot = d["totals_ms"]
    keys = [("always_cap0p", "Always cap0p", CAP), ("always_dstar", "Always D* Lite", DST),
            ("default_rule", "Stage 10 rule", "#B0740B"), ("learned_auto", "Learned selector", "#008462"),
            ("oracle", "Hindsight oracle", "#64748B")]
    svg = Svg(975, 447)
    _header(svg, "How much time does planner selection save?",
            f"Experiment D    /    {d['test_tasks']} held-out tasks    ·    A map can contribute multiple tasks. Totals are descriptive and task-weighted.")
    if not d["test_tasks"]:
        svg.text(487, 240, "No held-out tasks to compare", 15, "middle")
        svg.save(out)
        return
    svg.text(32, 103, "Cumulative time (ms)", 14, weight="bold")
    xmax = max(max(tot.values()), .01)
    for i, (key, label, col) in enumerate(keys):
        y = 124 + 50 * i
        svg.text(150, y + 18, label, 13, "end")
        svg.rect(165, y, 332, 26, PANEL)
        svg.rect(165, y, 332 * tot[key] / xmax, 26, col)
        svg.text(592, y + 18, f"{tot[key]:,.2f}", 13, "end", "bold")
    svg.rect(618, 88, 325, 282, PANEL)
    svg.text(638, 115, "Learned selector minus always cap0p", 14, weight="bold")
    delta = tot["learned_auto"] - tot["always_cap0p"]
    change = f"   ({delta / tot['always_cap0p']:+.1%})" if tot["always_cap0p"] else ""
    svg.text(638, 151, f"{delta:+,.2f} ms{change}", 21, weight="bold")
    svg.text(638, 174, "Positive means higher total cost after selection.", 12, color=MUTED)
    svg.line(638, 191, 922, 191, GRID)
    picks = d["learned_picks"]
    items = [("Learned accuracy", f"{d['learned_accuracy_pct']}%"),
             ("Stage 10 accuracy", f"{d['default_accuracy_pct']}%"),
             ("Chose cap0p", picks["cap0p"]), ("Chose D* Lite", picks["dstar"]),
             ("Median overhead per task", f"{d['median_selector_overhead_us']} µs")]
    for i, (label, value) in enumerate(items):
        svg.text(638, 218 + 30 * i, label, 13, color=MUTED)
        svg.text(921, 218 + 30 * i, value, 13, "end", "bold")
    svg.text(32, 397, "Both selectors include measured selection overhead. The oracle chooses the faster planner after seeing both times.", 12, color=MUTED)
    svg.text(32, 420, "Accuracy compares choices with the faster planner before selection overhead. Ties favor cap0p.", 12, color=MUTED)
    svg.save(out)


# --------------------------------------------------------------------------- Overview
def overview(summary: dict, out: Path) -> None:
    """Mean time ratios on all stress trips and the fixed, still-connected subset."""
    sizes = summary["exp_b"]["sizes"]
    a, b = summary["exp_a"]["terrains"], summary["exp_b"]["terrains"]
    limit = summary["config"]["limit"]
    cw, ch, x0, y0 = 160, 70, 138, 122
    svg = Svg(max(960, x0 + cw * len(sizes) + 30), y0 + ch * len(TERRAIN_LABEL) + 104)
    _header(svg, f"Planning time by map layout   ·   Up to {limit} closures", RATIO_KEY)
    svg.text(32, 82, "Bold values include all stress trips, even when the route is lost. The second line uses only trips still connected at the limit.", 13, color=MUTED)
    for j, size in enumerate(sizes):
        svg.text(x0 + j * cw + cw / 2, y0 - 10, size.replace("x", "×"), 13, "middle", "bold")
    for i, terrain in enumerate(TERRAIN_LABEL):
        y = y0 + i * ch
        svg.text(32, y + ch / 2 + 4, TERRAIN_LABEL[terrain], 13, weight="bold")
        for j, size in enumerate(sizes):
            x = x0 + j * cw
            if size in a.get(terrain, {}):
                cell = a[terrain][size]
                stats = cell["stress_all_stats"]
                n, full = cell["stress_full_n"], cell["stress_full_stats"]
                subset = _ratio(full["mean_a"], full["mean_b"]) if n and full else None
            elif size in b.get(terrain, {}):
                cell = b[terrain][size]
                stats = cell["stats"]
                n = cell["full_n"]
                subset = _ratio(cell["full_cap_us"], cell["full_dstar_us"]) if n else None
            else:
                svg.rect(x + 2, y + 2, cw - 4, ch - 4, PANEL)
                svg.text(x + cw / 2, y + ch / 2 + 4, "Not tested", 12, "middle", color=MUTED)
                continue
            ratio = _ratio(stats["mean_a"], stats["mean_b"]) if stats["n"] else None
            svg.rect(x + 2, y + 2, cw - 4, ch - 4, _heat_color(ratio), GRID)
            svg.text(x + cw / 2, y + 29, _ratio_text(ratio), 18, "middle", "bold")
            svg.text(x + cw / 2, y + 52, f"{_ratio_text(subset)}   ·   {n}/{cell['maps']}", 13, "middle")
    ly = y0 + ch * len(TERRAIN_LABEL) + 23
    for x, ratio, label in [(32, .125, "D* Lite lower"), (210, 8, "cap0p lower")]:
        svg.rect(x, ly, 22, 13, _heat_color(ratio))
        svg.text(x + 30, ly + 11, label, 13)
    svg.text(384, ly + 11, "Shading follows the all-trip ratio. A dash means no ratio is available.", 13, color=MUTED)
    svg.text(32, ly + 43, f"Counts show connected trips / total at k = {limit}. Times include setup and all replanning calls on this CPU.", 13, color=MUTED)
    svg.save(out)


def render_all(study: Path, out: Path) -> list[Path]:
    summary = json.loads((study / "study_summary.json").read_text(encoding="utf-8"))
    out.mkdir(parents=True, exist_ok=True)
    jobs = [
        ("fig1_terrain_crossovers.svg", fig1),
        ("fig2_scale_and_disconnect.svg", fig2),
        ("fig3_octile_and_clusters.svg", fig3),
        ("fig4_auto_selector.svg", fig4),
        ("overview_benchmark.svg", overview),
    ]
    paths = []
    for name, fn in jobs:
        p = out / name
        fn(summary, p)
        paths.append(p)
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("study", type=Path, help="Folder containing study_summary.json")
    parser.add_argument("output", type=Path, help="Folder for SVG figures")
    a = parser.parse_args()
    for p in render_all(a.study, a.output):
        print("wrote", p)


if __name__ == "__main__":
    main()
