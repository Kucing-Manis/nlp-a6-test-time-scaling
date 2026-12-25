# A6 分组规则敏感性/消融实验报告（post-hoc exploratory）

日期：2026-12-24（UTC+8）  
仓库：`D:\my_world\学习\NLP\a6`，分支 `extension/local-verifiers`，HEAD `873dd0eb56b8f999aef33a3b8ed78b91069c9832`，冻结提交 `484ddba96156b10f133e3f67c96aece5ccdf4bf6`。  
本实验**只读**访问仓库、冻结 artifacts、预测、评分与论文；**零 API、零新推理、零 Git 提交**；所有新文件只写入本 scratch 目录；正确性标签只用于选择/闸门完成后的判分。  
**所有新增检验均为 post-hoc exploratory**，不是确认性证据；统计方案在查看结果前写死于 `statistical-plan.md`。

## 0. 结论摘要

- **版本间差异很小**：在 3 cohorts × 3 scopes × 5 verifiers × 7 methods 的 1890 个单元格中，D2 相对 A 只有 40 个单元格正确数变化，单格最多 ±2 题；`C1` 与 `C2`、`D1` 与 `D2` 在本数据上的选中候选、答案与正确性**完全相同**（0 差异）。
- **统计上无显著差异**：`F_primary` 945 个检验无 raw p<0.05（最小 p=0.5，Holm q=1）；`F_mechanism` 1260 个检验同样无 raw p<0.05；`F_method` 1080 个检验有 48 个 raw p<0.05，但 Holm 后 0 个 q<0.05（最小 raw p=0.000729，q=0.787）；2×2 交互 630 行全部为 0。
- **D2 Vote 逐题等于 Core M1**：dev/main/repeat 共 280 题，分组、赢家、选中候选、答案表示、正确性全部 0 差异；D1/D2 Vote 相同；`no_vote` 与 unresolved 均为 0。
- **统一 M1 基线后 BCAV 仍非普遍正收益**：180 个 BCAV 单元格中，A 为 92 正/47 负/41 零，D2 为 81 正/53 负/46 零；ORM 0.6B 在 Main pooled 为正（+1~+5），PRM 在 Main/Repeat/Dev 多为负，V1/V2 在 Main@5% 为 -1、@10% 为 0，不能写成“统一分组后 BCAV 普遍提升”。
- **Main 第一层闸门保护现象仍在**：Main pooled 上 D2 的 Margin-only − Full 为 V1 +3、V2 0、ORM 0.6B +4、ORM 1.7B +6、PRM +10（A 为 +3/0/+4/+6/+8）；所有版本方向一致，但未通过多重校正显著。
- **论文最重要 headline 部分变化**：V2@10% 与 Full V2 在 Main pooled 由 A 的 121=121 变为 D2 的 120 vs 121（不再相等）；调用由 127 变为 135，降幅 91.1%→90.6%；ORM 0.6B @10%/50% 不变（123/125）；Margin-only 独立贡献仍在；BCAV Vote 现在等于 M1，Main OlymMATH-HARD 由 29→30，与论文 Table 1 的 M1 行一致，但 Figure 3 的“BCAV vote 与 ungated V2 在 OlymMATH 一致”不再成立。
- **若 D2 成为未来标准**：Table 1 数值不变；Table 8 有 13 个单元格变化（Main AIME 3 个 5% 单元格，Main OlymMATH 10 个），Table 9 有 3 个实现验证率变化，Figure 3 的标注/曲线/实现率、Abstract、§5.1、D.2、D.4 以及方法描述（§3.2.3、B.3、B.4）需更新；详见 `paper-impact.md`。**当前论文 A 结果仍然有效；D2 是假设性未来标准，不是论文已报告结果，本实验未修改论文。**

## 1. 版本、冻结口径与数据

| 版本 | 投票/闸门分组 | 无效候选 | ORM/PRM 内部答案组 | V1/V2 | 说明 |
|---|---|---|---|---|---|
| A | parsed-value 精确分组 | 保留 `bad:<cid>` 单元素组 | parsed-value | 候选级 | 当前冻结版本 |
| B | parsed-value 精确分组 | 排除 | parsed-value | 候选级 | 上一轮反事实 |
| C1 | Core M1 数学等价分组 | 保留单元素组 | parsed-value | 候选级 | 只改投票/闸门分组 |
| C2 | Core M1 数学等价分组 | 保留单元素组 | Core M1 | 候选级 | 投票+内部组统一 |
| D1 | Core M1 数学等价分组 | 排除 | parsed-value | 候选级 | 只统一投票/闸门分组 |
| D2 | Core M1 数学等价分组 | 排除 | Core M1 | 候选级 | 完全统一（重点） |

所有版本共用：N=10、候选索引 1–10；`p1` 分母固定 10；`n1>=n2`、单组 `n2=0`；Margin 资格 `n1-n2<=1`（tie/near）；预算按 `(p1, question_id)` 升序，`m_b=ceil(f*Q_b/100)`，f=5/10/30/50%；无效候选为 `parse_status` 非 parsed；排除无效的版本若无可选组返回 `no_vote`（p1=null，不触发 tie/near）；Core M1 直接复用最终审计 `compute_m1.py` / `tts.pilot_evaluation.select_prefix` 路径（完整 M1 逻辑，15/30/60 超时，不使用 2026-12-23 的 8 秒 dev 变体）。V1/V2 始终候选级；ORM/PRM 原冻结为答案组级（组内最高可用分，平票最早成员，缺分不是 0，无可用选择回退该版本 Vote）；A/B/C1/D1 的 ORM/PRM 内部组为 parsed-value 组，C2/D2 改为 Core M1 数学等价组。每种版本的 Full 都按该版本自己的验证器内部规则重算。

| Cohort | 题数 | Oracle | Core M1 正确 | 无效候选/题 | M1 合并组/分区变化题 | unresolved/issues/ambiguities |
| --- | --- | --- | --- | --- | --- | --- |
| Dev | 80 (50 AIME + 30 Oly) | 67 (49+18) | 53 (45+8) | 28 / 21 | 6 / 6 | 0 / 0 / 0 |
| Main | 150 (100 AIME + 50 Oly) | 136 (96+40) | 120 (90+30) | 69 / 38 | 4 / 4 | 0 / 0 / 0 |
| Repeat | 50 (25 AIME + 25 Oly) | 43 (24+19) | 36 (24+12) | 19 / 13 | 1 / 1 | 0 / 0 / 0 |

