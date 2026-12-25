## Per-benchmark G-only gate at N=10 (convention B; V4 min, V1/V2 candidate-level)

Gate: buckets tie + near only; per benchmark, eligible questions sorted ascending by (p1, question_id), at most m_b = ceil(f * Q_b / 100) verified; f in 5, 10, 30, 50 percent. G only adopts the verifier answer group (highest group score, earliest candidate index on ties); no usable pick falls back to the vote. Denominators are 50 / 30 / 80. V4 (PRM) primary aggregation is min (single-value score read from the V4-min exports, score == min). V1/V2 use the candidate-level selection rule for both best and sum (G-only candidate-level selection is aggregation-independent).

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
| V1 | 46/50 (2+/1-) | 8/30 (1+/1-) | 54/80 (3+/2-) |
| V2 | 46/50 (1+/0-) | 9/30 (1+/0-) | 55/80 (2+/0-) |

### f = 10% (AIME m_b = 5, verified 5; OlymMATH m_b = 3, verified 3; pooled verified 8)

| verifier | AIME (50) | OlymMATH (30) | Total (80) |
|---|---:|---:|---:|
| ORM 0.6B | 46/50 (1+/0-) | 7/30 (0+/1-) | 53/80 (1+/1-) |
| ORM 1.7B | 46/50 (1+/0-) | 7/30 (0+/1-) | 53/80 (1+/1-) |
| PRM min | 46/50 (2+/1-) | 7/30 (0+/1-) | 53/80 (2+/2-) |
| V1 | 47/50 (3+/1-) | 9/30 (2+/1-) | 56/80 (5+/2-) |
| V2 | 47/50 (2+/0-) | 10/30 (2+/0-) | 57/80 (4+/0-) |

### f = 30% (AIME m_b = 15, verified 8; OlymMATH m_b = 9, verified 9; pooled verified 17)

| verifier | AIME (50) | OlymMATH (30) | Total (80) |
|---|---:|---:|---:|
| ORM 0.6B | 46/50 (1+/0-) | 9/30 (2+/1-) | 55/80 (3+/1-) |
| ORM 1.7B | 46/50 (1+/0-) | 8/30 (1+/1-) | 54/80 (2+/1-) |
| PRM min | 46/50 (2+/1-) | 8/30 (1+/1-) | 54/80 (3+/2-) |
| V1 | 46/50 (3+/2-) | 10/30 (4+/2-) | 56/80 (7+/4-) |
| V2 | 46/50 (2+/1-) | 10/30 (2+/0-) | 56/80 (4+/1-) |

### f = 50% (AIME m_b = 25, verified 8; OlymMATH m_b = 15, verified 9; pooled verified 17)

| verifier | AIME (50) | OlymMATH (30) | Total (80) |
|---|---:|---:|---:|
| ORM 0.6B | 46/50 (1+/0-) | 9/30 (2+/1-) | 55/80 (3+/1-) |
| ORM 1.7B | 46/50 (1+/0-) | 8/30 (1+/1-) | 54/80 (2+/1-) |
| PRM min | 46/50 (2+/1-) | 8/30 (1+/1-) | 54/80 (3+/2-) |
| V1 | 46/50 (3+/2-) | 10/30 (4+/2-) | 56/80 (7+/4-) |
| V2 | 46/50 (2+/1-) | 10/30 (2+/0-) | 56/80 (4+/1-) |

## Reference comparisons (old gate-gonly table vs new table)

V4 best cells old vs new (min): 12/12 identical.

V1/V2 best cells old vs new (candidate-level): 24/24 identical.

V1/V2 sum cells old (group-level) vs new (candidate-level): 8/24 identical; 16 changed:

