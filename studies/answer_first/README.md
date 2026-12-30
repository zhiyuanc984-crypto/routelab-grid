# Answer-first: how long does the robot wait after a closure?

A robot follows a shortest route on a grid map, and cells close ahead of it. Until the planner has found a new shortest route, the robot does not know whether its next step is still right. This study measures the **longest such wait of every trip**. It compares `AnswerFirst` from [`routelab.planners`](../../src/routelab/planners.py) with five planners from the literature on official maps.

![Mean longest wait per trip, answer-first and five rivals on four map types](../../docs/figures/answer_first.svg)

## The planner

1. **Before the start** it searches backwards from the goal and stores for every cell the distance to the goal and the next step. The robot leaves as soon as this search has reached it. The rest of the table is filled in while the robot moves.
2. **When cells close**, it searches forward from the robot and uses the stored distances as a guide, although they are out of date. It stops at the first cell whose stored route is still intact.
3. **When cells reopen**, stored distances can be too long. The search then also considers, for every reopened cell, the shortest way that could lead through it.
4. **The table is repaired only when it pays**, after searches on the outdated table have added up to more than 1000 expanded cells, and only while the robot moves. (Searches count more if the table lacks reopened cells.) No answer waits for a repair.

*Why every answer is a shortest route.* Closures only make routes longer, so an old distance is never too long and can guide an A\* search as a lower bound. Where the stored route is intact, the old distance is exact, so the first such cell that the search reaches completes a shortest route. After a reopening the lower bound is the smaller of two values: the old distance and the least possible length of a way through a reopened cell. During the experiments every answer was also compared with an independent search.

## Results

The formal experiment has 12,790 trips with 198,314 closures. The criterion was fixed before the run: on every map type and against every rival, the mean longest wait has to be less than half as long, with the whole 95% interval below one half. All 20 comparisons meet it. These are the hardest ones:

| Map type | Hardest rival | Rival, ms | Answer-first, ms | Ratio (95% interval) |
|---|---|---:|---:|---:|
| Rooms | MPGAA\*-back, FIFO | 4.78 | 1.07 | 0.225 (0.155 to 0.285) |
| Mazes | D\* Lite | 0.273 | 0.039 | 0.143 (0.122 to 0.168) |
| Games | D\* Lite | 1.11 | 0.035 | 0.032 (0.025 to 0.042) |
| Streets | D\* Lite | 2.32 | 0.043 | 0.019 (0.015 to 0.024) |

The criterion also holds in each of the four settings alone. The hardest comparisons are 0.153 (0.121 to 0.201) for single cells, 0.168 (0.104 to 0.220) for small blocks, 0.330 (0.205 to 0.388) with diagonal moves and 0.238 (0.199 to 0.283) with cells that reopen. It holds as well if the wait lasts until the whole route is written out as a list, at worst 0.233 (0.166 to 0.292). The first route takes as long as with the fastest rival. All tables are in [`results/formal.md`](results/formal.md).

Two further experiments followed. They are smaller, and their rules were also fixed before they ran.

- **Improved rivals** ([tables](results/improved_rivals.md)). iMPGAA\* and iMPGAA\*-B update their estimates lazily when cells reopen. On 960 trips with reopening cells the hardest ratio is 0.111 (0.067 to 0.162), in rooms against iMPGAA\*-B.
- **Many closures in one trip** ([tables](results/many_closures.md)). This compares answer-first with itself without repairs. Averaged over the four map types, repairs change the longest wait by a factor of 0.766 (0.722 to 0.809) with up to 64 closures and 0.642 (0.600 to 0.682) with up to 200.

## Where it does not help

