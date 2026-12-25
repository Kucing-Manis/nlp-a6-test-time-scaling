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

## Revision 2 — prompted judges in the same table, and the two-level gate

### D1. Question set — 20 questions (10 AIME + 10 OlymMATH), N=8

The prompted judges exist on these questions only. Every number below is on this set,
not on the 50-question pool.

AIME (10):
  `aime:1986:aime:13`, `aime:1987:aime:12`, `aime:1988:aime:11`, `aime:1988:aime:13`, `aime:1990:aime:12`
  `aime:1998:aime:13`, `aime:1999:aime:14`, `aime:2000:aime-ii:12`, `aime:2011:aime-ii:14`, `aime:2016:aime-i:14`

OlymMATH (10):
  `olymmath-hard:OlymMATH-HARD-0-EN`, `olymmath-hard:OlymMATH-HARD-12-EN`, `olymmath-hard:OlymMATH-HARD-17-EN`, `olymmath-hard:OlymMATH-HARD-18-EN`, `olymmath-hard:OlymMATH-HARD-33-EN`
  `olymmath-hard:OlymMATH-HARD-34-EN`, `olymmath-hard:OlymMATH-HARD-44-EN`, `olymmath-hard:OlymMATH-HARD-80-EN`, `olymmath-hard:OlymMATH-HARD-95-EN`, `olymmath-hard:OlymMATH-HARD-97-EN`

AIME questions in the pool but outside this set (40):
  `aime:1984:aime:12`, `aime:1986:aime:14`, `aime:1986:aime:15`, `aime:1987:aime:11`, `aime:1994:aime:15`
  `aime:1995:aime:14`, `aime:1995:aime:15`, `aime:1996:aime:13`, `aime:1996:aime:15`, `aime:2000:aime-ii:11`
  `aime:2001:aime-ii:11`, `aime:2001:aime-ii:13`, `aime:2003:aime-i:14`, `aime:2003:aime-ii:14`, `aime:2004:aime-i:14`
  `aime:2004:aime-ii:14`, `aime:2004:aime-ii:15`, `aime:2005:aime-i:11`, `aime:2005:aime-i:12`, `aime:2005:aime-i:14`
  `aime:2005:aime-ii:15`, `aime:2006:aime-ii:11`, `aime:2007:aime-ii:11`, `aime:2008:aime-i:13`, `aime:2008:aime-ii:11`
  `aime:2011:aime-ii:12`, `aime:2012:aime-i:11`, `aime:2012:aime-ii:14`, `aime:2013:aime-ii:14`, `aime:2013:aime-ii:15`
  `aime:2015:aime-ii:12`, `aime:2016:aime-ii:11`, `aime:2018:aime-i:12`, `aime:2018:aime-ii:13`, `aime:2020:aime-i:13`
  `aime:2021:aime-i:12`, `aime:2022:aime-ii:14`, `aime:2023:aime-ii:12`, `aime:2023:aime-ii:15`, `aime:2024:aime-ii:13`

### D2. Accuracy on those 20 questions

| rule | usable slots | AIME | OlymMATH | all 20 | fixes | breaks |
|---|---:|---:|---:|---:|---:|---:|
| vote | 160 | 10/10 | 4/10 | 14/20 | 0 | 0 |
| V1 outcome | 135 | 10/10 | 6/10 | 16/20 | 3 | 1 |
| V2 process | 156 | 10/10 | 6/10 | 16/20 | 2 | 0 |
| ORM 0.6B | 160 | 10/10 | 4/10 | 14/20 | 2 | 2 |
| ORM 1.7B | 160 | 10/10 | 4/10 | 14/20 | 1 | 1 |
| PRM min | 160 | 10/10 | 2/10 | 12/20 | 0 | 2 |

Fixes and breaks are against the vote on the same questions. A candidate the judge did
not score is unselectable, never zero.

### D3. Structural buckets on those 20 questions