补充：三 cohorts 所有版本均无 `no_vote`、无验证器无可用分数回退、无无效候选被选为最终答案；V1/V2 在 Main+Repeat 的 eligible 候选 1912 个，可用分数分别为 1625/1902，与论文 D.1 一致。本地验证器分数文件齐全（无缺失文件；截断/不可用行按原规则不算 0，明细见 `inputs_manifest.json` 与 `validation.md`）。Dev 的 PRM-Min 使用 `extension-scores-n10-v4min`（`score==min`），不是上一轮审计的 mean 文件，详见验收第 2 项。

## 2. 输入、哈希与只读证明

完整清单：`inputs_manifest.json`（83 条输入，含 SHA256、字节数、角色）。关键哈希：

- `main.csv`：`121c11c29a26ee106d31104413f1de2989b10a92286a3624410e3f29393cf1e4`
- `repeat.csv`：`dcc2a40060800497b95e193bd12e45db32adc83238ce03e272b8e0d413340ee8`
- 冻结配置：`v3-orm-qwen3-0.6b.json` `e849f1f6…`；`v3-orm-qwen3-1.7b.json` `3124556d…`；`v4-prm-sharp-step.json` `6ff9efe4…`
- 最终论文 PDF：`e3033e8789c3f491e37890ecad52375b4c2d8d50eb51674f6bffec79900ecd16`
- 最终审计 `m1_groups.json` / `m1_compare_cache.json` / `m1_vs_bcav_vote.csv` 与上一轮审计预测文件哈希见 `inputs_manifest.json`。

输入哈希在运行前后一致；`git status --short` 与开始时一致（仍为原有 4 个修改文件和 10 个未跟踪文件，无新增仓库改动）；未调用 API、未启动验证器/生成推理、未提交 Git。

## 3. 验收检查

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

**Dev 与上一轮审计 PRM 差异说明**：上一轮无效候选审计的 `load_dev()` 使用 `artifacts/extension-scores-n10/n10-*-prm/scores.jsonl`（manifest `primary=mean`），而冻结 PRM-Min 使用 `extension-scores-n10-v4min`（`score==min`）。因此 A/B 在 dev 上只有 PRM 验证器出现差异（25 行、9 题；gate_fired 与 fallback_to_vote 均为 0 差异）；把 dev PRM 临时换回 mean 文件后，A 与 B 均逐行 1600/1600 复现上一轮审计预测（0 字段差异）。在正确的 PRM-Min 下，dev pooled PRM 的 Full 为 44（mean 为 47），Margin 为 48（mean 49），BCAV@30/50 为 48（mean 49）。本报告其余 dev 结果均使用 PRM-Min。

| Version | dev PRM-Min vs 上一轮审计（mean PRM） | dev 换 mean PRM 后 vs 上一轮审计 |
| --- | --- | --- |
| A | 73 字段 / 9 题 | 0 字段（pass=True） |
| B | 73 字段 / 9 题 | 0 字段（pass=True） |

符号比较记录：main/repeat 最终审计 `m1_groups.json` 的 unresolved/issues/ambiguities 全 0；dev 重算（`m1_dev.log`）80 题、547 次新比较、2809 次缓存命中、worker 265 次、状态 different 537 / equivalent 10、unresolved 0 / ambiguities 0；scratch 缓存副本共 1908 条（different 1591 / equivalent 317）。未出现 evaluator_error/timeout 被强行当作 no_vote 或 selected 的情况。

## 4. 统计方案与总体结果

- 精确双侧 McNemar：`p=min(1, 2*Σ_{k=0}^{min(b,c)} C(b+c,k)/2^(b+c))`，b=regression，c=repair。
- 配对 95% CI：按题目 paired bootstrap，20,000 次，seed `20261206`，percentile；Main vs Repeat 只在 matched question_ids（每 benchmark 25、pooled 50）重采样。
- 全部检验 post-hoc exploratory；`F_primary` 945、`F_mechanism` 1260、`F_method` 1080、matched 630（描述性）、2×2 交互 630（描述性）。Holm 分别在 F_primary/F_mechanism/F_method 内校正；报告 raw p 与 q。

| Family | 检验数 | raw p<0.05 | Holm q<0.05 | min raw p | min Holm q |
| --- | --- | --- | --- | --- | --- |
| F_primary | 945 | 0 | 0 | 0.5 | 1 |
| F_mechanism | 1260 | 0 | 0 | 0.5 | 1 |
| F_method | 1080 | 48 | 0 | 0.000728607 | 0.786896 |
| Matched Main-vs-Repeat | 630 | — | —（描述性，不校正） | 0.0625 | — |
| 2×2 interaction (I1/I2) | 630 | 全部 0（interaction_pp=0） | — | — | — |

`F_method` 最小 raw p 为 PRM 的 `Full_vs_Vote`（Main pooled D2：Full 105 vs Vote 120，repair 17/regression 2，p=0.000729），Holm q=0.787；`Margin_vs_Full` PRM Main pooled D2（Margin 115 vs Full 105，p=0.00635，q=1.0）。所有结论均只能作为探索性观察。2×2 交互 `(A-B)-(C1-D1)` 与 `(C1-C2)-(D1-D2)` 全部为 0：无效处理效应与分组规则、内部组规则与无效处理在观测结果上可加，无交互。

## 5. 研究问题 Q1–Q7

### Q1. D 的纯 Vote 能否逐题复现 Core M1 N=10？

能。D1/D2 的 Vote 与 Core M1 在 dev 80 + main 150 + repeat 50 = 280 题上：分组 partition、选中候选 id、组 key、答案表示（选中候选 parsed key）、正确性全部 0 差异；D1 与 D2 的 Vote 字段（候选/答案/正确性/bucket/p1/n1/n2/eligible）也全部相同；`no_vote` 为 0，unresolved/incomplete 为 0。Dev 重算的 M1 与最终审计 `m1_vs_bcav_vote.csv` 的 dev 行 80/80 在 `m1_candidate_id`/`m1_correct`/`m1_key` 一致，分区差异题集合一致（6 题，均 OlymMATH-HARD）。

