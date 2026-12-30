# Many closures in one trip

The longest wait of answer-first divided by the longest wait of the same planner without repair. Below one means that repairing the distance table helps. The mean over the four map types decides.

## Up to 64 closures

| Map type | Trips | Closures per trip | With repair, ms | Without, ms | Ratio (95 % interval) |
|---|---:|---:|---:|---:|---:|
| Rooms | 160 | 60 | 1.36 | 1.79 | 0.760 (0.701 to 0.810) |
| Mazes | 160 | 58 | 0.064 | 0.095 | 0.670 (0.592 to 0.750) |
| Games | 160 | 62 | 0.068 | 0.086 | 0.794 (0.708 to 0.875) |
| Streets | 160 | 63 | 0.100 | 0.119 | 0.838 (0.718 to 0.961) |
| **Mean of the four ratios** | 640 |  | 0.397 | 0.521 | **0.766 (0.722 to 0.809)** |

| Closures | Rooms | Mazes | Games | Streets | Mean of the four ratios |
|---|---:|---:|---:|---:|---:|
| after every step | 0.781 (0.719 to 0.850) | 0.611 (0.523 to 0.699) | 0.730 (0.642 to 0.827) | 0.809 (0.669 to 0.950) | 0.733 (0.684 to 0.783) |
| spread along the way | 0.758 (0.693 to 0.812) | 1.032 (1.008 to 1.058) | 1.002 (0.985 to 1.026) | 1.058 (1.026 to 1.095) | 0.962 (0.943 to 0.981) |

## Up to 200 closures

| Map type | Trips | Closures per trip | With repair, ms | Without, ms | Ratio (95 % interval) |
|---|---:|---:|---:|---:|---:|
| Rooms | 160 | 180 | 1.20 | 1.79 | 0.671 (0.629 to 0.715) |
| Mazes | 160 | 175 | 0.077 | 0.157 | 0.493 (0.409 to 0.592) |
| Games | 160 | 182 | 0.407 | 0.512 | 0.795 (0.687 to 0.878) |
| Streets | 160 | 186 | 0.308 | 0.506 | 0.609 (0.514 to 0.699) |
| **Mean of the four ratios** | 640 |  | 0.498 | 0.741 | **0.642 (0.600 to 0.682)** |

| Closures | Rooms | Mazes | Games | Streets | Mean of the four ratios |
|---|---:|---:|---:|---:|---:|
| after every step | 0.651 (0.539 to 0.767) | 0.442 (0.352 to 0.547) | 0.772 (0.655 to 0.851) | 0.600 (0.489 to 0.701) | 0.616 (0.562 to 0.667) |
| spread along the way | 0.674 (0.626 to 0.721) | 0.960 (0.906 to 1.013) | 0.812 (0.657 to 0.933) | 0.633 (0.467 to 0.844) | 0.770 (0.711 to 0.832) |
