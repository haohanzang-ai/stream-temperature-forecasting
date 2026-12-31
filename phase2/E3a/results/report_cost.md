# E3a results: computational cost

Run 20261222_232547. 30 fresh processes, one core, single-threaded; each value is a process median of 5 repeats. Other CPU load before each process: median 11%, maximum 100%. One desktop computer.

## One forecast, plain Python (microseconds)

| Method | Median | 25th-75th | 5th-95th | Min | Max | CV |
|---|---|---|---|---|---|---|
| Naive | 0.246 | 0.107 to 0.315 | 0.0956 to 0.442 | 0.093 | 0.474 | 50.0% |
| Climatology | 1.47 | 1.39 to 1.66 | 0.977 to 2.44 | 0.881 | 2.9 | 28.8% |
| Damped | 3 | 2.86 to 3.49 | 2.14 to 4.69 | 1.6 | 5.57 | 25.9% |
| Ridge | 4.78 | 4.65 to 5.48 | 3.75 to 8.67 | 3.63 | 9.82 | 27.7% |

## One forecast, scikit-learn on a prepared row, Phase I style (microseconds)

| Method | Median | 25th-75th | 5th-95th | Min | Max | CV |
|---|---|---|---|---|---|---|
| Ridge (scikit-learn) | 191 | 180 to 266 | 175 to 438 | 171 | 477 | 37.8% |

## Fitting one station-fold (milliseconds)

| Method | Median | 25th-75th | 5th-95th | Min | Max | CV |
|---|---|---|---|---|---|---|
| Ridge (NumPy) | 0.12 | 0.115 to 0.146 | 0.111 to 0.29 | 0.106 | 0.355 | 41.6% |
| Climatology (NumPy) | 0.263 | 0.237 to 0.332 | 0.229 to 0.613 | 0.223 | 0.67 | 40.8% |
| Damped (NumPy) | 0.621 | 0.554 to 0.711 | 0.53 to 1.38 | 0.525 | 1.49 | 38.6% |
| Ridge (scikit-learn) | 1.26 | 1.18 to 1.36 | 1.1 to 2.4 | 1.07 | 2.76 | 30.5% |
| Ridge with tuning (scikit-learn) | 4.5 | 4.12 to 6.47 | 3.88 to 10.6 | 3.75 | 10.9 | 39.8% |

## Within-process ratios

| Ratio | Median | 25th-75th | 5th-95th |
|---|---|---|---|
| One forecast, plain Python: ridge / damped | 1.62 | 1.47 to 1.87 | 1.03 to 2.73 |
| One forecast, plain Python: damped / naive | 12.53 | 11.16 to 27.77 | 7.97 to 35.78 |
| One forecast: scikit-learn ridge / plain-Python ridge | 43.02 | 38.75 to 48.66 | 32.37 to 64.03 |
| Fitting, NumPy: ridge / damped | 0.20 | 0.18 to 0.22 | 0.11 to 0.42 |
| Fitting: ridge with Phase I tuning / damped | 7.36 | 7.01 to 8.57 | 6.03 to 12.75 |

## Size and data needs

| Model | Fitted numbers | Recent readings needed |
|---|---|---|
| Naive | 0 | 1 |
| Climatology | 5 | 0 |
| Damped | 6 | 1 |
| Ridge | 9 (+ alpha) | 7 |

Plain-Python times include each model's own feature calculations. Fitting times exclude preparing the training table.
