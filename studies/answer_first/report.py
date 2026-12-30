"""Turn recorded times into the tables of this study.

    python report.py            write results/*.md again from results/*.csv
    python report.py --check    only compare them, nothing is written

The rules were fixed before the runs: which wait counts, the median over the rounds, the mean over the trips, and the
95 % interval from drawing whole maps with replacement. Tables under "Added after the run" are descriptions, no tests.

The CSV files hold one row per trip and planner. All times are whole nanoseconds, so nothing is lost by rounding:

    first       until the first route is decided
    longest     the longest wait of the trip, from hearing of a closure until the new route and its next step are decided
    written     the same, until the whole route is written out as a list of cells
    reopening   the longest answer to an event in which cells only reopen. The robot can walk on, so this is no wait
    answers     all answers of the trip together
    postponed   all postponed work of the trip together, done while the robot moves
    piece       the longest piece of postponed work between two events
    cells       the largest number of cells expanded for one answer to a closure"""
from __future__ import annotations

from array import array
from collections import defaultdict
import csv
from itertools import chain
import pathlib
import random
from statistics import fmean, median
import sys

HERE = pathlib.Path(__file__).resolve().parent
HALF, SAMPLES, MS = 0.5, 10_000, 1e6
OURS, WITHOUT = "answer_first", "no_repair"
KINDS = {"rooms": "Rooms", "mazes": "Mazes", "games": "Games", "streets": "Streets"}
NAMES = {"answer_first": "answer-first", "no_repair": "answer-first, never repaired",
         "mpgaa_back": "MPGAA*-back", "mpgaa_back_near": "MPGAA*-back, FIFO", "mpgaa": "MPGAA*",
         "dstar_extra_lite": "D* Extra Lite", "dstar_lite": "D* Lite",
         "impgaa_back": "iMPGAA*-B", "impgaa_back_near": "iMPGAA*-B, FIFO", "impgaa": "iMPGAA*"}
ORIGINAL = {"impgaa_back": "mpgaa_back", "impgaa_back_near": "mpgaa_back_near", "impgaa": "mpgaa"}
SETTINGS = {"base": "one cell", "block": "small block", "diagonal": "diagonal moves", "reopen": "cells reopen"}
RHYTHMS = {"near": "after every step", "spread": "spread along the way"}
CHANGES = {"swap1": "1 closes, 1 opens", "swap10": "10 close, 10 open", "swap100": "100 close, 100 open",
           "swap_share": "0.5 % close, as many open", "close_share": "0.5 % close, none open"}
TIMES = ("first", "longest", "written", "reopening", "answers", "postponed", "piece")
ABOUT = {"formal": ("setting", "rhythm", "home"), "many_closures": ("limit", "rhythm"),
         "improved_rivals": ("part", "home", "rhythm", "condition")}


# ---- from the records to one row per trip and planner ------------------------------------------------------------------


def collect(records):
    """For every trip and planner the runs as (first plan, flat array with four numbers for each event), and their number."""
    seen, count = defaultdict(lambda: defaultdict(list)), 0
    for r in records:
        count += 1
        for planner, (first, rows) in r["times"].items():
            seen[r["trip"]][planner].append((first, array("q", chain.from_iterable(rows))))
    return seen, count


def summarize(experiment, trips, seen):
    """Every event counts with its median over the rounds."""
    for t in trips:
        events = range(len(t["events"]))
        shut = [k for k in events if t["events"][k][2]]                          # a wait starts when something closes
        free = [k for k in events if t["events"][k][3] and not t["events"][k][2]]
        for planner, runs in seen.get(t["id"], {}).items():
            decided, written, worked = ([int(median(value(rows, 4 * k) for _, rows in runs)) for k in events] for value in (
                lambda rows, i: rows[i], lambda rows, i: rows[i] + rows[i + 1], lambda rows, i: rows[i + 2]))
            yield dict(trip=t["id"], kind=t["kind"], map=t["map"], **{k: t.get(k, "") for k in ABOUT[experiment]}, planner=planner,
                       rounds=len(runs), closures=len(shut), first=int(median(f for f, _ in runs)),
                       longest=max(decided[k] for k in shut), written=max(written[k] for k in shut),
                       reopening=max((decided[k] for k in free), default=""), answers=sum(decided), postponed=sum(worked),
                       piece=max(worked), cells=max(runs[0][1][4 * k + 3] for k in shut))


