# Experimental scope and provenance

## Software and bundled model

The grid search and six-probe geometric bypass routines derive from Route Lab Stage 5. The portable 96-tree representation (`src/routelab/selector.json`) and 35-feature integer extractor (`src/routelab/_model.py`) derive from Stage 6 so inference runs directly on any CPU without bundling training dependencies.

The tree ensemble was fitted offline with XGBoost 3.1.3 on 9,000 synthetic `31x19` grid closure events and selected on a separate validation set of 1,800 events (three leads per map, 96 trees, maximum depth 4, decision threshold `0.35`). During training, a positive label indicated that trying local repair first yielded fewer A* pops plus an experimental penalty of 4 search units per extra step (counting full-search fallback on local failure). That weight of 4 was an exploratory heuristic rather than a physical time or energy conversion. The distance-capped planner (`limited`) applies a post-hoc mathematical lower-bound check without retraining the model. Model scores are uncalibrated.

No third-party benchmark maps, external datasets, or compiled wheels are distributed in this repository. Earlier cross-checks during local prototyping used warehouse maps from Nathan Sturtevant's [Moving AI Lab MAPF benchmarks](https://www.movingai.com/benchmarks/mapf.html) (Stern, R. et al., 2019, *Multi-Agent Pathfinding: Definitions, Variants, and Benchmarks*, SoCS, 151–158) under [ODC-By 1.0](https://opendatacommons.org/licenses/by/1-0/). Within this standalone package, `examples/detour.txt` is a synthetic `31x19` grid (`density=0.16`, `seed=2000004`) and `examples/aisle.txt` is a hand-authored corridor demonstration.

## Exploratory 270-map comparison protocol

The primary distance outcome in `examples/study.py` is total excess moves above the post-closure shortest path across reachable alerts, with unreachable alerts tallied separately. Secondary metrics include maximum excess moves, exact-optimum count, distance-cap rechecks, failed-patch retries, total A* pops, occupancy probes, and local CPU wall-clock time. Every compared strategy receives identical `Alert` objects.

- **Map generation:** Generate 30 initially connected grids for each pair of size (`31x19`, `61x39`, `121x79`) and pre-conditioning wall probability (`0.16`, `0.26`, `0.36`), starting from seed `2000001 + 100000 * group_index` in row-major order and skipping disconnected draws.
- **Paired closures:** Cycle closure fractions (`1/3`, `1/2`, `2/3` of initial path length, rounded down) across accepted grids and evaluate leads `(1, 4, 8)` on the same blocked cell (`270` maps, `810` correlated events).
- **Verification:** An independent reverse breadth-first search checks initial and post-closure distances. The excess-distance guarantee of `limited` holds specifically for single-cell insertions on initially shortest four-neighbour unit-cost paths.
- **Timing protocol:** Warm up each timed planner once over all events, then rotate planner execution order across six cyclic batches and report the median of batch means (excluding map loading, initial route planning, oracle verification, HTML rendering, and physical robot motion).
- **Limitations:** Results reflect synthetic four-connected grids with fixed endpoint placement and single permanent closures. The bundled selector was trained only on `31x19` grids.

## AI assistance disclosure

OpenAI Codex assisted in prototyping the initial algorithms, tests, synthetic experiments, and draft documentation across Stages 1–7. Google Gemini assisted in Stage 8 release packaging, visual UI verification, related-software comparison, and follow-up search-pruning experiments. The human author established the research direction—specifically prioritizing excess detour reduction and strict zero-detour guarantees—reviewed design choices, and verified deterministic test and benchmark outputs.
