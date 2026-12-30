# Formal experiment

Below one half with the whole interval in 20 of 20 comparisons of map type and rival.

The wait lasts from hearing of a closure until the new route and its next step are decided. A trip counts with its longest wait. Milliseconds are means over the trips. Every rival is compared on its own trips: the robot follows the rival's route, and the closures fall on it.

## Hardest rival on each map type

| Map type | Rival | Rival, ms | Answer-first, ms | Ratio (95 % interval) |
|---|---|---:|---:|---:|
| Rooms | MPGAA\*-back, FIFO | 4.78 | 1.07 | 0.225 (0.155 to 0.285) |
| Mazes | D\* Lite | 0.273 | 0.039 | 0.143 (0.122 to 0.168) |
| Games | D\* Lite | 1.11 | 0.035 | 0.032 (0.025 to 0.042) |
| Streets | D\* Lite | 2.32 | 0.043 | 0.019 (0.015 to 0.024) |

## Hardest comparison in each setting

| Setting | Map type | Rival | Ratio (95 % interval) |
|---|---|---|---:|
| one cell | Mazes | D\* Lite | 0.153 (0.121 to 0.201) |
| small block | Rooms | MPGAA\*-back, FIFO | 0.168 (0.104 to 0.220) |
| diagonal moves | Rooms | MPGAA\*-back, FIFO | 0.330 (0.205 to 0.388) |
| cells reopen | Mazes | D\* Lite | 0.238 (0.199 to 0.283) |

## All rivals

| Map type | Rival | Trips | Rival, ms | Answer-first, ms | Ratio (95 % interval) | Trips where slower |
|---|---|---:|---:|---:|---:|---:|
| Rooms | MPGAA\*-back | 640 | 4.84 | 0.895 | 0.185 (0.134 to 0.235) | 0.5% |
| Rooms | MPGAA\*-back, FIFO | 640 | 4.78 | 1.07 | 0.225 (0.155 to 0.285) | 0.8% |
| Rooms | MPGAA\* | 640 | 12.5 | 0.733 | 0.059 (0.036 to 0.085) | 0.0% |
| Rooms | D\* Extra Lite | 640 | 17.9 | 0.814 | 0.045 (0.028 to 0.069) | 4.5% |
| Rooms | D\* Lite | 640 | 24.7 | 0.764 | 0.031 (0.020 to 0.042) | 8.8% |
| Mazes | MPGAA\*-back | 638 | 1.41 | 0.038 | 0.027 (0.020 to 0.037) | 0.0% |
| Mazes | MPGAA\*-back, FIFO | 638 | 1.02 | 0.039 | 0.038 (0.028 to 0.049) | 0.0% |
| Mazes | MPGAA\* | 638 | 3.12 | 0.037 | 0.012 (0.009 to 0.015) | 0.0% |
| Mazes | D\* Extra Lite | 638 | 8.16 | 0.040 | 0.005 (0.004 to 0.005) | 0.8% |
| Mazes | D\* Lite | 638 | 0.273 | 0.039 | 0.143 (0.122 to 0.168) | 4.4% |
| Games | MPGAA\*-back | 640 | 3.45 | 0.033 | 0.010 (0.007 to 0.013) | 0.0% |
| Games | MPGAA\*-back, FIFO | 640 | 2.58 | 0.036 | 0.014 (0.011 to 0.019) | 0.0% |
| Games | MPGAA\* | 640 | 2.60 | 0.032 | 0.012 (0.009 to 0.017) | 0.0% |
| Games | D\* Extra Lite | 640 | 5.47 | 0.036 | 0.007 (0.005 to 0.009) | 2.7% |
| Games | D\* Lite | 640 | 1.11 | 0.035 | 0.032 (0.025 to 0.042) | 11.2% |
| Streets | MPGAA\*-back | 640 | 12.4 | 0.044 | 0.004 (0.002 to 0.006) | 0.0% |
| Streets | MPGAA\*-back, FIFO | 640 | 10.5 | 0.043 | 0.004 (0.003 to 0.007) | 0.0% |
| Streets | MPGAA\* | 640 | 6.46 | 0.049 | 0.008 (0.005 to 0.011) | 0.2% |
| Streets | D\* Extra Lite | 640 | 24.0 | 0.046 | 0.002 (0.001 to 0.003) | 6.2% |
| Streets | D\* Lite | 640 | 2.32 | 0.043 | 0.019 (0.015 to 0.024) | 23.4% |