| bucket | rule | questions | vote | correct | fixes | breaks | oracle |
|---|---|---:|---:|---:|---:|---:|---:|
| unanimous | vote | 7 | 7/7 | 7/7 | 0 | 0 | 7/7 |
| unanimous | V1 outcome | 7 | 7/7 | 7/7 | 0 | 0 | 7/7 |
| unanimous | V2 process | 7 | 7/7 | 7/7 | 0 | 0 | 7/7 |
| unanimous | ORM 0.6B | 7 | 7/7 | 7/7 | 0 | 0 | 7/7 |
| unanimous | ORM 1.7B | 7 | 7/7 | 7/7 | 0 | 0 | 7/7 |
| unanimous | PRM min | 7 | 7/7 | 7/7 | 0 | 0 | 7/7 |
| tie | vote | 2 | 0/2 | 0/2 | 0 | 0 | 2/2 |
| tie | V1 outcome | 2 | 0/2 | 2/2 | 2 | 0 | 2/2 |
| tie | V2 process | 2 | 0/2 | 1/2 | 1 | 0 | 2/2 |
| tie | ORM 0.6B | 2 | 0/2 | 1/2 | 1 | 0 | 2/2 |
| tie | ORM 1.7B | 2 | 0/2 | 1/2 | 1 | 0 | 2/2 |
| tie | PRM min | 2 | 0/2 | 0/2 | 0 | 0 | 2/2 |
| near | vote | 1 | 0/1 | 0/1 | 0 | 0 | 0/1 |
| near | V1 outcome | 1 | 0/1 | 0/1 | 0 | 0 | 0/1 |
| near | V2 process | 1 | 0/1 | 0/1 | 0 | 0 | 0/1 |
| near | ORM 0.6B | 1 | 0/1 | 0/1 | 0 | 0 | 0/1 |
| near | ORM 1.7B | 1 | 0/1 | 0/1 | 0 | 0 | 0/1 |
| near | PRM min | 1 | 0/1 | 0/1 | 0 | 0 | 0/1 |
| clear | vote | 10 | 7/10 | 7/10 | 0 | 0 | 9/10 |
| clear | V1 outcome | 10 | 7/10 | 7/10 | 1 | 1 | 9/10 |
| clear | V2 process | 10 | 7/10 | 8/10 | 1 | 0 | 9/10 |
| clear | ORM 0.6B | 10 | 7/10 | 6/10 | 1 | 2 | 9/10 |
| clear | ORM 1.7B | 10 | 7/10 | 6/10 | 0 | 1 | 9/10 |
| clear | PRM min | 10 | 7/10 | 5/10 | 0 | 2 | 9/10 |

| total | rule | questions | vote | correct | fixes | breaks | oracle |
|---|---|---:|---:|---:|---:|---:|---:|
| **total** | vote | **20** | **14/20** | **14/20** | **0** | **0** | **18/20** |
| **total** | V1 outcome | **20** | **14/20** | **16/20** | **3** | **1** | **18/20** |
| **total** | V2 process | **20** | **14/20** | **16/20** | **2** | **0** | **18/20** |
| **total** | ORM 0.6B | **20** | **14/20** | **14/20** | **2** | **2** | **18/20** |
| **total** | ORM 1.7B | **20** | **14/20** | **14/20** | **1** | **1** | **18/20** |
| **total** | PRM min | **20** | **14/20** | **12/20** | **0** | **2** | **18/20** |

### E. Two-level gate vs the flat rank gate (filter: tie, near)

The flat gate verifies the first `m = round(f · Q)` questions by `(p1, question_id)`;
the two-level gate restricts to the allowed buckets first and then spends at most `m`
calls inside them. `Q` is every question in the pool, so the eligible set saturates.

**AIME** — 50 questions, vote 45/50, eligible 9 (tie, near)

| verifier | verify % | flat m | flat acc | flat Δ | 2-level m | 2-level acc | 2-level Δ |
|---|---:|---:|---:|---:|---:|---:|---:|
| ORM 0.6B | 0% | 0 | 45/50 | +0 | 0 | 45/50 | +0 |
| ORM 0.6B | 30% | 15 | 44/50 | -1 | 9 | 45/50 | +0 |
| ORM 0.6B | 50% | 25 | 44/50 | -1 | 9 | 45/50 | +0 |
| ORM 0.6B | 70% | 35 | 43/50 | -2 | 9 | 45/50 | +0 |
| ORM 0.6B | 100% | 50 | 43/50 | -2 | 9 | 45/50 | +0 |
| ORM 1.7B | 0% | 0 | 45/50 | +0 | 0 | 45/50 | +0 |
| ORM 1.7B | 30% | 15 | 46/50 | +1 | 9 | 46/50 | +1 |
| ORM 1.7B | 50% | 25 | 46/50 | +1 | 9 | 46/50 | +1 |
| ORM 1.7B | 70% | 35 | 45/50 | +0 | 9 | 46/50 | +1 |
| ORM 1.7B | 100% | 50 | 45/50 | +0 | 9 | 46/50 | +1 |
| PRM min | 0% | 0 | 45/50 | +0 | 0 | 45/50 | +0 |
| PRM min | 30% | 15 | 40/50 | -5 | 9 | 43/50 | -2 |
| PRM min | 50% | 25 | 38/50 | -7 | 9 | 43/50 | -2 |
| PRM min | 70% | 35 | 37/50 | -8 | 9 | 43/50 | -2 |
| PRM min | 100% | 50 | 37/50 | -8 | 9 | 43/50 | -2 |

