# Change log

## 0.4.0 — 2026-12-20

- Added `DStarTrip` for incremental replanning over persistent closures and a paired replay API, `paired_trip`. The existing single-alert planner retains snapshot isolation.
- Added `routelab trip`, route CSV export and a study with independent shortest-distance checks, paired timing logs, replay verification and an offline Chinese/English report (`examples/study_trips.py`, `examples/render_trips.py`).
- Expanded automated `unittest` suite to 49 tests while keeping `0.1.0`–`0.3.0` single-alert outputs unchanged.

## 0.3.0 — 2026-12-20

- Added pure-stdlib stateful incremental D* Lite baseline (`DStarLitePlanner`, `dstar_planner`, CLI `--dstar`, and optional `render_map.py --dstar` viewer tab) with per-alert snapshot isolation so paired multi-lead experiments never leak state.
- Added `examples/study_dstar.py` implementing a two-ledger evaluation (pre-trip initialization cost vs. mid-trip replanning cost) across 270 validation maps (810 paired closures).
- Expanded automated `unittest` suite to 34 tests including 2,950 exhaustive `4x3` D* Lite block/lead checks while keeping default `0.1.0` / `0.2.0` outputs bit-for-bit unchanged.

## 0.2.0 — 2026-12-20

- Added `prune=True` option to `limited()` (and `--prune` to the `routelab` CLI) implementing suffix-absorbing branch-and-bound A* rechecks plus a zero-pop straight-corridor parity certificate.
- Preserved exact zero-detour (`max_extra=0`) and bounded-detour (`max_extra=k`) guarantees while cutting `cap0` recheck A* node expansions by ~45–46% across the Stage 7 reference set and a held-out 270-map validation set (`examples/ablation_pruning.py`).
- Kept default `limited(..., prune=False)` 100% bit-for-bit compatible with `0.1.0` benchmark digests.

## 0.1.0 — 2026-12-19

Initial public development release.

- Standalone zero-dependency Python package (`routelab-grid`, import name `routelab`) for paired single-closure grid replanning benchmarks.
- Built-in `global`, `local`, `rule`, `ml` (bundled portable CPU tree ensemble), and `hybrid` policies plus configurable excess-distance caps (`limited`).
- Strict route validator (`endpoints`, `walls`, `4-neighbour adjacency`, and independent shortest-path reachability) and custom callback plugin interface.
- Command-line interface (`routelab demo`, `routelab run`) with CSV export and overwrite protection.
- Self-contained bilingual (`zh`/`en`) SVG route comparison renderer (`examples/render_map.py`) and deterministic 270-map evaluation protocol (`examples/study.py`).
- Automated `unittest` suite and GitHub Actions workflow across Ubuntu and Windows (Python 3.10, 3.12, 3.13) under the MIT License.
