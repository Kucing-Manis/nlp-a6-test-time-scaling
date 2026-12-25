# NLP A6 最终分组规则敏感性实验 — 给 WB 免费 AI 的交接

日期：2026-12-24（UTC+8）
角色：鱼鱼负责技术交接、任务拆解和最终验收；WB 免费 AI 负责代码、运行、统计和报告。
本次是**查看 held-out 结果后的 post-hoc 敏感性分析**，不是新的确认性实验，不得覆盖、改写冻结实验或论文。

## 0. 一句话任务

在完全相同的 N=10 候选、p1 分母、Margin 资格、预算、验证器评分和正确性标签下，把 BCAV 的答案分组从 parsed-value 精确分组切换到 Core M1 的数学等价分组，做 2×2 消融，并进一步区分 D1（只改投票/闸门分组）和 D2（连 ORM/PRM 验证器内部答案组选择也改），报告原始版与修正版的性能、结论和论文影响。

## 1. 硬边界

必须遵守：

- 只读访问仓库、冻结 artifacts、原始预测、评分和论文。
- 不调用付费 API，不重新生成候选，不重新跑验证器推理，不修改原始评分。
- 不修改冻结实验、冻结配置、冻结预测、论文、原始提交文件。
- 不提交、不推送 Git。
- 所有新代码、缓存、CSV、报告只写入独立 scratch 目录：
  `C:\Users\24173\Documents\deepseek-harness\default-workspace\_scratch\a6-grouping-rule-ablation-20261224\`
- 正确性标签、参考答案只能用于“选择/闸门完成后的判分”；绝不能进入分组、投票、p1、资格、排序、预算或验证器选择。
- 报告和 CSV 不输出题面、候选正文或参考答案；使用 question_id、candidate_id、version、method、verifier、fraction 等标识。
- 发现输入缺失、冲突或实现不一致，先记录，不要静默修复，不要为了得到更好看的结果调整口径。
- 不得用汇总准确率反推逐题结果，也不得根据结果挑选更有利的预算点、验证器、bucket 或校正范围。

## 2. 仓库、分支、环境和当前状态

仓库：`D:\my_world\学习\NLP\a6`
分支：`extension/local-verifiers`
当前 HEAD：`873dd0eb56b8f999aef33a3b8ed78b91069c9832`
冻结提交：`484ddba96156b10f133e3f67c96aece5ccdf4bf6`

当前 `git status --short` 不是干净的：有既有修改（`.gitignore`、`AGENTS.md`、`docs/research-logs/README.md`、`scripts/make_packet.py`）和既有未跟踪文件（`main.csv`、`repeat.csv`、最终论文 PDF、团队评审 PDF、部分脚本和日志）。**这是当前工作状态，不要 reset、clean、checkout 或提交。** 工作前后记录 `git status --short`，确认你没有新增仓库改动。

环境：

- Windows，仓库自带 `.venv`。
- 使用 `PYTHONPATH=src .\.venv\Scripts\python.exe`。
- 原则只需要 CPU 离线重放。
- 不安装新包；优先使用已有脚本和缓存。
- 本地全量 N=10 V3/V4 分数已经存在。若某个版本确实缺分，先列出缺少的文件、候选数量和预计 GPU 开销，不要自行启动新推理；其余可做部分继续。

## 3. 先读什么，可复用什么

### 3.1 冻结与历史

先读：

- `docs/extension-freeze.md`
- `docs/extension-freeze-signoff.md`
- `docs/extension-plan.md`
- `docs/research-logs/2026-12-16-n10-strict-b-gate-tau.md`
- `docs/research-logs/2026-12-17-heldout-unseal-and-blind-predictions.md`
- `docs/research-logs/2026-12-23-symbolic-grouping-sensitivity.md`
- `docs/research-logs/2026-12-24-bcav-full-consistency.md`
- `artifacts/bcav-full-consistency/report.md`（如存在）

### 3.2 上两次审计

**无效候选审计**（A/B、无效候选单元素组、B 的完整预测）：

- `C:\Users\24173\Documents\deepseek-harness\default-workspace\_scratch\a6-invalid-audit-20261224\report.md`
- 同目录 `audit_invalid_candidates.py`
- 同目录 `out\summary.json`
- 同目录 `out\{main,repeat,dev}-{A,B}-predictions.jsonl`

**最终离线审计**（最终论文对象、M1 缓存、完整审计包）：

- `C:\Users\24173\Documents\deepseek-harness\default-workspace\_scratch\a6-final-audit-20261224\`
- 重点读 `report.md`、`paper_impact.md`、`compute_m1.py`、`m1_groups.json`、`m1_compare_cache.json`、`m1_vs_bcav_vote.csv`、`per_question.csv`、`paired_comparisons.csv`、`inputs_manifest.json`
- 最新 ZIP：`a6-bcav-final-audit-20261224.zip`，SHA256 `783ab3bc68e09ac78492e793bcae1ebf9ef8bea061dcf7dc62aeb63382465bdf`
- 最新 `SHA256SUMS.txt` SHA256：`f65137f75f90a59c33bdb89926cae21cbf48e03d8a11e78cb053091cb0a0ab17`

最终审计的 `report.md` 已经以最终论文为对象，`m1_vs_bcav_vote.csv` 包含 Dev/Main/Repeat 的 M1-vs-BCAV vote 对照；但它是**既有 A 版审计**，不是本次 C/D 完整版本。`m1_vs_bcav_vote.csv` 里的 counterfactual B/C 列只能当 vote/闸门层面的交叉检查，不能当成完整 C1/C2/D1/D2 性能。

### 3.3 Core M1 分组实现的正确来源

**必须复用**：

- `src/tts/pilot_evaluation.py::select_prefix`
- `tts.answer_evaluation.compare_candidates` / `SymbolicEvaluation` 的实际代码路径
- 最终审计的 `compute_m1.py`

`compute_m1.py` 的 Core M1 口径：

- 排除非 parsed 候选；
- 按候选顺序做 complete-link 双向符号等价分组；
- `SymbolicEvaluation().activate()` 的会话超时为 15/30/60；
- 最大组获胜，平票取最早组，组内选最早候选；
- 记录 ambiguities、comparison_issues、unresolved；
- 不能自行实现“看起来等价”的简化分组，也不能改超时后把结果当成 Core M1。

**重要陷阱：**

1. `2026-12-23` 的 dev 符号分组敏感性脚本使用的是 8 秒超时变体；那不是本次要求的 Core M1 最终路径。只能做交叉检查，不能作为 C/D 的正式分组实现。
2. 最终审计的 `m1_groups.json` 只含 `main` 和 `repeat`；Dev 80 题需要用同一 Core M1 函数和 `m1_compare_cache.json` 重算或补齐。最终审计的 `m1_vs_bcav_vote.csv` 有 Dev 的 M1 candidate/key，可用于核对，但它不是完整 group member list。
3. 最终审计的 `m1_compare_cache.json` 可复用；不要覆盖，必要时复制到新 scratch 再写。
4. 如果 Core M1 返回 `unresolved`（符号比较存在 evaluator_error/timeout 等不确定结果），不要强行选一个赢家。记录问题；本次预期 0 unresolved，但必须复核。`no_vote` 和 `unresolved` 是不同状态，不能混用。

### 3.4 新标签

- Main：`D:\my_world\学习\NLP\a6\main.csv`，1500 行 N=10 候选标签，SHA256 `121c11c29a26ee106d31104413f1de2989b10a92286a3624410e3f29393cf1e4`
- Repeat：`D:\my_world\学习\NLP\a6\repeat.csv`，500 行，SHA256 `dcc2a40060800497b95e193bd12e45db32adc83238ce03e272b8e0d413340ee8`
- Dev：`artifacts/extension-scores-n10/labels/{aime,olymmath}/candidate-evaluations.jsonl`
- 这些标签只用于选择后的判分。不得用于分组、投票、p1、资格、排序、预算、验证器选择。

### 3.5 最终论文

- `D:\my_world\学习\NLP\a6\NLP_Final_Project___Group_174___Test_Time_Scaling.pdf`
- 这是论文 impact 的唯一目标。`A6 — Final Experimental Results (Team Review).pdf` 不是最终论文，不要拿它做论文表号或结论核对。
- 当前论文结果对应 A（parsed-value + invalid singleton）。D/C 是 post-hoc 假设版本，不得写成当前论文已完成的结果。

## 4. 冻结口径

所有版本保持：

- 原始候选槽位 1–10，N=10；
- p1 的分母固定为 10，即使排除无效候选也不改成“有效候选数”；
- `n1 >= n2`；只有一组时 n2=0；
- Margin 资格：`n1 - n2 <= 1`，即 tie/near；
- 预算排序：按 `(p1, question_id)` 升序；
- 分 benchmark、分 cohort 算预算：`Q_b` 为题数，`m_b = ceil(f * Q_b / 100)`；
- f = 5%、10%、30%、50%；
- 原始验证器评分、聚合、缺分规则；
- 原始准确率分母：该 benchmark/cohort 的全部题目，包括 no_vote/unresolved；
- 50% 预算不沿用旧结论，必须在每个版本中重新检查是否仍等价于 Margin-only。

分组/状态约定：

- 无效候选：`parse_status` 非 parsed（invalid/truncated/extraction_failure 等）的候选。
- 保留无效候选的版本 A/C1/C2：每个无效候选是一个 `bad:<candidate_id>` 单元素组，参与投票、p1、n1/n2；组顺序按最早候选索引。
- 排除无效候选的版本 B/D1/D2：无效候选不进入分组、投票、n1/n2；p1 分母仍为 10。
- B/D 如果排除后没有任何有效答案组：返回 `no_vote`；`p1=null`，不触发 tie/near，不允许空集合索引错误，不允许把 n1=n2=0 自动判成 tie。
- C 保留无效候选，所以即使全是无效候选，也仍有 10 个单元素组；这不是 no_vote。如果最早组是无效组，C 的 vote 可能选到无效候选；记录这种情况，并说明验证器可选择的集合仍排除无效候选。
- Core M1 的 `unsuccessful` 对应 B/D 的 no_vote；Core M1 的 `unresolved`/`incomplete` 必须保留为 unresolved/incomplete，不能强行当成 no_vote 或 selected。

## 5. 版本矩阵（必须做，且必须区分清楚）

把分组规则和验证器内部选择分开：

| 版本 | 投票/闸门分组 | 无效候选 | ORM/PRM 验证器内部答案组 | V1/V2 验证器 | 说明 |
|---|---|---|---|---|---|
| A | parsed-value 精确分组 | 保留单元素组 | 原冻结 parsed-value 组 | 候选级 | 当前冻结版本 |
| B | parsed-value 精确分组 | 排除 | 原冻结 parsed-value 组 | 候选级 | 上一轮反事实 |
| C1 | Core M1 数学等价分组 | 保留单元素组 | 原冻结 parsed-value 组 | 候选级 | C 的 D1 范围 |
| C2 | Core M1 数学等价分组 | 保留单元素组 | Core M1 数学等价组 | 候选级 | C 的 D2 范围 |
| D1 | Core M1 数学等价分组 | 排除 | 原冻结 parsed-value 组 | 候选级 | 仅统一投票/闸门分组 |
| D2 | Core M1 数学等价分组 | 排除 | Core M1 数学等价组 | 候选级 | 完全统一，重点 |

实现要求：

- **C1/C2/D1/D2 的数学分组必须直接复用 Core M1 实现**，不得重写简化版。
- C 的投票/闸门分组 = “Core M1 的有效候选 groups” + “每个无效候选一个 bad 单元素组”，按最早候选索引合并排序。
- D 的投票/闸门分组 = Core M1 的有效候选 groups，无效候选不进入。
- D 的 Vote 必须逐题对齐 Core M1 N=10：检查分组、赢家、最终答案、正确性；不能只比总正确题数。D1/D2 的 Vote 应完全相同。
- C 的 Vote 不一定等于 M1，因为 C 保留无效 singleton；不要为了对齐 M1 而删掉它们。
- 对每个版本，`Vote only`、`Full Verification`、`Margin-only`、`BCAV@5/10/30/50%` 都要按该版本自己的投票/闸门分组和验证器内部规则独立计算。

### 5.1 验证器内部规则与 Full 基线

- **V1/V2**：始终候选级选择，最高可用 raw score，平票最早 candidate_index；无效候选不可选；没有可用分数时回退到该版本自己的 Vote。所有版本相同，但回退会随版本 Vote 改变。
- **ORM 0.6B / ORM 1.7B / PRM-Min**：原冻结实现是答案组级选择，组内取最高可用分，平票取最早组成员；无效候选不可选；缺分不是 0；没有可用选择时回退到该版本自己的 Vote。
- 对 A/B/C1/D1：ORM/PRM 的验证器内部组仍是 **原 parsed-value 组**。
- 对 C2/D2：ORM/PRM 的验证器内部组改为 **Core M1 数学等价组**；组的 score 仍是组内最高可用候选分，平票仍取最早组成员。V1/V2 不变。
- C2 的无效 singleton 仍然不进入验证器可选集合；验证器内部数学组只在有效候选上构建。
- **每种版本的 Full Verification 必须使用该版本自己的验证器内部规则**；不能拿 A 的 Full 直接复制给 D2。V1/V2 的 Full 可能跨版本相同，但必须实际计算并确认；ORM/PRM 的 Full 在 C2/D2 下可能变化。
- Full 没有 gate/cap；若某题没有可用选择，按该版本自己的 Vote 回退。

## 6. 数据范围、验证器、方法

### 6.1 数据

- Dev：80 题（AIME 50 + OlymMATH 30）
- Main：150 题（AIME 100 + OlymMATH 50）
- Repeat：50 题（AIME 25 + OlymMATH 25）
- AIME 和 OlymMATH 分开报告；cohort 内再报告按题数加权的 pooled。
- Main 和 Repeat 不得合并视为独立样本。任何 Main 与 Repeat 的比较都限制在相同 question_id 的 matched subset：每 benchmark 25 题、pooled 50 题。不要拿 Main 全 150 和 Repeat 50 直接对比。

### 6.2 验证器

- V1
- V2-Min
- ORM 0.6B
- ORM 1.7B
- PRM-Min

### 6.3 每个版本、每个验证器、每个 cohort/benchmark 要算

1. Vote only
2. Full Verification
3. Margin-only
4. BCAV @5%
5. BCAV @10%
6. BCAV @30%
7. BCAV @50%

每个单元格至少给出：

- 正确题数、准确率；
- 相对该版本 Vote 的净收益；
- 相对该版本 Full 的净收益；
- Repair / Regression（相对 Vote 和/或 Full 时明确写清）；
- Oracle 正确数；
- 各 bucket（unanimous/clear/near/tie）的题数、正确率；
- 资格题数（eligible）；
- 实际触发题数（verified/triggered）；
- 模拟验证调用数及相对对应 Full 的降幅；
- 在可复用记录支持时的 API 成本和 GPU 时间估计；
- 双侧精确 McNemar p；
- 配对准确率差的 95% CI。

Oracle 使用与最终审计一致的“N=10 前缀内至少一个正确候选”定义；不要为了新版本重新定义。准确率分母是全部题目，no_vote 计错。

## 7. 必须回答的研究问题

1. **D 的纯 Vote 能否逐题复现 Core M1 N=10？** 检查分组、赢家、最终答案和正确性，不允许只看总正确数。差异逐题解释。
2. **分组规则到底改了多少题？** 分别报告：分组变化、资格变化、开闸名单变化、候选变化、最终答案变化、正确性变化。不要把分组差异和正确性差异混为一谈。
3. **完全统一 M1 投票基线后，BCAV 是否仍有正向观察收益？** 对每个版本、验证器、benchmark、cohort、预算分别报告；不要只报 pooled。
4. **Main 上第一层闸门保护正确答案的现象是否仍然存在？** 用每个版本自己的 Margin-only vs Full 检查，不要沿用 A 的结论。
5. **Near 桶净收益高、Tie 桶净收益低的现象在统一分组后是否仍在？** 不要因此把 Near-only 升为正式方法。
6. **论文最重要的结论是否仍成立：**
   - V2 @10% 与 Full V2 的准确率关系；
   - V2 @10% 的验证调用节省；
   - ORM 0.6B 在 10% 和 50% 的表现；
   - Margin-only 的独立贡献；
   - BCAV 相对于 M1 和 M2 的观察结果。
7. **如果采用 D2 作为未来标准实现，论文中哪些表、图、数字、摘要和文字需要改？** 详见第 9 节。

## 8. 统计方案（必须先写死，再看结果）

本次所有新增检验都是 **post-hoc exploratory**，不能写成确认性证据。开始看结果前，在 `report.md` 或单独的 `statistical-plan.md` 中先写清楚。

建议并默认采用：

- **主检验族 F_primary**：三个预设对比
  1. A vs D1
  2. D1 vs D2
  3. A vs D2
  对全部 7 个方法输出（Vote、Full、Margin、BCAV@5/10/30/50%）× 5 验证器 × 3 cohort × 3 scope（AIME、OlymMATH、pooled）做 Holm 校正。共 3 × 7 × 5 × 3 × 3 = 945 个检验。Vote 与验证器无关，但为了因子网格完整仍保留在各验证器下。  
  这是保守方案，不按结果挑预算、验证器、benchmark 或 scope。
- **次级/机制分析**：B/C、2×2 交互、bucket、成本等，先标注 exploratory；如果要作显著性声明，必须事前声明单独 family，不得事后挑显著子集。不得用“某个预算下显著”替代全过程结论。
- 精确 McNemar 双侧检验；报告原始 p 和 Holm q。不要只报其中一个。
- 配对准确率差 95% CI：按题目做 paired bootstrap，20,000 次，seed `20261206`，percentile interval；Main vs Repeat 只在 matched question_ids 上重采样，不能把 Repeat 当独立样本。
- 所有方法用同一批 question_ids、同一批候选、同一版本标签。
- 不根据显著与否改方法、改预算、改 bucket、改适用范围。

机制/交互必须拆清楚，不能把 A vs D1 误写成“纯分组效应”：

- A vs D1：分组规则 + 无效处理都变，**是组合变化**。
- B vs D1：排除无效下的纯分组变化。
- A vs C1：保留无效下的纯分组变化。
- A vs B：parsed 下的纯无效处理变化。
- C1 vs D1：math 下的纯无效处理变化。
- D1 vs D2：纯验证器内部答案分组变化。
- A vs D2：全部变化。
- 2×2 交互：例如 `(A - B) - (C1 - D1)`，或等价的 `(A - C1) - (B - D1)`；明确符号并报告。C2/D2 可用时同样拆。

## 9. 论文 impact（如果 D2 成为未来标准）

必须基于最终论文 `NLP_Final_Project___Group_174___Test_Time_Scaling.pdf`，不要用团队评审 PDF。至少检查：

- **方法描述**：B.4 当前写的是 parsed-value 分组和无效 singleton；如果 D2 标准，这两段需要改（改为数学等价；无效候选排除；BCAV 与 M1 的投票基线相同）。B.4 的“invalid singleton can theoretically win; none selected”不再适用。
- **统计口径**：B.5 的 138/320/48 族、D.4 的显著性结论需要在新版本上重算/重新声明；不能沿用 A 的 family 结果。
- **Table 1**：Full Verification 的 ORM/PRM 结果可能变化；V1/V2 也可能因回退变化，必须实际核对。
- **Table 8**：BCAV vote、各验证器各预算的结果可能变化。
- **Table 9**：实际验证率可能变化。
- **Figure 3**：BCAV vote、Core M1 vote、Full V2 的一致性标注/曲线可能变化（例如当前标注“Core M1 和 BCAV vote 在 AIME 一致”“BCAV vote 和 ungated V2 在 OlymMATH 一致”）。
- **Figure 5 / Repeat 分析**：matched 25 的数值可能变化。
- **D.1/D.2/D.3/D.4**：可用率、BCAV vote vs M1、调用/成本、显著性结论。
- **Abstract / §5.1 / §5.2 / Conclusion**：如果 headline 数字或结论变化，必须列具体句子/数字。
- **Limitations**：post-hoc 性质、原 A 结果保留、统一分组后的重算需要说明。
- **当前论文的 A 结果仍然有效**；D2 是假设性未来标准。不要把 D2 的结果写成“论文已经报告的结果”，也不要修改论文。

## 10. 成本与 GPU

- 优先 CPU 离线重放。
- V1/V2 的模拟调用：按该版本实际验证题目的 parse-eligible 候选数计；本地验证器按每题 10 个槽位计。复用上轮审计的同一套计数口径并写清楚。
- API 成本：只有保存的 token usage/per-request 记录支持时才按论文 B.5 公式计算；没有就写 N/A，不要仅凭调用数捏造成本。
- GPU 时间：只有保存的 scoring duration 支持时才按选中候选求和；没有就写 N/A。
- 如果新版本选中题目/候选变化，必须重新按选中集合求和，不能直接复制 A 的总成本。
- 缺 V3/V4 分时：列出缺失文件、候选数量、预计 GPU 开销，不启动新推理；其余版本继续。

## 11. 验收检查（必须逐项写到报告里）

- **A**：逐行复现原始冻结 held-out 4000 条预测（Main 3000 + Repeat 1000）。如果有差异，列出。
- **B**：逐行复现上一轮无效候选审计的 B 预测。
- **D**：Vote 逐题对齐 Core M1；检查分组、赢家、最终答案、正确性。D1/D2 的 Vote 应相同。差异逐题解释。
- 每个版本检查：`Correct(Margin-only) - Correct(Full) = Regression(未触发, Vote→Full) - Repair(未触发, Vote→Full)`，或用版本自己的等价定义；不符合时列出具体 question/verifier 和原因。
- 每个版本重新检查 BCAV@50% 是否等价于 Margin-only；不得沿用 A 的结论。
- 所有版本使用同一批候选、同一版本正确性标签。
- 参考答案/标签未进入选择、分组、闸门、预算、排序。
- 符号计算失败、超时、ambiguity、unresolved 单独记录。
- 输入哈希前后一致；冻结文件、预测、论文未修改；没有新推理/API；没有 Git 提交。
- 检查结果一致性：`report.md`、`summary.md`、`A-B-C-D-comparison.csv`、`per-question.csv`、`paired-comparisons.csv`、`bucket-breakdown.csv`、`paper-impact.md`、`english-summary.md` 必须互相一致。

## 12. 交付物（写入独立 scratch）

必须包含：

1. `report.md`：中文完整报告。
2. `summary.md`：一页以内关键结论。
3. `A-B-C-D-comparison.csv`：完整对照表；使用精确文件名，里面包含 A、B、C1、C2、D1、D2（若 C2 无法做，写明原因）。
4. `per-question.csv`：逐题决策及正确性变化。
5. `paired-comparisons.csv`：配对统计（含 CI、p、q）。
6. `bucket-breakdown.csv`：分桶结果。
7. `paper-impact.md`：对最终论文的具体影响。
8. `english-summary.md`：可供论文采用的英文描述。
9. 可复现脚本、运行命令、配置、输入哈希。
10. 最终 ZIP 和 SHA256。

建议附带 `validation.md`（逐项验收结果）和 `statistical-plan.md`（校正方案先写死）。CSV 表头用英文，报告/总结用中文；英文摘要用英文。不要打包题面、候选正文或参考答案。

## 13. 最终给鱼鱼的汇报

WB 的最终回复至少写清：

- 用了哪些输入和哈希；是否只读；是否零 API/零新推理。
- A/B/C1/C2/D1/D2 哪些做完了，哪些缺材料。
- A 4000/4000、B 复现、D 对齐、Margin 恒等式、50% 等价的通过/失败结果。
- 关键性能表（至少 Main/Repeat 的 Vote/Full/Margin/BCAV@10/50，按验证器）。
- Q1–Q7 的结论。
- 如果采用 D2，论文最少改哪些地方。
- ZIP 路径和 SHA256。

汇报保持中立：D 更好或更差都如实说；不要用预期选择口径。

## 14. 运行提示

建议先：

```powershell
cd "D:\my_world\学习\NLP\a6"
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -c "import tts; print('tts ok')"
```

然后先做最小闭环：

1. 读取并校验 A 的 4000 行预测；
2. 读取 M1 cache，验证 Main/Repeat groups 与 `select_prefix` 的对应；
3. 做 D1 Vote 对齐检查；
4. 再扩展到 C1/C2/D1/D2 的 Full/Margin/BCAV。

不要一开始就重算全部；先让 A/B/D-Vote 的复现链稳定，再做各版本完整网格。
