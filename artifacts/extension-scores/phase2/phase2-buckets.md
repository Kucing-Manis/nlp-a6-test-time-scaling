loading aime
loading olymmath

## AIME — 50 questions, N=8, oracle 49/50

### ORM 0.6B — verifier-only 43/50, vote 45/50, scored 50/50 questions

### A. Structural buckets — ORM 0.6B (AIME)

| bucket | condition | questions | vote | verifier | fixes | breaks | oracle |
|---|---|---:|---:|---:|---:|---:|---:|
| unanimous | `p1 == 1` | 21 | 21/21 | 21/21 | 0 | 0 | 21/21 |
| tie | `n1 == n2` | 6 | 2/6 | 2/6 | 1 | 1 | 5/6 |
| near | `n1 - n2 == 1` | 3 | 2/3 | 2/3 | 0 | 0 | 3/3 |
| clear | `n1 - n2 >= 2` | 20 | 20/20 | 18/20 | 0 | 2 | 20/20 |
| **total** | | **50** | **45/50** | **43/50** | **1** | **3** | **49/50** |

### B. Equal-frequency control — ORM 0.6B (AIME)

| bin | p1 range | questions | vote | verifier | fixes | breaks | oracle |
|---|---|---:|---:|---:|---:|---:|---:|
| bin1 | 0.125–0.500 | 10 | 5/10 | 5/10 | 1 | 1 | 9/10 |
| bin2 | 0.500–0.750 | 10 | 10/10 | 9/10 | 0 | 1 | 10/10 |
| bin3 | 0.750–1.000 | 10 | 10/10 | 9/10 | 0 | 1 | 10/10 |
| bin4 | 1.000–1.000 | 10 | 10/10 | 10/10 | 0 | 0 | 10/10 |
| bin5 | 1.000–1.000 | 10 | 10/10 | 10/10 | 0 | 0 | 10/10 |

### C. Gate frontier — ORM 0.6B (AIME)

| verify | m | implied g | coverage | accuracy | vs vote |
|---|---:|---:|---:|---:|---:|
| 0% | 0 | — | — | 45/50 | +0 |
| 30% | 15 | 0.625 | 100% | 44/50 | -1 |
| 50% | 25 | 0.875 | 100% | 44/50 | -1 |
| 70% | 35 | 1.000 | 100% | 43/50 | -2 |
| 100% | 50 | 1.000 | 100% | 43/50 | -2 |

### ORM 1.7B — verifier-only 45/50, vote 45/50, scored 50/50 questions

### A. Structural buckets — ORM 1.7B (AIME)

| bucket | condition | questions | vote | verifier | fixes | breaks | oracle |
|---|---|---:|---:|---:|---:|---:|---:|
| unanimous | `p1 == 1` | 21 | 21/21 | 21/21 | 0 | 0 | 21/21 |
| tie | `n1 == n2` | 6 | 2/6 | 3/6 | 1 | 0 | 5/6 |
| near | `n1 - n2 == 1` | 3 | 2/3 | 2/3 | 0 | 0 | 3/3 |
| clear | `n1 - n2 >= 2` | 20 | 20/20 | 19/20 | 0 | 1 | 20/20 |
| **total** | | **50** | **45/50** | **45/50** | **1** | **1** | **49/50** |

### B. Equal-frequency control — ORM 1.7B (AIME)

| bin | p1 range | questions | vote | verifier | fixes | breaks | oracle |
|---|---|---:|---:|---:|---:|---:|---:|
| bin1 | 0.125–0.500 | 10 | 5/10 | 6/10 | 1 | 0 | 9/10 |
| bin2 | 0.500–0.750 | 10 | 10/10 | 10/10 | 0 | 0 | 10/10 |
| bin3 | 0.750–1.000 | 10 | 10/10 | 9/10 | 0 | 1 | 10/10 |
| bin4 | 1.000–1.000 | 10 | 10/10 | 10/10 | 0 | 0 | 10/10 |
| bin5 | 1.000–1.000 | 10 | 10/10 | 10/10 | 0 | 0 | 10/10 |

