# Experimental scope and provenance

## Software, bundled model, and incremental D* Lite baseline

The grid search and six-probe geometric bypass routines derive from Route Lab Stage 5. The portable 96-tree representation (`src/routelab/selector.json`) and 35-feature integer extractor (`src/routelab/_model.py`) derive from Stage 6 so inference runs directly on any CPU without bundling training dependencies.

The tree ensemble was fitted offline with XGBoost 3.1.3 on 9,000 synthetic `31x19` grid closure events and selected on a separate validation set of 1,800 events (three leads per map, 96 trees, maximum depth 4, decision threshold `0.35`). During training, a positive label indicated that trying local repair first yielded fewer A* pops plus an experimental penalty of 4 search units per extra step (counting full-search fallback on local failure). That weight of 4 was an exploratory heuristic rather than a physical time or energy conversion. The distance-capped planner (`limited`) applies a post-hoc mathematical lower-bound check without retraining the model. Model scores are uncalibrated.

**Origin of `cap0p`.** Its recheck stops when it reaches the open part of the route used before the closure, because the remaining distance there is still exact. Path-Adaptive A* introduced this reusable route: Hernández, C., Meseguer, P., Sun, X. & Koenig, S. (2009), *Path-Adaptive A\* for Incremental Heuristic Search in Unknown Terrain*, ICAPS-09, 358–361. Earlier versions of this repository did not cite it. `cap0p` adds an upper bound from a local patch and keeps no heuristic values between closures.

**Two procedures share the name.** Experiments A, B and D and the baseline study use `limited(event, max_extra=0, prune=True)`, which first consults the bundled selector and may answer with a plain full A* search. Experiment C uses `general_cap0p`, which has neither step. Their timings should not be compared with each other.

`src/routelab/_dstar.py` implements the optimized D* Lite algorithm of Koenig, S. & Likhachev, M. (2002), *D\* Lite*, AAAI-02, 476–483, specialized to four-connected unit-cost occupancy grids with deterministic tie-breaking and pre-closure snapshot cloning so paired `--lead` events on a shared map do not contaminate one another's search trees. `src/routelab/motion.py` generalizes both suffix-absorbing `cap0p` and D* Lite (`GeneralDStarTrip`) to multi-cell obstacle clusters (`single`, `bar3`, `box2x2`) and 8-connected no-corner-cutting octile motion using exact integer costs (`1000` cardinal, `1414` diagonal) to eliminate floating-point key drift.

`src/routelab/_mpaa.py` implements Multipath Adaptive A*: Hernández, C., Baier, J. A. & Asín, R. (2014), *Making A\* Run Faster than D\*-Lite for Path-Planning in Partially Known Terrain*, ICAPS-14, 504–508. `src/routelab/_dstar_fast.py` is the same D* Lite algorithm as `_dstar.py` with inlined neighbour loops. The original file is unchanged so that saved search counts can be replayed. Timing ratios reported for experiments A, B and D use that original, slower implementation. Experiment C uses `GeneralDStarTrip`, a separate D* Lite for clusters and diagonal moves.

No third-party benchmark maps or compiled wheels are distributed in this repository. The fixed trips and the results in `studies/answer_first` are derived from official Moving AI maps and scenarios and are available under ODC-By 1.0, see their [licence notice](studies/answer_first/data/README.md). Earlier cross-checks during local prototyping used warehouse maps from Nathan Sturtevant's [Moving AI Lab MAPF benchmarks](https://www.movingai.com/benchmarks/mapf.html) (Stern, R. et al., 2019, *Multi-Agent Pathfinding: Definitions, Variants, and Benchmarks*, SoCS, 151–158) under [ODC-By 1.0](https://opendatacommons.org/licenses/by/1-0/). The check on official room maps and mazes described in the README used the [2D pathfinding benchmarks](https://movingai.com/benchmarks/grids.html) from the same site and under the same license (Sturtevant, N., 2012, *Benchmarks for Grid-Based Pathfinding*, IEEE Transactions on Computational Intelligence and AI in Games, 4(2), 144–148). Within this standalone package, `examples/detour.txt` is a synthetic `31x19` grid (`density=0.16`, `seed=2000004`) and `examples/aisle.txt` is a hand-authored corridor demonstration.

