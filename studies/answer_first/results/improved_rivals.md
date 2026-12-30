# Improved rivals, and many cells that change at once

## Improved MPGAA\*

Closed cells reopen later, as in the formal experiment. Every improved rival is compared on its own trips. Its original version ran on the same trips for comparison.

| Map type | Rival | Trips | Rival, ms | Its original version, ms | Answer-first, ms | Ratio (95 % interval) |
|---|---|---:|---:|---:|---:|---:|
| Rooms | iMPGAA\*-B | 80 | 3.68 | 3.59 | 0.408 | 0.111 (0.067 to 0.162) |
| Rooms | iMPGAA\*-B, FIFO | 80 | 3.31 | 3.27 | 0.340 | 0.103 (0.069 to 0.146) |
| Rooms | iMPGAA\* | 80 | 7.51 | 7.36 | 0.312 | 0.042 (0.020 to 0.073) |
| Mazes | iMPGAA\*-B | 80 | 0.816 | 0.799 | 0.024 | 0.029 (0.023 to 0.036) |
| Mazes | iMPGAA\*-B, FIFO | 80 | 0.722 | 0.716 | 0.023 | 0.032 (0.025 to 0.040) |
| Mazes | iMPGAA\* | 80 | 2.10 | 2.07 | 0.021 | 0.010 (0.008 to 0.014) |
| Games | iMPGAA\*-B | 80 | 2.86 | 2.84 | 0.019 | 0.007 (0.005 to 0.011) |
| Games | iMPGAA\*-B, FIFO | 80 | 2.00 | 1.96 | 0.019 | 0.010 (0.005 to 0.022) |
| Games | iMPGAA\* | 80 | 2.13 | 2.09 | 0.016 | 0.008 (0.005 to 0.013) |
| Streets | iMPGAA\*-B | 80 | 12.6 | 12.5 | 0.024 | 0.002 (0.001 to 0.004) |
| Streets | iMPGAA\*-B, FIFO | 80 | 12.0 | 12.0 | 0.024 | 0.002 (0.001 to 0.004) |
| Streets | iMPGAA\* | 80 | 2.39 | 2.37 | 0.024 | 0.010 (0.007 to 0.015) |

## Many cells change at once, walls open

Before the start 5 % of the free cells get an extra obstacle. Then cells anywhere on the map change after every 50 steps, and the robot hears of all changes at once. The last column compares with the rival that is fastest on average in that row. Above one means that answer-first is slower.

| Every change | Map type | Trips | iMPGAA\*-B, ms | iMPGAA\*-B, FIFO, ms | iMPGAA\*, ms | D\* Lite, ms | answer-first, ms | Ratio to the fastest rival (95 % interval) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 closes, 1 opens | Rooms | 20 | 1.32 | 1.66 | 26.1 | 1.21 | 23.1 | 19.2 (11.1 to 45.3) |
| 1 closes, 1 opens | Mazes | 20 | 29.6 | 29.8 | 125 | 68.9 | 122 | 4.127 (2.982 to 6.278) |
| 1 closes, 1 opens | Games | 20 | 0.131 | 0.213 | 5.61 | 0.042 | 1.89 | 45.5 (1.2 to 170.6) |
| 1 closes, 1 opens | Streets | 20 | 0.137 | 0.265 | 3.55 | 0.024 | 0.074 | 3.116 (2.083 to 4.294) |
| 10 close, 10 open | Rooms | 20 | 22.2 | 22.2 | 63.1 | 21.6 | 88.2 | 4.077 (3.130 to 5.804) |
| 10 close, 10 open | Mazes | 20 | 59.7 | 59.3 | 180 | 186 | 239 | 4.032 (3.473 to 4.676) |
| 10 close, 10 open | Games | 20 | 0.665 | 1.95 | 9.51 | 3.53 | 5.64 | 8.483 (3.361 to 19.066) |
| 10 close, 10 open | Streets | 20 | 3.61 | 13.4 | 9.69 | 0.095 | 7.64 | 80.1 (6.2 to 217.0) |
| 100 close, 100 open | Rooms | 20 | 52.0 | 51.9 | 77.8 | 75.5 | 559 | 10.8 (8.5 to 13.5) |
| 100 close, 100 open | Mazes | 20 | 64.3 | 64.4 | 141 | 148 | 581 | 9.047 (7.823 to 10.207) |
| 100 close, 100 open | Games | 20 | 2.37 | 5.34 | 19.4 | 14.2 | 26.3 | 11.1 (6.4 to 18.8) |
| 100 close, 100 open | Streets | 20 | 7.34 | 47.5 | 16.1 | 3.26 | 68.2 | 20.9 (8.2 to 47.9) |
| 0.5 % close, as many open | Rooms | 20 | 91.9 | 92.3 | 59.4 | 80.1 | 4,743 | 79.8 (61.0 to 106.0) |
| 0.5 % close, as many open | Mazes | 20 | 67.5 | 67.4 | 72.8 | 52.2 | 1,951 | 37.4 (26.0 to 50.9) |
| 0.5 % close, as many open | Games | 20 | 6.19 | 11.2 | 22.6 | 35.6 | 111 | 18.0 (8.7 to 26.5) |
| 0.5 % close, as many open | Streets | 20 | 22.9 | 88.0 | 30.1 | 75.3 | 3,761 | 164.0 (96.6 to 275.6) |
| 0.5 % close, none open | Rooms | 20 | 37.9 | 36.1 | 50.5 | 316 | 18.9 | 0.525 (0.451 to 0.598) |
| 0.5 % close, none open | Mazes | 20 | 28.5 | 24.5 | 84.6 | 983 | 17.0 | 0.695 (0.662 to 0.726) |
| 0.5 % close, none open | Games | 20 | 3.18 | 7.14 | 5.92 | 35.1 | 1.68 | 0.530 (0.420 to 0.644) |
| 0.5 % close, none open | Streets | 20 | 19.4 | 74.8 | 16.2 | 97.2 | 6.88 | 0.425 (0.364 to 0.544) |
