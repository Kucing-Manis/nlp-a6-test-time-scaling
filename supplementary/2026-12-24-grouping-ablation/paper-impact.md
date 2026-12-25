# Paper impact — 若采用 D2 作为未来标准实现

目标论文：`NLP_Final_Project___Group_174___Test_Time_Scaling.pdf`（SHA256 `e3033e8789c3f491e37890ecad52375b4c2d8d50eb51674f6bffec79900ecd16`）。  
**前提**：当前论文结果对应 A（parsed-value 分组 + 无效 singleton）。D2（Core M1 数学等价分组 + 排除无效候选 + ORM/PRM 内部答案组也用 Core M1）是 **post-hoc 假设性未来标准**；以下列的是“如果采用 D2，论文最少要改哪些地方”。本实验未修改论文，也不把 D2 写成论文已报告结果。

## 1. 方法描述

1. **§3.2.3（BCAV 定义，正文第 3 页）**：当前写 “Candidates are grouped by exact parsed values, with each invalid candidate forming a separate singleton group.” 需改为：BCAV 使用与 M1 相同的双向数学等价分组；无效候选不进入分组/投票（p1 分母仍为 N=10）；若排除后无有效组，返回 no_vote（本数据未出现）。同时删除/改写 “Since BCAV and M1 differ in their answer grouping and invalid-answer handling, we report their voting results separately.”——D2 下 BCAV Vote 与 M1 Vote 相同。
2. **B.4（BCAV Implementation，第 12 页）**：整段改写：
   - “Unlike M1, BCAV groups candidates by exact parsed-value representations rather than symbolic mathematical equivalence.” 不再成立，改为与 M1 相同。
   - “Invalid candidates form separate singleton groups and contribute to the leading vote-share denominator.” 改为无效候选排除、不计入 n1/n2，但 p1 分母固定 N=10。
   - “Although an invalid singleton can theoretically win BCAV voting, none was selected in the delivered held-out predictions.” 删除（D2 无 singleton）；本实验也确认 A/C 下实际也无无效候选获胜。
   - “Verification budgets are applied separately…” 与 “saved-score replay” 两句保留。
3. **B.2（Answer Extraction and Selection，第 11 页）**：
   - “Prompted Verifier Selection… If no usable scores exist, selection falls back to M1 over the same candidate prefix.” 在 D2 下回退到版本 Vote 即 M1，与正文一致；在 A 下严格说是回退到 A 的 Vote（parsed-value），但本数据无 fallback 发生。若以 D2 为标准，保留 M1 回退表述即可。
4. **B.3（Pretrained Verifier Selection，第 11 页）**：当前 “Each answer group receives its maximum usable candidate score. Ties favor the group with the earliest original member.” 需明确 “answer group” 是 Core M1 数学等价组（不是 parsed-value 组）；并说明组内选最高可用分成员、平票最早成员，组正确性按组内任一正确成员计。V1/V2 仍为候选级选择，不变。
5. **§3.2.2（第 3 页）**：“V3 and V4 select the answer group with the highest maximum usable candidate score.” 同样需注明组为数学等价组。

## 2. 统计口径

- **B.5（第 12 页）**：138 个 primary core comparisons 族与四个 benchmark–cohort 各 80 个的 BCAV 族（合计 320）需在新版本上重算；不能沿用 A 的族结果。我们的新检验族是 945/1260/1080（见 `statistical-plan.md`），全部 post-hoc exploratory，Holm 后无显著。
- **D.4（第 16 页）**：“None of the 320 BCAV paired comparisons remains statistically significant after Holm correction… none of the 48 gated-versus-ungated comparisons is statistically significant…” 必须基于 D2 重新计算 320/48 族（本实验未重算这两个原族，只给出新预声明族的结论：无显著）；同时应注明这些是 post-hoc exploratory，不能写成确认性等价结论。
- **B.5 的 138 族**：若只改 BCAV 分组与 ORM/PRM 内部组，Table 1 的 Full 行与 M1 行不变，但 138 族中若含任何 BCAV/ORM/PRM 组相关对比需逐项核对；本实验未重算 138 族，不能宣称不变（见“未复核范围”）。

## 3. 表与图

### Table 1（第 5 页，N=10 答案选择准确率）
- 数值**不变**：M1 行（90/60/96/48）本来就是 Core M1；V1/V2/ORM/PRM 的 Full 行在 D2 下逐项核对与 A 相同（Main AIME/Oly、Repeat AIME/Oly 全部一致）。但表注/正文需说明 V3/V4 的答案组定义已改为数学等价组；本实验验证了在这些 cohorts 上数值未变。

