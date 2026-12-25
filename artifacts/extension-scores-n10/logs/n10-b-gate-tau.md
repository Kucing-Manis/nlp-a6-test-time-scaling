## G/G+�� at N=10 (convention B)

eligible 17 ({'aime': 8, 'olymmath': 9}); m {'30': {'m': 24, 'verified': 17}, '50': {'m': 40, 'verified': 17}, '70': {'m': 56, 'verified': 17}}; verified sets are identical at 30/50/70%.

| verifier | aggregation | G only | G+�� dev best (tau) | plateau | CV |
|---|---|---:|---|---|---|
| orm_0.6b | best | 51/80 | 53/80 (inf) | 1.25, 1.5, 3.0, 5.0, 10.0, 100.0, inf | 52/80 |
| orm_0.6b | sum | 55/80 | 55/80 (0.5) | 0.0, 0.25, 0.5 | 53/80 |
| orm_1.7b | best | 53/80 | 53/80 (inf) | 0.0, 0.25, 0.5, 1.25, 1.5, 2.0, 3.0, 5.0, 10.0, 100.0, inf | 51/80 |
| orm_1.7b | sum | 54/80 | 54/80 (5.0) | 0.0, 0.25, 2.0, 3.0, 5.0 | 52/80 |
| prm | best | 48/80 | 53/80 (inf) | 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 5.0, 10.0, 100.0, inf | 53/80 |
| prm | sum | 54/80 | 54/80 (5.0) | 0.0, 5.0 | 51/80 |
| v1 | best | 56/80 | 58/80 (1.25) | 0.5, 0.75, 1.0, 1.25 | 57/80 |
| v1 | sum | 58/80 | 58/80 (1.5) | 0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5 | 56/80 |
| v2 | best | 56/80 | 57/80 (1.5) | 0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5 | 57/80 |
| v2 | sum | 58/80 | 57/80 (1.5) | 0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5 | 56/80 |

G only is identical at 30/50/70% and G+�� has the same grid at all three fractions.

Full per-verifier tables (G only and G+�� at the dev-best tau):
### orm_0.6b

| aggregation | fraction | family | tau | correct | fixes | breaks | changed |
|---|---:|---|---:|---:|---:|---:|---:|
| best | 30% | G only | �� | 51/80 | 2 | 4 | 10 |
| best | 30% | G+�� | inf | 53/80 | 0 | 0 | 0 |
| best | 50% | G only | �� | 51/80 | 2 | 4 | 10 |
| best | 50% | G+�� | inf | 53/80 | 0 | 0 | 0 |
| best | 70% | G only | �� | 51/80 | 2 | 4 | 10 |
| best | 70% | G+�� | inf | 53/80 | 0 | 0 | 0 |

| sum | 30% | G only | �� | 55/80 | 3 | 1 | 4 |
| sum | 30% | G+�� | 0.5 | 55/80 | 3 | 1 | 4 |
| sum | 50% | G only | �� | 55/80 | 3 | 1 | 4 |
| sum | 50% | G+�� | 0.5 | 55/80 | 3 | 1 | 4 |
| sum | 70% | G only | �� | 55/80 | 3 | 1 | 4 |
| sum | 70% | G+�� | 0.5 | 55/80 | 3 | 1 | 4 |


### orm_1.7b

| aggregation | fraction | family | tau | correct | fixes | breaks | changed |
|---|---:|---|---:|---:|---:|---:|---:|
| best | 30% | G only | �� | 53/80 | 2 | 2 | 9 |
| best | 30% | G+�� | inf | 53/80 | 0 | 0 | 0 |
| best | 50% | G only | �� | 53/80 | 2 | 2 | 9 |
| best | 50% | G+�� | inf | 53/80 | 0 | 0 | 0 |
| best | 70% | G only | �� | 53/80 | 2 | 2 | 9 |
| best | 70% | G+�� | inf | 53/80 | 0 | 0 | 0 |

