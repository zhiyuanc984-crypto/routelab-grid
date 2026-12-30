"""Fix the trips with up to 64 and up to 200 closures before anything is timed.

    python make_many_closures_trips.py MAPS data/formal_trips.json.gz OUTPUT [--jobs 4]

The start/goal pairs are the 320 pairs of the formal experiment. The robot follows the routes of answer-first itself,
because this experiment only compares it with its own version that never repairs the table."""
from __future__ import annotations

import argparse
import gzip
import json
from multiprocessing import Pool
import pathlib

from maps import Maps
from planners import AnswerFirst, Board
from trips import make_trip

SEED = "Route Lab stage 12, repair and choice"                 # only a label here, these trips use no random numbers
CLOSURES, RHYTHMS = (64, 200), ("near", "spread")


def formal_pairs(path):
    plan = json.loads(gzip.decompress(pathlib.Path(path).read_bytes()))
    keys, found = ("kind", "family", "map", "scene", "row", "start", "goal"), {}
    for t in plan["trips"]:
        found.setdefault("-".join(t["id"].split("-")[:2]), {k: t[k] for k in keys})
    return found


def build(job):
    folder, name, pair = job
    walls, width, height = Maps(folder).load(pair["family"], pair["map"])
    board, out = Board(width, height, walls), []
    for limit in CLOSURES:
        for rhythm in RHYTHMS:
            t = make_trip(AnswerFirst, board, walls, pair["start"], pair["goal"], rhythm=rhythm, limit=limit)
            if t and t["events"]:
                out.append(dict(pair, id=f"{name}-{limit}-{rhythm}", limit=limit, rhythm=rhythm, **t))
    return out


def main():
    a = argparse.ArgumentParser()
    a.add_argument("maps")
    a.add_argument("formal")
    a.add_argument("output")
    a.add_argument("--jobs", type=int, default=4)
    a = a.parse_args()
    pairs = formal_pairs(a.formal)
    with Pool(a.jobs) as pool:
        trips = [t for found in pool.imap(build, [(a.maps, n, p) for n, p in sorted(pairs.items())]) for t in found]
    plan = dict(seed=SEED, seconds_per_cell=0.1, trips=trips, rounds=3)
    with open(a.output, "wb") as f:                              # no time stamp inside, so the same plan gives the same file
        f.write(gzip.compress(json.dumps(plan, separators=(",", ":")).encode(), 9, mtime=0))
    print(len(pairs), "pairs", len(trips), "trips")


if __name__ == "__main__":
    main()
