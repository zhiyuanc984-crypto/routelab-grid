# Contributing and support

Contributions, bug reports, and methodological feedback are welcome through **GitHub Issues** and **Pull Requests** on this repository. All collaboration and support are conducted asynchronously in writing; no live calls or meetings are required.

## Environment and checks

Before opening a pull request, install the package in a clean Python 3.10+ environment and run the verification suite from the repository root:

~~~console
python -m pip install .
python -I -m unittest discover -s tests -v
python -I -m routelab demo --lead 1 4 8 --max-extra 0 2 --prune --dstar --csv smoke.csv
python -I examples/custom.py
python -I examples/study_environments.py env_smoke --fast
python -I examples/plot_figures.py env_smoke env_smoke/figures
python -I examples/study_baselines.py baseline_smoke --fast
python -I examples/study_baselines.py baseline_smoke --check
python -I studies/answer_first/demo.py
python -I studies/answer_first/report.py --check
~~~

`src/routelab/planners.py` and the programs, trips and results in `studies/answer_first` belong to recorded runs, and tests compare their hashes. Put a changed planner into a new file.

Keep examples deterministic and free of machine-specific paths. The core `routelab` package must remain runnable on a standard CPU using only the Python standard library.

## Reporting bugs

When filing an issue, please include:

1. Your operating system and Python version (`python --version`).
2. A minimal ASCII map (`S`, `G`, `.`, `#`) or a Moving AI `.map` file that you have permission to share publicly, along with the command and flags you used (for example `--block`, `--lead`, `--diagonal`, `--cluster`).
3. Expected versus observed outputs (do not attach private data or credentials).

## Proposing new policies, terrains or metrics

When proposing a replanning policy, map generator or cost metric:

1. State the exact information available to the planner at alert time and how pre-search probes, node expansions, and fallback searches are counted.
2. Add unit tests under `tests/` verifying path legality and distance invariants against an independent shortest-path oracle (breadth-first search for 4-connected unit costs, Dijkstra for 8-connected or multi-cell cases), including unreachable post-closure cases.
3. Keep hardware-dependent wall-clock timing scripts separate from deterministic unit-test assertions.