## Two-ledger comparison protocol (`examples/study_dstar.py`)

Because stateful incremental planners invest extra computation and memory before departure to build a backward search tree (`g`/`rhs`), comparing only mid-trip node updates omits pre-trip setup overhead, whereas re-initializing D* Lite from scratch at the blockage would omit incremental reuse. `examples/study_dstar.py` reports both ledgers explicitly across 270 held-out connected grids (`seed 5,000,001+`, 810 paired closures):

1. **Pre-trip setup ledger (per map):** Forward A* initial route search (required by stateless route-based policies `hybrid` and `cap0p`) versus D* Lite initial backward tree construction.
2. **Mid-trip response ledger (per event):** State updates / A* pops and cyclic-batch median wall-clock latency upon receiving the closure alert, validated against an independent reverse breadth-first search.

## Repeated closure study (`examples/study_trips.py`)

`examples/study_trips.py` starts with 30 distinct initially reachable grids per combination of width × height (31 × 19, 61 × 39, 121 × 79) and nominal wall probability (16%, 26%, 36%). The first seed is 7,000,001 plus 100,000 times the zero-based stratum index in size-major order. Every map has two schedules with up to 16 permanent closures. Each planner starts fresh on each schedule.

The simulator advances one cell on the most recent cap0p shortest path. Both methods face the same positions and closures. These choices can favor a planner whose own tied route misses the obstacle. The column `dstar_prior_hit` records membership of the closure in D* Lite's previous path. Direct blocks the fourth cell ahead. Stress tries leads 4, 3, 5, 2, 6, 1, 7, 8 in order, skipping the goal and beyond. It takes the first reachable case. If none work, the fourth cell closes and the run stops. Both schedules stop when too short to place the preferred closure. The simulator verifies both responses against breadth-first search (BFS) and checks the returned routes.

Six rounds replay the saved inputs in alternating traversal order. Each planner goes first three times per trip. Each timed call must reproduce the audited plan. Row zero measures setup through route extraction. Later rows in `times.csv` give cumulative nanoseconds, including setup. Timers exclude simulation, BFS, alert assembly, verification, file access and movement. The study uses one process and a warmed selector. Machine load can affect the results.

`--check` regenerates events and compares the CSV byte for byte. It verifies the saved cumulative clocks, planner order, hashes and summary arithmetic. Timings themselves vary between runs.

## Baseline study (`examples/study_baselines.py`)

The study reuses the 240 maps of experiment A and the 72 maps of experiment B with the same seeds and closure rules. Six procedures receive the same positions and closures: `cap0p`, two ablations of it, MPAA*, and both D* Lite implementations. `cap0p_lean` drops the selector and the plain full A* search. `suffix_search` also drops the local patch.

Each map is run with two schedules. In the first, the robot follows `cap0p`'s route, as in the other experiments. A closure can then miss the route that MPAA* or D* Lite would have taken. In the second, the robot follows MPAA*'s route, so every closure lands on it. Every answer of every planner is compared with breadth-first search. The reference run has 1,104 trips, 4 timing rounds with rotating order, and a per-call median over rounds. It ran on Linux with Python 3.13.18 on a shared cloud machine, unlike the Windows reference run of A–D.

Mean total planning time per trip in milliseconds, 256 × 256, stress closures on `cap0p`'s route, 12 maps per layout:

| Layout | `cap0p` | `DStarTrip` | `FastDStarTrip` | MPAA* |
|---|---:|---:|---:|---:|
| Warehouse | 6.8 | 57.1 | 37.6 | 3.2 |
| Rooms | 83.7 | 54.4 | 35.0 | 18.0 |
| Corridors | 4.1 | 75.4 | 49.2 | 3.5 |

Ratios of group means over all 60 groups. A value above one means that the second procedure was faster.