| Cohort | A Vote | D1 Vote | D2 Vote | Core M1 (ref) | D 对齐差异 (partition/cid/answer/correct) |
| --- | --- | --- | --- | --- | --- |
| Dev | 53/80 (66.2%) | 53/80 (66.2%) | 53/80 (66.2%) | 53/80 (66.2%) | 0/0/0 |
| Main | 119/150 (79.3%) | 120/150 (80.0%) | 120/150 (80.0%) | 120/150 (80.0%) | 0/0/0（仅 OlymMATH-HARD-19 题投票候选改变） |
| Repeat | 36/50 (72.0%) | 36/50 (72.0%) | 36/50 (72.0%) | 36/50 (72.0%) | 0/0/0 |

A 与 D 的差异只来自 main 的 1 题（OlymMATH-HARD-19）：A 的 parsed-value 分组最大组平票按最早组选到原答案（错误），Core M1 合并等价组后最大组为 3 人并选到正确答案；因此 Main pooled Vote 从 119 变为 120（AIME 不变，OlymMATH-HARD 29→30）。Dev 与 Repeat Vote 不变（分别 53 与 36）。

### Q2. 分组规则到底改了多少题？

下表按版本相对 A 分开报告：全分组分区变化（含无效 singleton 移除）、有效候选分区变化（仅数学等价合并）、资格变化、bucket 变化、Vote 候选/答案/正确性变化、开闸名单对称差（5/10/30/50）。完整逐题明细见 `per-question.csv`，逐验证器/方法候选/答案/正确性变化见 `change-details.csv` 与 `summary.json["changes_vs_A"]`，开闸名单增删题 id 见 `verified-set-changes.csv`。

| Cohort | Version | 全分组分区变化 | 有效候选分区变化 | 资格变化 | bucket 变化 | Vote 候选变化 | Vote 答案变化 | Vote 正确性变化 | 开闸名单对称差 5/10/30/50 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Dev | A | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0/0/0 |
| Dev | B | 21 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0/0/0 |
| Dev | C1 | 6 | 6 | 1 | 1 | 0 | 0 | 0 | 0/0/1/1 |
| Dev | C2 | 6 | 6 | 1 | 1 | 0 | 0 | 0 | 0/0/1/1 |
| Dev | D1 | 25 | 6 | 1 | 1 | 0 | 0 | 0 | 0/0/1/1 |
| Dev | D2 | 25 | 6 | 1 | 1 | 0 | 0 | 0 | 0/0/1/1 |
| Main | A | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0/0/0 |
| Main | B | 38 | 0 | 1 | 1 | 0 | 0 | 0 | 2/2/1/1 |
| Main | C1 | 4 | 4 | 2 | 3 | 1 | 1 | 1 | 4/2/4/2 |
| Main | C2 | 4 | 4 | 2 | 3 | 1 | 1 | 1 | 4/2/4/2 |
| Main | D1 | 39 | 4 | 3 | 4 | 1 | 1 | 1 | 6/4/5/3 |
| Main | D2 | 39 | 4 | 3 | 4 | 1 | 1 | 1 | 6/4/5/3 |
| Repeat | A | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0/0/0 |
| Repeat | B | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 0/0/0/0 |
| Repeat | C1 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0/0/0/0 |
| Repeat | C2 | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0/0/0/0 |
| Repeat | D1 | 14 | 1 | 0 | 1 | 0 | 0 | 0 | 0/0/0/0 |
| Repeat | D2 | 14 | 1 | 0 | 1 | 0 | 0 | 0 | 0/0/0/0 |

要点：

- **B 与 D 的“全分组分区变化”很大（main 38/39 题、dev 21/25 题、repeat 13/14 题）主要因为移除了无效候选 singleton**；有效候选分区变化只有 Core M1 合并的题：dev 6、main 4、repeat 1，全部在 OlymMATH-HARD。
- **C1/C2/D1/D2 的 Vote 候选变化**：main 1 题（OlymMATH-HARD-19），dev/repeat 0；Vote 答案变化与正确性变化同样 main 1 题，dev/repeat 0。
- **资格变化**：main 3 题失去资格（AIME 2000、OlymMATH 4、OlymMATH 62 由 near/tie 变 clear；OlymMATH 19 由 tie 变 near 但仍合格）；dev 1 题（OlymMATH 60 由 near 变 clear）；repeat 0。Bucket 变化：main 4、dev 1、repeat 1。
- **开闸名单变化（对称差，5/10/30/50）**：main D1/D2 为 6/4/5/3（AIME 11→10 eligible，OlymMATH 18→16 eligible），C1/C2 为 4/2/4/2，B 为 2/2/1/1；dev C1/D1 为 0/0/1/1（移除 OlymMATH-60），B 为 0；repeat 全 0。
- **验证器/方法层面**：D2 相对 A 在 Main 的每个 verifier×method 组合中，候选变化 0–6 题、答案变化 0–5 题、正确性变化 0–2 题（最大是 ORM 0.6B BCAV@5% 候选 6 题、正确性 2 题）；Dev 每格 0–1 题；Repeat 全部 0。C1 与 C2、D1 与 D2 之间选中候选/答案/正确性均为 0 差异（见下段）。
- **为什么 C2≡C1、D2≡D1**：在冻结的“组内最高可用分、平票最早成员”规则下，组得分是组内候选最高分，合并答案组不改变全候选集合上的最高分候选（除非并列跨组且组最早成员不同）；在 11 道 M1 分区变化题上，逐题核对 3 个本地验证器的选中候选与组正确性均未变化。因此 D1→D2（以及 C1→C2）在这批数据上是**定义上的统一，但观测结果为零差异**（945 个 F_primary 检验中 D1 vs D2 全部 0 差异）。这不代表在其他数据上必然为零，但当前证据不支持“改内部答案组会改善/恶化指标”。

### Q3. 完全统一 M1 投票基线后，BCAV 是否仍有正向观察收益？

**不是普遍正向**。D2 下 180 个 BCAV 单元格（3 cohorts × 3 scopes × 5 verifiers × 4 budgets）中 81 正、53 负、46 零（A 为 92 正/47 负/41 零）。下面分别给出 D2 的 `net_vs_vote = Correct(BCAV) - Correct(Vote)`（正=优于该版本 Vote；每格即该 cohort/benchmark/verifier/budget 的观察净收益）：

**Main · AIME**

