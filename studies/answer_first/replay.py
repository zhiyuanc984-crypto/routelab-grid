"""Replay a trip with one planner and time every answer. Each answer is checked after its clock has stopped."""
from __future__ import annotations

import gc
from time import perf_counter, perf_counter_ns


def check(route, walls, width, start, goal, diagonal, length, where):
    """The route must be legal on the current map and exactly as long as the independent reference says."""
    if length is None:
        if route:
            raise AssertionError(f"route although the goal is cut off: {where}")
        return
    if not route or route[0] != start or route[-1] != goal:
        raise AssertionError(f"wrong ends: {where}")
    total, straight = 0, 1000 if diagonal else 1
    for a, b in zip(route, route[1:]):
        dx, dy = abs(a % width - b % width), abs(a // width - b // width)
        if walls[b] or max(dx, dy) != 1:
            raise AssertionError(f"illegal step: {where}")
        if dx and dy:
            if not diagonal or walls[a // width * width + b % width] or walls[b // width * width + a % width]:
                raise AssertionError(f"cut corner: {where}")
            total += 1414
        else:
            total += straight
    if total != length:
        raise AssertionError(f"not a shortest route: {where}")


def replay(planner, board, walls, trip, seconds_per_cell=None, where=""):
    """Returns the time of the first route and one row per event, all in nanoseconds:

    [until the route is decided, writing it out as a list, postponed work since the last event, cells expanded]

    Between two events the robot walks. Its planner may use that time, seconds_per_cell for every step, for postponed work.
    If a piece of that work runs past the moment of the next closure, the delay is added to the answer. With None all
    postponed work is finished before the next event."""
    start, goal, width, diagonal = trip["start"], trip["goal"], board.width, board.diagonal
    walls, rows = bytearray(walls), []
    gc.collect()
    gc.disable()
    try:
        t = perf_counter_ns()
        p = planner(board, board.pad(start), board.pad(goal))
        p.first()
        first = perf_counter_ns() - t
        check([board.unpad(c) for c in p.route()], walls, width, start, goal, diagonal, trip["first"], (where, "first"))
        for n, (moved, robot, closed, opened, length) in enumerate(trip["events"]):
            shut, free, at, late = [board.pad(c) for c in closed], [board.pad(c) for c in opened], board.pad(robot), 0
            t = perf_counter_ns()
            if seconds_per_cell is None:
                p.finish()
            else:
                end = perf_counter() + seconds_per_cell * moved
                p.work(end)
                late = max(0, int((perf_counter() - end) * 1e9))
            worked = perf_counter_ns() - t
            t = perf_counter_ns()
            p.answer(at, shut, free)
            decided = perf_counter_ns()
            route = p.route()
            written = perf_counter_ns()
            rows.append([decided - t + late, written - decided, worked, p.expanded])
            for c in closed:
                walls[c] = 1
            for c in opened:
                walls[c] = 0
            check([board.unpad(c) for c in route], walls, width, robot, goal, diagonal, length, (where, n))
    finally:
        gc.enable()
    return first, rows