| Ratio | Minimum | Median | Maximum | Groups above one |
|---|---:|---:|---:|---:|
| `cap0p` / `mpaa` | 1.14 | 2.04 | 4.66 | 60 |
| `dstar` / `mpaa` | 2.19 | 4.31 | 21.41 | 60 |
| `dstar_fast` / `mpaa` | 1.55 | 3.06 | 13.98 | 60 |
| `suffix_search` / `mpaa` | 0.80 | 1.20 | 4.75 | 47 |
| `cap0p` / `cap0p_lean` | 1.08 | 1.34 | 1.93 | 60 |
| `cap0p` / `suffix_search` | 0.83 | 1.48 | 2.18 | 54 |
| `dstar` / `dstar_fast` | 1.28 | 1.37 | 1.61 | 60 |

The groups share maps across closure rules and schedules, so they are not independent replications. The per-group Wilcoxon values in the summary are exploratory and unadjusted. The study does not cover diagonal movement, multi-cell closures, reopened cells, closures far from the robot, external maps or memory use. `cap0p` stores one route, while MPAA* and D* Lite store arrays over the whole grid.

`--check` verifies the CSV hash, rebuilds the summary and replays one map per group. `--check --all` replays every trip. Timings are not repeated.

## Answer-first study (`studies/answer_first`)

The [page of the study](studies/answer_first/README.md) has the protocol, the results, the limits and the earlier work. This section records where the files come from and how they were checked.

- **Planners.** `src/routelab/planners.py` is byte for byte the file that was timed, and so is `studies/answer_first/improved.py`. All planners were written for this project after the published descriptions. Programs of the original authors were not used.
- **Runs.** The three experiments ran on 23 and 24 December 2026 on a Windows computer of the author, one after the other. The run with improved rivals was interrupted once and went on from its last record. [`results/runs.json`](studies/answer_first/results/runs.json) has the times, the computer, and the hashes of trips, programs and raw records.
- **Programs.** `run.py` and `report.py` are tidied versions of the programs that were used then. Applied to the raw records, `report.py` gives the same numbers as the original evaluation. A separate program, which shares no code with it, recomputed the quoted numbers from the raw times. The trip builders are the original files, except that `make_rival_trips.py` has a new description and `make_many_closures_trips.py` leaves out the part for another experiment.
- **Trips.** All 12,790 formal trips were built a second time from the official archives, and the content was identical. The same holds for a sample of the other two sets (16 and 44 trips).
- **Tests.** The test suite runs every planner on 301 random maps with closures and reopenings and compares each answer with a separate search. For this release the same test ran on 50,000 maps with 3.4 million answers, and every route was a shortest one. Of 20 planners that were broken on purpose, the suite catches 18. The other two never gave a wrong answer on 3,000 further maps.
- **Not included.** The raw times of every round (76 MB) are not in the repository. Neither are the trials during development, which used other start and goal pairs, and the small trial with C versions that the text mentions.

## How to interpret the four environment experiments

The standard run starts at seed 8,000,001 and uses four timing rounds. Simulation, correctness checks and travel are outside planner timers. The simulator advances one robot on the previous cap0p route. A closure may miss D* Lite's previous path when several routes have equal cost. Each map receives both planners' responses to the same closures. No future closures are provided to the planners.

The values below describe the saved reference run on Windows with Python 3.12.10. Runtime ratios describe these implementations and workloads. Repeating the experiment can change the timing, learned rule and ranking. The layouts are generated in software. Moving AI support is a separate import feature.

![Mean D* Lite time over mean cap0p time by layout and grid size](docs/figures/overview_benchmark.svg)

The figure covers the stress trips of A and B. A value above one favors `cap0p`. The first line of each cell includes all trips, and the second only those that still had a route after the final scheduled closure, with their count. D* Lite here is the original `DStarTrip`. MPAA* was not part of these experiments.