## By setting

| Setting | Map type | Rival | Trips | Rival, ms | Answer-first, ms | Ratio (95 % interval) | Trips where slower |
|---|---|---|---:|---:|---:|---:|---:|
| one cell | Rooms | MPGAA\*-back | 160 | 3.14 | 0.379 | 0.121 (0.089 to 0.155) | 0.0% |
| one cell | Rooms | MPGAA\*-back, FIFO | 160 | 3.20 | 0.430 | 0.134 (0.095 to 0.174) | 0.6% |
| one cell | Rooms | MPGAA\* | 160 | 7.52 | 0.316 | 0.042 (0.027 to 0.062) | 0.0% |
| one cell | Rooms | D\* Extra Lite | 160 | 17.6 | 0.418 | 0.024 (0.014 to 0.035) | 7.5% |
| one cell | Rooms | D\* Lite | 160 | 23.0 | 0.436 | 0.019 (0.012 to 0.027) | 11.2% |
| one cell | Mazes | MPGAA\*-back | 160 | 1.31 | 0.028 | 0.022 (0.016 to 0.030) | 0.0% |
| one cell | Mazes | MPGAA\*-back, FIFO | 160 | 0.982 | 0.031 | 0.032 (0.023 to 0.042) | 0.0% |
| one cell | Mazes | MPGAA\* | 160 | 2.22 | 0.027 | 0.012 (0.010 to 0.016) | 0.0% |
| one cell | Mazes | D\* Extra Lite | 160 | 6.88 | 0.031 | 0.005 (0.004 to 0.005) | 1.2% |
| one cell | Mazes | D\* Lite | 160 | 0.201 | 0.031 | 0.153 (0.121 to 0.201) | 6.2% |
| one cell | Games | MPGAA\*-back | 160 | 3.51 | 0.025 | 0.007 (0.005 to 0.010) | 0.0% |
| one cell | Games | MPGAA\*-back, FIFO | 160 | 2.68 | 0.029 | 0.011 (0.008 to 0.015) | 0.0% |
| one cell | Games | MPGAA\* | 160 | 2.01 | 0.025 | 0.012 (0.009 to 0.018) | 0.0% |
| one cell | Games | D\* Extra Lite | 160 | 5.24 | 0.029 | 0.006 (0.004 to 0.009) | 5.0% |
| one cell | Games | D\* Lite | 160 | 0.648 | 0.028 | 0.043 (0.032 to 0.062) | 20.0% |
| one cell | Streets | MPGAA\*-back | 160 | 12.5 | 0.031 | 0.002 (0.002 to 0.004) | 0.0% |
| one cell | Streets | MPGAA\*-back, FIFO | 160 | 12.3 | 0.033 | 0.003 (0.002 to 0.005) | 0.0% |
| one cell | Streets | MPGAA\* | 160 | 3.25 | 0.039 | 0.012 (0.009 to 0.015) | 0.0% |
| one cell | Streets | D\* Extra Lite | 160 | 21.7 | 0.032 | 0.001 (0.001 to 0.003) | 10.0% |
| one cell | Streets | D\* Lite | 160 | 1.30 | 0.033 | 0.025 (0.018 to 0.035) | 35.0% |
| small block | Rooms | MPGAA\*-back | 160 | 4.17 | 0.556 | 0.133 (0.089 to 0.172) | 0.0% |
| small block | Rooms | MPGAA\*-back, FIFO | 160 | 4.87 | 0.820 | 0.168 (0.104 to 0.220) | 0.6% |
| small block | Rooms | MPGAA\* | 160 | 8.24 | 0.529 | 0.064 (0.022 to 0.129) | 0.0% |
| small block | Rooms | D\* Extra Lite | 160 | 20.5 | 0.686 | 0.033 (0.016 to 0.055) | 1.2% |
| small block | Rooms | D\* Lite | 160 | 27.8 | 0.682 | 0.025 (0.012 to 0.039) | 1.2% |
| small block | Mazes | MPGAA\*-back | 158 | 1.60 | 0.040 | 0.025 (0.018 to 0.036) | 0.0% |
| small block | Mazes | MPGAA\*-back, FIFO | 158 | 1.17 | 0.042 | 0.036 (0.027 to 0.048) | 0.0% |
| small block | Mazes | MPGAA\* | 158 | 2.87 | 0.042 | 0.014 (0.011 to 0.019) | 0.0% |
| small block | Mazes | D\* Extra Lite | 158 | 6.97 | 0.043 | 0.006 (0.005 to 0.007) | 1.3% |
| small block | Mazes | D\* Lite | 158 | 0.361 | 0.043 | 0.119 (0.083 to 0.165) | 3.8% |
| small block | Games | MPGAA\*-back | 160 | 3.69 | 0.035 | 0.010 (0.007 to 0.013) | 0.0% |
| small block | Games | MPGAA\*-back, FIFO | 160 | 3.01 | 0.038 | 0.013 (0.010 to 0.018) | 0.0% |
| small block | Games | MPGAA\* | 160 | 2.38 | 0.037 | 0.015 (0.011 to 0.022) | 0.0% |
| small block | Games | D\* Extra Lite | 160 | 9.08 | 0.037 | 0.004 (0.003 to 0.006) | 1.2% |
| small block | Games | D\* Lite | 160 | 1.21 | 0.040 | 0.033 (0.026 to 0.043) | 1.2% |
| small block | Streets | MPGAA\*-back | 160 | 13.6 | 0.050 | 0.004 (0.002 to 0.007) | 0.0% |
| small block | Streets | MPGAA\*-back, FIFO | 160 | 13.5 | 0.051 | 0.004 (0.003 to 0.007) | 0.0% |
| small block | Streets | MPGAA\* | 160 | 5.31 | 0.055 | 0.010 (0.006 to 0.018) | 0.0% |
| small block | Streets | D\* Extra Lite | 160 | 49.2 | 0.056 | 0.001 (0.001 to 0.002) | 5.0% |
| small block | Streets | D\* Lite | 160 | 3.82 | 0.050 | 0.013 (0.010 to 0.017) | 6.2% |
| diagonal moves | Rooms | MPGAA\*-back | 160 | 8.84 | 2.21 | 0.249 (0.153 to 0.344) | 0.6% |
| diagonal moves | Rooms | MPGAA\*-back, FIFO | 160 | 7.95 | 2.63 | 0.330 (0.205 to 0.388) | 0.6% |
| diagonal moves | Rooms | MPGAA\* | 160 | 26.2 | 1.71 | 0.065 (0.035 to 0.101) | 0.0% |
| diagonal moves | Rooms | D\* Extra Lite | 160 | 16.0 | 1.73 | 0.108 (0.053 to 0.186) | 1.9% |
| diagonal moves | Rooms | D\* Lite | 160 | 24.6 | 1.50 | 0.061 (0.042 to 0.077) | 5.0% |
| diagonal moves | Mazes | MPGAA\*-back | 160 | 1.45 | 0.057 | 0.039 (0.028 to 0.054) | 0.0% |
| diagonal moves | Mazes | MPGAA\*-back, FIFO | 160 | 1.05 | 0.056 | 0.053 (0.040 to 0.068) | 0.0% |
| diagonal moves | Mazes | MPGAA\* | 160 | 5.09 | 0.054 | 0.011 (0.008 to 0.014) | 0.0% |
| diagonal moves | Mazes | D\* Extra Lite | 160 | 11.9 | 0.057 | 0.005 (0.004 to 0.006) | 0.0% |
| diagonal moves | Mazes | D\* Lite | 160 | 0.420 | 0.056 | 0.133 (0.114 to 0.158) | 0.0% |
| diagonal moves | Games | MPGAA\*-back | 160 | 3.10 | 0.049 | 0.016 (0.012 to 0.022) | 0.0% |
| diagonal moves | Games | MPGAA\*-back, FIFO | 160 | 2.09 | 0.054 | 0.026 (0.019 to 0.035) | 0.0% |
| diagonal moves | Games | MPGAA\* | 160 | 4.07 | 0.047 | 0.012 (0.008 to 0.016) | 0.0% |
| diagonal moves | Games | D\* Extra Lite | 160 | 4.10 | 0.055 | 0.013 (0.011 to 0.017) | 0.6% |
| diagonal moves | Games | D\* Lite | 160 | 2.22 | 0.050 | 0.022 (0.017 to 0.035) | 3.8% |
| diagonal moves | Streets | MPGAA\*-back | 160 | 11.2 | 0.065 | 0.006 (0.004 to 0.010) | 0.0% |
| diagonal moves | Streets | MPGAA\*-back, FIFO | 160 | 4.58 | 0.056 | 0.012 (0.008 to 0.020) | 0.0% |
| diagonal moves | Streets | MPGAA\* | 160 | 14.5 | 0.070 | 0.005 (0.003 to 0.008) | 0.0% |
| diagonal moves | Streets | D\* Extra Lite | 160 | 6.02 | 0.066 | 0.011 (0.008 to 0.016) | 0.6% |
| diagonal moves | Streets | D\* Lite | 160 | 3.27 | 0.060 | 0.018 (0.013 to 0.029) | 19.4% |
| cells reopen | Rooms | MPGAA\*-back | 160 | 3.19 | 0.440 | 0.138 (0.096 to 0.182) | 1.2% |
| cells reopen | Rooms | MPGAA\*-back, FIFO | 160 | 3.09 | 0.418 | 0.135 (0.097 to 0.173) | 1.2% |
| cells reopen | Rooms | MPGAA\* | 160 | 8.11 | 0.380 | 0.047 (0.027 to 0.074) | 0.0% |
| cells reopen | Rooms | D\* Extra Lite | 160 | 17.7 | 0.424 | 0.024 (0.015 to 0.034) | 7.5% |
| cells reopen | Rooms | D\* Lite | 160 | 23.3 | 0.434 | 0.019 (0.012 to 0.026) | 17.5% |
| cells reopen | Mazes | MPGAA\*-back | 160 | 1.30 | 0.027 | 0.020 (0.015 to 0.028) | 0.0% |
| cells reopen | Mazes | MPGAA\*-back, FIFO | 160 | 0.896 | 0.027 | 0.030 (0.021 to 0.039) | 0.0% |
| cells reopen | Mazes | MPGAA\* | 160 | 2.30 | 0.025 | 0.011 (0.009 to 0.014) | 0.0% |
| cells reopen | Mazes | D\* Extra Lite | 160 | 6.82 | 0.027 | 0.004 (0.004 to 0.004) | 0.6% |
| cells reopen | Mazes | D\* Lite | 160 | 0.112 | 0.027 | 0.238 (0.199 to 0.283) | 7.5% |
| cells reopen | Games | MPGAA\*-back | 160 | 3.50 | 0.023 | 0.006 (0.005 to 0.009) | 0.0% |
| cells reopen | Games | MPGAA\*-back, FIFO | 160 | 2.55 | 0.022 | 0.009 (0.006 to 0.013) | 0.0% |
| cells reopen | Games | MPGAA\* | 160 | 1.93 | 0.020 | 0.010 (0.008 to 0.015) | 0.0% |
| cells reopen | Games | D\* Extra Lite | 160 | 3.47 | 0.023 | 0.007 (0.005 to 0.010) | 3.8% |
| cells reopen | Games | D\* Lite | 160 | 0.357 | 0.024 | 0.067 (0.052 to 0.090) | 20.0% |
| cells reopen | Streets | MPGAA\*-back | 160 | 12.4 | 0.031 | 0.003 (0.002 to 0.004) | 0.0% |
| cells reopen | Streets | MPGAA\*-back, FIFO | 160 | 11.7 | 0.030 | 0.003 (0.002 to 0.005) | 0.0% |
| cells reopen | Streets | MPGAA\* | 160 | 2.80 | 0.033 | 0.012 (0.009 to 0.015) | 0.6% |
| cells reopen | Streets | D\* Extra Lite | 160 | 18.9 | 0.031 | 0.002 (0.001 to 0.003) | 9.4% |
| cells reopen | Streets | D\* Lite | 160 | 0.891 | 0.031 | 0.035 (0.027 to 0.046) | 33.1% |