### C. Gate frontier — ORM 1.7B (AIME)

| verify | m | implied g | coverage | accuracy | vs vote |
|---|---:|---:|---:|---:|---:|
| 0% | 0 | — | — | 45/50 | +0 |
| 30% | 15 | 0.625 | 100% | 46/50 | +1 |
| 50% | 25 | 0.875 | 100% | 46/50 | +1 |
| 70% | 35 | 1.000 | 100% | 45/50 | +0 |
| 100% | 50 | 1.000 | 100% | 45/50 | +0 |

### PRM min — verifier-only 37/50, vote 45/50, scored 50/50 questions

### A. Structural buckets — PRM min (AIME)

| bucket | condition | questions | vote | verifier | fixes | breaks | oracle |
|---|---|---:|---:|---:|---:|---:|---:|
| unanimous | `p1 == 1` | 21 | 21/21 | 21/21 | 0 | 0 | 21/21 |
| tie | `n1 == n2` | 6 | 2/6 | 1/6 | 1 | 2 | 5/6 |
| near | `n1 - n2 == 1` | 3 | 2/3 | 1/3 | 0 | 1 | 3/3 |
| clear | `n1 - n2 >= 2` | 20 | 20/20 | 14/20 | 0 | 6 | 20/20 |
| **total** | | **50** | **45/50** | **37/50** | **1** | **9** | **49/50** |

### B. Equal-frequency control — PRM min (AIME)

| bin | p1 range | questions | vote | verifier | fixes | breaks | oracle |
|---|---|---:|---:|---:|---:|---:|---:|
| bin1 | 0.125–0.500 | 10 | 5/10 | 1/10 | 1 | 5 | 9/10 |
| bin2 | 0.500–0.750 | 10 | 10/10 | 7/10 | 0 | 3 | 10/10 |
| bin3 | 0.750–1.000 | 10 | 10/10 | 9/10 | 0 | 1 | 10/10 |
| bin4 | 1.000–1.000 | 10 | 10/10 | 10/10 | 0 | 0 | 10/10 |
| bin5 | 1.000–1.000 | 10 | 10/10 | 10/10 | 0 | 0 | 10/10 |

### C. Gate frontier — PRM min (AIME)

| verify | m | implied g | coverage | accuracy | vs vote |
|---|---:|---:|---:|---:|---:|
| 0% | 0 | — | — | 45/50 | +0 |
| 30% | 15 | 0.625 | 100% | 40/50 | -5 |
| 50% | 25 | 0.875 | 100% | 38/50 | -7 |
| 70% | 35 | 1.000 | 100% | 37/50 | -8 |
| 100% | 50 | 1.000 | 100% | 37/50 | -8 |


## OlymMATH — 10 questions, N=8, oracle 8/10

### ORM 0.6B — verifier-only 4/10, vote 4/10, scored 10/10 questions

### A. Structural buckets — ORM 0.6B (OlymMATH)

| bucket | condition | questions | vote | verifier | fixes | breaks | oracle |
|---|---|---:|---:|---:|---:|---:|---:|
| unanimous | `p1 == 1` | 0 | 0/0 | 0/0 | 0 | 0 | 0/0 |
| tie | `n1 == n2` | 2 | 0/2 | 1/2 | 1 | 0 | 2/2 |
| near | `n1 - n2 == 1` | 1 | 0/1 | 0/1 | 0 | 0 | 0/1 |
| clear | `n1 - n2 >= 2` | 7 | 4/7 | 3/7 | 1 | 2 | 6/7 |
| **total** | | **10** | **4/10** | **4/10** | **2** | **2** | **8/10** |

### B. Equal-frequency control — ORM 0.6B (OlymMATH)