**OlymMATH** — 10 questions, vote 4/10, eligible 3 (tie, near)

| verifier | verify % | flat m | flat acc | flat Δ | 2-level m | 2-level acc | 2-level Δ |
|---|---:|---:|---:|---:|---:|---:|---:|
| ORM 0.6B | 0% | 0 | 4/10 | +0 | 0 | 4/10 | +0 |
| ORM 0.6B | 30% | 3 | 5/10 | +1 | 3 | 5/10 | +1 |
| ORM 0.6B | 50% | 5 | 4/10 | +0 | 3 | 5/10 | +1 |
| ORM 0.6B | 70% | 7 | 5/10 | +1 | 3 | 5/10 | +1 |
| ORM 0.6B | 100% | 10 | 4/10 | +0 | 3 | 5/10 | +1 |
| ORM 1.7B | 0% | 0 | 4/10 | +0 | 0 | 4/10 | +0 |
| ORM 1.7B | 30% | 3 | 5/10 | +1 | 3 | 5/10 | +1 |
| ORM 1.7B | 50% | 5 | 4/10 | +0 | 3 | 5/10 | +1 |
| ORM 1.7B | 70% | 7 | 4/10 | +0 | 3 | 5/10 | +1 |
| ORM 1.7B | 100% | 10 | 4/10 | +0 | 3 | 5/10 | +1 |
| PRM min | 0% | 0 | 4/10 | +0 | 0 | 4/10 | +0 |
| PRM min | 30% | 3 | 4/10 | +0 | 3 | 4/10 | +0 |
| PRM min | 50% | 5 | 3/10 | -1 | 3 | 4/10 | +0 |
| PRM min | 70% | 7 | 3/10 | -1 | 3 | 4/10 | +0 |
| PRM min | 100% | 10 | 2/10 | -2 | 3 | 4/10 | +0 |

wrote artifacts\extension-scores\phase2\phase2-revision2.json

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
| 20-question set size | 20 | 20 | PASS |
| 20-question set composition (AIME, OlymMATH) | 10, 10 | 10, 10 | PASS |
| vote on the 20 | 14 | 14 | PASS |
| V1 on the 20 | 16 | 16 | PASS |
| V2 on the 20 | 16 | 16 | PASS |
| ORM 0.6B / 1.7B / PRM on the 20 | 14, 14, 12 | 14, 14, 12 | PASS |
| V1 fixes / breaks on the 20 | 3, 1 | 3, 1 | PASS |
| V2 fixes / breaks on the 20 | 2, 0 | 2, 0 | PASS |
| ORM 0.6B fixes / breaks on the 20 | 2, 2 | 2, 2 | PASS |
| ORM 1.7B fixes / breaks on the 20 | 1, 1 | 1, 1 | PASS |
| PRM fixes / breaks on the 20 | 0, 2 | 0, 2 | PASS |
| AIME half of the 20: vote and all five verifiers | 10, 10, 10, 10, 10, 10 | 10, 10, 10, 10, 10, 10 | PASS |
| AIME half of the 20: fixes and breaks, all zero | 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 | 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 | PASS |
| two-level gate, AIME eligible set at f>=30% | 9, 9, 9, 9 | 9, 9, 9, 9 | PASS |
| two-level gate, AIME accuracy (ORM 0.6B) at f>=30% | 45, 45, 45, 45 | 45, 45, 45, 45 | PASS |
| two-level gate, AIME accuracy (ORM 1.7B) at f>=30% | 46, 46, 46, 46 | 46, 46, 46, 46 | PASS |
| two-level gate, AIME accuracy (PRM min) at f>=30% | 43, 43, 43, 43 | 43, 43, 43, 43 | PASS |
| two-level gate, AIME accuracy at 0% | 45 | 45 | PASS |
| two-level gate, OlymMATH eligible set at f>=30% | 3, 3, 3, 3 | 3, 3, 3, 3 | PASS |
| two-level gate, OlymMATH accuracy (ORM 0.6B) at f>=30% | 5, 5, 5, 5 | 5, 5, 5, 5 | PASS |
| two-level gate, OlymMATH accuracy (ORM 1.7B) at f>=30% | 5, 5, 5, 5 | 5, 5, 5, 5 | PASS |
| two-level gate, OlymMATH accuracy (PRM min) at f>=30% | 4, 4, 4, 4 | 4, 4, 4, 4 | PASS |
| two-level gate, OlymMATH accuracy at 0% | 4 | 4 | PASS |

AIME PRM has no accepted phase-1 reference row: those numbers are exploratory.

RESULT: PASS - every acceptance row reproduces the reference tables exactly.