| Verifier | BCAV@5% | BCAV@10% | BCAV@30% | BCAV@50% |
| --- | --- | --- | --- | --- |
| V1 | -1 | +1 | +1 | +1 |
| V2-Min | -1 | +1 | +1 | +1 |
| ORM 0.6B | +0 | +3 | +3 | +3 |
| ORM 1.7B | +1 | +2 | +2 | +2 |
| PRM-Min | -2 | -2 | -2 | -2 |

**Main · OlymMATH-HARD**

| Verifier | BCAV@5% | BCAV@10% | BCAV@30% | BCAV@50% |
| --- | --- | --- | --- | --- |
| V1 | +0 | -1 | +1 | +1 |
| V2-Min | +0 | -1 | +0 | +0 |
| ORM 0.6B | +1 | +0 | +2 | +2 |
| ORM 1.7B | +1 | +0 | +1 | +1 |
| PRM-Min | +0 | -1 | -3 | -3 |

**Main · Pooled**

| Verifier | BCAV@5% | BCAV@10% | BCAV@30% | BCAV@50% |
| --- | --- | --- | --- | --- |
| V1 | -1 | +0 | +2 | +2 |
| V2-Min | -1 | +0 | +1 | +1 |
| ORM 0.6B | +1 | +3 | +5 | +5 |
| ORM 1.7B | +2 | +2 | +3 | +3 |
| PRM-Min | -2 | -3 | -5 | -5 |

**Repeat · AIME**

| Verifier | BCAV@5% | BCAV@10% | BCAV@30% | BCAV@50% |
| --- | --- | --- | --- | --- |
| V1 | +0 | +0 | +0 | +0 |
| V2-Min | +0 | +0 | +0 | +0 |
| ORM 0.6B | +0 | +0 | +0 | +0 |
| ORM 1.7B | +0 | +0 | +0 | +0 |
| PRM-Min | -1 | -1 | -1 | -1 |

**Repeat · OlymMATH-HARD**

| Verifier | BCAV@5% | BCAV@10% | BCAV@30% | BCAV@50% |
| --- | --- | --- | --- | --- |
| V1 | +1 | +1 | +1 | +1 |
| V2-Min | +1 | +2 | +2 | +2 |
| ORM 0.6B | +0 | +0 | +0 | +0 |
| ORM 1.7B | +0 | +1 | +1 | +1 |
| PRM-Min | +0 | +0 | +0 | +0 |

**Repeat · Pooled**

| Verifier | BCAV@5% | BCAV@10% | BCAV@30% | BCAV@50% |
| --- | --- | --- | --- | --- |
| V1 | +1 | +1 | +1 | +1 |
| V2-Min | +1 | +2 | +2 | +2 |
| ORM 0.6B | +0 | +0 | +0 | +0 |
| ORM 1.7B | +0 | +1 | +1 | +1 |
| PRM-Min | -1 | -1 | -1 | -1 |

**Dev · AIME**

| Verifier | BCAV@5% | BCAV@10% | BCAV@30% | BCAV@50% |
| --- | --- | --- | --- | --- |
| V1 | +1 | +2 | +1 | +1 |
| V2-Min | +1 | +2 | +1 | +1 |
| ORM 0.6B | -1 | +0 | -1 | -1 |
| ORM 1.7B | +0 | +1 | +1 | +1 |
| PRM-Min | -1 | -1 | -2 | -2 |

**Dev · OlymMATH-HARD**

| Verifier | BCAV@5% | BCAV@10% | BCAV@30% | BCAV@50% |
| --- | --- | --- | --- | --- |
| V1 | +0 | +1 | +2 | +2 |
| V2-Min | +1 | +2 | +2 | +2 |
| ORM 0.6B | -1 | -1 | -1 | -1 |
| ORM 1.7B | -1 | -1 | -1 | -1 |
| PRM-Min | -1 | -1 | -2 | -2 |

**Dev · Pooled**

| Verifier | BCAV@5% | BCAV@10% | BCAV@30% | BCAV@50% |
| --- | --- | --- | --- | --- |
| V1 | +1 | +3 | +3 | +3 |
| V2-Min | +2 | +4 | +3 | +3 |
| ORM 0.6B | -2 | -1 | -2 | -2 |
| ORM 1.7B | -1 | +0 | +0 | +0 |
| PRM-Min | -2 | -2 | -4 | -4 |

观察：

- Main pooled D2：ORM 0.6B 全部预算正（+1/+3/+5/+5），ORM 1.7B 全正（+2/+2/+3/+3）；V1/V2 @5% 为 -1、@10% 为 0、@30/50% 为 +1/+2（V2 +1）；PRM 全负（-2/-3/-5/-5）。Main AIME：V1/V2 @5% -1、PRM -2，其余 V1/V2 @10-50 +1；ORM0.6 +0/+3/+3/+3；ORM1.7 +1/+2/+2/+2。Main OlymMATH：PRM @30/50 -3，V1/V2 @10 -1；ORM0.6 +1/0/+2/+2。
- Repeat D2：V1/V2 pooled 全正（+1/+1/+1/+1 与 +1/+2/+2/+2）；ORM0.6 全 0；ORM1.7 0/+1/+1/+1；PRM AIME 与 pooled 全 -1。
- Dev D2：V1/V2 pooled 正（+1~+4）；ORM0.6 全负（-1~-2）；ORM1.7 0 或 -1；PRM 全负（-2~-4）。
- 与 A 相比，统一 M1 基线后正收益格从 92 降至 81、负收益从 47 升至 53；且所有版本/方法对比在 Holm 后均不显著。因此“BCAV 在所有设置下都提升投票”不成立；只能说对部分验证器（Main 的 ORM）和部分预算有观察正收益。

### Q4. Main 上第一层闸门保护正确答案的现象是否仍然存在？

存在，且在所有版本方向一致。下表为 Main pooled 的 `Margin-only − Full / Margin-only − Vote`（正=闸门保护/优于基线）：

| Version | V1 | V2-Min | ORM 0.6B | ORM 1.7B | PRM-Min |
| --- | --- | --- | --- | --- | --- |
| A | +3 / +3 | +0 / +2 | +4 / +6 | +6 / +4 | +8 / -6 |
| B | +3 / +3 | +0 / +2 | +4 / +6 | +6 / +4 | +8 / -6 |
| C1 | +3 / +2 | +0 / +1 | +4 / +5 | +6 / +3 | +10 / -5 |
| C2 | +3 / +2 | +0 / +1 | +4 / +5 | +6 / +3 | +10 / -5 |
| D1 | +3 / +2 | +0 / +1 | +4 / +5 | +6 / +3 | +10 / -5 |
| D2 | +3 / +2 | +0 / +1 | +4 / +5 | +6 / +3 | +10 / -5 |

