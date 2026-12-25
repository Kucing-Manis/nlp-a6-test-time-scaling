## Per-benchmark G-only gate at N=10 (convention B)

Gate: buckets tie + near only; per benchmark, eligible questions sorted ascending by (p1, question_id), at most m_b = ceil(f * Q_b / 100) verified; f in 5, 10, 30, 50 percent. G only adopts the verifier answer group (highest group score, earliest candidate index on ties); no usable pick falls back to the vote. Denominators are 50 / 30 / 80.

### Gate counts

| benchmark | Q_b | eligible_b | 5% m_b | 5% verified | 10% m_b | 10% verified | 30% m_b | 30% verified | 50% m_b | 50% verified |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AIME | 50 | 8 | 3 | 3 | 5 | 5 | 15 | 8 | 25 | 8 |
| OlymMATH | 30 | 9 | 2 | 2 | 3 | 3 | 9 | 9 | 15 | 9 |
| pooled | 80 | 17 | n/a | 5 | n/a | 8 | n/a | 17 | n/a | 17 |

## Primary aggregation: best

### f = 5% (AIME m_b = 3, verified 3; OlymMATH m_b = 2, verified 2; pooled verified 5)

| verifier | AIME (50) | OlymMATH (30) | Total (80) |
|---|---:|---:|---:|
| ORM 0.6B | 44/50 (0+/1-) | 7/30 (0+/1-) | 51/80 (0+/2-) |
| ORM 1.7B | 45/50 (0+/0-) | 7/30 (0+/1-) | 52/80 (0+/1-) |
| PRM min | 44/50 (0+/1-) | 7/30 (0+/1-) | 51/80 (0+/2-) |
| V1 | 46/50 (2+/1-) | 8/30 (1+/1-) | 54/80 (3+/2-) |
| V2 | 46/50 (1+/0-) | 9/30 (1+/0-) | 55/80 (2+/0-) |

### f = 10% (AIME m_b = 5, verified 5; OlymMATH m_b = 3, verified 3; pooled verified 8)

| verifier | AIME (50) | OlymMATH (30) | Total (80) |
|---|---:|---:|---:|
| ORM 0.6B | 45/50 (1+/1-) | 7/30 (0+/1-) | 52/80 (1+/2-) |
| ORM 1.7B | 46/50 (1+/0-) | 7/30 (0+/1-) | 53/80 (1+/1-) |
| PRM min | 44/50 (0+/1-) | 7/30 (0+/1-) | 51/80 (0+/2-) |
| V1 | 47/50 (3+/1-) | 9/30 (2+/1-) | 56/80 (5+/2-) |
| V2 | 47/50 (2+/0-) | 10/30 (2+/0-) | 57/80 (4+/0-) |

### f = 30% (AIME m_b = 15, verified 8; OlymMATH m_b = 9, verified 9; pooled verified 17)

| verifier | AIME (50) | OlymMATH (30) | Total (80) |
|---|---:|---:|---:|
| ORM 0.6B | 44/50 (1+/2-) | 7/30 (1+/2-) | 51/80 (2+/4-) |
| ORM 1.7B | 46/50 (1+/0-) | 7/30 (1+/2-) | 53/80 (2+/2-) |
| PRM min | 43/50 (0+/2-) | 5/30 (0+/3-) | 48/80 (0+/5-) |
| V1 | 46/50 (3+/2-) | 10/30 (4+/2-) | 56/80 (7+/4-) |
| V2 | 46/50 (2+/1-) | 10/30 (2+/0-) | 56/80 (4+/1-) |

### f = 50% (AIME m_b = 25, verified 8; OlymMATH m_b = 15, verified 9; pooled verified 17)

| verifier | AIME (50) | OlymMATH (30) | Total (80) |
|---|---:|---:|---:|
| ORM 0.6B | 44/50 (1+/2-) | 7/30 (1+/2-) | 51/80 (2+/4-) |
| ORM 1.7B | 46/50 (1+/0-) | 7/30 (1+/2-) | 53/80 (2+/2-) |
| PRM min | 43/50 (0+/2-) | 5/30 (0+/3-) | 48/80 (0+/5-) |
| V1 | 46/50 (3+/2-) | 10/30 (4+/2-) | 56/80 (7+/4-) |
| V2 | 46/50 (2+/1-) | 10/30 (2+/0-) | 56/80 (4+/1-) |

## Secondary aggregation: sum (appendix)

### f = 5% (AIME m_b = 3, verified 3; OlymMATH m_b = 2, verified 2; pooled verified 5)

| verifier | AIME (50) | OlymMATH (30) | Total (80) |
|---|---:|---:|---:|
| ORM 0.6B | 46/50 (1+/0-) | 7/30 (0+/1-) | 53/80 (1+/1-) |
| ORM 1.7B | 46/50 (1+/0-) | 7/30 (0+/1-) | 53/80 (1+/1-) |
| PRM min | 45/50 (1+/1-) | 7/30 (0+/1-) | 52/80 (1+/2-) |
| V1 | 46/50 (2+/1-) | 9/30 (1+/0-) | 55/80 (3+/1-) |
| V2 | 46/50 (1+/0-) | 9/30 (1+/0-) | 55/80 (2+/0-) |

