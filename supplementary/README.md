# Supplementary audit material (post-hoc)

This directory collects post-hoc audit reports produced after the final report
`NLP_Final_Project___Group_174___Test_Time_Scaling.pdf` and after the core owner
returned the held-out grading results. They are not part of the frozen extension
protocol and do not change the frozen results at commits `484ddba` and `873dd0e`.

- `2026-12-24-final-audit/` — BCAV final offline audit: full report, English summary,
  and paper-impact notes.
- `2026-12-24-grouping-ablation/` — parsed-value vs. symbolic-equivalence grouping
  2×2 ablation: handoff, report, English summary, paper-impact notes, summary,
  validation, statistical plan, and reproduction notes.

The reports contain aggregate results and, where needed for traceability, a small
number of held-out question identifiers. They do **not** contain the per-candidate
grading CSVs, the per-question CSV dumps, or the audit ZIPs. Those remain with the
core author under the protocol in `docs/EXTENSION_WORKFLOW.md` ("Prefer storing
private held-out labels/results in a separate access-controlled local directory or
private storage outside the repo entirely").

## Withheld raw grading files (not in Git)

| file | rows | SHA-256 |
| --- | ---: | --- |
| `main.csv` | 1500 | `121C11C29A26EE106D31104413F1DE2989B10A92286A3624410E3F29393CF1E4` |
| `repeat.csv` | 500 | `DCC2A40060800497B95E193BD12E45DB32ADC83238CE03E272B8E0D413340EE8` |
| `a6-bcav-final-audit-20261224.zip` | — | `783AB3BC68E09AC78492E793BCAE1EBF9EF8BEA061DCF7DC62AEB63382465BDF` |
| `a6-grouping-rule-ablation-20261224.zip` | — | `0336F3F81037ED5526A125D54036DA52A7112F2CD59882F880AC6FD795CA7C6C` |

The raw files can be obtained from the core author. If release is approved, use a
separate access-controlled location (or a separate private repository) rather than
adding raw held-out labels to this repository's history.

The two PDFs in the working tree are intermediate files and are not included here.