## By rhythm of the closures

| Closures | Map type | Rival | Trips | Rival, ms | Answer-first, ms | Ratio (95 % interval) | Trips where slower |
|---|---|---|---:|---:|---:|---:|---:|
| after every step | Rooms | MPGAA\*-back | 320 | 3.64 | 0.139 | 0.038 (0.023 to 0.063) | 0.0% |
| after every step | Rooms | MPGAA\*-back, FIFO | 320 | 3.16 | 0.125 | 0.039 (0.027 to 0.057) | 0.0% |
| after every step | Rooms | MPGAA\* | 320 | 11.4 | 0.105 | 0.009 (0.006 to 0.014) | 0.0% |
| after every step | Rooms | D\* Extra Lite | 320 | 16.3 | 0.129 | 0.008 (0.006 to 0.011) | 7.2% |
| after every step | Rooms | D\* Lite | 320 | 19.8 | 0.127 | 0.006 (0.005 to 0.009) | 17.5% |
| after every step | Mazes | MPGAA\*-back | 318 | 2.21 | 0.045 | 0.020 (0.014 to 0.030) | 0.0% |
| after every step | Mazes | MPGAA\*-back, FIFO | 318 | 1.45 | 0.047 | 0.033 (0.023 to 0.045) | 0.0% |
| after every step | Mazes | MPGAA\* | 318 | 3.08 | 0.045 | 0.015 (0.010 to 0.022) | 0.0% |
| after every step | Mazes | D\* Extra Lite | 318 | 0.389 | 0.048 | 0.124 (0.094 to 0.167) | 1.6% |
| after every step | Mazes | D\* Lite | 318 | 0.439 | 0.048 | 0.108 (0.090 to 0.132) | 7.5% |
| after every step | Games | MPGAA\*-back | 320 | 3.88 | 0.038 | 0.010 (0.008 to 0.013) | 0.0% |
| after every step | Games | MPGAA\*-back, FIFO | 320 | 2.43 | 0.043 | 0.018 (0.013 to 0.025) | 0.0% |
| after every step | Games | MPGAA\* | 320 | 2.35 | 0.040 | 0.017 (0.012 to 0.026) | 0.0% |
| after every step | Games | D\* Extra Lite | 320 | 4.96 | 0.044 | 0.009 (0.007 to 0.013) | 5.3% |
| after every step | Games | D\* Lite | 320 | 1.61 | 0.045 | 0.028 (0.021 to 0.039) | 22.5% |
| after every step | Streets | MPGAA\*-back | 320 | 14.8 | 0.056 | 0.004 (0.002 to 0.006) | 0.0% |
| after every step | Streets | MPGAA\*-back, FIFO | 320 | 8.98 | 0.054 | 0.006 (0.004 to 0.013) | 0.0% |
| after every step | Streets | MPGAA\* | 320 | 7.12 | 0.067 | 0.009 (0.006 to 0.015) | 0.3% |
| after every step | Streets | D\* Extra Lite | 320 | 22.6 | 0.062 | 0.003 (0.002 to 0.005) | 12.5% |
| after every step | Streets | D\* Lite | 320 | 3.00 | 0.056 | 0.019 (0.014 to 0.026) | 46.2% |
| spread along the way | Rooms | MPGAA\*-back | 320 | 6.03 | 1.65 | 0.274 (0.205 to 0.338) | 0.9% |
| spread along the way | Rooms | MPGAA\*-back, FIFO | 320 | 6.40 | 2.02 | 0.316 (0.226 to 0.397) | 1.6% |
| spread along the way | Rooms | MPGAA\* | 320 | 13.6 | 1.36 | 0.100 (0.064 to 0.140) | 0.0% |
| spread along the way | Rooms | D\* Extra Lite | 320 | 19.6 | 1.50 | 0.077 (0.047 to 0.115) | 1.9% |
| spread along the way | Rooms | D\* Lite | 320 | 29.5 | 1.40 | 0.047 (0.034 to 0.061) | 0.0% |
| spread along the way | Mazes | MPGAA\*-back | 320 | 0.624 | 0.031 | 0.050 (0.041 to 0.059) | 0.0% |
| spread along the way | Mazes | MPGAA\*-back, FIFO | 320 | 0.604 | 0.031 | 0.051 (0.042 to 0.061) | 0.0% |
| spread along the way | Mazes | MPGAA\* | 320 | 3.16 | 0.029 | 0.009 (0.007 to 0.012) | 0.0% |
| spread along the way | Mazes | D\* Extra Lite | 320 | 15.9 | 0.031 | 0.002 (0.002 to 0.002) | 0.0% |
| spread along the way | Mazes | D\* Lite | 320 | 0.108 | 0.030 | 0.280 (0.255 to 0.306) | 1.2% |
| spread along the way | Games | MPGAA\*-back | 320 | 3.03 | 0.028 | 0.009 (0.007 to 0.013) | 0.0% |
| spread along the way | Games | MPGAA\*-back, FIFO | 320 | 2.73 | 0.028 | 0.010 (0.008 to 0.015) | 0.0% |
| spread along the way | Games | MPGAA\* | 320 | 2.85 | 0.025 | 0.009 (0.007 to 0.012) | 0.0% |
| spread along the way | Games | D\* Extra Lite | 320 | 5.99 | 0.029 | 0.005 (0.004 to 0.007) | 0.0% |
| spread along the way | Games | D\* Lite | 320 | 0.608 | 0.026 | 0.043 (0.034 to 0.055) | 0.0% |
| spread along the way | Streets | MPGAA\*-back | 320 | 10.0 | 0.033 | 0.003 (0.002 to 0.006) | 0.0% |
| spread along the way | Streets | MPGAA\*-back, FIFO | 320 | 12.0 | 0.031 | 0.003 (0.002 to 0.004) | 0.0% |
| spread along the way | Streets | MPGAA\* | 320 | 5.80 | 0.032 | 0.006 (0.004 to 0.008) | 0.0% |
| spread along the way | Streets | D\* Extra Lite | 320 | 25.3 | 0.031 | 0.001 (0.001 to 0.002) | 0.0% |
| spread along the way | Streets | D\* Lite | 320 | 1.64 | 0.031 | 0.019 (0.015 to 0.025) | 0.6% |