### Table 8（第 15 页，Complete BCAV results）
D2 相对 A 的变化（未列出的单元格不变；Full 与 Repeat 全部不变）：

- Main AIME（n=100）：V2-Min 5% `90→89`；ORM 0.6B 5% `91→90`；PRM-Min 5% `89→88`。
- Main OlymMATH-HARD（n=50）：V1 10% `30→29`、30% `30→31`；V2-Min 10% `30→29`、30% `29→30`；ORM 0.6B 5% `30→31`、30% `31→32`；ORM 1.7B 5% `30→31`；PRM-Min 5% `29→30`、30% `25→27`、50% `25→27`。
- 合计 13 个单元格变化（Main AIME 3 个 + Main Oly 10 个）；Repeat AIME/Repeat OlymMATH 全部不变。

### Table 9（第 15 页，Realized verification rates %）
- Main AIME：5% `5`、10% `10` 不变；30% `11→10`；50% `11→10`（D2 eligible 11→10）。
- Main OlymMATH-HARD：5% `6`、10% `10`、30% `30` 不变；50% `36→32`（D2 eligible 18→16）。
- Repeat AIME `4/4/4/4` 与 Repeat OlymMATH `8/12/24/24` 不变。

### Figure 3（第 6 页）
- 标注 “Core M1 and BCAV vote coincide”（AIME）：D2 下仍成立（两者 Main AIME 均 90）。
- 标注 “BCAV vote and ungated V2-Min coincide”（OlymMATH-HARD）：D2 下**不再成立**（BCAV vote 30 vs ungated V2 29）；反而 BCAV vote 与 Core M1 一致（30）。
- 曲线/实现率标注：AIME 的 “5/5 10/10 30/11 50/11” 改为 “5/5 10/10 30/10 50/10”；OlymMATH 的 “5/6 10/10 30/30 50/36” 改为 “5/6 10/10 30/30 50/32”。BCAV Vote 曲线在 OlymMATH 由 29 抬到 30；V2 门控曲线在 Main AIME 5% 89、Oly 10% 29/30% 30 等相应变化。
- Replay API cost 曲线：调用数变化（例如 V2@10% 总调用 127→135），需按新验证集合重画；API 成本无法用现有 token usage 重算，需补充数据或标注 N/A。

### Figure 5 / Repeat 分析（第 14 页）
- 论文 Figure 5 的 B1/M1 N=12/M2 D=4/V1 N=10/V2-Min N=10 均不依赖 BCAV 分组；Repeat 结果不变、V1/V2 Full 不变，因此 Figure 5 主图数值不变。
- 但 matched Main vs Repeat 的 BCAV/投票数值会变：D2 下 matched OlymMATH Vote 由 main 16→17（repeat 12），pooled Vote 39→40（repeat 36）；例如 pooled Vote diff −6pp→−8pp（p=0.21875），Oly Vote diff −16pp→−20pp（p=0.0625），部分 BCAV@5% 也随之变化。若附录/正文引用 matched BCAV 数值需用 `matched-main-repeat.csv` 更新。

### D.1（第 14 页，Verifier Resources and Reliability）
- 不变：V1/V2 均评估 1912 个 eligible 候选、可用 1625 vs 1902；本实验复核了这两个计数与论文一致。D.1 的 API 成本/时间不涉及 BCAV 分组，保持原文。

### D.2（第 15 页，Complete BCAV Results 文字）
- 原文 “Across the four evaluation panels, BCAV voting correctly answers 90, 29, 24, and 12 questions, respectively, while M1 yields 90, 30, 24, and 12.” 在 D2 下改为 BCAV voting 为 `90, 30, 24, 12`，与 M1 相同（Main AIME 90、Main Oly 30、Repeat AIME 24、Repeat Oly 12）。
- 原文 “Adaptive verification can improve or reduce accuracy relative to voting and unconditional verification…” 仍成立；可补充 D2 下 BCAV 并非普遍正收益（本实验 180 格中 81 正/53 负/46 零）。