- **A · Layouts.** 240 initial grids across four layouts and three sizes each yielded a direct and a stress trip. The 480 trips had 5,225 closures. Counts for each mode share the same underlying maps. A crossover is measured only among stress trips that stayed connected through the limit.
- **B · Large maps.** 72 additional stress trips used structured layouts at 201 × 129 and 256 × 256. Of 1,063 closures, 19 ended a trip with no path. The scaling plot also displays smaller grids from A. At 256 × 256 the corridor ratio of mean D* Lite time to mean cap0p time was 18.27 across all 12 trips and 8.98 among the four still connected after 16 closures. The remaining eight trips include the cost of proving disconnection. Filtering by outcome changes the set of maps and cannot isolate that cost by itself.
- **C · Motion and obstacles.** 36 grids of 121 × 79 cells each supplied five movement and obstacle combinations. Of 1,858 closures, 1,724 left a path and 134 disconnected the goal. Each reachable response was checked against Dijkstra. A three-cell bar and a 2 × 2 block specify maximum footprints. Actual added walls depend on existing obstructions, grid edges and protected cells. Replay reports their frequencies.
- **D · Pre-trip selection.** The program fits a cost-sensitive decision tree with a maximum depth of three. Training and test seeds start at offsets 500,000 and 900,000 respectively. The saved run used 707 training tasks and 694 test tasks on 156 held-out grids. Each map supplies a direct task plus available stress prefixes at horizons 1, 4, 8 and 16. A terminal failure can occur at a requested horizon. The default advisory tree matches the saved reference tree. New fits stay in the study output.

### Timing and interpretation

For A–C the study first takes a per-trip median across alternating timing rounds. It then reports means across trips. Each total covers setup and all responses up to the stopping point. A failed attempt counts in the main comparison. An additional direct comparison in A excludes that last call for disconnected trips only. A trip reaching the requested count on the same event that disconnects it is classified as disconnected. Excess distance refers to optimal remaining cost at one alert. It cannot predict the shortest route over future closures.

In D, measured overhead includes feature extraction and the learned decision. The comparison charges this same amount to the hand rule as an estimate. Fixed policies do not incur it. Across all held-out tasks, fixed cap0p took 2,827.37 ms and the learned selector took 3,172.05 ms. The 344.68 ms difference combines 98.59 ms of selection overhead and 246.09 ms from different planner choices. Selection is advisory.

Multiple tasks from one grid share planning work. The report therefore first averages each method's task costs within each test map and gives each map equal weight. The mean of paired map differences and its 95% bootstrap interval count maps as sampling units. Task totals describe the observed workload. The original task-level tests remain in the machine-readable summary for compatibility and cannot establish independent evidence across tasks. Two-sided Wilcoxon values use a normal approximation with tie and continuity corrections. The comparisons are exploratory and unadjusted for multiplicity.

### Reproduction limits

The CSVs contain per-trip medians and work counts, not raw timings for every round or all path coordinates. The checker verifies stored CSV hashes, key arithmetic, cumulative curve endpoints and crossover consistency. Interior timing points cannot be recovered individually from the CSVs. Replay reconstructs A–C from seeds and settings, then checks stopping conditions, search counts, route validity and current minimum cost. The octile check also uses a separate reverse Dijkstra implementation. Equivalent shortest paths can differ.

## AI usage disclosure

The project owner chose to prioritize excess distance while tracking search effort and failures. OpenAI Codex and Google Gemini assisted during development. Assistance included implementation, detailed experimental procedures, test execution, result analysis, visualizations and documentation. Codex also revised the offline report, added replay and checked the saved outputs. For version 0.5.0, Anthropic Claude searched for related algorithms and proposed MPAA* as a baseline. It wrote the MPAA* and inlined D* Lite implementations, the baseline study, its figure and its tests, and it drafted the changes to this file, the README and the change log. It also designed and ran the check on official maps.

On 22 December 2026 the author ran the release candidate's test suite and the check of its saved baseline results on Windows, and approved the release on the basis of a Chinese summary of the main conclusions and of this disclosure. A line-by-line review of the new code by the author has not been recorded.

For version 0.6.0, the author decided to develop a new planner and chose answer-first among several proposals. The author also set the success criterion, the map types, the four settings, the number of start and goal pairs and the definition of a wait, chose to repair the table only when needed, approved the two further experiments, ran all three on their own computer, and decided to report the weak spots openly. Anthropic Claude made the proposals and searched the literature. Before the runs it filled in the remaining rules, among them the 95% interval, the rivals, the home trips and the placement of the closures. It wrote the planners, the trip builders, the runners, the analysis, the tests, the figure and the text. On 30 December 2026 the author approved the publication on the basis of a Chinese summary of the contents, the weak spots and this disclosure. A line-by-line review of the new code by the author has not been recorded.