## Until the whole route is written out

| Map type | Rival | Trips | Rival, ms | Answer-first, ms | Ratio (95 % interval) | Trips where slower |
|---|---|---:|---:|---:|---:|---:|
| Rooms | MPGAA\*-back | 640 | 4.84 | 0.937 | 0.194 (0.143 to 0.243) | 1.1% |
| Rooms | MPGAA\*-back, FIFO | 640 | 4.79 | 1.12 | 0.233 (0.166 to 0.292) | 1.9% |
| Rooms | MPGAA\* | 640 | 12.5 | 0.772 | 0.062 (0.039 to 0.088) | 0.0% |
| Rooms | D\* Extra Lite | 640 | 18.0 | 0.854 | 0.048 (0.030 to 0.071) | 9.5% |
| Rooms | D\* Lite | 640 | 24.8 | 0.804 | 0.032 (0.022 to 0.044) | 0.0% |
| Mazes | MPGAA\*-back | 638 | 1.44 | 0.210 | 0.146 (0.108 to 0.205) | 0.0% |
| Mazes | MPGAA\*-back, FIFO | 638 | 1.05 | 0.210 | 0.201 (0.150 to 0.263) | 0.0% |
| Mazes | MPGAA\* | 638 | 3.14 | 0.209 | 0.066 (0.052 to 0.087) | 0.0% |
| Mazes | D\* Extra Lite | 638 | 8.24 | 0.211 | 0.026 (0.023 to 0.029) | 17.6% |
| Mazes | D\* Lite | 638 | 0.925 | 0.208 | 0.225 (0.213 to 0.237) | 0.0% |
| Games | MPGAA\*-back | 640 | 3.46 | 0.056 | 0.016 (0.013 to 0.021) | 0.2% |
| Games | MPGAA\*-back, FIFO | 640 | 2.59 | 0.059 | 0.023 (0.017 to 0.032) | 0.2% |
| Games | MPGAA\* | 640 | 2.60 | 0.055 | 0.021 (0.016 to 0.028) | 0.0% |
| Games | D\* Extra Lite | 640 | 5.49 | 0.060 | 0.011 (0.008 to 0.015) | 6.7% |
| Games | D\* Lite | 640 | 1.20 | 0.060 | 0.050 (0.039 to 0.065) | 0.3% |
| Streets | MPGAA\*-back | 640 | 12.4 | 0.099 | 0.008 (0.005 to 0.012) | 0.8% |
| Streets | MPGAA\*-back, FIFO | 640 | 10.5 | 0.098 | 0.009 (0.007 to 0.014) | 1.7% |
| Streets | MPGAA\* | 640 | 6.47 | 0.102 | 0.016 (0.012 to 0.021) | 0.5% |
| Streets | D\* Extra Lite | 640 | 24.0 | 0.102 | 0.004 (0.003 to 0.006) | 10.5% |
| Streets | D\* Lite | 640 | 2.47 | 0.098 | 0.040 (0.032 to 0.050) | 0.0% |