| verifier | benchmark | fraction | old | new |
|---|---|---:|---|---|
| V1 | aime | 30% | 47/50 (3+/1-, ch 5) | 46/50 (3+/2-, ch 6) |
| V1 | aime | 50% | 47/50 (3+/1-, ch 5) | 46/50 (3+/2-, ch 6) |
| V1 | olymmath | 5% | 9/30 (1+/0-, ch 1) | 8/30 (1+/1-, ch 2) |
| V1 | olymmath | 10% | 10/30 (2+/0-, ch 2) | 9/30 (2+/1-, ch 3) |
| V1 | olymmath | 30% | 11/30 (4+/1-, ch 6) | 10/30 (4+/2-, ch 8) |
| V1 | olymmath | 50% | 11/30 (4+/1-, ch 6) | 10/30 (4+/2-, ch 8) |
| V1 | pooled | 5% | 55/80 (3+/1-, ch 4) | 54/80 (3+/2-, ch 5) |
| V1 | pooled | 10% | 57/80 (5+/1-, ch 7) | 56/80 (5+/2-, ch 8) |
| V1 | pooled | 30% | 58/80 (7+/2-, ch 11) | 56/80 (7+/4-, ch 14) |
| V1 | pooled | 50% | 58/80 (7+/2-, ch 11) | 56/80 (7+/4-, ch 14) |
| V2 | aime | 30% | 47/50 (2+/0-, ch 3) | 46/50 (2+/1-, ch 4) |
| V2 | aime | 50% | 47/50 (2+/0-, ch 3) | 46/50 (2+/1-, ch 4) |
| V2 | olymmath | 30% | 11/30 (3+/0-, ch 4) | 10/30 (2+/0-, ch 3) |
| V2 | olymmath | 50% | 11/30 (3+/0-, ch 4) | 10/30 (2+/0-, ch 3) |
| V2 | pooled | 30% | 58/80 (5+/0-, ch 7) | 56/80 (4+/1-, ch 7) |
| V2 | pooled | 50% | 58/80 (5+/0-, ch 7) | 56/80 (4+/1-, ch 7) |

## Pick differences (candidate-level vs old group-level)

| judge | aggregation | pick differs | correctness differs | questions differing |
|---|---|---:|---:|---:|
| V1 | best | 1 | 0 | 1 |
| V1 | sum | 8 | 3 | 8 |
| V2 | best | 1 | 1 | 1 |
| V2 | sum | 4 | 4 | 4 |

| judge | aggregation | question_id | group pick | group pick_correct | candidate pick | candidate pick_correct |
|---|---|---|---|---|---|---|
| V1 | best | olymmath-hard:OlymMATH-HARD-33-EN | '\\frac{2}{1013}' | False | '\\frac{1}{2023}' | False |
| V1 | sum | aime:2004:aime-ii:15 | Fraction(593, 1) | True | Fraction(592, 1) | False |
| V1 | sum | aime:2011:aime-ii:12 | Fraction(97, 1) | True | Fraction(163, 1) | False |
| V1 | sum | olymmath-hard:OlymMATH-HARD-23-EN | '2' | False | '2^{1012}' | False |
| V1 | sum | olymmath-hard:OlymMATH-HARD-33-EN | '\\frac{2}{1013}' | False | '\\frac{1}{2023}' | False |
| V1 | sum | olymmath-hard:OlymMATH-HARD-48-EN | '\\frac{15\\sqrt{2}}{2}' | True | '3' | False |
| V1 | sum | olymmath-hard:OlymMATH-HARD-52-EN | '\\frac{7\\sqrt{2}}{4}' | False | '4' | False |
| V1 | sum | olymmath-hard:OlymMATH-HARD-9-EN | '\\sqrt[4]{3}' | True | '3^{1/4}' | True |
| V1 | sum | olymmath-hard:OlymMATH-HARD-99-EN | '1295' | False | '1225' | False |
| V2 | best | olymmath-hard:OlymMATH-HARD-18-EN | '\\frac{4\\sqrt{3}}{3}' | False | '-\\frac{4}{\\sqrt{3}}' | True |
| V2 | sum | aime:2004:aime-ii:15 | Fraction(593, 1) | True | Fraction(592, 1) | False |
| V2 | sum | aime:2021:aime-i:12 | Fraction(19, 1) | True | Fraction(93, 1) | False |
| V2 | sum | olymmath-hard:OlymMATH-HARD-18-EN | '\\frac{4\\sqrt{3}}{3}' | False | '-\\frac{4}{\\sqrt{3}}' | True |
| V2 | sum | olymmath-hard:OlymMATH-HARD-78-EN | '11^8(5^{11}-4^{11})' | True | '11^8' | False |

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

