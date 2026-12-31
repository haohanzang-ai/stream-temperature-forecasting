# Operating characteristics of the simulation rules (exact binomial)

Monte Carlo uncertainty only: these numbers describe how reliably a finite number of simulated studies classifies a procedure whose true false-claim rate is p. They say nothing about inferential error control, which is a property of the procedure itself.

## Verification: one-sided 95% Clopper-Pearson upper bound at most 6%

| Studies per scenario | Largest allowed count | Pass probability at p = 4% / 4.5% / 5% / 5.5% / 6% | All 6 scenarios pass at p = 5% | All 6 pass at p = 5.5% |
|---|---|---|---|---|
| 1000 | 47 (4.70%) | 0.885 / 0.656 / 0.366 / 0.149 / 0.044 | 0.002 | 0.000 |
| 3000 | 158 (5.27%) | 1.000 / 0.979 / 0.764 / 0.304 / 0.047 | 0.198 | 0.001 |
| 5000 | 272 (5.44%) | 1.000 / 0.999 / 0.926 / 0.442 / 0.049 | 0.632 | 0.007 |
| 8000 | 444 (5.55%) | 1.000 / 1.000 / 0.988 / 0.590 / 0.046 | 0.929 | 0.042 |
| 10000 | 560 (5.60%) | 1.000 / 1.000 / 0.997 / 0.679 / 0.047 | 0.981 | 0.098 |

Six-scenario columns assume independent scenarios with the same true rate and count one check per scenario.

## Development screening: observed rate at most 6% in every scenario (21 error scenarios)

| Studies per scenario | Pass probability in one scenario at p = 4% / 4.5% / 5% / 5.5% / 6% | 21 scenarios at p = 5% |
|---|---|---|
| 1000 | 0.999 / 0.988 / 0.933 / 0.780 / 0.534 | 0.233 |
| 2000 | 1.000 / 0.999 / 0.980 / 0.848 / 0.524 | 0.655 |
| 3000 | 1.000 / 1.000 / 0.994 / 0.892 / 0.520 | 0.875 |

The second screening clause (two-sided Clopper-Pearson lower bound at most 5%) never binds when the observed rate is at most 6% at these sizes:

- n = 1000: lower bound at exactly 6% observed = 4.61%
- n = 2000: lower bound at exactly 6% observed = 5.00%