## First route, postponed work, and the version that never repairs

| Setting | Map type | First route: answer-first, ms | First route: fastest rival, ms | Longest piece of postponed work, ms | Longest wait, ms | Longest wait, never repaired, ms |
|---|---|---:|---:|---:|---:|---:|
| one cell | Rooms | 31.1 | 31.3 (MPGAA\*-back, FIFO) | 88.9 | 0.396 | 0.407 |
| one cell | Mazes | 89.2 | 89.6 (MPGAA\*-back) | 16.3 | 0.030 | 0.029 |
| one cell | Games | 12.4 | 12.4 (MPGAA\*-back, FIFO) | 26.6 | 0.027 | 0.025 |
| one cell | Streets | 25.9 | 26.0 (MPGAA\*-back, FIFO) | 107 | 0.034 | 0.036 |
| small block | Rooms | 31.1 | 31.2 (MPGAA\*-back, FIFO) | 89.1 | 0.655 | 0.670 |
| small block | Mazes | 89.5 | 89.9 (MPGAA\*-back) | 16.4 | 0.042 | 0.042 |
| small block | Games | 12.4 | 12.4 (MPGAA\*-back, FIFO) | 26.6 | 0.037 | 0.038 |
| small block | Streets | 25.9 | 26.0 (MPGAA\*-back) | 107 | 0.052 | 0.051 |
| diagonal moves | Rooms | 73.3 | 73.4 (MPGAA\*-back, FIFO) | 122 | 1.95 | 2.06 |
| diagonal moves | Mazes | 160 | 160 (MPGAA\*-back) | 27.8 | 0.056 | 0.056 |
| diagonal moves | Games | 23.8 | 23.8 (MPGAA\*-back, FIFO) | 43.6 | 0.051 | 0.050 |
| diagonal moves | Streets | 54.8 | 55.0 (MPGAA\*-back) | 159 | 0.063 | 0.065 |
| cells reopen | Rooms | 31.1 | 31.3 (MPGAA\*-back, FIFO) | 89.3 | 0.419 | 0.381 |
| cells reopen | Mazes | 89.3 | 89.7 (MPGAA\*-back) | 16.3 | 0.026 | 0.026 |
| cells reopen | Games | 12.4 | 12.4 (MPGAA\*-back) | 26.5 | 0.022 | 0.022 |
| cells reopen | Streets | 25.9 | 26.0 (MPGAA\*-back) | 107 | 0.031 | 0.030 |

