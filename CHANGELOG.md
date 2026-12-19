# Change log

## 0.1.0 — 2026-12-19

Initial public development release.

- Standalone zero-dependency Python package (`routelab-grid`, import name `routelab`) for paired single-closure grid replanning benchmarks.
- Built-in `global`, `local`, `rule`, `ml` (bundled portable CPU tree ensemble), and `hybrid` policies plus configurable excess-distance caps (`limited`).
- Strict route validator (`endpoints`, `walls`, `4-neighbour adjacency`, and independent shortest-path reachability) and custom callback plugin interface.
- Command-line interface (`routelab demo`, `routelab run`) with CSV export and overwrite protection.
- Self-contained bilingual (`zh`/`en`) SVG route comparison renderer (`examples/render_map.py`) and deterministic 270-map evaluation protocol (`examples/study.py`).
- Automated `unittest` suite and GitHub Actions workflow across Ubuntu and Windows (Python 3.10, 3.12, 3.13) under the MIT License.