def write_rows(path, rows):
    rows = list(rows)
    with open(path, "w", newline="", encoding="ascii") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def read_rows(path):
    """One dictionary per trip, with the rows of its planners under "planners"."""
    trips = {}
    with open(path, newline="", encoding="ascii") as f:
        for row in csv.DictReader(f):
            planner = {k: int(row.pop(k) or 0) for k in (*TIMES, "cells")}
            trip = trips.setdefault(row["trip"], dict(row, scene=scene(row["kind"], row["map"]), planners={}))
            trip["planners"][row["planner"]] = planner
    return list(trips.values())


def scene(kind, name):
    """Street maps show the same scene in three sizes. What is drawn with replacement are scenes."""
    return name.rsplit("_", 1)[0] if kind == "streets" else name.removesuffix(".map")


# ---- ratios and intervals ----------------------------------------------------------------------------------------------


def groups_of(rows, top, bottom, value):
    groups = defaultdict(lambda: [0, 0])
    for r in rows:
        g = groups[r["scene"]]
        g[0] += r["planners"][top][value]
        g[1] += r["planners"][bottom][value]
    return [a for a, _ in groups.values()], [b for _, b in groups.values()]


def draw(tops, bottoms, rng):
    """SAMPLES ratios, each from as many scenes as there are, drawn with replacement."""
    n, a, b = range(len(tops)), tops.__getitem__, bottoms.__getitem__
    for _ in range(SAMPLES):
        pick = rng.choices(n, k=len(n))
        yield sum(map(a, pick)) / sum(map(b, pick))


def ends(draws):
    draws = sorted(draws)
    return draws[int(0.025 * SAMPLES)], draws[int(0.975 * SAMPLES) - 1]


def ratio(rows, top, bottom, value="longest", seed=20261223):
    """Mean of one planner divided by the mean of the other, with its 95 % interval."""
    tops, bottoms = groups_of(rows, top, bottom, value)
    return (sum(tops) / sum(bottoms), *ends(draw(tops, bottoms, random.Random(seed))))


def mean(rows, planner, value="longest"):
    return fmean(r["planners"][planner][value] for r in rows) / MS


def split(rows, keys):
    """The rows for every combination of the keys, in the order of the names above."""
    order, found = [*SETTINGS, *RHYTHMS, *KINDS, *NAMES], defaultdict(list)
    for r in rows:
        found[tuple(r[k] for k in keys)].append(r)
    return sorted(found.items(), key=lambda item: [order.index(k) for k in item[0]])


def compare(rows, keys, value="longest"):
    """Answer-first against the home planner of every trip, separately for each combination of the keys."""
    out = []
    for key, g in split(rows, (*keys, "home")):
        slower = [r for r in g if r["planners"][OURS][value] > r["planners"][key[-1]][value]]
        out.append(dict(key=key, home=key[-1], kind=g[0]["kind"], trips=len(g), theirs=mean(g, key[-1], value), ours=mean(g, OURS, value),
                        ratio=ratio(g, OURS, key[-1], value), slower=len(slower) / len(g)))
    return out


def hardest(table, by):
    """For every group the comparison whose interval ends highest."""
    best = {}
    for r in table:
        if by(r) not in best or r["ratio"][2] > best[by(r)]["ratio"][2]:
            best[by(r)] = r
    return best


# ---- Markdown ----------------------------------------------------------------------------------------------------------


def number(x):
    return f"{x:,.0f}" if x >= 100 else f"{x:.1f}" if x >= 10 else f"{x:.2f}" if x >= 0.995 else f"{x:.3f}"


def interval(r):
    return "{:.3f} ({:.3f} to {:.3f})".format(*r) if r[0] < 10 else "{:.1f} ({:.1f} to {:.1f})".format(*r)


def word(key):
    for names in (KINDS, SETTINGS, RHYTHMS, NAMES):
        if key in names:
            return names[key].replace("*", "\\*")
    raise KeyError(key)


def table(heads, rows, left=1):
    """`left` columns of words, then numbers."""
    return ["| " + " | ".join(heads) + " |", "|" + "---|" * left + "---:|" * (len(heads) - left),
            *("| " + " | ".join(r) + " |" for r in rows), ""]


def comparisons(found, heads):
    return table([*heads, "Rival", "Trips", "Rival, ms", "Answer-first, ms", "Ratio (95 % interval)", "Trips where slower"],
                 [[*map(word, r["key"]), str(r["trips"]), number(r["theirs"]), number(r["ours"]), interval(r["ratio"]), f"{r['slower']:.1%}"]
                  for r in found], len(heads) + 1)


