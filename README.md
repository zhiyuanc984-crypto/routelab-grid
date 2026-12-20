# Route Lab

**How much extra distance does a robot travel when its route is blocked—and when does stateless local repair outperform stateful incremental search?** Route Lab (`routelab-grid`) compares adaptive path-repair policies and incremental D* Lite on paired mid-trip blockage events. Load an occupancy grid, close one cell along an initially shortest route, and compare remaining route length, occupancy probes, search effort, failed repair fallbacks, pruned distance-cap rechecks, and two-ledger pre-trip versus mid-trip costs.

## Statement of need and scope

Existing Python planning frameworks serve broader settings: [PathBench](https://github.com/perfectly-balanced/PathBench) benchmarks end-to-end 2D/3D classical and PyTorch-based learned planners, [sbp-env](https://doi.org/10.21105/joss.03782) evaluates continuous-space sampling planners, [POGEMA](https://github.com/AIRI-Institute/pogema) benchmarks partially observable multi-agent reinforcement learning, and [NAMOSIM](https://doi.org/10.21105/joss.08816) plans navigation among movable obstacles.

Route Lab addresses a focused methodological gap in discrete single-agent replanning: **controlled, event-paired comparison between stateless route-repair selectors (`local`, `rule`, `ml`, `hybrid`), suffix-absorbing distance-capped planners (`limited`), scratch A* (`global`), and stateful incremental search (`dstar_planner`, Koenig & Likhachev's D* Lite)**, using only the Python standard library.

This software is a controlled simulation benchmark. It models one point robot, four unit-cost grid moves, an initially shortest route, a known occupancy grid, and one permanent single-cell closure per event. It has no robot hardware controller, continuous kinematics, or physical safety functions.

## Quick start

Requires **Python 3.10 or later**. Runtime execution uses only the Python standard library; the bundled decision-tree selector and D* Lite planner run on a standard CPU without NumPy, PyTorch, XGBoost, or a GPU. Building from source requires `flit_core`.

~~~console
python -m pip install .
python -m routelab demo --lead 1 4 8 --max-extra 0 2 --prune --dstar
python -m routelab run examples/detour.txt --lead 4 --block 12 --max-extra 0 2 --prune --dstar --csv trial.csv
python examples/render_map.py examples/detour.txt route.html --lead 4 --block 12 --dstar
python -m unittest discover -s tests -v
~~~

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
- `--dstar` adds stateful incremental D* Lite with per-alert snapshot isolation so paired `--lead` runs never leak state.

## Python interface

~~~python
from functools import partial
from routelab import Grid, benchmark, dstar_planner, limited, write_csv

grid = Grid.load("examples/detour.txt")
rows = benchmark(
    grid,
    case="detour",
    leads=(1, 4),
    block=12,
    custom={
        "cap0p": partial(limited, max_extra=0, prune=True),
        "dstar": dstar_planner(grid),
    },
)
write_csv(rows, "results.csv")
~~~

## Reproduce benchmarks

~~~console
python examples/custom.py
python examples/study.py experiment
python examples/ablation_pruning.py ablation_results
python examples/study_dstar.py dstar_results
~~~

## License and documentation

- **License:** Released under the [MIT License](LICENSE).
- **Documentation:** [Contributing and support](CONTRIBUTING.md) · [Change log](CHANGELOG.md) · [Experimental provenance and AI disclosure](PROVENANCE.md)