- **It is slow when walls open.** This test follows the set-up in which the improved rivals were [published](https://doi.org/10.1609/icaps.v27i1.13834): 5% of the free cells get an extra obstacle, then cells anywhere on the map change after every 50 steps. Here the robot hears of all changes at once. When as many cells opened as closed, answer-first waited 3 to 164 times as long as the fastest rival. With 0.5% of the cells closing and as many opening, its mean longest wait was 4.7 s in rooms. When cells only closed, it stayed ahead. There are two reasons. The way to a newly opened cell is only estimated, so the search looks at many more cells. And it compares each of them with every opened cell that the table does not know yet. The formal experiment rarely shows this, because only cells reopened that had closed on the same trip, mostly before the table was repaired.

  | Every change | Rooms | Mazes | Games | Streets |
  |---|---:|---:|---:|---:|
  | 1 closes, 1 opens | 19.2 (11.1 to 45.3) | 4.127 (2.982 to 6.278) | 45.5 (1.2 to 170.6) | 3.116 (2.083 to 4.294) |
  | 10 close, 10 open | 4.077 (3.130 to 5.804) | 4.032 (3.473 to 4.676) | 8.483 (3.361 to 19.066) | 80.1 (6.2 to 217.0) |
  | 100 close, 100 open | 10.8 (8.5 to 13.5) | 9.047 (7.823 to 10.207) | 11.1 (6.4 to 18.8) | 20.9 (8.2 to 47.9) |
  | 0.5% close, as many open | 79.8 (61.0 to 106.0) | 37.4 (26.0 to 50.9) | 18.0 (8.7 to 26.5) | 164.0 (96.6 to 275.6) |
  | 0.5% close, none open | 0.525 (0.451 to 0.598) | 0.695 (0.662 to 0.726) | 0.530 (0.420 to 0.644) | 0.425 (0.364 to 0.544) |

  Each entry is the longest wait of answer-first divided by that of the fastest among iMPGAA\*-B (both orders), iMPGAA\* and D\* Lite, on 20 trips. Above one means that answer-first is slower.
- **It computes more in total.** With the postponed work it needs 1.1 to 3.4 times as much computation per trip as MPGAA\*-back, and 0.6 to 2.5 times as much as the other rivals. The table is finished while the robot moves, which took 19 to 171 ms per trip.
- **The waits are short anyway.** The mean longest wait of the rivals was 0.27 to 24.7 ms, and the robot needs 100 ms for one cell. The difference lies in the occasional slow answer: in rooms, 32.6% of the trips had a wait above 10 ms with the rivals and 1.4% with answer-first.
- **Repairs did not matter in the formal experiment.** With at most 16 closures the mean longest wait was 0.244 ms with repairs and 0.249 ms without. With up to 64 closures spread along the way they only helped in rooms, and made mazes and streets 3% and 6% slower.
- **It is not always faster.** In 406 of the 12,790 trips (3.2%) answer-first waited longer than the rival, by at most 15 ms.
- **One finer comparison misses the mark.** Splitting the results by setting, rhythm, map type and rival gives 160 comparisons. One interval reaches above one half: diagonal moves in rooms with closures spread along the way, MPGAA\*-back, FIFO, 0.436 (0.298 to 0.510). This split was added after the run.
- **Reopenings alone show little or no advantage** over D\* Lite and D\* Extra Lite. In rooms the ratios were 1.488 (0.672 to 3.326) and 2.020 (0.866 to 5.626), on the other map types 0.67 to 0.79. The robot can keep walking on its old route meanwhile, so these answers do not count as waits.
- **A faster robot leaves less time for the postponed work.** Only 0.1 s per cell was tested formally. In an early trial on three maps per type, a robot with 0.02 s per cell missed the mark in one of 16 comparisons (streets, D\* Lite, ratio 0.68 instead of 0.16).
- **Closures that cut the goal off are not covered.** To find out that no route is left, answer-first has to search every cell that the robot can reach, so no advantage is to be expected.
- **Memory was not measured.** Answer-first keeps two numbers for every cell of the map, and from the first repair on a second copy of them.

**Limits of the comparison.** All planners are our own Python implementations and share the same map code. The original authors' programs were not used. The times come from one computer. [Jump Point Search](https://doi.org/10.1609/aaai.v25i1.7994), which searches from scratch, was not part of the study. There was a later small trial with C versions, on other start and goal pairs and with at most ten trips per case. When a closure filled a whole passage, Jump Point Search was 3 to 9 times faster than answer-first on game maps and about as fast on room maps, and answer-first took 0.8 times as long as MPGAA\*-back on game maps. When single cells closed in mazes, D\* Lite and D\* Extra Lite were as fast as answer-first or faster. That C code is not part of this release.

## How the experiments were done

- **Maps.** Official [Moving AI](https://movingai.com/benchmarks/grids.html) room maps (40 used), mazes (50), game maps (80) and city streets (30 scenes). Mazes with corridors one cell wide were left out, because every closure there cuts the goal off.
- **Trips.** 80 start and goal pairs per map type, drawn at random from the longest quarter of the official pairs of a map, at least 100 long. Pairs used during development were left out.
- **Home trips.** Closures that suit one planner can miss the route of another. So every rival has its own trips: the robot follows the routes of that rival, and the closures fall on them. Answer-first then gets the same closures.
- **Closures.** They appear about four cells ahead of the robot, after every step or spread along the way, at most 16 per trip, and only where a way to the goal remains.
- **Settings.** One cell closes, a small block closes (three cells in a row or two by two), diagonal moves with single cells, and cells that reopen (at most three places stay closed).
- **Wait.** From hearing of a closure until the new route and its next step are decided. If postponed work runs past that moment, the delay is added. A trip counts with its longest wait.
- **Timing.** Three rounds in random order, with rotating order of the planners. Every event counts with the median of its three times. Intervals come from drawing whole maps with replacement, 10,000 times. For streets, whole scenes are drawn.
- **Fixed in advance.** Trips, programs and rules were fixed before the timed runs. Every record carries a fingerprint of the trips and the timed programs.
- **Computer.** Intel Core i9-14900HX, Windows, Python 3.12.10, on 23 and 24 December 2026. [`results/runs.json`](results/runs.json) has the times of the runs, the fingerprints and the hashes of the files.

The rivals:

| Name | Class | Source |
|---|---|---|
| MPGAA\*-back | `GoalTreeFirst` | [Hernández & Baier 2017](https://doi.org/10.1609/icaps.v27i1.13834). With closures only it works like Tree-AA\*-Back ([2011](https://doi.org/10.65109/psmy6358)) |
| MPGAA\*-back, FIFO | `GoalTreeNearest` | The same, but cells with equal estimates are taken in the order in which they were found |
| MPGAA\* | `MultipathAdaptive` | [Hernández, Asín & Baier 2015](https://doi.org/10.1609/aaai.v29i1.9355) |
| D\* Extra Lite | `DStarExtraLite` | [Przybylski & Putz 2017](https://doi.org/10.1515/amcs-2017-0020) |
| D\* Lite | `DStarLite` | Koenig & Likhachev 2002, AAAI-02, 476–483, optimized version |
| iMPGAA\*, iMPGAA\*-B | [`improved.py`](improved.py) | [Hernández & Baier 2017](https://doi.org/10.1609/icaps.v27i1.13834) |

## What is known and what may be new

Every part of answer-first has been used before.

- A forward search that is guided by distances from before the change, and stops where a stored route is intact: Tree-AA\*-Back ([Hernández, Sun, Koenig & Meseguer 2011](https://doi.org/10.65109/psmy6358)) and compressed path databases ([Bono, Gerevini, Harabor & Stuckey 2019](https://doi.org/10.24963/ijcai.2019/167)).
- Shortest answers after a reopening without first updating everything: iMPGAA\* ([2017](https://doi.org/10.1609/icaps.v27i1.13834)) and Dynamically Pruned A\* ([van Toll & Geraerts 2015](https://doi.org/10.1109/IROS.2015.7353649)).
- Stored routes to each goal that are seldom repaired after changes: [Mahéo et al. 2021](https://doi.org/10.1609/socs.v12i1.18554).
- Searching on while the agent moves: RTD\* ([Bond, Widger, Ruml & Sun 2010](https://doi.org/10.1609/socs.v1i1.18174)), whose steps need not be optimal.
- Repairing stored routes after changes: [Verzeletti, Botea & Zanella 2019](https://doi.org/10.1609/socs.v10i1.18509) for compressed path databases, and earlier incremental searches such as Delayed D\* ([Ferguson & Stentz 2005](https://doi.org/10.1109/ROBOT.2005.1570414)).

In the literature that we searched in December 2026 we did not find the whole combination: shortest answers from an outdated table after closures and reopenings, with a full repair of the table that is started only when needed and runs only while the robot moves. That is no proof that nobody has done it.

## Run it again

~~~console
python -m pip install .
python studies/answer_first/demo.py
python studies/answer_first/report.py --check
python studies/answer_first/run.py formal MAPS outputs/formal --sample 20
python studies/answer_first/run.py formal MAPS outputs/formal_again
~~~

- `demo.py` needs no download. It lets every rival meet answer-first once on a generated map.
- `report.py --check` rebuilds all tables from the rows in `results/*.csv` in about half a minute.
- `run.py` needs the official archives in a folder `MAPS`. The twelve file names and their hashes are in [`maps.py`](maps.py). Download them from `https://movingai.com/benchmarks/SET/SET-map.zip` and `SET-scen.zip`, with `room`, `maze`, `dao`, `bg512`, `wc3maps512` and `street` as `SET`. `--sample 20` only checks answers. The full formal run took over four hours. Your times will differ, and a changed ranking is possible.
- `make_trips.py MAPS OUTPUT --per-kind 80 --measure longest_decided` makes the formal trips again. Compile `tools/oracle.c` first (`gcc -O2 -shared -fPIC -o tools/liboracle.so tools/oracle.c -lm`), or it takes far longer. Compressed bytes can depend on the Python version, so compare the `content_sha256` in `runs.json` with the hash of the decompressed file.

| File | Content |
|---|---|
| `data/` | The fixed trips, with their own [licence notice](data/README.md) |
| `results/*.csv` | One row per trip and planner, all times in nanoseconds |
| `results/*.md` | All tables, written by `report.py` |
| `results/runs.json` | Computer, dates, fingerprints and hashes |
| `run.py`, `replay.py`, `maps.py` | Timing |
| `trips.py`, `make_*.py`, `tools/oracle.c` | How the trips were made |
| `improved.py` | The improved MPGAA\* variants |
| `report.py`, `figure.py`, `demo.py` | Tables, figure, quick look |

What is not here: the raw times of every round (76 MB) and the 400 trips on which many cells change at once (`make_rival_trips.py` makes them again). The hashes of the raw files are in `runs.json`. The fingerprint of the many-closures run also covers two programs, `choice.py` and `walk.py`, and slightly extended copies of `replay.py` and `maps.py`. They belong to a separate experiment on another question that ran in the same session and is not part of this release. `planners.py` was the same file in all three runs.