### f = 10% (AIME m_b = 5, verified 5; OlymMATH m_b = 3, verified 3; pooled verified 8)

| verifier | AIME (50) | OlymMATH (30) | Total (80) |
|---|---:|---:|---:|
| ORM 0.6B | 46/50 (1+/0-) | 7/30 (0+/1-) | 53/80 (1+/1-) |
| ORM 1.7B | 46/50 (1+/0-) | 7/30 (0+/1-) | 53/80 (1+/1-) |
| PRM min | 46/50 (2+/1-) | 7/30 (0+/1-) | 53/80 (2+/2-) |
| V1 | 47/50 (3+/1-) | 10/30 (2+/0-) | 57/80 (5+/1-) |
| V2 | 47/50 (2+/0-) | 10/30 (2+/0-) | 57/80 (4+/0-) |

### f = 30% (AIME m_b = 15, verified 8; OlymMATH m_b = 9, verified 9; pooled verified 17)

| verifier | AIME (50) | OlymMATH (30) | Total (80) |
|---|---:|---:|---:|
| ORM 0.6B | 46/50 (1+/0-) | 9/30 (2+/1-) | 55/80 (3+/1-) |
| ORM 1.7B | 46/50 (1+/0-) | 8/30 (1+/1-) | 54/80 (2+/1-) |
| PRM min | 46/50 (2+/1-) | 8/30 (1+/1-) | 54/80 (3+/2-) |
| V1 | 47/50 (3+/1-) | 11/30 (4+/1-) | 58/80 (7+/2-) |
| V2 | 47/50 (2+/0-) | 11/30 (3+/0-) | 58/80 (5+/0-) |

### f = 50% (AIME m_b = 25, verified 8; OlymMATH m_b = 15, verified 9; pooled verified 17)

| verifier | AIME (50) | OlymMATH (30) | Total (80) |
|---|---:|---:|---:|
| ORM 0.6B | 46/50 (1+/0-) | 9/30 (2+/1-) | 55/80 (3+/1-) |
| ORM 1.7B | 46/50 (1+/0-) | 8/30 (1+/1-) | 54/80 (2+/1-) |
| PRM min | 46/50 (2+/1-) | 8/30 (1+/1-) | 54/80 (3+/2-) |
| V1 | 47/50 (3+/1-) | 11/30 (4+/1-) | 58/80 (7+/2-) |
| V2 | 47/50 (2+/0-) | 11/30 (3+/0-) | 58/80 (5+/0-) |

## Appendix: verified question IDs

| fraction | benchmark | verified IDs |
|---|---|---|
| 5% | AIME | aime:1994:aime:15, aime:2000:aime-ii:11, aime:2016:aime-ii:11 |
| 5% | OlymMATH | olymmath-hard:OlymMATH-HARD-20-EN, olymmath-hard:OlymMATH-HARD-48-EN |
| 10% | AIME | aime:1994:aime:15, aime:2000:aime-ii:11, aime:2016:aime-ii:11, aime:2001:aime-ii:13, aime:2003:aime-ii:14 |
| 10% | OlymMATH | olymmath-hard:OlymMATH-HARD-20-EN, olymmath-hard:OlymMATH-HARD-48-EN, olymmath-hard:OlymMATH-HARD-80-EN |
| 30% | AIME | aime:1994:aime:15, aime:2000:aime-ii:11, aime:2016:aime-ii:11, aime:2001:aime-ii:13, aime:2003:aime-ii:14, aime:2004:aime-i:14, aime:2004:aime-ii:15, aime:2012:aime-i:11 |
| 30% | OlymMATH | olymmath-hard:OlymMATH-HARD-20-EN, olymmath-hard:OlymMATH-HARD-48-EN, olymmath-hard:OlymMATH-HARD-80-EN, olymmath-hard:OlymMATH-HARD-99-EN, olymmath-hard:OlymMATH-HARD-44-EN, olymmath-hard:OlymMATH-HARD-55-EN, olymmath-hard:OlymMATH-HARD-60-EN, olymmath-hard:OlymMATH-HARD-78-EN, olymmath-hard:OlymMATH-HARD-95-EN |
| 50% | AIME | aime:1994:aime:15, aime:2000:aime-ii:11, aime:2016:aime-ii:11, aime:2001:aime-ii:13, aime:2003:aime-ii:14, aime:2004:aime-i:14, aime:2004:aime-ii:15, aime:2012:aime-i:11 |
| 50% | OlymMATH | olymmath-hard:OlymMATH-HARD-20-EN, olymmath-hard:OlymMATH-HARD-48-EN, olymmath-hard:OlymMATH-HARD-80-EN, olymmath-hard:OlymMATH-HARD-99-EN, olymmath-hard:OlymMATH-HARD-44-EN, olymmath-hard:OlymMATH-HARD-55-EN, olymmath-hard:OlymMATH-HARD-60-EN, olymmath-hard:OlymMATH-HARD-78-EN, olymmath-hard:OlymMATH-HARD-95-EN |