def formal(rows):
    """Tables of the formal experiment."""
    main, single = compare(rows, ["kind"]), compare(rows, ["setting", "kind"])
    paced, fine = compare(rows, ["rhythm", "kind"]), compare(rows, ["setting", "rhythm", "kind"])
    top = hardest(main, lambda r: r["kind"])
    half = sum(r["ratio"][2] < HALF for r in main)
    out = ["# Formal experiment", "",
           f"Below one half with the whole interval in {half} of {len(main)} comparisons of map type and rival.", "",
           "The wait lasts from hearing of a closure until the new route and its next step are decided. A trip counts with its longest "
           "wait. Milliseconds are means over the trips. Every rival is compared on its own trips: the robot follows the rival's route, "
           "and the closures fall on it.", "",
           "## Hardest rival on each map type", "",
           *table(["Map type", "Rival", "Rival, ms", "Answer-first, ms", "Ratio (95 % interval)"],
                  [[word(k), word(r["home"]), number(r["theirs"]), number(r["ours"]), interval(r["ratio"])] for k, r in top.items()], 2),
           "## Hardest comparison in each setting", "",
           *table(["Setting", "Map type", "Rival", "Ratio (95 % interval)"],
                  [[word(k), word(r["kind"]), word(r["home"]), interval(r["ratio"])]
                   for k, r in hardest(single, lambda r: r["key"][0]).items()], 3),
           "## All rivals", "", *comparisons(main, ["Map type"]),
           "## By setting", "", *comparisons(single, ["Setting", "Map type"]),
           "## By rhythm of the closures", "", *comparisons(paced, ["Closures", "Map type"]),
           "## Until the whole route is written out", "", *comparisons(compare(rows, ["kind"], "written"), ["Map type"]),
           "## First route, postponed work, and the version that never repairs", ""]
    lines = []
    for (setting, kind), g in split(rows, ("setting", "kind")):
        homes = {h: fmean(r["planners"][h]["first"] for r in g if r["home"] == h) / MS for h in sorted({r["home"] for r in g})}
        best = min(homes, key=homes.get)
        lines.append([word(setting), word(kind), number(mean(g, OURS, "first")), f"{number(homes[best])} ({word(best)})",
                      number(mean(g, OURS, "piece")), number(mean(g, OURS)), number(mean(g, WITHOUT))])
    out += table(["Setting", "Map type", "First route: answer-first, ms", "First route: fastest rival, ms", "Longest piece of postponed work, ms",
                  "Longest wait, ms", "Longest wait, never repaired, ms"], lines, 2)
    out += ["## Events in which cells only reopen", "", "The robot can walk on meanwhile, so these answers do not count as waits.", "",
            *comparisons(compare([r for r in rows if r["setting"] == "reopen" and r["planners"][OURS]["reopening"]], ["kind"], "reopening"),
                         ["Map type"]),
            "## Added after the run", "", "The formal criterion does not use these numbers.", "",
            "**Both settings and rhythms at once.** Of the " + f"{len(fine)} comparisons of setting, rhythm, map type and rival, these do not "
            "stay below one half with the whole interval:", "",
            *(f"- {', '.join(map(word, r['key']))}: {interval(r['ratio'])}" for r in fine if r["ratio"][2] >= HALF), "",
            "**All computation of a trip.** First route, all answers and all postponed work, means in ms:", ""]
    lines = []
    for (kind, home), g in split(rows, ("kind", "home")):
        theirs, ours = ({v: mean(g, p, v) for v in ("first", "answers", "postponed")} for p in (home, OURS))
        lines.append([word(kind), word(home), *(number(theirs[v]) for v in theirs), *(number(ours[v]) for v in ours),
                      f"{sum(ours.values()) / sum(theirs.values()):.2f}"])
    out += table(["Map type", "Rival", "Rival: first", "answers", "postponed", "Answer-first: first", "answers", "postponed", "Ratio of the sums"], lines, 2)
    ours, theirs = [r["planners"][OURS]["longest"] for r in rows], [r["planners"][r["home"]]["longest"] for r in rows]
    more = [a - b for a, b in zip(ours, theirs) if a > b]
    out += [f"**Slower trips.** Answer-first waited longer than the rival in {len(more):,} of {len(rows):,} trips ({len(more) / len(rows):.1%}), "
            f"at most {max(more) / MS:.1f} ms longer.", "",
            f"**Repair.** Mean longest wait {number(mean(rows, OURS))} ms with repair and {number(mean(rows, WITHOUT))} ms without.", "",
            "**Long waits.** Share of the trips with a wait above 10 ms:", "",
            *table(["Map type", "Rivals", "Answer-first"],
                   [[word(kind), *(f"{fmean(r['planners'][p or r['home']]['longest'] > 10 * MS for r in g):.1%}" for p in ("", OURS))]
                    for (kind,), g in split(rows, ("kind",))])]
    return out


