"""Build a self-contained bilingual report from a Route Lab repeated-closure run."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import sys


def _count(value, maximum=None):
    if type(value) is not int or value < 0 or (maximum is not None and value > maximum):
        raise ValueError("Invalid count in the experiment records")
    return value


def _us(value):
    if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
        raise ValueError("Timing values must be finite, nonnegative numbers")
    return value


def _data(summary, timing):
    """Whitelist fields and check that each timing series has the advertised cohort."""
    limit, rounds = _count(summary["limit"]), _count(timing["rounds"])
    if limit < 1 or rounds < 1:
        raise ValueError("The report needs at least one closure and one timing round")
    if timing.get("events_sha256") != summary.get("events_sha256"):
        raise ValueError("Timing data and event data do not match")
    cohorts, clocks = summary["groups"], timing["groups"]
    if "all" not in cohorts or cohorts.keys() != clocks.keys():
        raise ValueError("Cohort names differ between summary and timings")
    groups = []
    for size in ["all", *(name for name in cohorts if name != "all")]:
        if size != "all" and not re.fullmatch(r"[1-9][0-9]*x[1-9][0-9]*", size):
            raise ValueError("Invalid map dimensions")
        sample, times = cohorts[size], clocks[size]
        maps = _count(sample["maps"])
        fixed = _count(sample["fixed"], maps)
        stopped = _count(sample["stopped"], maps)
        dead = _count(sample["direct_stopped"], maps)
        if fixed + stopped != maps or fixed != times["n"]:
            raise ValueError(f"Cohort size mismatch for {size}")
        a = [_us(x) for x in times["cap0p"]]
        b = [_us(x) for x in times["dstar"]]
        wins = [_count(x, rounds) for x in times["wins"]]
        map_wins = [_count(x, fixed) for x in times["map_wins"]]
        expected = limit + 1 if fixed else 0
        if any(len(values) != expected for values in (a, b, wins, map_wins)):
            raise ValueError(f"Incomplete cumulative series for {size}")
        if any(x > y for v in (a, b) for x, y in zip(v, v[1:])):
            raise ValueError(f"Cumulative time decreased for {size}")
        for key in ("first", "sustained"):
            pos = times.get(key)
            if pos is not None and (not fixed or _count(pos, limit) < 1):
                raise ValueError(f"Invalid crossover for {size}")
        groups.append(dict(size=size, maps=maps, fixed=fixed, stopped=stopped, dead=dead,
                           extra=_count(sample["extra"]), a=a, b=b, wins=wins, mapWins=map_wins,
                           beforeA=_us(times["before_cap_us"]), beforeB=_us(times["before_dstar_us"]),
                           first=times.get("first"), stable=times.get("sustained"),
                           directA=_us(times["direct_cap_us"]), directB=_us(times["direct_dstar_us"])))
    return dict(limit=limit, rounds=rounds, groups=groups)


def render(summary, timing):
    """Return a portable HTML string with no network requests or library dependencies."""
    model = _data(summary, timing)
    raw = json.dumps(model, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    template = Path(__file__).with_name("trip_template.html").read_text(encoding="utf-8")
    return template.replace("__JSON__", raw)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Folder with summary.json and timing.json")
    parser.add_argument("output", type=Path, help="New report file, e.g. trips.html")
    args = parser.parse_args(argv)
    try:
        html = render(json.loads((args.folder/"summary.json").read_bytes()),
                      json.loads((args.folder/"timing.json").read_bytes()))
        with args.output.open("x", encoding="utf-8", newline="\n") as f:
            f.write(html)
    except FileExistsError:
        print("Output already exists. Choose another filename.", file=sys.stderr)
        return 2
    except (OSError, KeyError, ValueError, TypeError, AttributeError, OverflowError) as exc:
        print(f"Cannot render the experiment. {exc}", file=sys.stderr)
        return 2
    print(f"Saved {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