## Events in which cells only reopen

The robot can walk on meanwhile, so these answers do not count as waits.

| Map type | Rival | Trips | Rival, ms | Answer-first, ms | Ratio (95 % interval) | Trips where slower |
|---|---|---:|---:|---:|---:|---:|
| Rooms | MPGAA\*-back | 80 | 0.491 | 0.078 | 0.160 (0.066 to 0.253) | 2.5% |
| Rooms | MPGAA\*-back, FIFO | 80 | 0.533 | 0.100 | 0.188 (0.090 to 0.275) | 2.5% |
| Rooms | MPGAA\* | 80 | 0.542 | 0.034 | 0.063 (0.029 to 0.142) | 1.2% |
| Rooms | D\* Extra Lite | 80 | 0.049 | 0.099 | 2.020 (0.866 to 5.626) | 30.0% |
| Rooms | D\* Lite | 80 | 0.069 | 0.103 | 1.488 (0.672 to 3.326) | 32.5% |
| Mazes | MPGAA\*-back | 86 | 0.304 | 0.011 | 0.035 (0.033 to 0.037) | 0.0% |
| Mazes | MPGAA\*-back, FIFO | 85 | 0.305 | 0.011 | 0.035 (0.033 to 0.037) | 0.0% |
| Mazes | MPGAA\* | 87 | 0.308 | 0.011 | 0.035 (0.033 to 0.037) | 0.0% |
| Mazes | D\* Extra Lite | 85 | 0.013 | 0.010 | 0.787 (0.748 to 0.829) | 7.1% |
| Mazes | D\* Lite | 85 | 0.014 | 0.011 | 0.736 (0.697 to 0.777) | 8.2% |
| Games | MPGAA\*-back | 80 | 0.065 | 0.008 | 0.126 (0.118 to 0.135) | 0.0% |
| Games | MPGAA\*-back, FIFO | 80 | 0.064 | 0.008 | 0.128 (0.119 to 0.138) | 0.0% |
| Games | MPGAA\* | 80 | 0.063 | 0.008 | 0.130 (0.121 to 0.140) | 0.0% |
| Games | D\* Extra Lite | 80 | 0.010 | 0.008 | 0.794 (0.768 to 0.821) | 7.5% |
| Games | D\* Lite | 80 | 0.012 | 0.008 | 0.682 (0.668 to 0.697) | 0.0% |
| Streets | MPGAA\*-back | 80 | 0.083 | 0.011 | 0.130 (0.093 to 0.199) | 1.2% |
| Streets | MPGAA\*-back, FIFO | 80 | 0.091 | 0.009 | 0.096 (0.081 to 0.116) | 0.0% |
| Streets | MPGAA\* | 80 | 0.081 | 0.014 | 0.172 (0.102 to 0.294) | 1.2% |
| Streets | D\* Extra Lite | 80 | 0.012 | 0.009 | 0.749 (0.720 to 0.782) | 3.8% |
| Streets | D\* Lite | 80 | 0.013 | 0.009 | 0.672 (0.653 to 0.692) | 0.0% |