def many_closures(rows):
    """Does repairing the table shorten the longest wait when many cells close during a trip?"""
    def whole(g):
        """The ratio for every map type and the plain mean over the types."""
        rng, each, draws = random.Random(20261223), {}, []
        for (kind,), some in split(g, ("kind",)):
            tops, bottoms = groups_of(some, OURS, WITHOUT, "longest")
            draws.append(list(draw(tops, bottoms, rng)))
            each[kind] = (sum(tops) / sum(bottoms), *ends(draws[-1]))
        return each, (fmean(r[0] for r in each.values()), *ends(fmean(d) for d in zip(*draws)))

    out = ["# Many closures in one trip", "", "The longest wait of answer-first divided by the longest wait of the same planner without repair. "
           "Below one means that repairing the distance table helps. The mean over the four map types decides.", ""]
    for limit in ("64", "200"):
        part = [r for r in rows if r["limit"] == limit]
        each, all_types = whole(part)
        out += [f"## Up to {limit} closures", "",
                *table(["Map type", "Trips", "Closures per trip", "With repair, ms", "Without, ms", "Ratio (95 % interval)"],
                       [[word(k), str(len(g)), f"{fmean(int(r['closures']) for r in g):.0f}", number(mean(g, OURS)), number(mean(g, WITHOUT)),
                         interval(each[k])] for (k,), g in split(part, ("kind",))]
                       + [["**Mean of the four ratios**", str(len(part)), "", number(mean(part, OURS)), number(mean(part, WITHOUT)),
                           f"**{interval(all_types)}**"]]),
                *table(["Closures", *KINDS.values(), "Mean of the four ratios"],
                       [[word(rhythm), *map(interval, one.values()), interval(four)] for (rhythm,), g in split(part, ("rhythm",))
                        for one, four in [whole(g)]])]
    return out


def improved_rivals(rows):
    """The improved MPGAA* variants, and many cells that change at once."""
    out = ["# Improved rivals, and many cells that change at once", "", "## Improved MPGAA\\*", "",
           "Closed cells reopen later, as in the formal experiment. Every improved rival is compared on its own trips. Its original version "
           "ran on the same trips for comparison.", ""]
    lines = []
    for (kind, home), g in split([r for r in rows if r["part"] == "rival"], ("kind", "home")):
        lines.append([word(kind), word(home), str(len(g)), number(mean(g, home)), number(mean(g, ORIGINAL[home])), number(mean(g, OURS)),
                      interval(ratio(g, OURS, home, seed=20261224))])
    out += table(["Map type", "Rival", "Trips", "Rival, ms", "Its original version, ms", "Answer-first, ms", "Ratio (95 % interval)"], lines, 2)
    out += ["## Many cells change at once, walls open", "", "Before the start 5 % of the free cells get an extra obstacle. Then cells anywhere on "
            "the map change after every 50 steps, and the robot hears of all changes at once. The last column compares with the rival that is "
            "fastest on average in that row. Above one means that answer-first is slower.", ""]
    rivals, lines = (*ORIGINAL, "dstar_lite"), []
    for change, words in CHANGES.items():
        for (kind,), g in split([r for r in rows if r["condition"] == change], ("kind",)):
            best = min(rivals, key=lambda p: mean(g, p))
            lines.append([words, word(kind), str(len(g)), *(number(mean(g, p)) for p in (*rivals, OURS)), interval(ratio(g, OURS, best, seed=20261224))])
    out += table(["Every change", "Map type", "Trips", *(word(p) + ", ms" for p in (*rivals, OURS)), "Ratio to the fastest rival (95 % interval)"], lines, 2)
    return out


TABLES = {"formal": formal, "many_closures": many_closures, "improved_rivals": improved_rivals}


def main():
    check, same = "--check" in sys.argv[1:], True
    for name, tables in TABLES.items():
        text = "\n".join(tables(read_rows(HERE / "results" / f"{name}.csv"))).rstrip() + "\n"
        path = HERE / "results" / f"{name}.md"
        if not check:
            path.write_text(text, encoding="ascii", newline="\n")
        good = path.read_text(encoding="ascii") == text
        same = same and good
        print(f"results/{name}.md {'agrees with' if good else 'DIFFERS FROM'} results/{name}.csv", flush=True)
    return 0 if same else 1


if __name__ == "__main__":
    raise SystemExit(main())
