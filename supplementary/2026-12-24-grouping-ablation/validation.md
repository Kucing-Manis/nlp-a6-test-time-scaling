# 验收与校验记录（validation）

## 1. 逐项验收结果

| 检查项 | 结果 | 细节 |
| --- | --- | --- |
| A 冻结预测 Main | PASS | 3000/3000 行，key 集合相等=True，字段差异=0 |
| A 冻结预测 Repeat | PASS | 1000/1000 行，key 集合相等=True，字段差异=0 |
| A 上一轮审计预测 Main | PASS | 3000/3000 行，字段差异=0 |
| B 上一轮审计预测 Main | PASS | 3000/3000 行，字段差异=0 |
| A 上一轮审计预测 Repeat | PASS | 1000/1000 行，字段差异=0 |
| B 上一轮审计预测 Repeat | PASS | 1000/1000 行，字段差异=0 |
| A 上一轮审计预测 Dev | PARTIAL（PRM 源文件差异） | 1600 行；差异 73 字段 / 9 题，全部为 dev PRM；见下节，换 mean 后 1600/1600 复现 |
| B 上一轮审计预测 Dev | PARTIAL（PRM 源文件差异） | 1600 行；差异 73 字段 / 9 题，全部为 dev PRM；见下节，换 mean 后 1600/1600 复现 |
| D Vote 对齐 Core M1（3 cohorts） | PASS | dev: partition=0, cid=0, key=0, answer=0, correct=0, D1/D2 diff=0；main: partition=0, cid=0, key=0, answer=0, correct=0, D1/D2 diff=0；repeat: partition=0, cid=0, key=0, answer=0, correct=0, D1/D2 diff=0 |
| Dev M1 与最终审计 m1_vs_bcav_vote 交叉检查 | PASS | 80/80 行 m1_candidate_id/m1_correct/m1_key 一致；分区差异题集合一致=True（6 题，均 OlymMATH-HARD） |
| Margin-only 恒等式 | PASS | 270/270 通过；LHS=C_margin-C_full，RHS=未触发 Regression-Repair |
| BCAV@50% 等价 Margin-only | PASS | 90/90 通过；cap 覆盖全部 eligible=True |
| Repeat question_id ⊆ Main | PASS | repeat 50 题，main 150 题 |
| 符号比较 unresolved/issues/ambiguities | PASS（全 0） | main/repeat 来自最终审计 m1_groups.json：unresolved/issues/ambiguities=0；dev 重算：unresolved=0, ambiguities=0, issues=0；缓存状态 different/equiv 见 validation.md |

## 2. 复现明细

- **A 冻结预测**：`artifacts/held-out/predictions/run1/main-predictions.jsonl` 3000 行、`repeat-predictions.jsonl` 1000 行；按 `(cohort, benchmark, question_id, verifier, fraction_pct)` 对齐；`gate_fired`、`fallback_to_vote`、`selected_candidate_id`、`selected_candidate_index`、`selected_answer` 全部 0 差异，key 集合完全相等。
- **上一轮审计 A/B 预测**：Main 3000/Repeat 1000 全 0 差异；Dev 1600 行中 A/B 各 25 行（9 题）差异，全部集中在 `prm` 验证器；`gate_fired` 与 `fallback_to_vote` 0 差异。差异原因与换源复现：
| Version | dev PRM-Min vs 上一轮审计（mean PRM） | dev 换 mean PRM 后 vs 上一轮审计 |
| --- | --- | --- |
| A | 73 字段 / 9 题 | 0 字段（pass=True） |
| B | 73 字段 / 9 题 | 0 字段（pass=True） |
  上一轮审计 `load_dev()` 读取 `artifacts/extension-scores-n10/n10-{aime,olymmath}-prm/scores.jsonl`（manifest `primary: mean`）；冻结 PRM-Min 读取 `artifacts/extension-scores-n10-v4min/...`（manifest `primary: min`，`score == min` 校验通过）。将 dev PRM 临时换为 mean 后，A/B 均与上一轮审计预测 1600/1600 完全一致（0 字段差异），证明差异是数据源口径而非实现错误。Dev 正确结果一律使用 PRM-Min（Full 44 vs mean 47；Margin 48 vs 49；BCAV@30/50 48 vs 49）。
- **D 对齐 Core M1**：D1 与 D2 的 Vote 在 dev/main/repeat 280 题上 `partition`、`selected_cid`、`selected_key`、`selected_answer`、`correct` 全部 0 差异；D1 vs D2 Vote 字段 0 差异；`no_vote_questions=0`。Dev 重算 M1 与最终审计 `m1_vs_bcav_vote.csv` 的 dev 80 行在 `m1_candidate_id`/`m1_correct`/`m1_key` 全部一致，`parsed_partition_diff` 题集合完全一致（6 题，OlymMATH-HARD 18/20/52/58/60/9）。
- **Margin-only 恒等式**：`identity_margin_full.csv` 270 行（3 cohorts × 6 versions × 3 scopes × 5 verifiers），全部满足 `Correct(Margin-only)-Correct(Full) = Regression(未触发, Vote→Full) - Repair(未触发, Vote→Full)`，且触发题 `margin_correct == full_correct`、未触发题 `margin_correct == vote_correct`。
- **BCAV@50% 等价 Margin-only**：`bcav50-vs-margin.csv` 90 行（3 cohorts × 6 versions × 5 verifiers），trigger/candidate/correctness 差异全 0；`cap_covers_eligible` 全部为 True。
- **同批候选/同批标签/标签隔离**：所有版本共用同一 `questions` 与 `labels`；代码在分组、投票、p1、资格、排序、预算、验证器选择阶段只访问候选与分数，不访问 `correct`；`correct` 只在选择后判分、oracle 统计与评估中使用。
- **输入与仓库完整性**：`inputs_manifest.json` 记录 83 个输入的 SHA256；`main.csv`/`repeat.csv`/三份 config/论文 PDF 哈希与任务给定一致；运行前后输入哈希一致；`git status --short` 与开始时相同，HEAD 仍为 `873dd0eb56b8f999aef33a3b8ed78b91069c9832`，无新提交；未调用 API、未启动推理/评分。

## 3. M1 符号比较状态

- Main/Repeat：最终审计 `m1_groups.json` 中 150/50 题 `unresolved=0, issues=0, ambiguities=0`；`complete=true`。
- Dev：`m1_dev.py` 使用最终审计 `compute_m1.py` 路径与本地缓存副本；80 题、547 次新比较、2809 次缓存命中、worker 265 次；状态 different 537 / equivalent 10；`unresolved=0`、`ambiguities=0`、`issues=0`；耗时 313.7 秒。缓存副本 1908 条（different 1591 / equivalent 317）。未出现超时/evaluator_error 被强行归为 no_vote 或 selected；本数据中 no_vote 本身为 0。

## 4. 统计与一致性

- `summary.json` 与 `A-B-C-D-comparison.csv`、`paired-comparisons.csv`、`bucket-breakdown.csv`、`matched-main-repeat.csv`、`change-summary.csv`、`change-details.csv`、`verified-set-changes.csv`、`interaction-2x2.csv` 均由同一 `run_ablation.py` 运行生成，字段一致。
- 所有 `paired` 行 `exploratory=true`；F_primary/F_mechanism/F_method 的 Holm q 分别在各自 family 内计算；matched 630 行为描述性（无校正）；2×2 交互 630 行全部 0。
- 未用标签做选择、未按结果改预算/验证器/benchmark/bucket、未修改论文或仓库文件。