| bin | p1 range | questions | vote | verifier | fixes | breaks | oracle |
|---|---|---:|---:|---:|---:|---:|---:|
| bin1 | 0.250–0.375 | 2 | 0/2 | 1/2 | 1 | 0 | 2/2 |
| bin2 | 0.500–0.500 | 2 | 1/2 | 0/2 | 0 | 1 | 1/2 |
| bin3 | 0.500–0.625 | 2 | 0/2 | 0/2 | 0 | 0 | 1/2 |
| bin4 | 0.750–0.750 | 2 | 1/2 | 2/2 | 1 | 0 | 2/2 |
| bin5 | 0.875–0.875 | 2 | 2/2 | 1/2 | 0 | 1 | 2/2 |

### C. Gate frontier — ORM 0.6B (OlymMATH)

| verify | m | implied g | coverage | accuracy | vs vote |
|---|---:|---:|---:|---:|---:|
| 0% | 0 | — | — | 4/10 | +0 |
| 30% | 3 | 0.500 | 100% | 5/10 | +1 |
| 50% | 5 | 0.500 | 100% | 4/10 | +0 |
| 70% | 7 | 0.750 | 100% | 5/10 | +1 |
| 100% | 10 | 0.875 | 100% | 4/10 | +0 |

### ORM 1.7B — verifier-only 4/10, vote 4/10, scored 10/10 questions

### A. Structural buckets — ORM 1.7B (OlymMATH)

| bucket | condition | questions | vote | verifier | fixes | breaks | oracle |
|---|---|---:|---:|---:|---:|---:|---:|
| unanimous | `p1 == 1` | 0 | 0/0 | 0/0 | 0 | 0 | 0/0 |
| tie | `n1 == n2` | 2 | 0/2 | 1/2 | 1 | 0 | 2/2 |
| near | `n1 - n2 == 1` | 1 | 0/1 | 0/1 | 0 | 0 | 0/1 |
| clear | `n1 - n2 >= 2` | 7 | 4/7 | 3/7 | 0 | 1 | 6/7 |
| **total** | | **10** | **4/10** | **4/10** | **1** | **1** | **8/10** |

### B. Equal-frequency control — ORM 1.7B (OlymMATH)

| bin | p1 range | questions | vote | verifier | fixes | breaks | oracle |
|---|---|---:|---:|---:|---:|---:|---:|
| bin1 | 0.250–0.375 | 2 | 0/2 | 1/2 | 1 | 0 | 2/2 |
| bin2 | 0.500–0.500 | 2 | 1/2 | 0/2 | 0 | 1 | 1/2 |
| bin3 | 0.500–0.625 | 2 | 0/2 | 0/2 | 0 | 0 | 1/2 |
| bin4 | 0.750–0.750 | 2 | 1/2 | 1/2 | 0 | 0 | 2/2 |
| bin5 | 0.875–0.875 | 2 | 2/2 | 2/2 | 0 | 0 | 2/2 |

### C. Gate frontier — ORM 1.7B (OlymMATH)

| verify | m | implied g | coverage | accuracy | vs vote |
|---|---:|---:|---:|---:|---:|
| 0% | 0 | — | — | 4/10 | +0 |
| 30% | 3 | 0.500 | 100% | 5/10 | +1 |
| 50% | 5 | 0.500 | 100% | 4/10 | +0 |
| 70% | 7 | 0.750 | 100% | 4/10 | +0 |
| 100% | 10 | 0.875 | 100% | 4/10 | +0 |

### PRM min — verifier-only 2/10, vote 4/10, scored 10/10 questions

### A. Structural buckets — PRM min (OlymMATH)

