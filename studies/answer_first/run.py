"""Time the planners again on the fixed trips.

    python run.py formal MAPS OUTPUT             each rival and answer-first, on the trips of that rival
    python run.py many_closures MAPS OUTPUT      answer-first with and without repair, up to 64 and up to 200 closures
    python run.py improved_rivals MAPS OUTPUT    the improved MPGAA* variants

    --sample N     only N trips and one round, to see that everything works. The times mean nothing then, but the last stored
                   length of each trip is also compared with the Dijkstra search of this package
    --trips FILE   other trips. The complete trips of the third run, with many cells that change at once, are too large for the
                   repository. make_rival_trips.py builds them
    --report       only write the tables again

MAPS is the folder with the official archives, see README.md. Records go to OUTPUT, one line per trip and round. An interrupted
run goes on where it stopped. Every answer is compared with the stored shortest length after its clock has stopped, and an
answer that is not shortest ends the run with an error.

The recorded runs used three separate runners with these steps. The last two would have skipped and reported a trip with an
error. There was none."""
from __future__ import annotations

import argparse
from array import array
import base64
import ctypes
import gc
import gzip
import hashlib
import json
import os
import pathlib
import platform
import random
import sys
import time
import zlib

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))                                     # python -I leaves it out

import report                                                     # noqa: E402
from improved import IMPROVED, ORIGINAL                           # noqa: E402
from maps import Maps                                             # noqa: E402
from planners import PLANNERS, Board                              # noqa: E402
from replay import replay                                         # noqa: E402
from routelab import dijkstra_distance                            # noqa: E402
import routelab.planners                                          # noqa: E402

ALL = {**PLANNERS, **IMPROVED}
CROWD = (*IMPROVED, "dstar_lite", "answer_first")                 # who runs when many cells change at once
PROGRAMS = {"planners.py": pathlib.Path(routelab.planners.__file__), **{n: HERE / n for n in ("improved.py", "replay.py", "maps.py")}}
TIMED = {"formal": ("planners.py", "replay.py", "maps.py"), "many_closures": ("planners.py", "replay.py", "maps.py"),
         "improved_rivals": ("planners.py", "improved.py", "replay.py", "maps.py")}


def load_plan(experiment, path=None):
    """The fixed trips, and a fingerprint of all that a time depends on: this file and the timed programs."""
    raw = pathlib.Path(path or HERE / "data" / f"{experiment}_trips.json.gz").read_bytes()
    mark = hashlib.sha256(raw)
    for name in TIMED[experiment]:
        mark.update(PROGRAMS[name].read_bytes())
    return json.loads(gzip.decompress(raw)), mark.hexdigest()


def unpack(text):
    """Long lists of cells are stored as compressed 32-bit integers."""
    a = array("i")
    a.frombytes(zlib.decompress(base64.b85decode(text)))
    if sys.byteorder == "big":
        a.byteswap()
    return a.tolist()


def prepare(trip, walls):
    """Who runs on this trip, its walls before the start, and the trip with plain lists of cells."""
    if "extra" in trip:                                           # many cells at once
        walls = bytearray(walls)
        for c in unpack(trip["extra"]):
            walls[c] = 1
        events = [[moved, at, unpack(closed), unpack(opened), length] for moved, at, closed, opened, length in trip["events"]]
        return CROWD, bytes(walls), dict(trip, events=events)
    if trip.get("home") in IMPROVED:
        return (trip["home"], ORIGINAL[trip["home"]], "answer_first"), walls, trip
    return (*([trip["home"]] if "home" in trip else []), "answer_first", "no_repair"), walls, trip


def measure(trip, walls, width, height, pace, turn):
    """Replay one trip with all planners that belong to it, one after the other. Everybody goes first equally often."""
    names, walls, trip = prepare(trip, walls)
    board, shift = Board(width, height, walls, trip.get("diagonal", False)), turn % len(names)
    return {p: replay(ALL[p], board, walls, trip, pace, (trip["id"], p)) for p in names[shift:] + names[:shift]}


def certify(trip, walls, width):
    """The last stored length against a search that neither the planners nor the trip builder use."""
    _, walls, trip = prepare(trip, walls)
    walls = bytearray(walls)
    for _, robot, closed, opened, length in trip["events"]:
        for cells, wall in ((closed, 1), (opened, 0)):
            for c in cells:
                walls[c] = wall
    if dijkstra_distance(walls, width, robot, trip["goal"], trip.get("diagonal", False)) != length:
        raise AssertionError(f"wrong stored length: {trip['id']}")


def keep_awake(on):
    """Ask Windows not to fall asleep while this program runs. The request ends with the program."""
    if os.name == "nt":
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (0x00000001 if on else 0))


class _Throttling(ctypes.Structure):
    _fields_ = [("version", ctypes.c_uint32), ("control", ctypes.c_uint32), ("state", ctypes.c_uint32)]


