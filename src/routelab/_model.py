"""Integer features and portable inference for the frozen Stage 6 trees."""
from functools import lru_cache
from importlib.resources import files
import json
import math


OFFSETS = [(u, v) for v in range(-2, 3) for u in range(-2, 3) if u or v]
FEATURES = ["lead", "remaining", "goal_l1", "join_l1", "turn", "bend_in",
            "bend_out", "walls", "free_near", "side_runs", "turn_open"] + [
                f"wall_{u}_{v}" for u, v in OFFSETS]


def observe(grid, width, path, b, lead):
    """Align positive u with incoming route heading. Treat off-map as a wall."""
    if (width < 1 or len(grid) % width or not 1 <= lead <= b < len(path) - 1):
        raise ValueError("Invalid grid dimensions or alert position")
    a, mid, j, s = path[b-1], path[b], path[b+1], path[b-lead]
    height = len(grid) // width
    cy, cx = divmod(mid, width)
    dx, dy = cx - a % width, cy - a // width
    side = dx * (j // width - cy) - dy * (j % width - cx)
    patch, checked = {}, []
    for u, v in OFFSETS:
        x, y = cx + u * dx - v * dy, cy + u * dy + v * dx
        if 0 <= x < width and 0 <= y < height:
            idx = y * width + x
            checked.append(idx)
            patch[u, v] = int(bool(grid[idx]))
        else:
            patch[u, v] = 1

    def distance(t):
        return abs(s % width - t % width) + abs(s // width - t // width)

    def bends(segment):
        return sum(c - p != n - c for p, c, n in zip(segment, segment[1:], segment[2:]))

    runs = sum(not any(patch[u, v] for u in (-1, 0, 1)) for v in (-1, 1))
    turn_open = int(side != 0 and not patch[-1, side])
    free_near = sum(not patch[k] for k in OFFSETS if abs(k[0])+abs(k[1]) == 1)
    x = [lead, len(path)-1-b+lead, distance(path[-1]), distance(j), side,
         bends(path[b-lead:b+1]), bends(path[b:b+6]), sum(patch.values()),
         free_near, runs, turn_open] + list(patch.values())
    return x, checked


@lru_cache(maxsize=1)
def read_model():
    data = json.loads(files(__package__).joinpath("selector.json").read_bytes())
    if data["features"] != FEATURES or not 0 <= data["threshold"] <= 1:
        raise ValueError("Unexpected model format")
    return data


def score(model, features):
    margin = 0.0
    for tree in model["trees"]:
        node = tree
        while isinstance(node, list):
            k, cut, left, right = node
            node = left if features[k] < cut else right
        margin += node
    return 1 / (1 + math.exp(-margin))
