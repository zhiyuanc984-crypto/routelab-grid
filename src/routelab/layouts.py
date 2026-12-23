"""Structured robotics map generators and Moving AI Lab (.map / .scen) loaders.

All generators are deterministic, zero-dependency, and return standard Grid
instances compatible with isolated alerts, repeated trips, and HTML renderers.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import random

from .maps import Grid

LAYOUT_KINDS = ("random", "warehouse", "rooms", "corridors")

_MOVINGAI_FREE = frozenset(".GS")
_MOVINGAI_BLOCKED = frozenset("@OTW#")


@dataclass(frozen=True, slots=True)
class Scenario:
    """One start/goal task parsed from a Moving AI Lab .scen file."""

    bucket: int
    map_name: str
    width: int
    height: int
    start: tuple[int, int]
    goal: tuple[int, int]
    optimal: float


def _check_dims(width: int, height: int, min_w: int, min_h: int) -> None:
    if type(width) is not int or type(height) is not int:
        raise ValueError("Grid width and height must be integers.")
    if width < min_w or height < min_h:
        raise ValueError(f"Expected width >= {min_w} and height >= {min_h}.")


def _pick_endpoints(
    walls: list[bool], width: int, height: int, rng: random.Random
) -> tuple[int, int]:
    """Choose deterministic free staging endpoints on opposite sides of the map."""
    left_cols = range(1, max(2, width // 6))
    right_cols = range(width - 2, max(0, width - max(2, width // 6) - 1), -1)
    rows = list(range(1, height - 1)) if height > 2 else [0]
    rng.shuffle(rows)

    start = None
    for x in left_cols:
        for y in rows:
            idx = y * width + x
            if not walls[idx]:
                start = idx
                break
        if start is not None:
            break

    rng.shuffle(rows)
    goal = None
    for x in right_cols:
        for y in rows:
            idx = y * width + x
            if not walls[idx] and idx != start:
                goal = idx
                break
        if goal is not None:
            break

    if start is None or goal is None:
        free = [i for i, w in enumerate(walls) if not w]
        if len(free) < 2:
            raise ValueError("Layout has fewer than two passable cells.")
        start, goal = free[0], free[-1]
    return start, goal


def warehouse_grid(
    width: int,
    height: int,
    *,
    seed: int = 0,
    shelf_width: int = 6,
    shelf_height: int = 2,
    aisle: int = 2,
    cross_aisle: int = 2,
    clutter: float = 0.02,
) -> Grid:
    """Generate a structured fulfillment-center grid with parallel storage racks.

    Includes a clear perimeter ring aisle inside outer walls, regular rack blocks
    separated by horizontal picking aisles and vertical cross-aisles, and light
    seeded floor clutter (e.g. parked pallets) away from staging lanes.
    """
    _check_dims(width, height, 15, 11)
    for name, val in (
        ("shelf_width", shelf_width),
        ("shelf_height", shelf_height),
        ("aisle", aisle),
        ("cross_aisle", cross_aisle),
    ):
        if type(val) is not int or val < 1:
            raise ValueError(f"{name} must be a positive integer.")
    if type(clutter) not in (int, float) or not 0.0 <= clutter <= 0.35:
        raise ValueError("clutter must be a probability in [0, 0.35].")
    if type(seed) is not int:
        raise ValueError("seed must be an integer.")

    rng = random.Random(seed)
    walls = [False] * (width * height)

    # Outer boundary walls
    for x in range(width):
        walls[x] = True
        walls[(height - 1) * width + x] = True
    for y in range(height):
        walls[y * width] = True
        walls[y * width + (width - 1)] = True

    # Leave perimeter staging/ring lanes free: x in [1..2] and [width-3..width-2],
    # y in [1..2] and [height-3..height-2].
    margin_x = min(3, max(2, width // 10))
    margin_y = 2
    pitch_x = shelf_width + cross_aisle
    pitch_y = shelf_height + aisle

    for y in range(margin_y, height - margin_y):
        local_y = (y - margin_y) % pitch_y
        if local_y >= shelf_height:
            continue
        for x in range(margin_x, width - margin_x):
            local_x = (x - margin_x) % pitch_x
            if local_x < shelf_width:
                walls[y * width + x] = True

    # Light seeded floor clutter inside aisles (never sealing the outer staging columns)
    if clutter > 0:
        for y in range(1, height - 1):
            for x in range(2, width - 2):
                idx = y * width + x
                if not walls[idx] and rng.random() < clutter:
                    walls[idx] = True

    # Keep left and right vertical staging corridors clear
    for y in range(1, height - 1):
        walls[y * width + 1] = False
        walls[y * width + (width - 2)] = False

    start, goal = _pick_endpoints(walls, width, height, rng)
    walls[start] = walls[goal] = False
    return Grid(width, height, tuple(walls), start, goal)


def rooms_grid(
    width: int,
    height: int,
    *,
    seed: int = 0,
    room_w: int = 10,
    room_h: int = 8,
    door_width: int = 2,
    clutter: float = 0.03,
) -> Grid:
    """Generate a multi-room floorplan with partition walls and seeded doorways."""
    _check_dims(width, height, 15, 11)
    for name, val in (("room_w", room_w), ("room_h", room_h), ("door_width", door_width)):
        if type(val) is not int or val < 1:
            raise ValueError(f"{name} must be a positive integer.")
    if room_w < 4 or room_h < 4:
        raise ValueError("room_w and room_h must be at least 4.")
    if type(clutter) not in (int, float) or not 0.0 <= clutter <= 0.35:
        raise ValueError("clutter must be a probability in [0, 0.35].")
    if type(seed) is not int:
        raise ValueError("seed must be an integer.")

    rng = random.Random(seed)
    walls = [False] * (width * height)

    # Outer walls
    for x in range(width):
        walls[x] = True
        walls[(height - 1) * width + x] = True
    for y in range(height):
        walls[y * width] = True
        walls[y * width + (width - 1)] = True

    # Partition coordinates
    xs = [0]
    cur_x = room_w
    while cur_x < width - 3:
        xs.append(cur_x)
        cur_x += room_w
    xs.append(width - 1)

    ys = [0]
    cur_y = room_h
    while cur_y < height - 3:
        ys.append(cur_y)
        cur_y += room_h
    ys.append(height - 1)

    for px in xs[1:-1]:
        for y in range(1, height - 1):
            walls[y * width + px] = True
    for py in ys[1:-1]:
        for x in range(1, width - 1):
            walls[py * width + x] = True

    # Carve doorways between every pair of horizontally and vertically adjacent rooms
    for i in range(len(ys) - 1):
        y0, y1 = ys[i] + 1, ys[i + 1] - 1
        span = y1 - y0 + 1
        dw = min(door_width, max(1, span))
        for px in xs[1:-1]:
            door_start = rng.randint(y0, y1 - dw + 1)
            for dy in range(dw):
                walls[(door_start + dy) * width + px] = False

    for j in range(len(xs) - 1):
        x0, x1 = xs[j] + 1, xs[j + 1] - 1
        span = x1 - x0 + 1
        dw = min(door_width, max(1, span))
        for py in ys[1:-1]:
            door_start = rng.randint(x0, x1 - dw + 1)
            for dx in range(dw):
                walls[py * width + (door_start + dx)] = False

    # Light interior clutter strictly away from partition walls / doorways
    wall_xs = set(xs)
    wall_ys = set(ys)
    if clutter > 0:
        for y in range(2, height - 2):
            if y in wall_ys or (y - 1) in wall_ys or (y + 1) in wall_ys:
                continue
            for x in range(2, width - 2):
                if x in wall_xs or (x - 1) in wall_xs or (x + 1) in wall_xs:
                    continue
                idx = y * width + x
                if not walls[idx] and rng.random() < clutter:
                    walls[idx] = True

    # Endpoints in far-west and far-east rooms
    west_cells = [
        y * width + x
        for y in range(1, height - 1)
        for x in range(1, min(xs[1], width - 1))
        if not walls[y * width + x]
    ]
    east_cells = [
        y * width + x
        for y in range(1, height - 1)
        for x in range(max(1, xs[-2] + 1), width - 1)
        if not walls[y * width + x]
    ]
    if west_cells and east_cells:
        start = rng.choice(west_cells)
        goal = rng.choice(east_cells)
    else:
        start, goal = _pick_endpoints(walls, width, height, rng)
    walls[start] = walls[goal] = False
    return Grid(width, height, tuple(walls), start, goal)


def corridors_grid(
    width: int,
    height: int,
    *,
    seed: int = 0,
    lane_width: int = 2,
    wall_thickness: int = 2,
    connectors_per_wall: int | None = None,
    connector_width: int = 2,
) -> Grid:
    """Generate a long-corridor bottleneck network with sparse vertical cross-links."""
    _check_dims(width, height, 15, 11)
    for name, val in (
        ("lane_width", lane_width),
        ("wall_thickness", wall_thickness),
        ("connector_width", connector_width),
    ):
        if type(val) is not int or val < 1:
            raise ValueError(f"{name} must be a positive integer.")
    if connectors_per_wall is not None and (
        type(connectors_per_wall) is not int or connectors_per_wall < 1
    ):
        raise ValueError("connectors_per_wall must be a positive integer or None.")
    if type(seed) is not int:
        raise ValueError("seed must be an integer.")

    rng = random.Random(seed)
    walls = [False] * (width * height)

    # Outer walls
    for x in range(width):
        walls[x] = True
        walls[(height - 1) * width + x] = True
    for y in range(height):
        walls[y * width] = True
        walls[y * width + (width - 1)] = True

    pitch = lane_width + wall_thickness
    n_conn = connectors_per_wall if connectors_per_wall is not None else max(3, width // 18)

    # Build horizontal barrier strips between lanes
    y = 1 + lane_width
    while y + wall_thickness < height - 1:
        for dy in range(wall_thickness):
            row_off = (y + dy) * width
            for x in range(1, width - 1):
                walls[row_off + x] = True
        # Carve sparse cross-connectors distributed along the strip
        usable = width - 4 - connector_width
        if usable >= 1:
            seg = max(1, usable // n_conn)
            for k in range(n_conn):
                lo = 2 + k * seg
                hi = min(width - 2 - connector_width, lo + max(0, seg - connector_width))
                cx = rng.randint(lo, max(lo, hi))
                for dy in range(wall_thickness):
                    row_off = (y + dy) * width
                    for dx in range(connector_width):
                        walls[row_off + cx + dx] = False
        y += pitch

    # Ensure both end columns inside walls connect the lanes cleanly
    for yy in range(1, height - 1):
        walls[yy * width + 1] = False
        walls[yy * width + (width - 2)] = False

    start, goal = _pick_endpoints(walls, width, height, rng)
    walls[start] = walls[goal] = False
    return Grid(width, height, tuple(walls), start, goal)


def make_grid(kind: str, width: int, height: int, *, seed: int = 0, density: float = 0.20) -> Grid:
    """Unified factory for 'random', 'warehouse', 'rooms', and 'corridors' layouts."""
    if kind == "random":
        return Grid.random(width, height, density, seed)
    if kind == "warehouse":
        shelf_w = 4 if width < 50 else (6 if width < 100 else 8)
        shelf_h = 2 if height < 50 else 3
        aisle = 2 if height < 100 else 3
        cross = 2 if width < 100 else 3
        return warehouse_grid(
            width, height, seed=seed,
            shelf_width=shelf_w, shelf_height=shelf_h,
            aisle=aisle, cross_aisle=cross, clutter=0.02,
        )
    if kind == "rooms":
        rw = 8 if width < 50 else (12 if width < 100 else 16)
        rh = 6 if height < 50 else (9 if height < 100 else 12)
        dw = 2 if width < 150 else 3
        return rooms_grid(width, height, seed=seed, room_w=rw, room_h=rh, door_width=dw, clutter=0.03)
    if kind == "corridors":
        lw = 2 if height < 100 else 3
        wt = 2 if height < 100 else 3
        cw = 2 if width < 150 else 3
        return corridors_grid(width, height, seed=seed, lane_width=lw, wall_thickness=wt, connector_width=cw)
    raise ValueError(f"Unknown layout kind {kind!r}. Choose from {LAYOUT_KINDS}.")


def parse_movingai(
    text: str,
    *,
    start: tuple[int, int] | None = None,
    goal: tuple[int, int] | None = None,
) -> Grid:
    """Parse Nathan Sturtevant's Moving AI Lab .map format into a Route Lab Grid.

    Characters '.', 'G', and 'S' are treated as passable terrain; '@', 'O', 'T',
    'W', and '#' are treated as impassable walls. If start or goal coordinates
    (x, y) are omitted, opposite passable cells nearest the midline are chosen.
    """
    if not isinstance(text, str):
        raise ValueError("Moving AI map text must be a string.")
    lines = text.removeprefix("\ufeff").replace("\r\n", "\n").split("\n")
    idx = 0
    width = height = None
    while idx < len(lines):
        line = lines[idx].strip()
        idx += 1
        if not line:
            continue
        low = line.lower()
        if low.startswith("type "):
            continue
        if low.startswith("height "):
            height = int(line.split()[1])
        elif low.startswith("width "):
            width = int(line.split()[1])
        elif low == "map":
            break
        else:
            raise ValueError(f"Unexpected Moving AI header line: {line!r}")

    if width is None or height is None or width < 1 or height < 1:
        raise ValueError("Moving AI .map header must specify positive width and height.")

    body = [ln for ln in lines[idx:idx + height]]
    if len(body) != height:
        raise ValueError(f"Expected {height} map rows, found {len(body)}.")

    walls: list[bool] = []
    for r, row in enumerate(body, 1):
        if len(row) != width:
            raise ValueError(f"Row {r} has length {len(row)}, expected {width}.")
        for c, ch in enumerate(row, 1):
            if ch in _MOVINGAI_FREE:
                walls.append(False)
            elif ch in _MOVINGAI_BLOCKED:
                walls.append(True)
            else:
                raise ValueError(f"Unknown Moving AI cell {ch!r} at row {r}, col {c}.")

    def _to_index(coord: tuple[int, int], label: str) -> int:
        if (
            not isinstance(coord, tuple)
            or len(coord) != 2
            or type(coord[0]) is not int
            or type(coord[1]) is not int
        ):
            raise ValueError(f"{label} must be an (x, y) integer tuple.")
        x, y = coord
        if not (0 <= x < width and 0 <= y < height):
            raise ValueError(f"{label} {coord} is outside {width}x{height}.")
        cell = y * width + x
        if walls[cell]:
            raise ValueError(f"{label} {coord} lands on a wall.")
        return cell

    mid_y = height // 2
    free_cells = [i for i, w in enumerate(walls) if not w]
    if len(free_cells) < 2:
        raise ValueError("Moving AI map has fewer than two passable cells.")

    if start is not None:
        s_idx = _to_index(start, "start")
    else:
        s_idx = min(free_cells, key=lambda i: (i % width, abs(i // width - mid_y)))

    if goal is not None:
        g_idx = _to_index(goal, "goal")
    else:
        g_idx = max(
            (i for i in free_cells if i != s_idx),
            key=lambda i: (i % width, -abs(i // width - mid_y)),
        )

    return Grid(width, height, tuple(walls), s_idx, g_idx)


def load_movingai(
    path: str | Path,
    *,
    start: tuple[int, int] | None = None,
    goal: tuple[int, int] | None = None,
) -> Grid:
    """Load a Moving AI Lab .map file from disk."""
    try:
        text = Path(path).read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Save {path} as UTF-8 before loading.") from exc
    return parse_movingai(text, start=start, goal=goal)


def load_movingai_scen(path: str | Path) -> list[Scenario]:
    """Parse a Moving AI Lab .scen benchmark scenario file."""
    text = Path(path).read_bytes().decode("utf-8").removeprefix("\ufeff")
    scenarios: list[Scenario] = []
    for line in text.replace("\r\n", "\n").split("\n"):
        stripped = line.strip()
        if not stripped or stripped.lower().startswith("version"):
            continue
        parts = stripped.split()
        if len(parts) < 9:
            raise ValueError(f"Malformed .scen row: {line!r}")
        scenarios.append(
            Scenario(
                bucket=int(parts[0]),
                map_name=parts[1],
                width=int(parts[2]),
                height=int(parts[3]),
                start=(int(parts[4]), int(parts[5])),
                goal=(int(parts[6]), int(parts[7])),
                optimal=float(parts[8]),
            )
        )
    return scenarios