| bucket | condition | questions | vote | verifier | fixes | breaks | oracle |
|---|---|---:|---:|---:|---:|---:|---:|
| unanimous | `p1 == 1` | 0 | 0/0 | 0/0 | 0 | 0 | 0/0 |
| tie | `n1 == n2` | 2 | 0/2 | 0/2 | 0 | 0 | 2/2 |
| near | `n1 - n2 == 1` | 1 | 0/1 | 0/1 | 0 | 0 | 0/1 |
| clear | `n1 - n2 >= 2` | 7 | 4/7 | 2/7 | 0 | 2 | 6/7 |
| **total** | | **10** | **4/10** | **2/10** | **0** | **2** | **8/10** |

### B. Equal-frequency control — PRM min (OlymMATH)

| bin | p1 range | questions | vote | verifier | fixes | breaks | oracle |
|---|---|---:|---:|---:|---:|---:|---:|
| bin1 | 0.250–0.375 | 2 | 0/2 | 0/2 | 0 | 0 | 2/2 |
| bin2 | 0.500–0.500 | 2 | 1/2 | 0/2 | 0 | 1 | 1/2 |
| bin3 | 0.500–0.625 | 2 | 0/2 | 0/2 | 0 | 0 | 1/2 |
| bin4 | 0.750–0.750 | 2 | 1/2 | 1/2 | 0 | 0 | 2/2 |
| bin5 | 0.875–0.875 | 2 | 2/2 | 1/2 | 0 | 1 | 2/2 |

### C. Gate frontier — PRM min (OlymMATH)

| verify | m | implied g | coverage | accuracy | vs vote |
|---|---:|---:|---:|---:|---:|
| 0% | 0 | — | — | 4/10 | +0 |
| 30% | 3 | 0.500 | 100% | 4/10 | +0 |
| 50% | 5 | 0.500 | 100% | 3/10 | -1 |
| 70% | 7 | 0.750 | 100% | 3/10 | -1 |
| 100% | 10 | 0.875 | 100% | 2/10 | -2 |

wrote artifacts\extension-scores\phase2\phase2-buckets.json

## Acceptance — agreement with the accepted phase-1 pipeline

| check | got | expected | result |
|---|---|---|---|
| AIME N=8, vote accuracy | 45 | 45 | PASS |
| AIME N=8, ORM 0.6B verifier-only | 43 | 43 | PASS |
| AIME N=8, ORM 1.7B verifier-only | 45 | 45 | PASS |
| OlymMATH N=8, vote accuracy | 4 | 4 | PASS |
| OlymMATH N=8, ORM 0.6B verifier-only | 4 | 4 | PASS |
| OlymMATH N=8, ORM 1.7B verifier-only | 4 | 4 | PASS |
| OlymMATH N=8, PRM min verifier-only | 2 | 2 | PASS |
| bucket question counts sum (AIME) | 50 | 50 | PASS |
| bucket question counts sum (OlymMATH) | 10 | 10 | PASS |
| equal-frequency bin counts (AIME) | 10, 10, 10, 10, 10 | 10, 10, 10, 10, 10 | PASS |
| equal-frequency bin counts (OlymMATH) | 2, 2, 2, 2, 2 | 2, 2, 2, 2, 2 | PASS |
| frontier verify counts (AIME) | 0, 15, 25, 35, 50 | 0, 15, 25, 35, 50 | PASS |
| frontier verify counts (OlymMATH) | 0, 3, 5, 7, 10 | 0, 3, 5, 7, 10 | PASS |
| frontier at 0% equals the vote (AIME) | 45, 45, 45 | 45, 45, 45 | PASS |
| frontier at 100% equals verifier-only (AIME) | 43, 45, 37 | 43, 45, 37 | PASS |
| frontier at 0% equals the vote (OlymMATH) | 4, 4, 4 | 4, 4, 4 | PASS |
| frontier at 100% equals verifier-only (OlymMATH) | 4, 4, 2 | 4, 4, 2 | PASS |

AIME PRM has no accepted phase-1 reference row: those numbers are exploratory.

RESULT: PASS - every acceptance row reproduces the phase-1 table exactly.
