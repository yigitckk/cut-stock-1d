# Benchmark summary

Environment: Python 3.14.7, SciPy 1.18.1 (HiGHS), x86_64, serial. ALNS 3000 iterations, seed 1; CG integer master time limit 10 s.

## Public instances (BPPLIB): instances solved to the best known optimum

| family | n | FFD | BFD | CG | ALNS | mean runtime FFD / CG / ALNS (s) |
|---|---:|---:|---:|---:|---:|---|
| Falkenauer U | 5 | 2/5 | 2/5 | 5/5 | 5/5 | 0.000 / 0.34 / 0.01 |
| Falkenauer T | 5 | 0/5 | 0/5 | 2/5 | 0/5 | 0.000 / 0.46 / 0.07 |
| Scholl 1 | 5 | 5/5 | 5/5 | 5/5 | 5/5 | 0.000 / 0.06 / 0.10 |
| Scholl 2 | 5 | 4/5 | 4/5 | 4/5 | 5/5 | 0.000 / 10.97 / 0.00 |
| Scholl 3 (hard) | 5 | 0/5 | 0/5 | 0/5 | 3/5 | 0.000 / 52.39 / 0.19 |
| Waescher | 17 | 2/17 | 2/17 | 5/17 | 4/17 | 0.000 / 5.04 / 0.09 |
| Schwerin 1 | 5 | 0/5 | 0/5 | 0/5 | 5/5 | 0.000 / 1.84 / 0.00 |
| Hard28 | 28 | 5/28 | 5/28 | 7/28 | 5/28 | 0.000 / 10.31 / 0.16 |
| **all** | 75 | **18/75** | **18/75** | **28/75** | **32/75** | |

Extra bars over the best known optimum, summed over all public instances: FFD 80, BFD 80, CG 59, ALNS 43

## Realistic lists (sign raceways, letter returns, steel frames)

| instance | pieces | LB (LP) | FFD cost | BFD cost | CG cost | ALNS cost | FFD waste % | BFD waste % | CG waste % | ALNS waste % | kept offcut m (FFD→best) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| frames_month | 393 | 96 | 98 | 98 | 97 | 97 | 2.2 | 2.2 | 0.9 | 1.3 | 3.4 → 4.9 |
| frames_month_offcuts | 393 | 92.6579 | 95 | 95 | 93 | 94 | 2.3 | 2.3 | 0.9 | 1.5 | 4.7 → 1.5 |
| frames_week1 | 109 | 28 | 29 | 29 | 28 | 29 | 2.3 | 2.3 | 0.9 | 1.1 | 3.6 → 0.0 |
| frames_week2 | 107 | 28 | 28 | 28 | 28 | 28 | 2.6 | 2.6 | 1.4 | 1.3 | 2.4 → 4.5 |
| frames_week3 | 87 | 20 | 20 | 20 | 20 | 20 | 2.4 | 2.4 | 0.9 | 2.4 | 0.0 → 1.8 |
| frames_week4 | 90 | 22 | 22 | 22 | 22 | 22 | 2.6 | 2.6 | 1.0 | 2.6 | 1.4 → 3.6 |
| raceway_month | 66 | 35 | 35 | 35 | 35 | 35 | 1.3 | 1.1 | 1.3 | 1.1 | 8.9 → 9.3 |
| raceway_month_4stock | 66 | 2237.65 | 2260 | 2260 | 2248 | 2260 | 1.4 | 1.4 | 0.8 | 0.9 | 0.0 → 0.0 |
| raceway_week1 | 18 | 11 | 11 | 11 | 11 | 11 | 1.7 | 1.7 | 1.7 | 1.7 | 7.3 → 7.3 |
| raceway_week2 | 16 | 11 | 11 | 11 | 11 | 11 | 1.7 | 1.7 | 1.7 | 1.7 | 9.8 → 9.8 |
| raceway_week3 | 16 | 8 | 8 | 8 | 8 | 8 | 2.1 | 2.7 | 2.1 | 1.2 | 6.8 → 7.2 |
| raceway_week4 | 16 | 8 | 8 | 8 | 8 | 8 | 2.7 | 2.7 | 2.7 | 2.7 | 1.1 → 1.1 |
| returns_J1 | 20 | 11 | 11 | 11 | 11 | 11 | 3.5 | 3.5 | 3.5 | 3.5 | 2.8 → 2.8 |
| returns_J2 | 29 | 11 | 11 | 11 | 11 | 11 | 2.4 | 2.4 | 1.0 | 2.4 | 0.0 → 0.4 |
| returns_J3 | 20 | 8 | 8 | 8 | 8 | 8 | 3.0 | 3.0 | 3.0 | 3.0 | 1.3 → 1.3 |
| returns_J4 | 27 | 10 | 10 | 10 | 10 | 10 | 2.7 | 2.7 | 2.2 | 2.7 | 0.8 → 0.9 |
| returns_J5 | 11 | 11 | 11 | 11 | 11 | 11 | 0.0 | 0.0 | 0.0 | 0.0 | 11.3 → 11.3 |
| returns_all | 107 | 44 | 45 | 45 | 44 | 44 | 2.5 | 2.5 | 0.9 | 1.8 | 1.6 → 0.9 |