| sum | 30% | G only | �� | 54/80 | 2 | 1 | 3 |
| sum | 30% | G+�� | 5.0 | 54/80 | 1 | 0 | 1 |
| sum | 50% | G only | �� | 54/80 | 2 | 1 | 3 |
| sum | 50% | G+�� | 5.0 | 54/80 | 1 | 0 | 1 |
| sum | 70% | G only | �� | 54/80 | 2 | 1 | 3 |
| sum | 70% | G+�� | 5.0 | 54/80 | 1 | 0 | 1 |


### prm

| aggregation | fraction | family | tau | correct | fixes | breaks | changed |
|---|---:|---|---:|---:|---:|---:|---:|
| best | 30% | G only | �� | 48/80 | 0 | 5 | 10 |
| best | 30% | G+�� | inf | 53/80 | 0 | 0 | 0 |
| best | 50% | G only | �� | 48/80 | 0 | 5 | 10 |
| best | 50% | G+�� | inf | 53/80 | 0 | 0 | 0 |
| best | 70% | G only | �� | 48/80 | 0 | 5 | 10 |
| best | 70% | G+�� | inf | 53/80 | 0 | 0 | 0 |

| sum | 30% | G only | �� | 54/80 | 3 | 2 | 5 |
| sum | 30% | G+�� | 5.0 | 54/80 | 2 | 1 | 3 |
| sum | 50% | G only | �� | 54/80 | 3 | 2 | 5 |
| sum | 50% | G+�� | 5.0 | 54/80 | 2 | 1 | 3 |
| sum | 70% | G only | �� | 54/80 | 3 | 2 | 5 |
| sum | 70% | G+�� | 5.0 | 54/80 | 2 | 1 | 3 |


### v1

| aggregation | fraction | family | tau | correct | fixes | breaks | changed |
|---|---:|---|---:|---:|---:|---:|---:|
| best | 30% | G only | �� | 56/80 | 7 | 4 | 14 |
| best | 30% | G+�� | 1.25 | 58/80 | 6 | 1 | 9 |
| best | 50% | G only | �� | 56/80 | 7 | 4 | 14 |
| best | 50% | G+�� | 1.25 | 58/80 | 6 | 1 | 9 |
| best | 70% | G only | �� | 56/80 | 7 | 4 | 14 |
| best | 70% | G+�� | 1.25 | 58/80 | 6 | 1 | 9 |

| sum | 30% | G only | �� | 58/80 | 7 | 2 | 11 |
| sum | 30% | G+�� | 1.5 | 58/80 | 6 | 1 | 8 |
| sum | 50% | G only | �� | 58/80 | 7 | 2 | 11 |
| sum | 50% | G+�� | 1.5 | 58/80 | 6 | 1 | 8 |
| sum | 70% | G only | �� | 58/80 | 7 | 2 | 11 |
| sum | 70% | G+�� | 1.5 | 58/80 | 6 | 1 | 8 |


### v2

| aggregation | fraction | family | tau | correct | fixes | breaks | changed |
|---|---:|---|---:|---:|---:|---:|---:|
| best | 30% | G only | �� | 56/80 | 4 | 1 | 7 |
| best | 30% | G+�� | 1.5 | 57/80 | 4 | 0 | 6 |
| best | 50% | G only | �� | 56/80 | 4 | 1 | 7 |
| best | 50% | G+�� | 1.5 | 57/80 | 4 | 0 | 6 |
| best | 70% | G only | �� | 56/80 | 4 | 1 | 7 |
| best | 70% | G+�� | 1.5 | 57/80 | 4 | 0 | 6 |

| sum | 30% | G only | �� | 58/80 | 5 | 0 | 7 |
| sum | 30% | G+�� | 1.5 | 57/80 | 4 | 0 | 6 |
| sum | 50% | G only | �� | 58/80 | 5 | 0 | 7 |
| sum | 50% | G+�� | 1.5 | 57/80 | 4 | 0 | 6 |
| sum | 70% | G only | �� | 58/80 | 5 | 0 | 7 |
| sum | 70% | G+�� | 1.5 | 57/80 | 4 | 0 | 6 |


wrote artifacts/extension-scores-n10/phase2-b/gate-tau-b.json
