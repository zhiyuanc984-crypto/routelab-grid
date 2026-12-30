# Fixed trips

| File | Trips | Made by |
|---|---:|---|
| `formal_trips.json.gz` | 12,790 | `make_trips.py` |
| `many_closures_trips.json.gz` | 1,280 | `make_many_closures_trips.py` |
| `improved_rivals_trips.json.gz` | 960 | `make_rival_trips.py`, without the 400 trips on which many cells change at once |

Every trip names an official map, a start and a goal. Its `events` are lists of five entries: steps since the last event, cell of the robot, cells that close, cells that reopen, and the length of the shortest route afterwards (`null` if there is none). Cells are numbered row by row, `y * width + x`. With diagonal moves a straight step has length 1000 and a diagonal one 1414.

## Licence

The trips contain information from the [2D Pathfinding Benchmarks](https://movingai.com/benchmarks/grids.html) of the Moving AI Lab, which are made available under the [Open Data Commons Attribution License (ODC-By) 1.0](https://opendatacommons.org/licenses/by/1-0/). The files in this folder and in `../results` are made available under the same licence. The programs of this repository are under the MIT License. The maps themselves are not part of this repository.

Please cite the benchmarks as N. R. Sturtevant, "Benchmarks for Grid-Based Pathfinding", *IEEE Transactions on Computational Intelligence and AI in Games* 4(2), 2012, 144–148, [doi:10.1109/TCIAIG.2012.2197681](https://doi.org/10.1109/TCIAIG.2012.2197681).
