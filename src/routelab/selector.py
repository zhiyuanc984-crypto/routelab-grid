"""Pre-trip cost-sensitive planner selector (Cap0p vs D* Lite) with zero dependencies."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .maps import Grid

FEATURE_NAMES = (
    "area",
    "span",
    "free_ratio",
    "corridor_ratio",
    "open_ratio",
    "expected_closures",
    "diagonal",
    "disconnect_risk",
)


@dataclass(frozen=True, slots=True)
class GridFeatures:
    """Fast O(1)-budget topological features extracted before departure."""

    area: int
    span: int
    free_ratio: float
    corridor_ratio: float
    open_ratio: float
    expected_closures: int
    diagonal: int
    disconnect_risk: int

    def as_tuple(self) -> tuple[float, ...]:
        return (
            float(self.area),
            float(self.span),
            self.free_ratio,
            self.corridor_ratio,
            self.open_ratio,
            float(self.expected_closures),
            float(self.diagonal),
            float(self.disconnect_risk),
        )


def extract_grid_features(
    grid: Grid,
    expected_closures: int = 1,
    *,
    diagonal: bool = False,
    disconnect_risk: bool = False,
) -> GridFeatures:
    """Compute lightweight grid topology metrics using bounded strided sampling."""
    if not isinstance(grid, Grid):
        raise ValueError("grid must be a Grid instance")
    if type(expected_closures) is not int or expected_closures < 1:
        raise ValueError("expected_closures must be a positive integer")

    w, h = grid.width, grid.height
    walls = grid.walls
    area = w * h
    sx, sy = grid.start % w, grid.start // w
    gx, gy = grid.goal % w, grid.goal // w
    span = abs(sx - gx) + abs(sy - gy)

    # Deterministic 2D R2 low-discrepancy sampling (~360 interior cells max) avoids
    # periodic aliasing on regular racks, rooms, and corridors while staying O(1).
    sampled = 0
    free_cnt = 0
    corridor_cnt = 0
    open_cnt = 0

    if area <= 400:
        indices = range(area)
    else:
        n_pts = 360
        a1 = 0.7548776662466927  # 1 / plastic constant phi_2
        a2 = 0.5698402909980532  # 1 / phi_2^2
        inner_w = max(1, w - 2)
        inner_h = max(1, h - 2)
        ox = 1 if w > 2 else 0
        oy = 1 if h > 2 else 0
        indices = [
            (oy + int(((k * a2 + 0.5) % 1.0) * inner_h)) * w
            + (ox + int(((k * a1 + 0.5) % 1.0) * inner_w))
            for k in range(1, n_pts + 1)
        ]

    for idx in indices:
        sampled += 1
        if not walls[idx]:
            free_cnt += 1
            y, x = divmod(idx, w)
            deg = 0
            if x > 0 and not walls[idx - 1]:
                deg += 1
            if x + 1 < w and not walls[idx + 1]:
                deg += 1
            if y > 0 and not walls[idx - w]:
                deg += 1
            if y + 1 < h and not walls[idx + w]:
                deg += 1
            if deg <= 2:
                corridor_cnt += 1
            elif deg == 4:
                open_cnt += 1

    free_ratio = free_cnt / sampled if sampled else 0.0
    corridor_ratio = corridor_cnt / free_cnt if free_cnt else 0.0
    open_ratio = open_cnt / free_cnt if free_cnt else 0.0

    return GridFeatures(
        area=area,
        span=span,
        free_ratio=round(free_ratio, 4),
        corridor_ratio=round(corridor_ratio, 4),
        open_ratio=round(open_ratio, 4),
        expected_closures=expected_closures,
        diagonal=int(bool(diagonal)),
        disconnect_risk=int(bool(disconnect_risk)),
    )


@dataclass(frozen=True)
class _Node:
    """Compact serializable decision-tree node."""

    choice: str
    feature_idx: int | None = None
    threshold: float | None = None
    left: _Node | None = None
    right: _Node | None = None

    def predict(self, vec: tuple[float, ...]) -> str:
        if self.feature_idx is None:
            return self.choice
        if vec[self.feature_idx] <= self.threshold:
            return self.left.predict(vec)
        return self.right.predict(vec)

    def to_dict(self) -> dict:
        if self.feature_idx is None:
            return {"choice": self.choice}
        return {
            "feature": FEATURE_NAMES[self.feature_idx],
            "threshold": self.threshold,
            "left": self.left.to_dict(),
            "right": self.right.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> _Node:
        if "choice" in data:
            return cls(choice=data["choice"])
        return cls(
            choice="cap0p",
            feature_idx=FEATURE_NAMES.index(data["feature"]),
            threshold=float(data["threshold"]),
            left=cls.from_dict(data["left"]),
            right=cls.from_dict(data["right"]),
        )


class AutoPlannerSelector:
    """Cost-sensitive decision tree selecting 'cap0p' vs 'dstar' to minimize total time.

    Trained strictly by minimizing realized cumulative CPU cost sum(t_chosen)
    rather than unweighted 0/1 classification accuracy.
    """

    def __init__(self, root: _Node) -> None:
        self._root = root

    @classmethod
    def fit(
        cls,
        samples: Sequence[tuple[GridFeatures, float, float]],
        *,
        max_depth: int = 3,
        min_leaf: int = 8,
    ) -> AutoPlannerSelector:
        """Fit a shallow regret-minimizing tree from (features, cap_us, dstar_us) records."""
        if not samples:
            raise ValueError("Provide at least one training sample")
        if max_depth < 0 or min_leaf < 1:
            raise ValueError("max_depth >= 0 and min_leaf >= 1 required")
        rows = [(f.as_tuple(), float(c), float(d)) for f, c, d in samples]
        n_feat = len(FEATURE_NAMES)

        def leaf_choice(subset) -> tuple[str, float]:
            tot_c = sum(r[1] for r in subset)
            tot_d = sum(r[2] for r in subset)
            return ("dstar", tot_d) if tot_d < tot_c else ("cap0p", tot_c)

        def build(subset, depth: int) -> _Node:
            choice, base_cost = leaf_choice(subset)
            if depth == 0 or len(subset) < 2 * min_leaf:
                return _Node(choice=choice)

            best_cost = base_cost
            best_split = None

            for f_idx in range(n_feat):
                ordered = sorted(subset, key=lambda r: r[0][f_idx])
                n = len(ordered)
                # Prefix sums of (cap_cost, dstar_cost)
                pref_c = [0.0] * (n + 1)
                pref_d = [0.0] * (n + 1)
                for i, r in enumerate(ordered):
                    pref_c[i + 1] = pref_c[i] + r[1]
                    pref_d[i + 1] = pref_d[i] + r[2]
                tot_c, tot_d = pref_c[n], pref_d[n]

                for cut in range(min_leaf, n - min_leaf + 1):
                    v_lo = ordered[cut - 1][0][f_idx]
                    v_hi = ordered[cut][0][f_idx]
                    if v_lo == v_hi:
                        continue
                    lc, ld = pref_c[cut], pref_d[cut]
                    rc, rd = tot_c - lc, tot_d - ld
                    split_cost = min(lc, ld) + min(rc, rd)
                    if split_cost + 1e-9 < best_cost:
                        best_cost = split_cost
                        thresh = round(0.5 * (v_lo + v_hi), 4)
                        best_split = (f_idx, thresh, ordered[:cut], ordered[cut:])

            if best_split is None:
                return _Node(choice=choice)
            f_idx, thresh, left_rows, right_rows = best_split
            return _Node(
                choice=choice,
                feature_idx=f_idx,
                threshold=thresh,
                left=build(left_rows, depth - 1),
                right=build(right_rows, depth - 1),
            )

        return cls(build(rows, max_depth))

    def choose(self, features: GridFeatures) -> str:
        return self._root.predict(features.as_tuple())

    def recommend(
        self,
        grid: Grid,
        expected_closures: int = 1,
        *,
        diagonal: bool = False,
        disconnect_risk: bool = False,
    ) -> str:
        feats = extract_grid_features(
            grid, expected_closures, diagonal=diagonal, disconnect_risk=disconnect_risk
        )
        return self.choose(feats)

    def to_dict(self) -> dict:
        return self._root.to_dict()

    @classmethod
    def from_dict(cls, data: dict) -> AutoPlannerSelector:
        return cls(_Node.from_dict(data))


# Legacy hand-set rule derived from Stage 9-10 random-map crossover curves
# (large grids >= 6,000 cells with >= 3 expected closures -> dstar). The Stage 11
# held-out evaluation found it transfers poorly to structured layouts; it is kept
# only so earlier analyses and examples/study_environments.py stay reproducible.
STAGE10_RULE = AutoPlannerSelector.from_dict(
    {
        "feature": "disconnect_risk",
        "threshold": 0.5,
        "left": {
            "feature": "area",
            "threshold": 6000.0,
            "left": {"choice": "cap0p"},
            "right": {
                "feature": "expected_closures",
                "threshold": 2.5,
                "left": {"choice": "cap0p"},
                "right": {"choice": "dstar"},
            },
        },
        "right": {"choice": "cap0p"},
    }
)

# Default selector: the cost-sensitive tree fitted only on the Stage 11 training
# split (examples/study_environments.py, seed_base 8,000,001). On 694 held-out
# tasks it beat STAGE10_RULE but remained slower than always choosing cap0p, so
# treat recommendations as advisory. See PROVENANCE.md.
DEFAULT_SELECTOR = AutoPlannerSelector.from_dict(
    {
        "feature": "free_ratio",
        "threshold": 0.8764,
        "left": {"choice": "cap0p"},
        "right": {"choice": "dstar"},
    }
)


def recommend_planner(
    grid: Grid,
    expected_closures: int = 1,
    *,
    diagonal: bool = False,
    disconnect_risk: bool = False,
) -> str:
    """Recommend 'cap0p' or 'dstar' before departure using lightweight grid features."""
    return DEFAULT_SELECTOR.recommend(
        grid, expected_closures, diagonal=diagonal, disconnect_risk=disconnect_risk
    )
