"""Immutable row-major occupancy grids and reproducible single-trip maps."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


def _dimensions(width: int, height: int) -> None:
    if type(width) is not int or type(height) is not int or width < 1 or height < 1:
        raise ValueError("Grid width and height must be positive integers.")


@dataclass(frozen=True, slots=True)
class Grid:
    """Cell (x, y) has index y * width + x. True marks a wall.

    Start and goal must be distinct free cells. A valid map can be disconnected.
    """

    width: int
    height: int
    walls: tuple[bool, ...]
    start: int
    goal: int

    def __post_init__(self) -> None:
        _dimensions(self.width, self.height)
        size = self.width * self.height
        if type(self.walls) is not tuple or len(self.walls) != size:
            raise ValueError(f"walls must be a tuple containing exactly {size} booleans.")
        if any(type(cell) is not bool for cell in self.walls):
            raise ValueError("Each entry of walls must be True or False.")
        for name, index in (("start", self.start), ("goal", self.goal)):
            if type(index) is not int or not 0 <= index < size:
                raise ValueError(f"{name} must be an integer cell index from 0 to {size - 1}.")
            if self.walls[index]:
                raise ValueError(f"The {name} cell cannot be a wall.")
        if self.start == self.goal:
            raise ValueError("Start and goal must be different cells.")

    @classmethod
    def parse(cls, text: str) -> Grid:
        """Parse rectangular ASCII rows with '.', '#', one 'S' and one 'G'."""
        if not isinstance(text, str):
            raise ValueError("Map text must be a string.")
        text = text.removeprefix("\ufeff").replace("\r\n", "\n").removesuffix("\n")
        rows = text.split("\n")
        width = len(rows[0])
        if not width:
            raise ValueError("Expected a non-empty map with no blank lines.")
        for number, row in enumerate(rows, 1):
            if len(row) != width:
                raise ValueError(
                    f"Map must be rectangular. Row {number} has {len(row)} cells, expected {width}."
                )
            for col, symbol in enumerate(row, 1):
                if symbol not in ".#SG":
                    raise ValueError(
                        f"Invalid map character {symbol!r} at row {number}, column {col}. "
                        "Use only '.', '#', 'S' and 'G'."
                    )
        cells = "".join(rows)
        for marker in "SG":
            count = cells.count(marker)
            if count != 1:
                raise ValueError(f"Map must contain exactly one {marker}. Found {count}.")
        return cls(width, len(rows), tuple(c == "#" for c in cells),
                   cells.index("S"), cells.index("G"))

    @classmethod
    def load(cls, path: str | Path) -> Grid:
        """Read a UTF-8 map with an optional byte order mark."""
        try:
            text = Path(path).read_bytes().decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError(f"Save {path} as UTF-8 before loading the map.") from exc
        return cls.parse(text)

    def to_text(self) -> str:
        """Return a canonical ASCII map with one LF after each row."""
        cells = ["#" if wall else "." for wall in self.walls]
        cells[self.start], cells[self.goal] = "S", "G"
        return "".join("".join(cells[i:i + self.width]) + "\n"
                       for i in range(0, len(cells), self.width))

    @classmethod
    def random(cls, width: int, height: int, density: float, seed: int) -> Grid:
        """Generate one grid using Route Lab's 32-bit linear congruential generator.

        Density is a wall probability in [0, 1]. Consume one draw per cell,
        including both endpoints, then clear them without resampling the map.
        """
        _dimensions(width, height)
        if width < 4:
            raise ValueError("A random grid needs a width of at least 4.")
        if type(density) not in (float, int) or not 0 <= density <= 1:
            raise ValueError("Wall density must be a probability between 0 and 1.")
        if type(seed) is not int:
            raise ValueError("Seed must be an integer.")
        middle = (height // 2) * width
        start, goal = middle + 1, middle + width - 2
        state = seed
        walls = []
        for _ in range(width * height):
            state = (1664525 * state + 1013904223) % (2**32)
            walls.append(state / (2**32) < density)
        walls[start] = walls[goal] = False
        return cls(width, height, tuple(walls), start, goal)
