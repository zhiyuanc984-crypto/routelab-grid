# Change log

## 0.6.0 — 2026-12-30

- Added `routelab.planners` with the new planner `AnswerFirst`. After a closure it answers from its last table of distances and repairs the table later, while the robot moves. Its rivals MPGAA*, MPGAA*-back, D* Extra Lite and D* Lite share the same interface. All of them accept closures, reopened cells, several cells at once and diagonal moves.
- Added the answer-first study (`studies/answer_first`) with 12,790 fixed trips on official Moving AI maps, results per trip, all tables, a runner, a figure and a demo without downloads. The mean longest wait per trip was less than half that of every rival on all four map types.
- Documented where answer-first is slow, above all when walls open.
- The trips and results of this study are available under ODC-By 1.0. The software stays under the MIT License.
- Added tests for all new planners on random maps, and for the recorded files and quoted numbers of the study.

## 0.5.0 — 2026-12-23

- Added Multipath Adaptive A* (`MPAATrip`) and an inlined D* Lite (`FastDStarTrip`). The original `DStarTrip` is unchanged.
- Added a baseline study with replay and a figure (`examples/study_baselines.py`, `examples/plot_baselines.py`). On generated maps, MPAA* had a lower mean planning time than `cap0p` and both D* Lite implementations in all 60 groups.
- Credited Path-Adaptive A* (2009) for the reusable route that `cap0p` stops on. Earlier versions did not cite it.
- Documented that two procedures are called `cap0p`, and which D* Lite implementation each of experiments A–D timed.
- Noted a first check on official 512 × 512 maps, where D* Lite was faster than MPAA* in large rooms. The check is not part of this release.
- Rewrote the README around the new comparison.
- The bilingual report now uses the run's actual measurements. It compares connected and disconnected trips, breaks down the cost of choosing a planner and gives each test map equal weight in a separate comparison.
- Added validation of saved tables and optional replay of every trip in experiments A–C. The report detects outdated figures. Running a new study over existing observations is blocked.
- Added deterministic structured robotics map generators (`warehouse_grid`, `rooms_grid`, `corridors_grid`, `make_grid`) and Moving AI Lab `.map` / `.scen` parsers (`parse_movingai`, `load_movingai`, `load_movingai_scen`), plus CLI `routelab layout`.
- Generalized replanning beyond 4-connected single-cell closures (`src/routelab/motion.py`): added multi-cell obstacle clusters (`single`, `bar3`, `box2x2`), 8-connected no-corner-cutting octile motion with exact integer costs (`1000` cardinal, `1414` diagonal), generalized suffix-absorbing `general_cap0p`, `GeneralDStarTrip`, `general_paired_trip`, independent `dijkstra_distance` oracle, and CLI `--diagonal` / `--cluster` flags on `routelab trip`.
- Added zero-dependency paired non-parametric statistics (`wilcoxon_signed_rank`, `paired_comparison` with 95% bootstrap CI) and a pre-trip cost-sensitive planner selector (`extract_grid_features`, `AutoPlannerSelector`, `recommend_planner`, CLI `routelab recommend`).
- Added the four-part Stage 11 benchmark (`examples/study_environments.py`) and pure-Python publication SVG generator (`examples/plot_figures.py`), scaling up to `256x256` structured grids and evaluating `AutoPlannerSelector` on 694 unseen held-out tasks.
- Added regression tests for earlier commands, layouts, motion rules, timing summaries and report generation.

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
