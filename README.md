# Route Lab

**How much extra distance does a robot travel when its route is blocked?** Route Lab (`routelab-grid`) compares adaptive path-repair policies on paired mid-trip blockage events. Load an occupancy grid, close one cell along an initially shortest route, and compare remaining route length, occupancy probes, A* search effort, failed repair fallbacks, and global rechecks triggered by an explicit detour limit.

## Statement of need and scope

Existing Python planning frameworks serve broader settings: [PathBench](https://github.com/perfectly-balanced/PathBench) benchmarks end-to-end 2D/3D classical and PyTorch-based learned planners, [sbp-env](https://doi.org/10.21105/joss.03782) evaluates continuous-space sampling planners, [POGEMA](https://github.com/AIRI-Institute/pogema) benchmarks partially observable multi-agent reinforcement learning, and [NAMOSIM](https://doi.org/10.21105/joss.08816) plans navigation among movable obstacles.

Route Lab addresses a focused methodological gap in discrete single-agent replanning: **controlled, event-paired comparison between bounded local repair, global replanning, learned/hybrid branch selectors, and distance-capped policies**, with separate accounting for pre-search occupancy probes (`probes`), model invocations (`model_calls`), A* node expansions across retries (`nodes`), patch failures (`fallback`), and distance-bound rechecks (`over_budget`).

This software is a controlled simulation benchmark. It models one point robot, four unit-cost grid moves, an initially shortest route, a known occupancy grid, and one permanent single-cell closure per event. It has no robot hardware controller, continuous kinematics, or physical safety functions.

## Quick start

Requires **Python 3.10 or later**. Runtime execution uses only the Python standard library; the bundled decision-tree selector runs on a standard CPU without NumPy, PyTorch, XGBoost, or a GPU. Building from source requires `flit_core` (fetched automatically by `pip` unless `--no-build-isolation` is used).

~~~console
python -m pip install .
python -m routelab demo --lead 1 4 8 --max-extra 0 2
python -m routelab run examples/detour.txt --lead 4 --block 12 --max-extra 0 2 --csv trial.csv
python examples/render_map.py examples/detour.txt route.html --lead 4 --block 12
python -m unittest discover -s tests -v
~~~

The distribution name is `routelab-grid` and the import package is `routelab` (CLI command: `routelab`). Output files are protected from accidental overwriting unless `--force` is passed.

**Expected result.** In `examples/detour.txt` (`--lead 4 --block 12`), `hybrid` tries bounded local repair, pops 20 cells, and returns a 34-step route. Both capped variants (`cap0`, `cap2`) trigger a full recheck of 130 cells and shorten the remaining path to 30 steps. Direct full search (`global`) takes 130 pops and 30 steps. Open `route.html` in a browser to switch between strategies and toggle English/Chinese labels. For an example where local repair already achieves the post-closure shortest distance, run `examples/aisle.txt` with `--lead 4`.

## Bring your own map

Provide a rectangular UTF-8 text file containing exactly one `S` (start), one `G` (goal), `.` (free cell), and `#` (wall), with no spaces (an optional UTF-8 BOM is accepted):

~~~text
...........
.S.......G.
..###.###..
~~~

- `--block` is a zero-based index along the initial shortest route, excluding `S` and `G` (default: midpoint rounded down).
- `--lead` specifies how many moves before the blocked cell the notification arrives (`1 <= lead <= block`).
- Maps without an initial route or internal route step are rejected with an informative error. Disconnection after the closure is recorded cleanly with empty distance fields (`reachable = 0`).
- `examples/render_map.py` renders self-contained SVG reports for grids up to 40,000 cells; the Python API and CSV exporter have no display size cap.

## Python interface

~~~python
from functools import partial
from routelab import Grid, benchmark, limited, repair, write_csv

grid = Grid.load("examples/detour.txt")


def short_notice(event):
    return repair(event, local=event.lead <= 2)


rows = benchmark(
    grid,
    case="detour",
    leads=(1, 4),
    block=12,
    custom={
        "cap0": limited,
        "cap2": partial(limited, max_extra=2),
        "short_notice": short_notice,
    },
)
write_csv(rows, "results.csv")
~~~

- `Grid.parse(text)`, `Grid.load(path)`, and `Grid.random(width, height, density, seed)` construct immutable grids. `Grid.random` uses a deterministic 32-bit linear congruential generator (`1664525`, `1013904223`) with endpoints cleared on the middle row. `Grid.to_text()` serializes back to canonical ASCII.
- `alerts(grid, leads=(1,), block=None)` computes the initial shortest route and emits immutable `Alert` instances (`walls`, `width`, `path`, `block`, `lead`, plus `start`, `goal`, `blocked_cell`). Cell IDs are row-major (`y * width + x`).
- `solve(event, policy)` runs one built-in policy (`"global"`, `"local"`, `"rule"`, `"ml"`, `"hybrid"`). `repair(event, local=True)` attempts one bounded patch with full-search fallback. `limited(event, max_extra=0, base="hybrid")` enforces a non-negative excess-distance cap relative to the pre-closure suffix lower bound.
- `benchmark(grid, leads=..., block=..., policies=..., custom=..., case=...)` runs all requested policies on identical `Alert` events and validates every returned `Plan` against an independent shortest-path reference (checking endpoints, wall collisions, four-neighbour adjacency, and optimal reachability). Reference searches are excluded from planner cost counters.
- Custom callbacks take an `Alert` and return a `Plan(route, nodes, local=..., fallback=..., probes=..., model_calls=..., over_budget=...)`. See [`examples/custom.py`](examples/custom.py) for both a rule callback and an independent breadth-first planner.
- `write_csv(rows, path, force=False)` exports one row per event and policy.

## Policies and distance bound

A* breaks ties deterministically by `(g + h, h, cell_id)`. Local repair searches a bounding rectangle around the alert cell and the first waypoint past the closure (with a two-cell margin), splices the remaining suffix, and erases loops chronologically; failure falls back to full A*. `rule` checks for a short geometric bypass using at most six occupancy probes. `ml` extracts 35 local/route integer features for the bundled 96-tree classifier. `hybrid` skips model feature extraction and inference whenever `rule` already certifies a short bypass.

Because the initial path is shortest, its remaining suffix length $L$ from the alert cell is a lower bound on the post-closure shortest distance $L^* \ge L$. For any requested allowance $k \ge 0$, `limited(..., max_extra=k)` accepts a local repair of length at most $L + k$ and otherwise runs full A*, guaranteeing at most $k$ extra moves over $L^*$ on reachable single-closure unit-cost grids (`k = 0` guarantees exact shortest paths).

## Reproduce the 270-map distance study

~~~console
python examples/custom.py
python examples/study.py experiment
python examples/study.py experiment --check
~~~

`examples/study.py` evaluates 270 deterministic connected grids across three sizes (`31x19`, `61x39`, `121x79`), three obstacle probabilities (`0.16`, `0.26`, `0.36`), three closure positions, and three lead distances (`810` paired events, `5,670` strategy rows), cross-checked against an independent reverse breadth-first search. See [`PROVENANCE.md`](PROVENANCE.md) for full experimental provenance and scope limitations.

## License, contributing, and AI disclosure

- **License:** Released under the [MIT License](LICENSE).
- **Documentation:** [Contributing and support](CONTRIBUTING.md) · [Change log](CHANGELOG.md) · [Experimental provenance and data attribution](PROVENANCE.md)
- **AI usage disclosure:** Generative AI tools (OpenAI Codex during prototype stages and Google Gemini during release packaging and verification) assisted with software implementation, test scaffolding, and documentation drafting. The human author defined the research scope and excess-distance evaluation priority, reviewed design trade-offs, and verified deterministic reproducibility across the test suite and benchmark protocol.