### D.3（第 15 页，Resource Savings）
- 调用降幅范围在 D2 下需重算（本实验：本地验证器 68.0–96.0%，V1/V2 68.5–96.3%；A 为 64.0–96.0% / 64.5–96.3%）。
- 论文 “verifier-only API cost 61.6–95.6% / total API cost 16.8–40.2%” 无法由现有 token usage 重算，必须用 D2 选中集合重新计算或标注未复核。
- 论文 “replayed GPU scoring time by 57.2–94.5%” 与本文按选中候选 latency_s 求和口径不一致（本实验 A 54.3–96.8%、D2 60.3–97.5%）；若采用 D2，需要统一 GPU 定义并重算该范围。

### D.4（第 16 页，Statistical Analysis）
- 320 族与 48 族必须重算并重新声明；本实验的新族（945/1260/1080）均无 Holm 显著，但这是不同族，不能替代 320/48 的原族结论。建议明确标注 post-hoc exploratory，并保留“不显著不等于等价”的表述。

## 4. 摘要、正文与结论

- **Abstract（第 1 页）**：  
  当前：“At an illustrative 10% verification budget, BCAV answers the same number of questions correctly (121/150) as full prompted process verification, with approximately 91% fewer estimated verifier calls when replaying saved scores.”  
  D2 下应改为：BCAV V2@10% 答对 **120/150**，Full V2 为 **121/150**（不再相同；低 1 题）；估计验证调用 **135** vs **1431**，约 **90.6%** 更少（A 为 127 与 91.1%）。同时保留“不建立统计等价”的限定。
- **Introduction（第 2 页）**：同样出现 “121/150”“91% fewer”，需同步改为 120/150 与 90.6%。
- **§5.1（第 6 页）**：
  - “At a 10% verification budget, BCAV achieves 91% accuracy on AIME and 60% on OlymMATH-HARD, compared with 92% and 58%…” → D2：AIME 91%、OlymMATH **58%**（29/50），Full 仍 92%/58%。
  - “Both methods correctly answer 121 of 150 questions.” → D2：BCAV 120/150，Full 121/150。
  - “BCAV uses only 127 estimated verifier calls compared with 1,431… reduction of 91.1%.” → D2：135 calls，90.6%。
  - “Including generation, total API cost decreases by 26.1% on AIME and 24.6% on OlymMATH-HARD.” → 未重算（无 token usage），若采用 D2 需重算后更新。
  - “Increasing the budget does not necessarily increase verification consumption. On main AIME, only 11 of 100 eligible…” → D2 仅 10 of 100 eligible（Table 9 同步）；该句数字 11→10。
  - “BCAV also reduces simulated local scoring calls… 64–96%…” → D2 范围 68.0–96.0%；“does not consistently outperform voting” 仍成立。
- **§5.2（第 6 页）**：V2 聚合敏感性（last-step vs min）不依赖 BCAV 分组，且本实验未改 V1/V2 Full 规则；可不变。若正文其他处引用 BCAV 数字需按上表改。
- **§7 Conclusion（第 7 页）**：“maintaining competitive accuracy”仍可保留（120 vs 121 仍接近），但不应再暗示“匹配/相同”；可加一句 D2 统一分组后结论为 post-hoc 探索性。
- **Limitations（第 7 页）**：补充：本次分组规则消融是 post-hoc exploratory；原论文 A 结果保留；D2 为假设性未来标准；统一 M1 分组后需重新做确认性评估；不显著不等于等价；C2/D2 内部组变化在当前数据未改变结果。

## 5. 不需要改或仅需说明的地方

- **Table 7（第 13 页，API 成本/延迟）**：只含 B1/M1/M2/V1/V2，不含 BCAV；D2 不改 V1/V2 Full 或 M1/M2，数值不变（但本实验未重算其成本/延迟）。
- **D.1**：不变（已复核 eligible/usable 计数与论文一致）。
- **Figure 5 主图**：不变（理由见上）。
- **Table 1**：数值不变（仅需在方法/表注说明 V3/V4 答案组改为数学等价组）。

## 6. 未复核/需重算清单（采用 D2 时）

1. 论文 138 个核心比较族、320 个 BCAV 族、48 个 full-local-verifier 族的精确 McNemar/Holm 结果（B.5、D.4）。
2. Table 7 与 §5.1/D.3 的 API 成本、重建延迟（缺 token usage/请求时长记录，未重算）。
3. D.3 GPU 时间范围（论文口径与本任务按选中候选 latency_s 求和口径不同，需统一定义后重算）。
4. M1 N=12 与 M2 D=4 的数值（本消融固定 N=10；M2 引用论文报告值，未重算）。
5. 若 Figure 3/附录使用 API cost 曲线，需按 D2 选中集合重算。
