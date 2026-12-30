"""Fix the trips of the formal experiment before anything is timed.

    python make_trips.py DATA OUTPUT [--per-kind 40] [--jobs 2] [--cache FOLDER]

The choice of maps and of start/goal pairs depends only on the seed. Pairs that were used while the planners were being
developed are left out: the last row of every scenario file and, for the rooms, also the 40th row from the end."""
from __future__ import annotations

import argparse
import copy
import gzip
import json
from multiprocessing import Pool
import pathlib
import random
import sys

from maps import KINDS, Maps
from planners import PLANNERS, RIVALS, Board
from trips import make_trip

SEED = "Route Lab stage 12, answer first, formal"
SHORTEST = 100                                                 # official length that a pair must have at least
SETTINGS = ("base", "block", "diagonal", "reopen")
RHYTHMS = ("near", "spread")


def scene(kind, name):
    return name.rsplit("_", 1)[0] if kind == "streets" else name.removesuffix(".map")


def choose(maps, kind, count):
    """`count` start/goal pairs, spread as evenly over the maps as possible, from the longest quarter of the official pairs."""
    rng = random.Random(f"{SEED} {kind}")
    names = [m for m in maps.names(kind) if not (kind == "mazes" and m[1].startswith("maze512-1-"))]   # width 1: every closure is final
    if kind == "streets":                                       # three sizes show the same scene, take one of them
        by_scene = {}
        for m in names:
            by_scene.setdefault(scene(kind, m[1]), []).append(m)
        pools = [[rng.choice(v) for v in by_scene.values()]]
    else:
        pools = [[m for m in names if m[0] == family] for family in KINDS[kind]]
    for p in pools:
        rng.shuffle(p)
    order = []
    while len(order) < 50 * count:                               # one map from every pool in turn, again and again
        for p in pools:
            p.append(p.pop(0))
            order.append(p[-1])
    out, used = [], {}
    for family, name in order:
        if len(out) == count:
            break
        walls, width, height = maps.load(family, name)
        rows = maps.pairs(family, name, width)
        skip = {len(rows) - 1} | ({len(rows) - 40} if kind == "rooms" else set()) | used.setdefault(name, set())
        longest = sorted(range(len(rows)), key=lambda k: rows[k][2])[-max(1, len(rows) // 4):]
        candidates = [k for k in longest if k not in skip and rows[k][2] >= SHORTEST]
        if not candidates:
            continue
        row = rng.choice(candidates)
        used[name].add(row)
        start, goal, _ = rows[row]
        board = Board(width, height, walls)
        probe = make_trip(PLANNERS["dstar_lite"], board, walls, start, goal, rhythm="spread")
        if probe and probe["events"]:                            # some place on the way can close without cutting the goal off
            out.append(dict(kind=kind, family=family, map=name, scene=scene(kind, name), row=row, start=start, goal=goal))
    return out


def choose_job(job):
    folder, kind, count = job
    return choose(Maps(folder), kind, count)


def copy_of(planner):
    """An independent copy of a planner without postponed work. Attributes that share a list still share it in the copy."""
    twin, made = copy.copy(planner), {}
    for name, value in vars(planner).items():
        if isinstance(value, (list, bytearray, set, dict)):
            if id(value) not in made:
                made[id(value)] = {k: list(v) for k, v in value.items()} if isinstance(value, dict) else type(value)(value)
            setattr(twin, name, made[id(value)])
    return twin


def build(job):
    """All trips of one pair. With a cache folder an interrupted run goes on where it stopped."""
    folder, pair, number, cache = job
    saved = pathlib.Path(cache) / f"{pair['kind']}-{number:03d}.json" if cache else None
    if saved and saved.exists():
        old = json.loads(saved.read_text())
        if old["pair"] == pair:
            return old["trips"]
    walls, width, height = Maps(folder).load(pair["family"], pair["map"])
    out, boards, ready = [], {d: Board(width, height, walls, d) for d in (False, True)}, {}
    for diagonal, board in boards.items():                      # the first plan is the same for every trip, so make it once
        for home in RIVALS:
            p = ready[home, diagonal] = PLANNERS[home](board, board.pad(pair["start"]), board.pad(pair["goal"]))
            p.first()
            p.finish()
    for setting in SETTINGS:
        board = boards[setting == "diagonal"]
        shape = ("bar", "square")[number % 2] if setting == "block" else "cell"
        for rhythm in RHYTHMS:
            for home in RIVALS:
                t = make_trip(copy_of(ready[home, board.diagonal]), board, walls, pair["start"], pair["goal"], rhythm=rhythm,
                              shape=shape, reopen=3 if setting == "reopen" else 0)
                if t and any(e[2] for e in t["events"]):
                    out.append(dict(pair, id=f"{pair['kind']}-{number:03d}-{setting}-{rhythm}-{home}", setting=setting, rhythm=rhythm,
                                    shape=shape, diagonal=board.diagonal, home=home, **t))
    if saved:
        part = saved.with_suffix(".part")
        part.write_text(json.dumps(dict(pair=pair, trips=out), separators=(",", ":")))
        part.replace(saved)
    return out


def main():
    a = argparse.ArgumentParser()
    a.add_argument("data")
    a.add_argument("output")
    a.add_argument("--per-kind", type=int, default=40)
    a.add_argument("--jobs", type=int, default=2)
    a.add_argument("--cache", default="")
    a.add_argument("--rounds", type=int, default=3)
    a.add_argument("--seconds-per-cell", type=float, default=0.1)
    a.add_argument("--judged", default=",".join(SETTINGS))
    a.add_argument("--main", default="answer_first")
    a.add_argument("--also", default="no_repair")
    a.add_argument("--measure", default="longest", choices=("longest", "longest_decided"))
    a = a.parse_args()
    trips = []
    if a.cache:
        pathlib.Path(a.cache).mkdir(parents=True, exist_ok=True)
    with Pool(a.jobs) as pool:
        chosen = pool.map(choose_job, [(a.data, kind, a.per_kind) for kind in KINDS], chunksize=1)
        pairs = [(a.data, p[n], n, a.cache) for n in range(a.per_kind) for p in chosen if n < len(p)]
        print(len(pairs), "pairs", flush=True)
        for n, found in enumerate(pool.imap(build, pairs), 1):
            trips += found
            print(n, len(pairs), len(trips), file=sys.stderr, flush=True)
    plan = dict(seed=SEED, rounds=a.rounds, seconds_per_cell=a.seconds_per_cell, judged_settings=a.judged.split(","),
                main=a.main, also=a.also, measure=a.measure, trips=trips)
    with open(a.output, "wb") as f:                              # no time stamp inside, so the same plan gives the same file
        f.write(gzip.compress(json.dumps(plan, separators=(",", ":")).encode(), 9, mtime=0))
    print(len(trips), "trips", sum(len(t["events"]) for t in trips), "events")


if __name__ == "__main__":
    main()