按 benchmark（D2；其余版本除 PRM Oly 外相同）：Main AIME 上 Margin−Full 为 V1 -1、V2 -1、ORM0.6 +1、ORM1.7 0、PRM +7；Main OlymMATH 上为 V1 +4、V2 +1、ORM0.6 +3、ORM1.7 +6、PRM +3。即 pooled 上除 V2 与 Full 持平外，其余 4 个验证器 Margin-only 都高于 Full（D2：V1 +3、ORM0.6 +4、ORM1.7 +6、PRM +10）；但 AIME 上 V1/V2 的 Margin-only 比 Full 低 1 题，所以“保护”不是每个 benchmark 都成立。该现象在 `F_method` 中 raw p 可小（PRM Margin vs Full Main pooled D2 p=0.00635），但 Holm q=1.0，不能声称统计显著。

### Q5. Near 桶净收益高、Tie 桶净收益低的现象是否仍在？

在 Main pooled 上，对 V1/V2/ORM 仍成立（Near 正、Tie 低/负），但不是所有验证器都成立（PRM 的 Near 在 Main pooled 为负）。D2 Main pooled 各桶（n 为 D2 分组下的题数；数值为相对 Vote 的净收益）：

| Verifier (D2 Main pooled) | unanimous | clear | near | tie |
| --- | --- | --- | --- | --- |
| V1 | n=49; F +0, M +0, B10 +0, B50 +0 | n=75; F -3, M +0, B10 +0, B50 +0 | n=19; F +4, M +4, B10 +2, B50 +4 | n=7; F -2, M -2, B10 -2, B50 -2 |
| V2-Min | n=49; F +0, M +0, B10 +0, B50 +0 | n=75; F +0, M +0, B10 +0, B50 +0 | n=19; F +4, M +4, B10 +2, B50 +4 | n=7; F -3, M -3, B10 -2, B50 -3 |
| ORM 0.6B | n=49; F +0, M +0, B10 +0, B50 +0 | n=75; F -4, M +0, B10 +0, B50 +0 | n=19; F +5, M +5, B10 +2, B50 +5 | n=7; F +0, M +0, B10 +1, B50 +0 |
| ORM 1.7B | n=49; F +0, M +0, B10 +0, B50 +0 | n=75; F -6, M +0, B10 +0, B50 +0 | n=19; F +4, M +4, B10 +2, B50 +4 | n=7; F -1, M -1, B10 +0, B50 -1 |
| PRM-Min | n=49; F +0, M +0, B10 +0, B50 +0 | n=75; F -10, M +0, B10 +0, B50 +0 | n=19; F -3, M -3, B10 -1, B50 -3 | n=7; F -2, M -2, B10 -2, B50 -2 |

A/D2 的 Main pooled bucket 题数变化：

| Version (Main pooled) | unanimous | clear | near | tie | no_vote |
| --- | --- | --- | --- | --- | --- |
| A | 49 | 72 | 20 | 9 | 0 |
| D2 | 49 | 75 | 19 | 7 | 0 |

要点：D2 下 Main pooled Near 19 题、Tie 7 题（A 为 20/9；OlymMATH-19 由 tie→near，OlymMATH-4/62 与 AIME-2000 退出资格/桶变化）；Near 上 V1 +4、V2 +4、ORM0.6 +5、ORM1.7 +4（Full/Margin 相同），Tie 上 V1 -2、V2 -3、ORM0.6 0、ORM1.7 -1、PRM -2；PRM 在 Near 也为 -3（Full/Margin）与 -1（BCAV@10）。Repeat 的 Near/Tie 仅 3/4 题（A 为 4/3），方向混合（Tie 甚至 +1~+2），Dev 也混合且 ORM/PRM 为负。因此“Near 高、Tie 低”只能作为 Main 上部分验证器的观察现象，**不应据此把 Near-only 升为正式方法**。

### Q6. 论文最重要的结论是否仍成立？

| Headline | A | D2 | A per-benchmark | D2 per-benchmark |
| --- | --- | --- | --- | --- |
| V2@10% vs Full V2 (Main pooled) | 121 vs 121（相等） | 120 vs 121（低 1 题，不再相等） | AIME 91 vs 92；Oly 30 vs 29 | AIME 91 vs 92；Oly 29 vs 29 |
| V2@10% 模拟调用/降幅 (Main pooled) | 127/1431，91.1% | 135/1431，90.6% | AIME 87/961=90.9% | AIME 95/961=90.1% |
| ORM 0.6B @10% / @50% (Main pooled) | 123 (82.0%) / 125 (83.3%) | 123 (82.0%) / 125 (83.3%) | 10%: AIME 93, Oly 30 | 10%: AIME 93, Oly 30；50%: AIME 93, Oly 32 |
| Margin-only vs Vote / Full (Main pooled, D2) | V1 +3/+3；V2 +2/0；ORM0.6 +6/+4；ORM1.7 +4/+6；PRM -6/+8 | V1 +2/+3；V2 +1/0；ORM0.6 +5/+4；ORM1.7 +3/+6；PRM -5/+10 | — | — |
| BCAV Vote vs M1/M2 (Main AIME/Oly) | 90/29 vs M1 90/30；vs M2 90/29 | 90/30 = M1；vs M2 90/29 (+1 Oly) | Repeat Vote 24/12 = M1 24/12 | Repeat unchanged |

逐项说明：

