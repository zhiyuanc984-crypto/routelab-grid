"""Zero-dependency paired non-parametric statistics for algorithm benchmarking."""
from __future__ import annotations

from dataclasses import dataclass
import math
import random
from statistics import median


@dataclass(frozen=True, slots=True)
class PairedStats:
    """Summary of paired timing comparison (b minus a; negative favors b)."""

    n: int
    n_nonzero: int
    mean_a: float
    mean_b: float
    median_a: float
    median_b: float
    median_diff: float
    speedup_pct: float
    wins_b: int
    wins_a: int
    ties: int
    wilcoxon_w: float
    z_score: float
    p_value: float
    rank_biserial: float
    ci95_diff_low: float
    ci95_diff_high: float


def wilcoxon_signed_rank(a: list[float], b: list[float]) -> tuple[float, float, float, float, int]:
    """Two-sided paired Wilcoxon signed-rank test with tie and continuity correction.

    Computes differences d_i = b_i - a_i. Negative rank_biserial indicates b < a.
    Returns (W, z_score, p_value, rank_biserial, n_nonzero).
    """
    if len(a) != len(b):
        raise ValueError("Paired samples must have identical length")
    diffs = [y - x for x, y in zip(a, b) if y != x]
    n = len(diffs)
    if n == 0:
        return 0.0, 0.0, 1.0, 0.0, 0

    ranked = sorted((abs(d), 1 if d > 0 else -1) for d in diffs)
    w_pos = 0.0
    w_neg = 0.0
    tie_corr = 0.0
    i = 0
    while i < n:
        j = i + 1
        while j < n and ranked[j][0] == ranked[i][0]:
            j += 1
        avg_rank = 0.5 * (i + 1 + j)
        t = j - i
        if t > 1:
            tie_corr += t * (t * t - 1)
        for k in range(i, j):
            if ranked[k][1] > 0:
                w_pos += avg_rank
            else:
                w_neg += avg_rank
        i = j

    w_min = min(w_pos, w_neg)
    total_rank = w_pos + w_neg
    rank_biserial = (w_pos - w_neg) / total_rank if total_rank > 0 else 0.0

    mean_w = n * (n + 1) / 4.0
    var_w = (n * (n + 1) * (2 * n + 1) - 0.5 * tie_corr) / 24.0
    if var_w <= 0:
        return w_min, 0.0, 1.0, rank_biserial, n

    # Continuity-corrected z statistic (signed: negative when b < a, i.e., w_pos < w_neg)
    delta = w_pos - mean_w
    adj = max(0.0, abs(delta) - 0.5)
    z = math.copysign(adj / math.sqrt(var_w), delta)
    p_val = min(1.0, max(0.0, math.erfc(abs(z) / math.sqrt(2.0))))
    return w_min, z, p_val, rank_biserial, n


def paired_comparison(
    a: list[float], b: list[float], *, bootstrap_samples: int = 1000, seed: int = 2026
) -> PairedStats:
    """Compute paired summary, Wilcoxon signed-rank test, and 95% bootstrap CI of mean diff."""
    if len(a) != len(b) or not a:
        raise ValueError("Paired samples must be non-empty and of equal length")
    n = len(a)
    diffs = [y - x for x, y in zip(a, b)]
    mean_a = sum(a) / n
    mean_b = sum(b) / n
    med_a = median(a)
    med_b = median(b)
    med_diff = median(diffs)
    speedup_pct = ((mean_a - mean_b) / mean_a * 100.0) if mean_a > 0 else 0.0
    wins_b = sum(1 for d in diffs if d < 0)
    wins_a = sum(1 for d in diffs if d > 0)
    ties = n - wins_b - wins_a

    w_stat, z_score, p_val, rb, n_nz = wilcoxon_signed_rank(a, b)

    rng = random.Random(seed)
    boot_means = []
    for _ in range(bootstrap_samples):
        s = 0.0
        for _k in range(n):
            s += diffs[rng.randrange(n)]
        boot_means.append(s / n)
    boot_means.sort()
    lo_idx = max(0, int(0.025 * bootstrap_samples))
    hi_idx = min(bootstrap_samples - 1, int(0.975 * bootstrap_samples))

    return PairedStats(
        n=n,
        n_nonzero=n_nz,
        mean_a=round(mean_a, 3),
        mean_b=round(mean_b, 3),
        median_a=round(med_a, 3),
        median_b=round(med_b, 3),
        median_diff=round(med_diff, 3),
        speedup_pct=round(speedup_pct, 2),
        wins_b=wins_b,
        wins_a=wins_a,
        ties=ties,
        wilcoxon_w=round(w_stat, 2),
        z_score=round(z_score, 4),
        p_value=p_val,
        rank_biserial=round(rb, 4),
        ci95_diff_low=round(boot_means[lo_idx], 3),
        ci95_diff_high=round(boot_means[hi_idx], 3),
    )
