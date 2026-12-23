"""Build a bilingual offline report from the four CSV files, summary and matching SVGs."""
from __future__ import annotations

import argparse
import base64
import csv
import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

from routelab.study_metrics import summarize


def _report_data(study_dir: Path) -> dict:
    summary = json.loads((study_dir / "study_summary.json").read_bytes())
    metrics = summarize(study_dir, summary)
    # Keep per-map numbers for the large-grid filter. No hardware identifiers.
    with (study_dir / "exp_b_scaling.csv").open(encoding="utf-8", newline="") as stream:
        large = [
            dict(terrain=r["terrain"], size=r["size"], seed=int(r["seed"]),
                 stop=r["stop"], k=int(r["closures"]),
                 cap=float(r["cap_total_us"]), ds=float(r["dstar_total_us"]),
                 capInit=float(r["cap_init_us"]), dsInit=float(r["dstar_init_us"]))
            for r in csv.DictReader(stream)
        ]
    a, b, c, d = (summary[f"exp_{letter}"] for letter in "abcd")
    return dict(
        config=summary["config"], python=summary["python"], version=summary["version"],
        events=metrics["events"], selector=metrics["selector"], large=large,
        terrains=a["terrains"], scaling=b["terrains"], regimes=c["regimes"],
        extra=[a["extra_steps_total"], b["extra_steps_total"], c["dijkstra_extra_cost_total"]],
        decisions={k: d[k] for k in ("totals_ms", "learned_accuracy_pct", "learned_picks",
                                      "median_selector_overhead_us", "train_tasks")},
    )


def _matching_figures(study_dir: Path, figures_dir: Path) -> dict:
    # A saved chart from an earlier run may have a valid name yet show other results.
    render_all = runpy.run_path(str(Path(__file__).with_name("plot_figures.py")))["render_all"]
    figures = {}
    with TemporaryDirectory() as temp:
        for expected in render_all(study_dir, Path(temp)):
            saved = (figures_dir / expected.name).read_text(encoding="utf-8")
            if saved != expected.read_text(encoding="utf-8"):
                raise ValueError(f"Figure {expected.name} differs from this study. "
                                 "Run plot_figures.py on the same folder first.")
            figures[expected.name] = base64.b64encode(saved.encode("utf-8")).decode("ascii")
    return figures


def render_stage11_html(study_dir: Path, figures_dir: Path, output_html: Path) -> None:
    if output_html.suffix.lower() not in (".html", ".htm"):
        raise ValueError("The report output must be an HTML file")
    data = _report_data(study_dir)
    html = Path(__file__).with_name("stage11_template.html").read_text(encoding="utf-8")
    for name, encoded in _matching_figures(study_dir, figures_dir).items():
        token = "@@" + name + "@@"
        if html.count(token) != 1:
            raise ValueError(f"Missing or repeated figure slot for {name}")
        html = html.replace(token, "data:image/svg+xml;base64," + encoded)
    model = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    html = html.replace("@@DATA@@", model)
    output_html.parent.mkdir(parents=True, exist_ok=True)
    output_html.write_text(html, encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path, help="Study folder with CSV files and study_summary.json")
    parser.add_argument("figures", type=Path, help="Matching SVG folder from plot_figures.py")
    parser.add_argument("output", type=Path, help="Report HTML path")
    args = parser.parse_args()
    try:
        render_stage11_html(args.study, args.figures, args.output)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print("Wrote", args.output)


if __name__ == "__main__":
    main()
