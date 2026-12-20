# Route Lab

**How much extra distance does a robot travel when its route is blocked?** Route Lab (`routelab-grid`) compares adaptive path-repair policies on paired mid-trip blockage events. Load an occupancy grid, close one cell along an initially shortest route, and compare remaining route length, occupancy probes, A* search effort, failed repair fallbacks, and global rechecks triggered by an explicit detour limit.

## Statement of need and scope

Existing Python planning frameworks serve broader settings: [PathBench](https://github.com/perfectly-balanced/PathBench) benchmarks end-to-end 2D/3D classical and PyTorch-based learned planners, [sbp-env](https://doi.org/10.21105/joss.03782) evaluates continuous-space sampling planners, [POGEMA](https://github.com/AIRI-Institute/pogema) benchmarks partially observable multi-agent reinforcement learning, and [NAMOSIM](https://doi.org/10.21105/joss.08816) plans navigation among movable obstacles.

Route Lab addresses a focused methodological gap in discrete single-agent replanning: **controlled, event-paired comparison between bounded local repair, global replanning, learned/hybrid branch selectors, and distance-capped policies**, with separate accounting for pre-search occupancy probes (`probes`), model invocations (`model_calls`), A* node expansions across retries (`nodes`), patch failures (`fallback`), and distance-bound rechecks (`over_budget`).

This software is a controlled simulation benchmark. It models one point robot, four unit-cost grid moves, an initially shortest route, a known occupancy grid, and one permanent single-cell closure per event. It has no robot hardware controller, continuous kinematics, or physical safety functions.

## Quick start

Requires **Python 3.10 or later**. Runtime execution uses only the Python standard library; the bundled decision-tree selector runs on a standard CPU without NumPy, PyTorch, XGBoost, or a GPU. Building from source requires `flit_core`.

~~~console
python -m pip install .
python -m routelab demo --lead 1 4 8 --max-extra 0 2
python -m routelab demo --lead 1 4 8 --max-extra 0 2 --prune
python -m routelab run examples/detour.txt --lead 4 --block 12 --max-extra 0 2 --prune --csv trial.csv
python examples/render_map.py examples/detour.txt route.html --lead 4 --block 12
python -m unittest discover -s tests -v
~~~

The distribution name is `routelab-grid` and the import package is `routelab` (CLI command: `routelab`). Output files are protected from accidental overwriting unless `--force` is passed.

## Bring your own map

Provide a rectangular UTF-8 text file containing exactly one `S` (start), one `G` (goal), `.` (free cell), and `#` (wall), with no spaces:

~~~text
...........
.S.......G.
..###.###..
~~~

- `--block` is a zero-based index along the initial shortest route, excluding `S` and `G` (default: midpoint rounded down).
- `--lead` specifies how many moves before the blocked cell the notification arrives (`1 <= lead <= block`).
- `--prune` enables suffix-absorbing branch-and-bound pruning during `--max-extra` rechecks, preserving exact excess-distance bounds while terminating redundant global searches early.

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
        "cap0p": partial(limited, max_extra=0, prune=True),
        "cap2p": partial(limited, max_extra=2, prune=True),
        "short_notice": short_notice,
    },
)
write_csv(rows, "results.csv")
~~~

## Policies, distance bound, and suffix-absorbing pruning

Because the initial path is shortest, its remaining suffix length $L$ from the alert cell lower-bounds the post-closure shortest distance $L^* \ge L$, and every waypoint past the single blocked cell retains its exact optimal distance to the goal. For any allowance $k \ge 0$, `limited(..., max_extra=k, prune=True)` absorbs recheck branches as soon as they reach the unblocked suffix and halts A* immediately once the open-set lower bound certifies that the local repair already satisfies $\text{steps} \le L^* + k$ (`k = 0` guarantees exact shortest paths).

## Reproduce benchmarks

~~~console
python examples/custom.py
python examples/study.py experiment
python examples/study.py experiment --check
python examples/ablation_pruning.py ablation_results
~~~

## License and documentation

- **License:** Released under the [MIT License](LICENSE).
- **Documentation:** [Contributing and support](CONTRIBUTING.md) · [Change log](CHANGELOG.md) · [Experimental provenance and AI disclosure](PROVENANCE.md)