1. **V2@10% 与 Full V2 的准确率关系**：A 在 Main pooled 为 121 vs 121（相等），分 benchmark 为 AIME 91 vs 92、Oly 30 vs 29；D2 为 120 vs 121（**不再相等，低 1 题**），分 benchmark 为 AIME 91 vs 92、Oly 29 vs 29。Repeat 两者均 38 vs 38（不变；AIME 24 vs 23、Oly 14 vs 15）。论文 Abstract/Introduction/§5.1 的“same number (121/150) as full”在 D2 下必须改为 120/150 vs 121/150，不能声称相等。
2. **V2@10% 的验证调用节省**：A 为 127/1431 = 91.1%（AIME 87/961=90.9%，Oly 40/470=91.5%）；D2 为 135/1431 = 90.6%（AIME 95/961=90.1%，Oly 40/470=91.5%）。节省仍约 91%，但数字与 AIME 分项变化；论文的 127 与 91.1% 需更新为 135 与 90.6%。总 API 成本降幅（26.1%/24.6%）因缺 token usage 未重算，不能沿用为 D2 已验证结果。
3. **ORM 0.6B 在 10% 和 50% 的表现**：Main pooled A 与 D2 均 123（82.0%）/125（83.3%）；Main AIME 93/93，Main Oly 30/32（均不变）。但 ORM0.6 的 Main AIME 5% 由 91→90、Main Oly 30% 由 31→32（pooled 124→125），论文 Table 8 相应单元格需改。
4. **Margin-only 的独立贡献**：D2 Main pooled Margin vs Vote 为 V1 +2、V2 +1、ORM0.6 +5、ORM1.7 +3、PRM -5；vs Full 为 V1 +3、V2 0、ORM0.6 +4、ORM1.7 +6、PRM +10。相对 Full 的独立正贡献在 4/5 验证器（V1、ORM0.6、ORM1.7、PRM）仍存在，V2 持平；相对 Vote 则 PRM 为负。方向与 A 一致，但均不显著。
5. **BCAV 相对于 M1 和 M2**：D2 下 BCAV Vote 等于 Core M1（Main 90/30，Repeat 24/12）；A 下 Main OlymMATH 为 29，比 M1 的 30 少 1。论文 D.2 原文“BCAV voting 90, 29, 24, 12 while M1 yields 90, 30, 24, 12”在 D2 下变为两者相同（90, 30, 24, 12）。M2 D=4 的论文 Main 报告值为 90% AIME、58% OlymMATH（90/29），D2 BCAV Vote 在 OlymMATH 比 M2 多 1 题（30 vs 29），AIME 持平。BCAV 门控方法仍不持续优于 Vote/M1（V1/V2 低预算和 PRM 多为负，ORM 为正），“does not consistently outperform voting”仍成立。

### Q7. 如果采用 D2 作为未来标准，论文哪些表、图、数字、摘要和文字需要改？

详见 `paper-impact.md` 的逐节清单。最小修改集摘要：§3.2.3 与 B.4 方法描述（数学等价分组、排除无效候选、BCAV Vote=M1）；B.2/B.3 的验证器内部答案组改为数学等价组（V3/V4）及回退=M1；B.5/D.4 的 320/48 族显著性需重算/重声明（不能沿用 A）；Table 1 数值不变；Table 8 改 13 个单元格并改 D.2 的 BCAV voting 句；Table 9 改 3 个实现率单元格；Figure 3 改 OlymMATH 标注（BCAV vote 与 ungated V2 不再一致）与实现率标注（AIME 30/50 由 11→10，Oly 50 由 36→32）、BCAV vote 曲线；Abstract/Introduction/§5.1 的 121/150 与 127/91.1% 改为 120/150 vs 121 与 135/90.6%；§5.2 的聚合敏感性不涉及 BCAV，可不变；Figure 5 的 M1 N=12/M2 D=4/V1/V2 全量值不变（Repeat 结果不变、V1/V2 Full 不变），但若附录展示 BCAV matched 值需更新 OlymMATH Vote/BCAV@5 等；D.1 不变；D.2/D.3/D.4 与 Limitations 增加 post-hoc/统一分组重算说明；Table 7 不涉及 BCAV，不变。**当前论文 A 结果仍有效；D2 是假设性未来标准，不能写成论文已报告结果。**

## 6. 关键性能表

### 6.1 Main pooled（n=150），A→D2

| Verifier | Vote | Full | Margin | BCAV@10% | BCAV@50% |
| --- | --- | --- | --- | --- | --- |
| V1 | 119→120 (79.3→80.0%) | 119/150 (79.3%) | 122/150 (81.3%) | 121→120 (80.7→80.0%) | 122/150 (81.3%) |
| V2-Min | 119→120 (79.3→80.0%) | 121/150 (80.7%) | 121/150 (80.7%) | 121→120 (80.7→80.0%) | 121/150 (80.7%) |
| ORM 0.6B | 119→120 (79.3→80.0%) | 121/150 (80.7%) | 125/150 (83.3%) | 123/150 (82.0%) | 125/150 (83.3%) |
| ORM 1.7B | 119→120 (79.3→80.0%) | 117/150 (78.0%) | 123/150 (82.0%) | 122/150 (81.3%) | 123/150 (82.0%) |
| PRM-Min | 119→120 (79.3→80.0%) | 105/150 (70.0%) | 113→115 (75.3→76.7%) | 117/150 (78.0%) | 113→115 (75.3→76.7%) |

### 6.2 Repeat pooled（n=50），A→D2

| Verifier | Vote | Full | Margin | BCAV@10% | BCAV@50% |
| --- | --- | --- | --- | --- | --- |
| V1 | 36/50 (72.0%) | 34/50 (68.0%) | 37/50 (74.0%) | 37/50 (74.0%) | 37/50 (74.0%) |
| V2-Min | 36/50 (72.0%) | 38/50 (76.0%) | 38/50 (76.0%) | 38/50 (76.0%) | 38/50 (76.0%) |
| ORM 0.6B | 36/50 (72.0%) | 33/50 (66.0%) | 36/50 (72.0%) | 36/50 (72.0%) | 36/50 (72.0%) |
| ORM 1.7B | 36/50 (72.0%) | 35/50 (70.0%) | 37/50 (74.0%) | 37/50 (74.0%) | 37/50 (74.0%) |
| PRM-Min | 36/50 (72.0%) | 28/50 (56.0%) | 35/50 (70.0%) | 35/50 (70.0%) | 35/50 (70.0%) |

### 6.3 Dev pooled（n=80），A→D2

| Verifier | Vote | Full | Margin | BCAV@10% | BCAV@50% |
| --- | --- | --- | --- | --- | --- |
| V1 | 53/80 (66.2%) | 58/80 (72.5%) | 56/80 (70.0%) | 56/80 (70.0%) | 56/80 (70.0%) |
| V2-Min | 53/80 (66.2%) | 58/80 (72.5%) | 56/80 (70.0%) | 57/80 (71.2%) | 56/80 (70.0%) |
| ORM 0.6B | 53/80 (66.2%) | 51/80 (63.8%) | 51/80 (63.8%) | 52/80 (65.0%) | 51/80 (63.8%) |
| ORM 1.7B | 53/80 (66.2%) | 52/80 (65.0%) | 53/80 (66.2%) | 53/80 (66.2%) | 53/80 (66.2%) |
| PRM-Min | 53/80 (66.2%) | 44/80 (55.0%) | 48→49 (60.0→61.2%) | 51/80 (63.8%) | 48→49 (60.0→61.2%) |