## Added after the run

The formal criterion does not use these numbers.

**Both settings and rhythms at once.** Of the 160 comparisons of setting, rhythm, map type and rival, these do not stay below one half with the whole interval:

- diagonal moves, spread along the way, Rooms, MPGAA\*-back, FIFO: 0.436 (0.298 to 0.510)

**All computation of a trip.** First route, all answers and all postponed work, means in ms:

| Map type | Rival | Rival: first | answers | postponed | Answer-first: first | answers | postponed | Ratio of the sums |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Rooms | MPGAA\*-back | 41.9 | 10.4 | 0.577 | 41.6 | 1.45 | 117 | 3.03 |
| Rooms | MPGAA\*-back, FIFO | 41.8 | 9.88 | 0.656 | 41.5 | 1.70 | 117 | 3.06 |
| Rooms | MPGAA\* | 80.4 | 33.5 | 6.97 | 41.7 | 1.26 | 115 | 1.30 |
| Rooms | D\* Extra Lite | 61.0 | 30.5 | 0.015 | 41.6 | 1.39 | 116 | 1.73 |
| Rooms | D\* Lite | 86.8 | 35.1 | 0.015 | 41.7 | 1.33 | 117 | 1.32 |
| Mazes | MPGAA\*-back | 107 | 7.25 | 0.184 | 107 | 0.292 | 19.2 | 1.10 |
| Mazes | MPGAA\*-back, FIFO | 108 | 6.52 | 0.170 | 107 | 0.307 | 19.4 | 1.11 |
| Mazes | MPGAA\* | 191 | 14.0 | 14.3 | 107 | 0.282 | 19.2 | 0.58 |
| Mazes | D\* Extra Lite | 155 | 28.1 | 0.019 | 107 | 0.310 | 19.4 | 0.69 |
| Mazes | D\* Lite | 210 | 1.15 | 0.017 | 107 | 0.299 | 19.4 | 0.60 |
| Games | MPGAA\*-back | 15.3 | 7.85 | 0.275 | 15.2 | 0.236 | 31.4 | 2.00 |
| Games | MPGAA\*-back, FIFO | 15.3 | 9.07 | 0.233 | 15.2 | 0.257 | 31.4 | 1.91 |
| Games | MPGAA\* | 23.8 | 9.78 | 1.87 | 15.2 | 0.230 | 31.4 | 1.32 |
| Games | D\* Extra Lite | 22.1 | 9.36 | 0.012 | 15.2 | 0.259 | 31.3 | 1.49 |
| Games | D\* Lite | 40.7 | 2.52 | 0.012 | 15.3 | 0.255 | 31.4 | 1.09 |
| Streets | MPGAA\*-back | 33.3 | 26.3 | 0.731 | 33.1 | 0.277 | 171 | 3.39 |
| Streets | MPGAA\*-back, FIFO | 33.3 | 32.2 | 0.523 | 33.1 | 0.289 | 171 | 3.10 |
| Streets | MPGAA\* | 58.7 | 27.5 | 4.43 | 33.1 | 0.281 | 171 | 2.26 |
| Streets | D\* Extra Lite | 48.1 | 34.3 | 0.014 | 33.1 | 0.302 | 171 | 2.49 |
| Streets | D\* Lite | 139 | 5.38 | 0.013 | 33.2 | 0.296 | 171 | 1.42 |

**Slower trips.** Answer-first waited longer than the rival in 406 of 12,790 trips (3.2%), at most 15.0 ms longer.

**Repair.** Mean longest wait 0.244 ms with repair and 0.249 ms without.

**Long waits.** Share of the trips with a wait above 10 ms:

| Map type | Rivals | Answer-first |
|---|---:|---:|
| Rooms | 32.6% | 1.4% |
| Mazes | 10.0% | 0.0% |
| Games | 6.8% | 0.0% |
| Streets | 20.2% | 0.0% |
