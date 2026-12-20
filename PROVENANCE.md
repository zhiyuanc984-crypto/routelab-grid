# Experimental scope and provenance

## Software and bundled model

The grid search and six-probe geometric bypass routines derive from Route Lab Stage 5. The portable 96-tree representation (`src/routelab/selector.json`) and 35-feature integer extractor (`src/routelab/_model.py`) derive from Stage 6 so inference runs directly on any CPU without bundling training dependencies.

The tree ensemble was fitted offline with XGBoost 3.1.3 on 9,000 synthetic `31x19` grid closure events and selected on a separate validation set of 1,800 events (three leads per map, 96 trees, maximum depth 4, decision threshold `0.35`). During training, a positive label indicated that trying local repair first yielded fewer A* pops plus an experimental penalty of 4 search units per extra step (counting full-search fallback on local failure). That weight of 4 was an exploratory heuristic rather than a physical time or energy conversion. The distance-capped planner (`limited`) applies a post-hoc mathematical lower-bound check without retraining the model. Model scores are uncalibrated.

No third-party benchmark maps, external datasets, or compiled wheels are distributed in this repository. Earlier cross-checks during local prototyping used warehouse maps from Nathan Sturtevant's [Moving AI Lab MAPF benchmarks](https://www.movingai.com/benchmarks/mapf.html) (Stern, R. et al., 2019, *Multi-Agent Pathfinding: Definitions, Variants, and Benchmarks*, SoCS, 151–158) under [ODC-By 1.0](https://opendatacommons.org/licenses/by/1-0/). Within this standalone package, `examples/detour.txt` is a synthetic `31x19` grid (`density=0.16`, `seed=2000004`) and `examples/aisle.txt` is a hand-authored corridor demonstration.

## Exploratory 270-map comparison and held-out pruning validation

`examples/study.py` evaluates 270 deterministic connected grids starting from `seed 2,000,001`. `examples/ablation_pruning.py` evaluates suffix-absorbing branch-and-bound pruning (`prune=True`) both on the Stage 7 reference suite (`seed 2,000,001+`) and on an independent held-out validation suite of 270 unseen grids (`seed 5,000,001+`), verifying zero-detour optimality against an independent reverse breadth-first search across all 1,620 events.

## AI usage disclosure

The research problem, excess-detour evaluation criteria, core design trade-offs, and verification of deterministic outputs were defined and conducted by the human author (Zhiyuan Cheng). Generative AI tools (OpenAI Codex and Google Gemini) were used to generate the Python source code, test scripts, and initial English documentation drafts.