### 6.4 Main 分 benchmark（D2）

**Main · AIME (D2)**

| Verifier | Vote | Full | Margin | BCAV@10% | BCAV@50% |
| --- | --- | --- | --- | --- | --- |
| V1 | 90/100 (90.0%) | 92/100 (92.0%) | 91/100 (91.0%) | 91/100 (91.0%) | 91/100 (91.0%) |
| V2-Min | 90/100 (90.0%) | 92/100 (92.0%) | 91/100 (91.0%) | 91/100 (91.0%) | 91/100 (91.0%) |
| ORM 0.6B | 90/100 (90.0%) | 92/100 (92.0%) | 93/100 (93.0%) | 93/100 (93.0%) | 93/100 (93.0%) |
| ORM 1.7B | 90/100 (90.0%) | 92/100 (92.0%) | 92/100 (92.0%) | 92/100 (92.0%) | 92/100 (92.0%) |
| PRM-Min | 90/100 (90.0%) | 81/100 (81.0%) | 88/100 (88.0%) | 88/100 (88.0%) | 88/100 (88.0%) |

**Main · OlymMATH-HARD (D2)**

| Verifier | Vote | Full | Margin | BCAV@10% | BCAV@50% |
| --- | --- | --- | --- | --- | --- |
| V1 | 30/50 (60.0%) | 27/50 (54.0%) | 31/50 (62.0%) | 29/50 (58.0%) | 31/50 (62.0%) |
| V2-Min | 30/50 (60.0%) | 29/50 (58.0%) | 30/50 (60.0%) | 29/50 (58.0%) | 30/50 (60.0%) |
| ORM 0.6B | 30/50 (60.0%) | 29/50 (58.0%) | 32/50 (64.0%) | 30/50 (60.0%) | 32/50 (64.0%) |
| ORM 1.7B | 30/50 (60.0%) | 25/50 (50.0%) | 31/50 (62.0%) | 30/50 (60.0%) | 31/50 (62.0%) |
| PRM-Min | 30/50 (60.0%) | 24/50 (48.0%) | 27/50 (54.0%) | 29/50 (58.0%) | 27/50 (54.0%) |

### 6.5 Repeat 分 benchmark（D2）

**Repeat · AIME (D2)**

| Verifier | Vote | Full | Margin | BCAV@10% | BCAV@50% |
| --- | --- | --- | --- | --- | --- |
| V1 | 24/25 (96.0%) | 23/25 (92.0%) | 24/25 (96.0%) | 24/25 (96.0%) | 24/25 (96.0%) |
| V2-Min | 24/25 (96.0%) | 23/25 (92.0%) | 24/25 (96.0%) | 24/25 (96.0%) | 24/25 (96.0%) |
| ORM 0.6B | 24/25 (96.0%) | 23/25 (92.0%) | 24/25 (96.0%) | 24/25 (96.0%) | 24/25 (96.0%) |
| ORM 1.7B | 24/25 (96.0%) | 24/25 (96.0%) | 24/25 (96.0%) | 24/25 (96.0%) | 24/25 (96.0%) |
| PRM-Min | 24/25 (96.0%) | 20/25 (80.0%) | 23/25 (92.0%) | 23/25 (92.0%) | 23/25 (92.0%) |

**Repeat · OlymMATH-HARD (D2)**

| Verifier | Vote | Full | Margin | BCAV@10% | BCAV@50% |
| --- | --- | --- | --- | --- | --- |
| V1 | 12/25 (48.0%) | 11/25 (44.0%) | 13/25 (52.0%) | 13/25 (52.0%) | 13/25 (52.0%) |
| V2-Min | 12/25 (48.0%) | 15/25 (60.0%) | 14/25 (56.0%) | 14/25 (56.0%) | 14/25 (56.0%) |
| ORM 0.6B | 12/25 (48.0%) | 10/25 (40.0%) | 12/25 (48.0%) | 12/25 (48.0%) | 12/25 (48.0%) |
| ORM 1.7B | 12/25 (48.0%) | 11/25 (44.0%) | 13/25 (52.0%) | 13/25 (52.0%) | 13/25 (52.0%) |
| PRM-Min | 12/25 (48.0%) | 8/25 (32.0%) | 12/25 (48.0%) | 12/25 (48.0%) | 12/25 (48.0%) |

### 6.6 Dev 分 benchmark（D2）

**Dev · AIME (D2)**

| Verifier | Vote | Full | Margin | BCAV@10% | BCAV@50% |
| --- | --- | --- | --- | --- | --- |
| V1 | 45/50 (90.0%) | 45/50 (90.0%) | 46/50 (92.0%) | 47/50 (94.0%) | 46/50 (92.0%) |
| V2-Min | 45/50 (90.0%) | 45/50 (90.0%) | 46/50 (92.0%) | 47/50 (94.0%) | 46/50 (92.0%) |
| ORM 0.6B | 45/50 (90.0%) | 42/50 (84.0%) | 44/50 (88.0%) | 45/50 (90.0%) | 44/50 (88.0%) |
| ORM 1.7B | 45/50 (90.0%) | 44/50 (88.0%) | 46/50 (92.0%) | 46/50 (92.0%) | 46/50 (92.0%) |
| PRM-Min | 45/50 (90.0%) | 39/50 (78.0%) | 43/50 (86.0%) | 44/50 (88.0%) | 43/50 (86.0%) |

**Dev · OlymMATH-HARD (D2)**

| Verifier | Vote | Full | Margin | BCAV@10% | BCAV@50% |
| --- | --- | --- | --- | --- | --- |
| V1 | 8/30 (26.7%) | 13/30 (43.3%) | 10/30 (33.3%) | 9/30 (30.0%) | 10/30 (33.3%) |
| V2-Min | 8/30 (26.7%) | 13/30 (43.3%) | 10/30 (33.3%) | 10/30 (33.3%) | 10/30 (33.3%) |
| ORM 0.6B | 8/30 (26.7%) | 9/30 (30.0%) | 7/30 (23.3%) | 7/30 (23.3%) | 7/30 (23.3%) |
| ORM 1.7B | 8/30 (26.7%) | 8/30 (26.7%) | 7/30 (23.3%) | 7/30 (23.3%) | 7/30 (23.3%) |
| PRM-Min | 8/30 (26.7%) | 5/30 (16.7%) | 6/30 (20.0%) | 7/30 (23.3%) | 6/30 (20.0%) |

