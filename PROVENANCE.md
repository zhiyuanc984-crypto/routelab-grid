# Experimental scope and provenance

## Software, bundled model, and incremental D* Lite baseline

The grid search and six-probe geometric bypass routines derive from Route Lab Stage 5. The portable 96-tree representation (`src/routelab/selector.json`) and 35-feature integer extractor (`src/routelab/_model.py`) derive from Stage 6 so inference runs directly on any CPU without bundling training dependencies.

The tree ensemble was fitted offline with XGBoost 3.1.3 on 9,000 synthetic `31x19` grid closure events and selected on a separate validation set of 1,800 events (three leads per map, 96 trees, maximum depth 4, decision threshold `0.35`). During training, a positive label indicated that trying local repair first yielded fewer A* pops plus an experimental penalty of 4 search units per extra step (counting full-search fallback on local failure). That weight of 4 was an exploratory heuristic rather than a physical time or energy conversion. The distance-capped planner (`limited`) applies a post-hoc mathematical lower-bound check without retraining the model. Model scores are uncalibrated.

`src/routelab/_dstar.py` implements the optimized D* Lite algorithm of Koenig, S. & Likhachev, M. (2002), *D\* Lite*, AAAI-02, 476–483, specialized to four-connected unit-cost occupancy grids with deterministic tie-breaking and pre-closure snapshot cloning so paired `--lead` events on a shared map do not contaminate one another's search trees.

No third-party benchmark maps, external datasets, or compiled wheels are distributed in this repository. Earlier cross-checks during local prototyping used warehouse maps from Nathan Sturtevant's [Moving AI Lab MAPF benchmarks](https://www.movingai.com/benchmarks/mapf.html) (Stern, R. et al., 2019, *Multi-Agent Pathfinding: Definitions, Variants, and Benchmarks*, SoCS, 151–158) under [ODC-By 1.0](https://opendatacommons.org/licenses/by/1-0/). Within this standalone package, `examples/detour.txt` is a synthetic `31x19` grid (`density=0.16`, `seed=2000004`) and `examples/aisle.txt` is a hand-authored corridor demonstration.

## Two-ledger comparison protocol (`examples/study_dstar.py`)

Because stateful incremental planners invest extra computation and memory before departure to build a backward search tree (`g`/`rhs`), comparing only mid-trip node updates omits pre-trip setup overhead, whereas re-initializing D* Lite from scratch at the blockage would omit incremental reuse. `examples/study_dstar.py` reports both ledgers explicitly across 270 held-out connected grids (`seed 5,000,001+`, 810 paired closures):

1. **Pre-trip setup ledger (per map):** Forward A* initial route search (required by stateless route-based policies `hybrid` and `cap0p`) versus D* Lite initial backward tree construction.
2. **Mid-trip response ledger (per event):** State updates / A* pops and cyclic-batch median wall-clock latency upon receiving the closure alert, validated against an independent reverse breadth-first search.

## Repeated closure study

`examples/study_trips.py` starts with 30 distinct initially reachable grids per combination of width × height (31 × 19, 61 × 39, 121 × 79) and nominal wall probability (16%, 26%, 36%). The first seed is 7,000,001 plus 100,000 times the zero-based stratum index in size-major order. Every map has two schedules with up to 16 permanent closures. Each planner starts fresh on each schedule.

The simulator advances one cell on the most recent cap0p shortest path. Both methods face the same positions and closures. These choices can favor a planner whose own tied route misses the obstacle. The column `dstar_prior_hit` records membership of the closure in D* Lite's previous path. Direct blocks the fourth cell ahead. Stress tries leads 4, 3, 5, 2, 6, 1, 7, 8 in order, skipping the goal and beyond. It takes the first reachable case. If none work, the fourth cell closes and the run stops. Both schedules stop when too short to place the preferred closure. The simulator verifies both responses against breadth-first search (BFS) and checks the returned routes.

Six rounds replay the saved inputs in alternating traversal order. Each planner goes first three times per trip. Each timed call must reproduce the audited plan. Row zero measures setup through route extraction. Later rows in `times.csv` give cumulative nanoseconds, including setup. Timers exclude simulation, BFS, alert assembly, verification, file access and movement. The study uses one process and a warmed selector. Machine load can affect the results.

For each planner the report shows the median across rounds of the mean cumulative time over the specified maps. Direct includes each trip to its stopping point. A secondary calculation drops only the final failed invocation on disconnected trips. Stress curves use a fixed subset that remains connected through the limit. This favors more open maps. A first lead is the earliest positive closure count with a lower displayed group statistic (computed to 0.001 microseconds). A sustained lead covers every remaining measured point. Neither implies future performance. Per-map wins use the median paired difference in nanoseconds across rounds, with ties excluded from wins. Rounds share maps and alerts within one journey are dependent.

`--check` regenerates events and compares the CSV byte for byte. It verifies the saved cumulative clocks, planner order, hashes and summary arithmetic. Timings themselves vary between runs.

## AI usage disclosure

The research problem, excess-detour evaluation criteria, two-ledger and repeated-closure experimental comparison designs, and verification of deterministic outputs were defined and conducted by the human author (Zhiyuan Cheng). Generative AI tools (OpenAI Codex and Google Gemini) were used to generate the Python source code, test scripts, interactive HTML report templates, and initial English documentation drafts.
