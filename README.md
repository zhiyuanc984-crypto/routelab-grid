# Route Lab

**When a road closes mid-trip, which planner finds the new shortest route with the least work?** Route Lab (`routelab-grid`) replays identical closures against several grid planners and checks every answer with an independent shortest-path search. It covers route-repair policies, the suffix-reuse planner `cap0p`, Multipath Adaptive A* (MPAA*) and D* Lite, using only the Python standard library.

![Mean planning time per trip by layout and grid size](docs/figures/baselines.svg)

**Reading the figure.** Each point is the mean planning time of a simulated trip, which is the first plan plus up to 16 responses to closures. Lower is better and the scale is logarithmic. There are 20 maps per point up to 121 × 79 and 12 above that. D* Lite here is the inlined `FastDStarTrip`. Absolute times depend on the machine.

## What the comparison shows

- **On generated maps, MPAA\* (2014) beat both `cap0p` and D\* Lite.** Its mean planning time was below that of `cap0p` and of both D* Lite implementations in all 60 groups of layout, size, closure rule and followed route. The ratio to `cap0p` was 1.14 to 4.66, median 2.04. The ratio to the inlined D* Lite was 1.55 to 13.98, median 3.06.
- **`cap0p` is not a new search principle.** It stops on the open part of the old route, as Path-Adaptive A* did in 2009. It keeps nothing else between closures, so it searches the same area again on large room maps.
- **The learned selector inside `cap0p` did not pay for itself.** Removing it, together with the plain full A* it can fall back on, lowered the mean time in all 60 groups.
- **The 2009 idea alone is a strong simple option.** A search that only stops on the open part of the old route (`suffix_search` in the study) was faster than `cap0p` in 54 groups and faster than MPAA* in 13, mostly corridors. On large room maps it was up to 4.7 times slower than MPAA*.
- **On generated maps, picking a planner per trip has little left to gain.** Knowing in advance which of MPAA*, D* Lite and `suffix_search` is fastest on each trip would save 5.0% of the time of always using MPAA* when closures follow `cap0p`'s route, and 6.7% when they follow MPAA*'s.
- **The scope is narrow.** The study covers four-way movement, permanent single-cell closures and generated maps up to 256 × 256. On the 256 × 256 room maps MPAA* beat the inlined D* Lite on only 7 of 12 maps under either schedule, so that comparison is still open.
- **Official maps give a different first picture.** A separate check used 100 [Moving AI](https://movingai.com/benchmarks/grids.html) maps of 512 × 512 cells: 40 room maps and 60 mazes, with one official start and goal each. On the 20 maps with rooms 32 or 64 cells wide, the inlined D* Lite needed 0.58 times the planning time of MPAA* (95% bootstrap interval over maps 0.40 to 0.84) and was faster on 16. On the 20 maps with smaller rooms the ratio was 1.23 (0.96 to 1.64). In mazes with corridors at least two cells wide it was 0.96 (0.91 to 1.00). This result is preliminary. The split between small and large rooms was chosen after seeing the data, and the check is not part of this release.

## Related algorithms

| Method | What it keeps between closures | In this package | Reference |
|---|---|---|---|
| Path-Adaptive A* | open part of the last route, improved heuristic values | no | [Hernández, Meseguer, Sun & Koenig 2009](https://doi.org/10.1609/icaps.v19i1.13395) |
| MPAA* | links of earlier routes, improved heuristic values | `MPAATrip` | [Hernández, Baier & Asín 2014](https://doi.org/10.1609/icaps.v24i1.13675) |
| MPGAA* | as MPAA*, for terrain where cells can also reopen | no | [Hernández, Asín & Baier 2015](https://doi.org/10.1609/aaai.v29i1.9355) |
| D* Lite | a search tree rooted at the goal | `DStarTrip`, `FastDStarTrip` | Koenig & Likhachev 2002, AAAI-02, 476–483 |
| `cap0p` | the last route | `limited`, `general_cap0p` | this package, using the reusable route of Path-Adaptive A* |

## Statement of need and scope

Existing Python planning frameworks serve broader settings: [PathBench](https://github.com/perfectly-balanced/PathBench) benchmarks end-to-end 2D/3D classical and PyTorch-based learned planners, [sbp-env](https://doi.org/10.21105/joss.03782) evaluates continuous-space sampling planners, [POGEMA](https://github.com/AIRI-Institute/pogema) benchmarks partially observable multi-agent reinforcement learning, and [NAMOSIM](https://doi.org/10.21105/joss.08816) plans navigation among movable obstacles.

Route Lab addresses a focused methodological gap in discrete single-agent replanning: **controlled, event-paired comparison between stateless route-repair selectors (`local`, `rule`, `ml`, `hybrid`), suffix-absorbing distance-capped planners (`limited`, `general_cap0p`), scratch A\* (`global`), MPAA\* (`MPAATrip`), and stateful incremental search (`dstar_planner`, `DStarTrip`, `FastDStarTrip`, `GeneralDStarTrip`)**, with independent BFS / Dijkstra shortest-path certification and pure-Python Wilcoxon signed-rank statistics.

This software is a controlled simulation benchmark. It models one point robot on a known occupancy grid (4-connected unit costs or 8-connected no-corner-cutting octile costs), an initially shortest route, and single-cell or multi-cell obstacle closures per event. It has no robot hardware controller, continuous kinematics, or physical safety functions.

## Quick start

Requires **Python 3.10 or later**. Runtime execution uses only the Python standard library; all planners, statistics, and SVG figure generators run on a standard CPU without NumPy, PyTorch, XGBoost, or a GPU. Building from source requires `flit_core`.

~~~console
python -m pip install .
python -m routelab demo --lead 1 4 8 --max-extra 0 2 --prune --dstar
python -m routelab run examples/detour.txt --lead 4 --block 12 --max-extra 0 2 --prune --dstar --csv trial.csv
python -m routelab layout warehouse --width 61 --height 39 --seed 3 --out wh.txt
python -m routelab recommend wh.txt --closures 8
python -m routelab trip wh.txt --mode stress --diagonal --cluster bar3 --csv general.csv
python -m unittest discover -s tests -v
~~~

## Structured layouts, Moving AI maps, and generalized motion

- **Structured generators (`routelab.layouts`):** Generate deterministic `random`, `warehouse`, `rooms`, and `corridors` grids via `make_grid(kind, width, height, seed=...)` or CLI `routelab layout`, scaling cleanly to `256x256` and beyond.
- **Moving AI Lab compatibility:** Load external `.map` and `.scen` benchmarks directly with `load_movingai()` and `load_movingai_scen()`, or pass a `.map` path directly to `routelab run`, `routelab trip`, or `routelab recommend`.
- **Obstacle shapes and movement**. Test `single`, `bar3` (up to three new cells) and `box2x2` (up to four). Existing walls, borders and protected endpoints can reduce the number of new walls. Four-way movement costs one per step. Eight-way movement costs 1000 per cardinal step and 1414 per diagonal step, with no corner cutting. The simulation checks both plans against Dijkstra.
- **Pre-trip selector and statistics (`routelab.selector`, `routelab.stats`):** `recommend_planner()` provides an advisory pre-departure recommendation (`cap0p` vs. `dstar`). Always using MPAA* was faster on average than either option in the baseline study. `paired_comparison()` computes two-sided Wilcoxon signed-rank $p$-values, rank-biserial effect sizes, and 95% bootstrap confidence intervals.

## Repeated closures on one trip

After installation, run these commands from the source directory. Choose new output names each time.

~~~console
python -m routelab trip examples/detour.txt --mode direct
python -m routelab trip examples/detour.txt --mode stress --limit 16 --csv trace.csv
python examples/study_environments.py env_quick --fast
python examples/study_environments.py env_quick --check
python examples/plot_figures.py env_quick env_quick/figures
python examples/render_stage11.py env_quick env_quick/figures env_quick/index.html
~~~

Open `env_quick/index.html` offline. Use the quick run to check the installation. In panel B, switch between all trips, connected trips and disconnected trips. Panel D separates planning choices from the cost of making those choices. Check the [study protocol](PROVENANCE.md) before interpreting the results.

Use a new directory for each study. The default run below uses 240 maps in A, 72 larger maps in B, 180 trips in C and a separate test split in D. Each test map can yield several tasks. The study uses generated maps. You can supply external grids separately using the importers above.

~~~python
from routelab import make_grid, general_paired_trip, paired_comparison

grid = make_grid("warehouse", 61, 39, seed=7)
trip = general_paired_trip(grid, move=1, lead=4, mode="stress", diagonal=True, cluster="bar3")
print(trip.closures, trip.stop)
for step in trip.steps[1:]:
    print(step.blocked, step.optimum_cost, step.cap.nodes, step.dstar.nodes)
~~~

- **Direct** closes the target cell(s) four moves ahead by default. All trips count, including the last attempt when no path remains.
- **Stress** preserves connectivity when possible by adjusting the warning distance. The stop codes are `disconnected` (no route remains), `too_short` (insufficient remaining route length), and `limit` (reached the requested closure count while connected).

## Bring your own map

Provide a rectangular UTF-8 text file containing `S` (start), `G` (goal), `.` (free cell), and `#` (wall) with no spaces, or pass a standard Moving AI `.map` file:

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

Use a planner with memory for a whole trip:

~~~python
from routelab import MPAATrip, make_grid

planner = MPAATrip(make_grid("warehouse", 61, 39, seed=7))
route = planner.initial_plan().route
plan = planner.advance(route[1], route[5])  # the robot is at route[1] and route[5] has closed
print(len(plan.route) - 1, plan.nodes)
~~~

`FastDStarTrip` and `DStarTrip` have the same calls. These classes accept closures only. Reopening a cell needs a different algorithm, such as MPGAA* for MPAA*.

## Reproduce benchmarks

~~~console
python examples/custom.py
python examples/study.py experiment
python examples/ablation_pruning.py ablation_results
python examples/study_dstar.py dstar_results
python examples/study_trips.py trip_results
python examples/study_environments.py env_results
python examples/study_environments.py env_results --check
python examples/replay_environments.py env_results
python examples/plot_figures.py env_results env_results/figures
python examples/render_stage11.py env_results env_results/figures env_results/index.html
python examples/study_baselines.py baseline_results
python examples/study_baselines.py baseline_results --check --all
python examples/plot_baselines.py baseline_results baseline_results/baselines.svg
~~~

The check validates CSV hashes and recalculates reported quantities from the saved rows. It replays a sample of A–C. The separate replay command checks all A–C trips by default. Neither step repeats timing measurements. Keep the JSON, all four CSVs and the matching SVGs together for regeneration. The generated HTML can be shared on its own.

## License and documentation

- **License:** Released under the [MIT License](LICENSE).
- **Documentation:** [Contributing and support](CONTRIBUTING.md) · [Change log](CHANGELOG.md) · [Experimental provenance and AI disclosure](PROVENANCE.md)