完整 1890 个单元格（含 A/B/C1/C2/D1/D2 全部 7 方法、repair/regression/net、eligible/verified/calls/GPU、McNemar p）见 `A-B-C-D-comparison.csv`；配对检验与 CI 见 `paired-comparisons.csv`；逐题记录见 `per-question.csv`。

## 7. 成本与 GPU 时间估计

- 模拟调用：V1/V2 = 该版本实际验证题目上的 parse-eligible 候选数；本地验证器 = 每题 10 槽位。Full 为全部题目；Vote 为 0；Margin/BCAV 为触发题目之和。计数口径与上一轮审计一致。
- API 成本：保存的 V1/V2 分数文件与本地评分文件均无 token usage / per-request 计费记录，无法按论文 B.5 公式计算；**API 成本为 N/A**，未用调用数捏造。
- GPU 时间：本地验证器按本任务口径对“选中候选的 `latency_s`”在触发/全量题目上求和（Vote 0；V1/V2 无保存时长，N/A）。若新版本改变选中题目/候选，已按新集合重新求和。下表中 `calls (相对 Full 降幅); GPU` 均为 D2 Main/Repeat pooled：

| Cohort | Verifier | Full calls | Vote | Full | Margin | BCAV@10% | BCAV@50% |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Main | V1 | 1431 | 0 (100.0%); 0.0s | 1431 (0.0%); N/A | 243 (83.0%); N/A | 135 (90.6%); N/A | 243 (83.0%); N/A |
| Main | V2-Min | 1431 | 0 (100.0%); 0.0s | 1431 (0.0%); N/A | 243 (83.0%); N/A | 135 (90.6%); N/A | 243 (83.0%); N/A |
| Main | ORM 0.6B | 1500 | 0 (100.0%); 0.0s | 1500 (0.0%); 70.2s | 260 (82.7%); 17.3s | 150 (90.0%); 12.5s | 260 (82.7%); 17.3s |
| Main | ORM 1.7B | 1500 | 0 (100.0%); 0.0s | 1500 (0.0%); 95.2s | 260 (82.7%); 25.2s | 150 (90.0%); 16.3s | 260 (82.7%); 25.2s |
| Main | PRM-Min | 1500 | 0 (100.0%); 0.0s | 1500 (0.0%); 57.4s | 260 (82.7%); 9.8s | 150 (90.0%); 5.6s | 260 (82.7%); 9.8s |
| Repeat | V1 | 481 | 0 (100.0%); 0.0s | 481 (0.0%); N/A | 66 (86.3%); N/A | 36 (92.5%); N/A | 66 (86.3%); N/A |
| Repeat | V2-Min | 481 | 0 (100.0%); 0.0s | 481 (0.0%); N/A | 66 (86.3%); N/A | 36 (92.5%); N/A | 66 (86.3%); N/A |
| Repeat | ORM 0.6B | 500 | 0 (100.0%); 0.0s | 500 (0.0%); 18.6s | 70 (86.0%); 3.5s | 40 (92.0%); 2.1s | 70 (86.0%); 3.5s |
| Repeat | ORM 1.7B | 500 | 0 (100.0%); 0.0s | 500 (0.0%); 32.5s | 70 (86.0%); 6.1s | 40 (92.0%); 3.8s | 70 (86.0%); 6.1s |
| Repeat | PRM-Min | 500 | 0 (100.0%); 0.0s | 500 (0.0%); 19.3s | 70 (86.0%); 2.9s | 40 (92.0%); 1.6s | 70 (86.0%); 2.9s |

Main pooled D2 相对 Full 的降幅范围：本地验证器模拟调用降幅 68.0%–96.0%，GPU 时间降幅（按选中候选口径）60.3%–97.5%；V1/V2 调用降幅 68.5%–96.3%，GPU N/A。A 对应范围分别为调用 64.0%–96.0%、GPU 54.3%–96.8%、V1/V2 64.5%–96.3%。论文 D.3 的“调用 64–96%、GPU 57.2–94.5%”中调用范围与 A 一致，GPU 范围与本脚本按选中候选求和的口径不同（论文未给出逐题定义），本报告不把论文 GPU 范围当作已复核；API 成本降幅 61.6–95.6%/16.8–40.2% 未复核（缺 token usage）。所有本地验证器分数文件完整（无缺失文件），未启动任何新推理。

## 8. 限制与未复核范围

- 所有版本对比与检验是 post-hoc exploratory；样本量小（Main 150、Repeat 50、Dev 80），单题变化即可改变 1–2 题差异；不能把“无显著差异”写成等价性证据。
- C1=C2、D1=D2 在本次数据上观测完全一致，只说明在这些题上内部组变化未触及选中候选/组正确性；不能外推为普遍等价。
- Dev 与上一轮审计的 PRM 差异来自数据源（mean vs v4min），不是实现错误；已在 `validation.md` 给出换源复现证据。
- 未重算论文的 138 个核心比较族、320 个 BCAV 族、48 个 full-local-verifier 族及其 Holm 显著性；未重算 Table 7 的 API 成本/重建延迟；未重算 M2 D=4 或 M1 N=12（本消融固定 N=10）。这些在 `paper-impact.md` 中列为需要在新标准下重算/重声明。
- 当前论文 A 结果仍有效；D2 为假设性未来标准；本实验未修改论文或仓库文件。

## 9. 交付物

见 `summary.md`、`A-B-C-D-comparison.csv`、`per-question.csv`、`paired-comparisons.csv`、`bucket-breakdown.csv`、`matched-main-repeat.csv`、`change-summary.csv`、`change-details.csv`、`verified-set-changes.csv`、`interaction-2x2.csv`、`identity_margin_full.csv`、`bcav50-vs-margin.csv`、`paper-impact.md`、`english-summary.md`、`validation.md`、`statistical-plan.md`、`inputs_manifest.json`、`SHA256SUMS.txt`、`reproduce.md` 及 ZIP。
