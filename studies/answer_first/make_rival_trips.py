"""Fix the trips of both parts before anything is timed.

    python make_rival_trips.py MAPS data/formal_trips.json.gz OUTPUT [--jobs 4] [--pairs 40] [--many-pairs 20] [--reverse]

The start/goal pairs are pairs of the formal experiment. --reverse swaps start and goal, for trials that must not touch the
formal trips.

rival   A closed place reopens later, as in the formal experiment. Every improved rival has its own home trips.
many    Like the 2017 paper: 5 % of the free cells get an extra obstacle before the start, then cells anywhere on the map
        change after every 50 steps. The changes are random and aimed at nobody, so all planners share one trip."""
from __future__ import annotations

import argparse
from array import array
import base64
import gzip
import json
from multiprocessing import Pool
import random
import sys
import zlib

from improved import IMPROVED
from maps import KINDS, Maps
from planners import Board
from trips import LIMIT, Reference, make_trip

SEED = "Route Lab stage 12, stronger rival"
STEPS = 50
# name: (cells that close at a time, None for 0.5 % of the free cells; do as many closed cells open?)
CONDITIONS = {"swap1": (1, True), "swap10": (10, True), "swap100": (100, True), "swap_share": (None, True), "close_share": (None, False)}


def pack(cells):
    a = array("i", cells)
    if sys.byteorder == "big":
        a.byteswap()
    return base64.b85encode(zlib.compress(a.tobytes(), 9)).decode()


def rival(maps, pair, number):
    walls, width, height = maps.load(pair["family"], pair["map"])
    board, out = Board(width, height, walls), []
    for rhythm in ("near", "spread"):
        for home, planner in IMPROVED.items():
            t = make_trip(planner, board, walls, pair["start"], pair["goal"], rhythm=rhythm, reopen=3)
            if t and any(e[2] for e in t["events"]):
                out.append(dict(pair, part="rival", id=f"{pair['kind']}-{number:03d}-{rhythm}-{home}", home=home, rhythm=rhythm, **t))
    return out


def many(maps, pair, number):
    walls, width, height = maps.load(pair["family"], pair["map"])
    start, goal, out = pair["start"], pair["goal"], []
    free = [c for c, w in enumerate(walls) if not w and c not in (start, goal)]
    rng = random.Random(f"{SEED} {pair['kind']} {pair['map']} {pair['row']} extra")
    for _ in range(20):                                           # until the goal can be reached
        extra, before = sorted(rng.sample(free, len(free) // 20)), bytearray(walls)
        for c in extra:
            before[c] = 1
        ref = Reference(before, width, height, goal, False)
        if ref.length(start) is not None:
            break
    else:
        return []
    first, board = ref.length(start), Board(width, height, bytes(before))
    for name, (count, both) in CONDITIONS.items():
        rng = random.Random(f"{SEED} {pair['kind']} {pair['map']} {pair['row']} {name}")
        now, p, events = bytearray(before), IMPROVED["impgaa_back"](board, board.pad(start), board.pad(goal)), []
        p.first()
        route = [board.unpad(c) for c in p.route()]
        while len(route) > STEPS + 2 and len(events) < LIMIT:
            robot = route[STEPS]
            open_cells = [c for c, w in enumerate(now) if not w and c not in (robot, goal)]
            shut_cells = [c for c, w in enumerate(now) if w]
            n = count or max(1, len(open_cells) // 200)
            for _ in range(50):
                closed = sorted(rng.sample(open_cells, n))
                opened = sorted(rng.sample(shut_cells, min(n, len(shut_cells)))) if both else []
                ref.walls[:] = now
                for c in closed:
                    ref.walls[c] = 1
                for c in opened:
                    ref.walls[c] = 0
                ref.update()
                if ref.length(robot) is not None:
                    break
            else:
                break                                              # the trip ends here
            now[:] = ref.walls
            events.append([STEPS, robot, pack(closed), pack(opened), ref.length(robot)])
            p.finish()
            p.answer(board.pad(robot), [board.pad(c) for c in closed], [board.pad(c) for c in opened])
            route = [board.unpad(c) for c in p.route()]
        if events:
            out.append(dict(pair, part="many", id=f"{pair['kind']}-{number:03d}-{name}", condition=name, extra=pack(extra),
                            first=first, events=events))
    return out


def build(job):
    folder, pair, number, part = job
    return part(Maps(folder), pair, number)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("data")
    a.add_argument("formal")
    a.add_argument("output")
    a.add_argument("--jobs", type=int, default=4)
    a.add_argument("--pairs", type=int, default=40)
    a.add_argument("--many-pairs", type=int, default=20)
    a.add_argument("--reverse", action="store_true")
    a = a.parse_args()
    with open(a.formal, "rb") as f:
        formal, pairs = json.loads(gzip.decompress(f.read()))["trips"], {k: {} for k in KINDS}
    for t in formal:
        pairs[t["kind"]].setdefault(t["id"].split("-")[1], {k: t[k] for k in ("kind", "family", "map", "scene", "row", "start", "goal")})
    del formal
    jobs, spare = [], {}
    for kind, found in pairs.items():
        ordered = [dict(p, start=p["goal"], goal=p["start"]) if a.reverse else p for _, p in sorted(found.items())]
        jobs += [(a.data, p, n, rival) for n, p in enumerate(ordered[:a.pairs])]
        spare[kind] = [(a.data, p, n, many) for n, p in enumerate(ordered)]
    with Pool(a.jobs) as pool:
        trips = [t for found in pool.map(build, jobs, chunksize=1) for t in found]
        for kind, left in spare.items():                          # extra obstacles can cut a narrow maze in two. Then the next pair is used
            done = 0
            while done < a.many_pairs and left:
                batch, left = left[:a.many_pairs - done], left[a.many_pairs - done:]
                for found in pool.map(build, batch, chunksize=1):
                    trips += found
                    done += bool(found)
    plan = dict(seed=SEED, rounds=3, seconds_per_cell=0.1, trips=trips)
    with open(a.output, "wb") as f:
        f.write(gzip.compress(json.dumps(plan, separators=(",", ":")).encode(), 9, mtime=0))
    print(sum(t["part"] == "rival" for t in trips), "rival trips,", sum(t["part"] == "many" for t in trips), "many trips")


if __name__ == "__main__":
    main()