def settle():
    """On Windows: a click into the window does not pause the run, and it keeps its full speed behind the lock screen. This
    belongs to this process and ends with it. Returns what worked."""
    if os.name != "nt":
        return {}
    done = {}
    try:
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        for name in ("GetStdHandle", "GetCurrentProcess"):
            getattr(kernel, name).restype = ctypes.c_void_p
        window, mode = ctypes.c_void_p(kernel.GetStdHandle(-10)), ctypes.c_uint32()
        done["window"] = bool(kernel.GetConsoleMode(window, ctypes.byref(mode))
                              and kernel.SetConsoleMode(window, ctypes.c_uint32(mode.value & ~0x0040 | 0x0080)))
        process, full = ctypes.c_void_p(kernel.GetCurrentProcess()), _Throttling(1, 1, 0)
        done["priority"] = bool(kernel.SetPriorityClass(process, 0x00008000))
        done["full_speed"] = bool(kernel.SetProcessInformation(process, 4, ctypes.byref(full), ctypes.sizeof(full)))
    except Exception as error:                                    # none of this is needed for correct results
        done["error"] = repr(error)
    return done


def computer():
    """What a reader has to know about the machine. Read from the registry, because platform can hang on some Windows systems."""
    about = dict(python=sys.version, cores=os.cpu_count(), system=sys.platform, processor=os.environ.get("PROCESSOR_IDENTIFIER", ""))
    try:
        import winreg
        about["system"] = "Windows {}.{}.{}".format(*sys.getwindowsversion()[:3])
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            about["processor"] = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    except ImportError:
        about.update(system=platform.platform(), processor=platform.processor())
    except OSError:
        pass
    return about


def finished(path):
    """The records so far. A line that an interruption cut off is left out and measured again."""
    if path.exists():
        with open(path, "rb") as f:
            for line in f:
                try:
                    yield json.loads(line)
                except ValueError:
                    pass


def run(trips, digest, maps, path, rounds, pace):
    done, marks = set(), set()
    for r in finished(path):
        done.add((r["round"], r["trip"]))
        marks.add(r["plan"])
    if marks - {digest}:
        raise SystemExit(f"{path} belongs to other trips or other programs. Choose a new folder.")
    work = []
    for n in range(rounds):
        order = list(range(len(trips)))
        random.Random(f"order {n}").shuffle(order)                # slow drifts of the computer do not follow the map types
        work += [(n, i) for i in order if (n, trips[i]["id"]) not in done]
    for family, name in sorted({(t["family"], t["map"]) for t in trips}):
        maps.load(family, name)                                   # a missing or damaged map shows up now and not after hours
    print(f"{rounds * len(trips)} records to make, {len(work)} left", flush=True)
    gc.collect()
    gc.freeze()                                                   # the plan has a million lists, replay() need not look at them
    begin = last = time.time()
    keep_awake(True)
    try:
        with open(path, "ab") as f:
            f.write(b"\n" if f.tell() else b"")                   # the last line may have been cut off
            for k, (n, i) in enumerate(work, 1):
                walls, width, height = maps.load(trips[i]["family"], trips[i]["map"])
                times = measure(trips[i], walls, width, height, pace, n + i)
                f.write(json.dumps(dict(plan=digest, round=n, trip=trips[i]["id"], times=times), separators=(",", ":")).encode() + b"\n")
                f.flush()
                now = time.time()
                if now - last > 15 or k == len(work):
                    last = now
                    print(f"{k} of {len(work)}, about {(now - begin) / k * (len(work) - k) / 60:.0f} minutes left", flush=True)
    finally:
        keep_awake(False)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("experiment", choices=TIMED)
    a.add_argument("maps", type=pathlib.Path)
    a.add_argument("output", type=pathlib.Path)
    a.add_argument("--trips", type=pathlib.Path)
    a.add_argument("--sample", type=int)
    a.add_argument("--report", action="store_true")
    a = a.parse_args()
    if a.output.resolve() in (HERE, HERE / "data", HERE / "results"):
        raise SystemExit("Choose a new folder. The recorded results stay as they are.")
    plan, digest = load_plan(a.experiment, a.trips)
    trips, rounds, records = plan["trips"], plan["rounds"], a.output / "times.jsonl"
    if a.sample:
        trips, rounds = random.Random(0).sample(trips, min(a.sample, len(trips))), 1
    a.output.mkdir(parents=True, exist_ok=True)
    if not a.report:
        about = dict(computer(), plan=digest, settings=settle())
        (a.output / "computer.json").write_text(json.dumps(about, indent=1), encoding="utf-8")
        maps = Maps(a.maps)
        run(trips, digest, maps, records, rounds, plan["seconds_per_cell"])
        for t in trips if a.sample else ():
            certify(t, *maps.load(t["family"], t["map"])[:2])
        print("Every route was a shortest one.")
    seen, count = report.collect(finished(records))
    if not count:
        raise SystemExit("There are no records yet.")
    report.write_rows(a.output / f"{a.experiment}.csv", report.summarize(a.experiment, trips, seen))
    print(f"{count} of {rounds * len(trips)} records. Times per trip: {a.output / (a.experiment + '.csv')}")
    if count == rounds * len(trips) and not a.sample:
        text = "\n".join(report.TABLES[a.experiment](report.read_rows(a.output / f"{a.experiment}.csv"))).rstrip() + "\n"
        (a.output / f"{a.experiment}.md").write_text(text, encoding="ascii", newline="\n")
        print(f"Tables: {a.output / (a.experiment + '.md')}")


if __name__ == "__main__":
    main()
