# NLP A6 BCAV 最终离线审计报告

日期：2026-12-24（UTC+8）。仓库：`D:/my_world/学习/NLP/a6`，分支 `extension/local-verifiers`，HEAD `873dd0eb56b8f999aef33a3b8ed78b91069c9832`，冻结提交 `484ddba96156b10f133e3f67c96aece5ccdf4bf6`。

本报告为只读、离线、零 API、零新推理审计；所有新文件只写入 scratch 目录 `C:/Users/24173/Documents/deepseek-harness/default-workspace/_scratch/a6-final-audit-20261224/`。未修改冻结代码、配置、预测、论文或交付 artifacts，未提交/推送 Git。正确性标签只用于选择完成后的判分，没有进入分组、投票、`p1` 统计、资格筛选、排序或预算分配；报告中不输出题面、候选正文或参考答案。

**证据状态标注**：`[已验证]` 有实跑/数据支持；`[代码推断]` 依据冻结代码逻辑但未单独实跑；`[缺材料]` 缺输入未验证。

## 0. 四个优先问题的直接回答

### 0.1 我们有没有算错？

**结论：没有发现算术、实现或判分错误；所有可复核的冻结基线都复现了。** `[已验证]`

- 新评分 CSV（`main.csv` 1500 行、`repeat.csv` 500 行）覆盖 Main 150 题 / Repeat 50 题的 N=10 前缀（1–10 槽），与 packets 的 `candidate_id` 集合完全一致，逐行 `question_id/candidate_index` 对齐 0 错误，无重复；`correct` 只有 True/False（Main 975/525，Repeat 292/208）。
- 用新标签重算后，冻结预测逐行复现：Main 3000 行、Repeat 1000 行（5 验证器 × 4 档）选择与 `gate_fired` **0 不一致**；Dev gate 触发集 12/12、V1/V2 BCAV 单元格 24/24 与冻结 JSON 一致；三份 config SHA-256 未变（`e849f1f6…`、`3124556d…`、`6ff9efe4…`）。
- 最终论文 `NLP_Final_Project___Group_174___Test_Time_Scaling.pdf` 的 **Table 1（N=10 答案选择准确率，28 格）、Table 8（完整 BCAV 结果，Full + 5/10/30/50%，100 格）、Table 9（实际验证率，16 格）全部与本次重算一致**；关键叙述也一致：Abstract/§5.1 的 BCAV@10% V2 121/150（AIME 91/100、Oly 30/50）与 Full V2 121/150（92/100、29/50）、127 vs 1,431 调用（91.1% 降幅）、Main AIME 11/100 eligible 饱和、D.2 的 BCAV vote 90/29/24/12 vs M1 90/30/24/12、D.1 的 V1/V2 可用率 85.0%/99.5%、D.3 的模拟调用降幅 64–96%。
- Margin-only vs Full 恒等式 45/45 单元格 PASS；逐题选择身份违规 0；无数学等价答案被错误判错（选错答案与某个判对候选数学等价的案例 0）；等价合并组内标签冲突 0。
- 口径表述需要更精确（不是数字错误）：最终论文 D.2 给出 BCAV vote 90/29/24/12 vs M1 90/30/24/12，与重算一致；差异只在 Main OlymMATH `OlymMATH-HARD-19-EN`（30/50 vs 29/50，**选中答案/正确性**差 1 题），但 parsed-value 分组划分在 Main OlymMATH 有 **4 题**不同（4/19/51/62-EN，其中 3 题不改变选中答案），Repeat 有 1 题（7-EN），AIME 无差异。最终论文 B.4 已写明 invalid singleton 参与投票且 delivered held-out 未被选中；本次核实 0 次无效组赢得投票、0 次最终输出无效候选。
- 缺失但未阻塞主审计的材料/未复核项：评分 CSV 未注明 `grading_version`/`grader_commit`；最终论文给出 Main M2 D=4 = 119/150，但本次无 held-out M2 逐题材料，未独立复核；本轮未复核最终论文 Table 7 成本/延时、138/320/48 族显著性结论（B.5/C.4/D.4）、D.3 的成本/GPU 时间百分比、§5.2 last-step aggregation 等。因此不能写“所有论文数字都验证”。

### 0.2 第一层闸门是否确实有保护正确答案的效果？

**结论：描述性上是的——第一层 tie/near 门确实挡掉了 clear 桶里大量负收益验证；但统计证据仍弱，Holm 校正后没有显著结果。** `[已验证]`

- Main pooled：Margin-only 相对 Full 在 4/5 验证器上更好（ORM 0.6B +4、ORM 1.7B +6、PRM +8、V1 +3、V2 0）；Repeat pooled 同样 4/5 更好（+3、+2、+7、+3、0）。原因是非触发组（unanimous/clear）上 Full 的回归多于修复：Main clear 桶 ORM 0.6B 3+/7−、ORM 1.7B 3+/9−、PRM 1+/9−、V1 2+/5−、V2 4+/4−；unanimous 桶全部 0+/0−。
- 触发组内：Main near 桶 Full 对 vote 净收益 ORM 0.6B +6、ORM 1.7B +5、V1 +4、V2 +4，只有 PRM −4；tie 桶混合偏负（V1 −1、V2 −2、ORM 1.7B −1、PRM −2、ORM 0.6B 0）。
- 统计上：按最终论文 B.5/D.4，held-out 四个 benchmark–cohort panel 上的 `Margin vs vote`/`Margin vs Full` 等价于 BCAV@50% vs vote/Full，属于原 320/48 族，直接用论文原 Holm 结论（均不显著）；其余 140 个检验（`Full vs vote`、`BCAV@10% vs Margin` 以及 dev/pooled 的 Margin 行）为探索性。探索性检验在原 F1/F2 各 90 检验的 Holm 下无 p_Holm<0.05（最小 0.2319）；仅对 140 个探索性检验做 Holm 也无显著（最小约 0.361）。Main pooled PRM Full vs vote 原始 p=0.0026 仅作探索性描述。

### 0.3 V2 的净变化很小，是变化次数很少，还是 Repair/Regression 相互抵消？

**结论：是相互抵消，不是变化少。** `[已验证]`

- Main pooled，V2：Full vs BCAV vote 修复 11 / 回归 9（20 次变化，净 +2，p=0.8238）；Margin-only vs BCAV vote 修复 7 / 回归 5（12 次变化，净 +2，p=0.7744）；Margin-only vs Full 修复 4 / 回归 4（8 次变化，净 0）；BCAV@10% vs Margin-only 修复 2 / 回归 2（净 0）。
- 分 benchmark：Main OlymMATH Full vs vote 5+/5−（净 0），Main AIME 6+/4−（净 +2）；Repeat OlymMATH 4+/1−（净 +3），Repeat AIME 0+/1−（净 −1）。
- 因此不能把“净变化小”写成“变化次数少”；V2 在 Main 上有 20 个不一致题对，只是方向互相抵消。

### 0.4 Dev 与 Held-out 的表现差异是否存在值得警惕的异常？

**结论：没有发现算术/实现/判分异常，但存在值得在论文中明确警示的样本与基线漂移：Dev 的 V1/V2 增益几乎全部来自 OlymMATH，而 Main OlymMATH 的投票基线大幅升高，导致相对增益消失甚至反转。** `[已验证]`

- OlymMATH 投票基线：Dev 8/30 (26.7%)；Main 全 50 题 29/50 (58.0%)；Repeat 25 题 12/25 (48.0%)。Repeat 是 Main 的 50 题子集（每 benchmark 25 题），因此 Main↔Repeat 必须用 matched 25：Main BCAV vote **16/25 (64.0%)** vs Repeat **12/25 (48.0%)**（discordant 4/0，双侧精确 McNemar p=0.125）；M1 **17/25 (68.0%)** vs **12/25 (48.0%)**（discordant 5/0，p=0.0625）；AIME matched 25 为 23/25 (92.0%) vs 24/25 (96.0%)（0/1，p=1.0）。不使用 Main 全 50 题与 Repeat 25 题直接比较。AIME 投票基线基本持平（Dev 45/50=90%，Main 90/100=90%，Repeat 24/25=96%）。
- V1/V2 Full 在 OlymMATH：Dev 13/30 (43.3%) 两者；Main V1 27/50 (54.0%)、V2 29/50 (58.0%)；Repeat V1 11/25 (44.0%)、V2 15/25 (60.0%)。Dev 上 V1/V2 相对投票的 +5 全部来自 OlymMATH（AIME 为 0）；Main 上 AIME 各 +2，但 OlymMATH V1 −2、V2 0。
- 整体准确率变化分解（Dev→Main）：BCAV vote +13.08pp（benchmark 构成 +2.64，组内 +10.44）；Full V1 +6.83pp（+1.94 / +4.89）；Full V2 +8.17pp（+1.94 / +6.22）。Oracle：Dev 67/80 (83.8%) → Main 136/150 (90.7%)，Main 池整体更容易/候选更好，但投票提升更多，留给验证器的 headroom 反而缩小（oracle−vote：17.5pp → 11.3pp）。
- 桶构成：Main 的 unanimous 占比更高（32.7% vs Dev 25.0%，该桶验证器无法改变结果），clear 桶投票准确率从 62.8% 升到 86.1%。覆盖率没有解释反转（V1 85.0%、V2 99.5%、ORM 94.6%、PRM 89.6%，Dev 与 Main 接近）。
- PRM 在三个集合都稳定负收益（Dev −9、Main −14、Repeat −8，Full vs vote），不是反转；ORM 0.6B 有小幅翻转（Full −2→+2；Margin −2→+6）。
- 警示：Dev 是 in-sample（80 题用于规则/阈值设计），样本小，OlymMATH 方差大；Main↔Repeat matched 25 的 OlymMATH 投票/M1 点估计差 16–20pp，但精确 McNemar p=0.125/0.0625（n=25，未显著），说明小样本波动不可忽略。不能把 Dev→Main 的反转强行归因，也不应再用 Dev 数字替代 held-out 结论。另外最终论文给出 Main M2 D=4 = 119/150，但本次无 held-out M2 逐题材料，未独立复核；Dev M2 D=4 有逐题评估（61/80）已复核。

## 1. 输入、版本与基线校验

### 1.1 新交付评分 CSV

定位结果：`D:/my_world/学习/NLP/a6/main.csv` 与 `repeat.csv`（用户本轮直接提供；2026-12-24 19:17 之前的仓库搜索未找到，现确认存在）。

| 文件 | 大小(bytes) | SHA-256 | 行数 | 列 | 覆盖 | 正确/错误 |
|---|---:|---|---:|---|---|---|
| `main.csv` | 170595 | `121c11c29a26ee106d31104413f1de2989b10a92286a3624410e3f29393cf1e4` | 1500 | `candidate_id,question_id,candidate_index,correct` | 150 题；候选 aime=1000，olymmath-hard=500；候选索引 1–10，每题 10 个 | 975/525 |
| `repeat.csv` | 60238 | `dcc2a40060800497b95e193bd12e45db32adc83238ce03e272b8e0d413340ee8` | 500 | `candidate_id,question_id,candidate_index,correct` | 50 题；候选 aime=250，olymmath-hard=250；候选索引 1–10，每题 10 个 | 292/208 |

- 格式属于任务目标格式 1（逐候选）：`candidate_id, question_id, candidate_index, correct`，覆盖 Main 1500 + Repeat 500 个 N=10 候选；未覆盖 11–12 槽（符合 N=10 口径）。
- `grading_version`、`grader_commit` **未注明**（CSV 无此列，文件本身也无元数据）；按任务要求记录为未注明，不猜测。
- 判分口径：逐候选参考判定；在冻结规则下，答案组正确性 = 组内任一候选 `correct=True`；`bad:<candidate_id>` 单元素组正确性 = 该候选的 `correct`。
- 校验：与 packets 的 N=10 前缀 `candidate_id` 集合完全一致；逐行 `question_id`/`candidate_index` 对齐 0 错误；无重复 candidate_id；无缺失/额外 question_id。

### 1.2 基线复现与完整性

| 检查 | 结果 |
|---|---|
| Main 冻结预测复现（3000 行，5 验证器 × 4 档，选择 + gate_fired） | 3000 行，0 不一致 |
| Repeat 冻结预测复现（1000 行） | 1000 行，0 不一致 |
| Main/Repeat gate 触发集 vs run1 summary | 各 12/12 单元格一致（mismatch 0/0） |
| Dev gate 触发集 vs 冻结 JSON | 12/12 一致；V1/V2 BCAV 24 单元格不一致 0 个 |
| 三份冻结 config SHA-256 | 全部未变（与冻结表一致） |
| `git diff 484ddba..873dd0e` 范围 | 仅 `STATUS.md`、签核记录、held-out 研究日志、`scripts/run_heldout_blind.py`、`tests/test_heldout_blind.py`（BCAV 分组/投票/信号函数未改） |
| 冻结文件修改 | 无；`artifacts/held-out/local-scores/`、预测、冻结文档未动 |
| 哨兵 | 批量/审计前后无 `STOP-EXTENSION` |

版本事实 `[已验证]`：`scripts/run_heldout_blind.py` 在 873dd0e 加入，但复用 484ddba 之前的冻结函数（`v3_combos_symbolic.parsed_groups`、`phase3_gate_tau`、`phase3_gate_confidence`、`phase3_gate_tau_v1v2_candidate`）；预测 manifest 固定 `frozen_commit=484ddba`。`artifacts/held-out/manifest.json` 的 `extension.commit=f8673f7` 是 packet-builder 提交（484ddba 祖先）。`artifacts/held-out/runs/core-9089a1de...` 原始 evaluation 源文件本地不存在，本审计未依赖它们。

## 2. 4.1 Core M1 N=10 与 BCAV vote 的差异

重算口径：Core M1 = `pilot_evaluation.select_prefix`（排除非 parsed 候选；`compare_candidates` 双向符号等价complete-link；最大组获胜，平票取最早组/最早候选）；BCAV vote = 冻结 parsed-value 精确分组（无效候选各自`bad:<cid>` 单元素组，留在 N=10 分母，参与投票，平票取最早候选索引）。两者均从候选池重算，未用汇总准确率反推。

| Cohort | 分组结构不同题数 | parsed 划分不同 | 选中 candidate_id 不同 | 答案不同 | 正确性不同 | M1 正确 | BCAV vote 正确 |
|---|---:|---:|---:|---:|---:|---:|---:|
| dev | 25 | 6 | 0 | 0 | 0 | 53 | 53 |
| main | 39 | 4 | 1 | 1 | 1 | 120 | 119 |
| repeat | 14 | 1 | 0 | 0 | 0 | 36 | 36 |

分 benchmark `[已验证]`：

| Cohort / benchmark | M1 正确 | BCAV vote 正确 | 分组结构不同 | parsed 划分不同 | 选中不同 | 正确性不同 |
|---|---:|---:|---:|---:|---:|---:|
| dev / aime | 45/50 | 45/50 | 10 | 0 | 0 | 0 |
| dev / olymmath | 8/30 | 8/30 | 15 | 6 | 0 | 0 |
| main / aime | 90/100 | 90/100 | 23 | 0 | 0 | 0 |
| main / olymmath-hard | 30/50 | 29/50 | 16 | 4 | 1 | 1 |
| repeat / aime | 24/25 | 24/25 | 6 | 0 | 0 | 0 |
| repeat / olymmath-hard | 12/25 | 12/25 | 8 | 1 | 0 | 0 |

**分组结构差异的来源拆分**：`grouping_structure_diff` 包含两类完全不同的事情：

1. **无效候选处理**（M1 排除非 parsed；BCAV 保留为单元素组）：Main 38 题（23 AIME + 15 OlymMATH-HARD）、Repeat 13 题、Dev 21 题。这些题里无效候选数 Main 69、Repeat 19、Dev 28；**0 个无效组赢得初始投票，0 个最终输出无效候选**（Main/Repeat/Dev 均如此）。这种结构差异不改变选中答案或正确性（见上表 0/0/0）。
2. **符号等价合并导致的 parsed 划分不同**：Dev 6 题、Main 4 题（均在 OlymMATH-HARD）、Repeat 1 题（OlymMATH-HARD）。Main 的 4 题是 `OlymMATH-HARD-4-EN`、`19-EN`、`51-EN`、`62-EN`；Repeat 是 `7-EN`。只有 **`OlymMATH-HARD-19-EN`** 改变了选中答案和正确性。

### 唯一的正确性差异（Main）

- 题目：`olymmath-hard:OlymMATH-HARD-19-EN`，桶 `tie`（n1=2, n2=2, p1=0.2），eligible，在 f=5/10/30/50% 全部被验证。
- BCAV vote：精确分组 `{'0'×2, '1'×2, '-11'×1, '-1'×1, ...}` 平票取最早组 `'0'`（候选 1/2），错误。
- Core M1：符号等价把候选 6、9、10 合并为 3 票组（`-5(2√3+3)/3`、`-5(3+2√3)/3`、`-5/3(3+2√3)` 三个等价写法），该组获胜并选候选 6，正确。
- 原因分类：**数学等价性判断 / parsed-value 精确分组**（`math_equivalence_grouping`）；反事实 B（精确分组但排除无效）仍错，反事实 C（M1 合并分组但保留无效单元素组）已对，说明不是无效候选处理造成。
- 无数学等价答案被错误判错：选错答案与某个判对候选数学等价的案例 = 0；合并等价组内标签冲突 = 0（Main 21 对等价不同写法、Repeat 1 对、Dev 7 个合并组，全部标签一致）。

### 对 BCAV 资格/排序/调用/准确率的影响

- 实际 BCAV 管线：gate 用冻结 parsed-value 分组计算，M1 不进入 gate；把 BCAV vote 基线换成 M1 vote 后，所有 cohort × benchmark × 验证器 × 档位的准确率差 **全部为 0**（因为唯一差异题 `19-EN` 在所有档位都被验证，最终输出用验证器选择；该题 ORM 0.6B/1.7B 选候选 8 错误，PRM/V1/V2 选候选 9 正确）。
- 诊断性反事实（把 gate 分组换成 M1 分组 + 无效单元素组）：Main OlymMATH eligible 18→16（移除 `4-EN`、`62-EN`），AIME 不变；verified 集在 5/10/30% 变化，50% 时 OlymMATH 18→16、本地调用 180→160；Repeat eligible 6 不变（`7-EN` near→tie）；Dev OlymMATH 9→8（移除 `60-EN`，与 2026-12-23 符号分组敏感性日志一致）。该反事实只用于诊断，不是正式口径。

## 3. 4.2 无效候选 A/B 实验的正确性核查

使用上一轮审计的 A/B 预测（`.../a6-invalid-audit-20261224/out/{cohort}-{A,B}-predictions.jsonl`）并用新标签判分。A = 正式实现（无效候选作为 `bad:` 单元素组参与投票/分母）；B = 反事实（无效候选不进入分组，但仍在分母）。A 预测与冻结 run1 逐行一致（Main 3000/3000、Repeat 1000/1000）。`[已验证]`

| Cohort | 最终答案变化 | 同答案换候选 | 变化明细 |
|---|---:|---:|---|
| Main | 3 | 22 | 3 个答案变化全部在 AIME、f=5%、题 `aime:2019:aime-ii:12`，验证器 ORM 0.6B / PRM-Min / V2 |
| Repeat | 0 | 0 | 无变化 |
| Dev | 0 | 0 | 无变化（A/B 选择完全相同） |

**三条答案变化的判分**（A→B）：

| 题 | 验证器 | 档位 | A 选中 | A 正确 | B 选中 | B 正确 | 分类（B 相对 A） |
|---|---|---:|---|---:|---|---:|---|
| `aime:2019:aime-ii:12` | ORM 0.6B | 5% | `.../2` | True | `.../1` | False | Regression（A 对 B 错） |
| `aime:2019:aime-ii:12` | PRM-Min | 5% | `.../2` | True | `.../9` | False | Regression（A 对 B 错） |
| `aime:2019:aime-ii:12` | V2 | 5% | `.../2` | True | `.../1` | False | Regression（A 对 B 错） |

- 分类结果：**3/3 为 Regression（A 正确、B 错误）**；没有 Repair，也没有保持不变。即正式实现 A 在这 3 个单元格上是对的，反事实 B 会变错。
- 机制 `[已验证]`：B 在 Main AIME f=5% 的 verified 集**加入 `aime:2019:aime-ii:12`、移除 `aime:2000:aime-i:15`**，eligible 从 **11 变为 10**；上述 3 个最终答案变化**全部来自新验证的 `aime:2019:aime-ii:12`**（A 下该题未触发、输出 BCAV vote 候选 `/2` 正确；B 下触发、采用验证器选择 `/1` 或 `/9` 错误）。被移除的 `aime:2000:aime-i:15` 只产生同答案换候选，不改变最终答案。
- 对准确率的影响（B 相对 A）：仅 Main AIME f=5% 的 ORM 0.6B 91→90、PRM-Min 89→88、V2 90→89；对应 Main pooled f=5%：121→120、118→117、120→119。其余所有 cohort/benchmark/验证器/档位不变。
- 22 次同答案换候选：全部在 Main AIME；预算分布 f=5% 6 次、f=10% 8 次、f=30% 4 次、f=50% 4 次；按验证器 ORM 0.6B 5、ORM 1.7B 6、PRM 1、V1 6、V2 4。此前摘要正确，无需修正。
- **B 只是诊断，不替换正式结果**；正式结果仍为 A（冻结实现）。

## 4. 4.3 第一层 Margin 闸门独立消融

方法定义：A = Core M1 N=10；B = BCAV vote；C = Full Verification（对全部题应用同一验证器选择规则，无门控/无预算帽；V3/V4 用 `local-scores-full` 全量 N=10 分，不用 gate-verified 子集）；D = Margin-only Verification（只保留 tie/near 第一层门，所有 eligible 都验证）；E = BCAV @10%（冻结两层门）。另列 BCAV @50% 以核实其与 Margin-only 的等价性。

**等价性核实 `[已验证]`**：三个 cohort 中 BCAV @50% 的 50% 帽都覆盖全部 eligible（Dev AIME 8≤25、OlymMATH 9≤15；Main AIME 11≤50、OlymMATH 18≤25；Repeat AIME 1≤13、OlymMATH 6≤13），verified 集 = eligible 集，逐题输出不一致 0，**BCAV @50% 严格等价于 Margin-only**。

**main / aime**（正确/题数；括号内为 verified 题数, simulated calls）

| 方法 | V1 | V2 | ORM 0.6B | ORM 1.7B | PRM-Min |
|---|---|---|---|---|---|
| Core M1 N=10 | 90/100 (0, 0) | 90/100 (0, 0) | 90/100 (0, 0) | 90/100 (0, 0) | 90/100 (0, 0) |
| BCAV vote | 90/100 (0, 0) | 90/100 (0, 0) | 90/100 (0, 0) | 90/100 (0, 0) | 90/100 (0, 0) |
| Full Verification | 92/100 (100, 961) | 92/100 (100, 961) | 92/100 (100, 1000) | 92/100 (100, 1000) | 81/100 (100, 1000) |
| Margin-only Verification | 91/100 (11, 97) | 91/100 (11, 97) | 93/100 (11, 110) | 92/100 (11, 110) | 88/100 (11, 110) |
| BCAV @10% | 91/100 (10, 87) | 91/100 (10, 87) | 93/100 (10, 100) | 92/100 (10, 100) | 88/100 (10, 100) |
| BCAV @50% | 91/100 (11, 97) | 91/100 (11, 97) | 93/100 (11, 110) | 92/100 (11, 110) | 88/100 (11, 110) |

**main / olymmath-hard**（正确/题数；括号内为 verified 题数, simulated calls）

| 方法 | V1 | V2 | ORM 0.6B | ORM 1.7B | PRM-Min |
|---|---|---|---|---|---|
| Core M1 N=10 | 30/50 (0, 0) | 30/50 (0, 0) | 30/50 (0, 0) | 30/50 (0, 0) | 30/50 (0, 0) |
| BCAV vote | 29/50 (0, 0) | 29/50 (0, 0) | 29/50 (0, 0) | 29/50 (0, 0) | 29/50 (0, 0) |
| Full Verification | 27/50 (50, 470) | 29/50 (50, 470) | 29/50 (50, 500) | 25/50 (50, 500) | 24/50 (50, 500) |
| Margin-only Verification | 31/50 (18, 167) | 30/50 (18, 167) | 32/50 (18, 180) | 31/50 (18, 180) | 25/50 (18, 180) |
| BCAV @10% | 30/50 (5, 40) | 30/50 (5, 40) | 30/50 (5, 50) | 30/50 (5, 50) | 29/50 (5, 50) |
| BCAV @50% | 31/50 (18, 167) | 30/50 (18, 167) | 32/50 (18, 180) | 31/50 (18, 180) | 25/50 (18, 180) |

**main / pooled**（正确/题数；括号内为 verified 题数, simulated calls）

| 方法 | V1 | V2 | ORM 0.6B | ORM 1.7B | PRM-Min |
|---|---|---|---|---|---|
| Core M1 N=10 | 120/150 (0, 0) | 120/150 (0, 0) | 120/150 (0, 0) | 120/150 (0, 0) | 120/150 (0, 0) |
| BCAV vote | 119/150 (0, 0) | 119/150 (0, 0) | 119/150 (0, 0) | 119/150 (0, 0) | 119/150 (0, 0) |
| Full Verification | 119/150 (150, 1431) | 121/150 (150, 1431) | 121/150 (150, 1500) | 117/150 (150, 1500) | 105/150 (150, 1500) |
| Margin-only Verification | 122/150 (29, 264) | 121/150 (29, 264) | 125/150 (29, 290) | 123/150 (29, 290) | 113/150 (29, 290) |
| BCAV @10% | 121/150 (15, 127) | 121/150 (15, 127) | 123/150 (15, 150) | 122/150 (15, 150) | 117/150 (15, 150) |
| BCAV @50% | 122/150 (29, 264) | 121/150 (29, 264) | 125/150 (29, 290) | 123/150 (29, 290) | 113/150 (29, 290) |

**repeat / aime**（正确/题数；括号内为 verified 题数, simulated calls）

| 方法 | V1 | V2 | ORM 0.6B | ORM 1.7B | PRM-Min |
|---|---|---|---|---|---|
| Core M1 N=10 | 24/25 (0, 0) | 24/25 (0, 0) | 24/25 (0, 0) | 24/25 (0, 0) | 24/25 (0, 0) |
| BCAV vote | 24/25 (0, 0) | 24/25 (0, 0) | 24/25 (0, 0) | 24/25 (0, 0) | 24/25 (0, 0) |
| Full Verification | 23/25 (25, 241) | 23/25 (25, 241) | 23/25 (25, 250) | 24/25 (25, 250) | 20/25 (25, 250) |
| Margin-only Verification | 24/25 (1, 9) | 24/25 (1, 9) | 24/25 (1, 10) | 24/25 (1, 10) | 23/25 (1, 10) |
| BCAV @10% | 24/25 (1, 9) | 24/25 (1, 9) | 24/25 (1, 10) | 24/25 (1, 10) | 23/25 (1, 10) |
| BCAV @50% | 24/25 (1, 9) | 24/25 (1, 9) | 24/25 (1, 10) | 24/25 (1, 10) | 23/25 (1, 10) |

**repeat / olymmath-hard**（正确/题数；括号内为 verified 题数, simulated calls）

| 方法 | V1 | V2 | ORM 0.6B | ORM 1.7B | PRM-Min |
|---|---|---|---|---|---|
| Core M1 N=10 | 12/25 (0, 0) | 12/25 (0, 0) | 12/25 (0, 0) | 12/25 (0, 0) | 12/25 (0, 0) |
| BCAV vote | 12/25 (0, 0) | 12/25 (0, 0) | 12/25 (0, 0) | 12/25 (0, 0) | 12/25 (0, 0) |
| Full Verification | 11/25 (25, 240) | 15/25 (25, 240) | 10/25 (25, 250) | 11/25 (25, 250) | 8/25 (25, 250) |
| Margin-only Verification | 13/25 (6, 57) | 14/25 (6, 57) | 12/25 (6, 60) | 13/25 (6, 60) | 12/25 (6, 60) |
| BCAV @10% | 13/25 (3, 27) | 14/25 (3, 27) | 12/25 (3, 30) | 13/25 (3, 30) | 12/25 (3, 30) |
| BCAV @50% | 13/25 (6, 57) | 14/25 (6, 57) | 12/25 (6, 60) | 13/25 (6, 60) | 12/25 (6, 60) |

**repeat / pooled**（正确/题数；括号内为 verified 题数, simulated calls）

| 方法 | V1 | V2 | ORM 0.6B | ORM 1.7B | PRM-Min |
|---|---|---|---|---|---|
| Core M1 N=10 | 36/50 (0, 0) | 36/50 (0, 0) | 36/50 (0, 0) | 36/50 (0, 0) | 36/50 (0, 0) |
| BCAV vote | 36/50 (0, 0) | 36/50 (0, 0) | 36/50 (0, 0) | 36/50 (0, 0) | 36/50 (0, 0) |
| Full Verification | 34/50 (50, 481) | 38/50 (50, 481) | 33/50 (50, 500) | 35/50 (50, 500) | 28/50 (50, 500) |
| Margin-only Verification | 37/50 (7, 66) | 38/50 (7, 66) | 36/50 (7, 70) | 37/50 (7, 70) | 35/50 (7, 70) |
| BCAV @10% | 37/50 (4, 36) | 38/50 (4, 36) | 36/50 (4, 40) | 37/50 (4, 40) | 35/50 (4, 40) |
| BCAV @50% | 37/50 (7, 66) | 38/50 (7, 66) | 36/50 (7, 70) | 37/50 (7, 70) | 35/50 (7, 70) |

**dev / pooled**（正确/题数；括号内为 verified 题数, simulated calls）

| 方法 | V1 | V2 | ORM 0.6B | ORM 1.7B | PRM-Min |
|---|---|---|---|---|---|
| Core M1 N=10 | 53/80 (0, 0) | 53/80 (0, 0) | 53/80 (0, 0) | 53/80 (0, 0) | 53/80 (0, 0) |
| BCAV vote | 53/80 (0, 0) | 53/80 (0, 0) | 53/80 (0, 0) | 53/80 (0, 0) | 53/80 (0, 0) |
| Full Verification | 58/80 (80, 772) | 58/80 (80, 772) | 51/80 (80, 800) | 52/80 (80, 800) | 44/80 (80, 800) |
| Margin-only Verification | 56/80 (17, 162) | 56/80 (17, 162) | 51/80 (17, 170) | 53/80 (17, 170) | 48/80 (17, 170) |
| BCAV @10% | 56/80 (8, 73) | 57/80 (8, 73) | 52/80 (8, 80) | 53/80 (8, 80) | 51/80 (8, 80) |
| BCAV @50% | 56/80 (17, 162) | 56/80 (17, 162) | 51/80 (17, 170) | 53/80 (17, 170) | 48/80 (17, 170) |

## 5. 4.4 逐题 Repair/Regression、McNemar 与结构桶

**检验族与校正声明（按最终论文 B.5/D.4 复核；以下族归属为按论文结构推断，原 80 比较成员清单不在本地仓库，需以原清单确认）**：最终论文 B.5 已声明 **138 个 primary core comparisons** 为一个 family，**original BCAV evaluation** 为四个 benchmark–cohort family、每族 80 个比较（共 **320**）；D.4 另报告 separate full-local-verifier analysis 的 **48** 个 gated-versus-ungated comparisons。本轮四个新比较的归属：

- `Full vs BCAV vote`：推断不属于 138（138 的 vote 基线是 core M1/B1，本轮用 BCAV vote，且含 local verifiers、dev、pooled）；也推断不属于 320/48（Full 不是 BCAV 配置）。→ **探索性**。
- `Margin-only vs BCAV vote`：因 BCAV@50% ≡ Margin-only，Main/Repeat 四个 benchmark–cohort panel 上等价于 BCAV@50% vs vote，推断属于原 320 BCAV 配对族 → **用原 Holm**（论文 D.4 已报告 320 个比较校正后均不显著，故这些行不再作为新探索性检验）；Dev 与 pooled scope 不在原四 panel 内 → 探索性。
- `Margin-only vs Full`：Main/Repeat 四 panel 上等价于 BCAV@50% vs Full，推断属于原 320 族；local verifiers 的 gated-vs-ungated 同时属于 D.4 的 48 族 → **用原 Holm**（论文报告 320/48 校正后均不显著）；Dev 与 pooled → 探索性。
- `BCAV@10% vs Margin-only`（= BCAV@10% vs BCAV@50%）：预算间比较，不是 BCAV 对基线的比较，推断不属于 138/320/48 → **探索性**。

因此不能说“所有新比较都是探索性”，也不能把原 320/48 族内的 BCAV@50% 行当作新探索性发现。论文的 80 个比较成员清单和完整 p 值表不在本地仓库，本轮无法重算原 Holm 的 adjusted p；我们直接采用论文 D.4 的结论（320/48 校正后均不显著）覆盖 BCAV@50% 行。其余 **140 个探索性检验**保留本轮最初声明的 F1/F2（各 90 检验）作为保守参考。CSV 中 `holm_p` 列未改；`paired_comparisons.csv` 与 `summary.json` 另以 `paper_family`/`holm_source` 标出 40 个原族行（`320` 或 `320;48` / `paper_D4`）和 140 个探索性行（`exploratory` / `exploratory_F1F2`），`summary.json` 的 `paired_family_counts` 为 320=28、320;48=12、exploratory=140。仅对 140 个探索性检验做 Holm 仍无 p_Holm<0.05（最小约 0.361，Main pooled PRM Full vs vote 原始 p=0.0026）。

McNemar 为双侧精确检验（`p = 2 Σ_{k=0}^{min(b,c)} C(b+c,k)/2^(b+c)`，上限 1）；Repair = 基线错、新方法对；Regression = 基线对、新方法错。**Holm 校正后没有任何检验 p_Holm<0.05**；原始 p<0.05 的 7 个检验全部来自 PRM，最小 p_Holm=0.2319。表中 `Holm p` 列为原 F1/F2 探索性校正结果；属于原 320/48 族的行以论文原 Holm 结论为准（均不显著）。

### main pooled 配对结果

| 验证器 | 比较 | 都对 | 都错 | Repair | Regression | 净 | 基线 | 新方法 | Δpp | McNemar p | Holm p |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ORM 0.6B | Full_vs_BCAVvote | 110 | 20 | 11 | 9 | +2 | 119 | 121 | +1.33 | 0.8238 | 1.0000 |
| ORM 0.6B | Margin_vs_BCAVvote | 117 | 23 | 8 | 2 | +6 | 119 | 125 | +4.00 | 0.1094 | 1.0000 |
| ORM 0.6B | Margin_vs_Full | 118 | 22 | 7 | 3 | +4 | 121 | 125 | +2.67 | 0.3438 | 1.0000 |
| ORM 0.6B | BCAV10_vs_Margin | 122 | 24 | 1 | 3 | -2 | 125 | 123 | -1.33 | 0.6250 | 1.0000 |
| ORM 1.7B | Full_vs_BCAVvote | 108 | 22 | 9 | 11 | -2 | 119 | 117 | -1.33 | 0.8238 | 1.0000 |
| ORM 1.7B | Margin_vs_BCAVvote | 117 | 25 | 6 | 2 | +4 | 119 | 123 | +2.67 | 0.2891 | 1.0000 |
| ORM 1.7B | Margin_vs_Full | 114 | 24 | 9 | 3 | +6 | 117 | 123 | +4.00 | 0.1460 | 1.0000 |
| ORM 1.7B | BCAV10_vs_Margin | 121 | 26 | 1 | 2 | -1 | 123 | 122 | -0.67 | 1.0000 | 1.0000 |
| PRM-Min | Full_vs_BCAVvote | 102 | 28 | 3 | 17 | -14 | 119 | 105 | -9.33 | 0.0026 | 0.2319 |
| PRM-Min | Margin_vs_BCAVvote | 111 | 29 | 2 | 8 | -6 | 119 | 113 | -4.00 | 0.1094 | 1.0000 |
| PRM-Min | Margin_vs_Full | 104 | 36 | 9 | 1 | +8 | 105 | 113 | +5.33 | 0.0215 | 1.0000 |
| PRM-Min | BCAV10_vs_Margin | 113 | 33 | 4 | 0 | +4 | 113 | 117 | +2.67 | 0.1250 | 1.0000 |
| V1 | Full_vs_BCAVvote | 112 | 24 | 7 | 7 | +0 | 119 | 119 | +0.00 | 1.0000 | 1.0000 |
| V1 | Margin_vs_BCAVvote | 117 | 26 | 5 | 2 | +3 | 119 | 122 | +2.00 | 0.4531 | 1.0000 |
| V1 | Margin_vs_Full | 117 | 26 | 5 | 2 | +3 | 119 | 122 | +2.00 | 0.4531 | 1.0000 |
| V1 | BCAV10_vs_Margin | 120 | 27 | 1 | 2 | -1 | 122 | 121 | -0.67 | 1.0000 | 1.0000 |
| V2 | Full_vs_BCAVvote | 110 | 20 | 11 | 9 | +2 | 119 | 121 | +1.33 | 0.8238 | 1.0000 |
| V2 | Margin_vs_BCAVvote | 114 | 24 | 7 | 5 | +2 | 119 | 121 | +1.33 | 0.7744 | 1.0000 |
| V2 | Margin_vs_Full | 117 | 25 | 4 | 4 | +0 | 121 | 121 | +0.00 | 1.0000 | 1.0000 |
| V2 | BCAV10_vs_Margin | 119 | 27 | 2 | 2 | +0 | 121 | 121 | +0.00 | 1.0000 | 1.0000 |

### repeat pooled 配对结果

| 验证器 | 比较 | 都对 | 都错 | Repair | Regression | 净 | 基线 | 新方法 | Δpp | McNemar p | Holm p |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ORM 0.6B | Full_vs_BCAVvote | 32 | 13 | 1 | 4 | -3 | 36 | 33 | -6.00 | 0.3750 | 1.0000 |
| ORM 0.6B | Margin_vs_BCAVvote | 36 | 14 | 0 | 0 | +0 | 36 | 36 | +0.00 | 1.0000 | 1.0000 |
| ORM 0.6B | Margin_vs_Full | 32 | 13 | 4 | 1 | +3 | 33 | 36 | +6.00 | 0.3750 | 1.0000 |
| ORM 0.6B | BCAV10_vs_Margin | 36 | 14 | 0 | 0 | +0 | 36 | 36 | +0.00 | 1.0000 | 1.0000 |
| ORM 1.7B | Full_vs_BCAVvote | 33 | 12 | 2 | 3 | -1 | 36 | 35 | -2.00 | 1.0000 | 1.0000 |
| ORM 1.7B | Margin_vs_BCAVvote | 36 | 13 | 1 | 0 | +1 | 36 | 37 | +2.00 | 1.0000 | 1.0000 |
| ORM 1.7B | Margin_vs_Full | 34 | 12 | 3 | 1 | +2 | 35 | 37 | +4.00 | 0.6250 | 1.0000 |
| ORM 1.7B | BCAV10_vs_Margin | 37 | 13 | 0 | 0 | +0 | 37 | 37 | +0.00 | 1.0000 | 1.0000 |
| PRM-Min | Full_vs_BCAVvote | 27 | 13 | 1 | 9 | -8 | 36 | 28 | -16.00 | 0.0215 | 1.0000 |
| PRM-Min | Margin_vs_BCAVvote | 35 | 14 | 0 | 1 | -1 | 36 | 35 | -2.00 | 1.0000 | 1.0000 |
| PRM-Min | Margin_vs_Full | 27 | 14 | 8 | 1 | +7 | 28 | 35 | +14.00 | 0.0391 | 1.0000 |
| PRM-Min | BCAV10_vs_Margin | 35 | 15 | 0 | 0 | +0 | 35 | 35 | +0.00 | 1.0000 | 1.0000 |
| V1 | Full_vs_BCAVvote | 32 | 12 | 2 | 4 | -2 | 36 | 34 | -4.00 | 0.6875 | 1.0000 |
| V1 | Margin_vs_BCAVvote | 36 | 13 | 1 | 0 | +1 | 36 | 37 | +2.00 | 1.0000 | 1.0000 |
| V1 | Margin_vs_Full | 33 | 12 | 4 | 1 | +3 | 34 | 37 | +6.00 | 0.3750 | 1.0000 |
| V1 | BCAV10_vs_Margin | 37 | 13 | 0 | 0 | +0 | 37 | 37 | +0.00 | 1.0000 | 1.0000 |
| V2 | Full_vs_BCAVvote | 34 | 10 | 4 | 2 | +2 | 36 | 38 | +4.00 | 0.6875 | 1.0000 |
| V2 | Margin_vs_BCAVvote | 36 | 12 | 2 | 0 | +2 | 36 | 38 | +4.00 | 0.5000 | 1.0000 |
| V2 | Margin_vs_Full | 36 | 10 | 2 | 2 | +0 | 38 | 38 | +0.00 | 1.0000 | 1.0000 |
| V2 | BCAV10_vs_Margin | 38 | 12 | 0 | 0 | +0 | 38 | 38 | +0.00 | 1.0000 | 1.0000 |

### dev pooled 配对结果

| 验证器 | 比较 | 都对 | 都错 | Repair | Regression | 净 | 基线 | 新方法 | Δpp | McNemar p | Holm p |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ORM 0.6B | Full_vs_BCAVvote | 46 | 22 | 5 | 7 | -2 | 53 | 51 | -2.50 | 0.7744 | 1.0000 |
| ORM 0.6B | Margin_vs_BCAVvote | 49 | 25 | 2 | 4 | -2 | 53 | 51 | -2.50 | 0.6875 | 1.0000 |
| ORM 0.6B | Margin_vs_Full | 48 | 26 | 3 | 3 | +0 | 51 | 51 | +0.00 | 1.0000 | 1.0000 |
| ORM 0.6B | BCAV10_vs_Margin | 50 | 27 | 2 | 1 | +1 | 51 | 52 | +1.25 | 1.0000 | 1.0000 |
| ORM 1.7B | Full_vs_BCAVvote | 48 | 23 | 4 | 5 | -1 | 53 | 52 | -1.25 | 1.0000 | 1.0000 |
| ORM 1.7B | Margin_vs_BCAVvote | 51 | 25 | 2 | 2 | +0 | 53 | 53 | +0.00 | 1.0000 | 1.0000 |
| ORM 1.7B | Margin_vs_Full | 50 | 25 | 3 | 2 | +1 | 52 | 53 | +1.25 | 1.0000 | 1.0000 |
| ORM 1.7B | BCAV10_vs_Margin | 52 | 26 | 1 | 1 | +0 | 53 | 53 | +0.00 | 1.0000 | 1.0000 |
| PRM-Min | Full_vs_BCAVvote | 43 | 26 | 1 | 10 | -9 | 53 | 44 | -11.25 | 0.0117 | 1.0000 |
| PRM-Min | Margin_vs_BCAVvote | 48 | 27 | 0 | 5 | -5 | 53 | 48 | -6.25 | 0.0625 | 1.0000 |
| PRM-Min | Margin_vs_Full | 43 | 31 | 5 | 1 | +4 | 44 | 48 | +5.00 | 0.2188 | 1.0000 |
| PRM-Min | BCAV10_vs_Margin | 48 | 29 | 3 | 0 | +3 | 48 | 51 | +3.75 | 0.2500 | 1.0000 |
| V1 | Full_vs_BCAVvote | 48 | 17 | 10 | 5 | +5 | 53 | 58 | +6.25 | 0.3018 | 1.0000 |
| V1 | Margin_vs_BCAVvote | 49 | 20 | 7 | 4 | +3 | 53 | 56 | +3.75 | 0.5488 | 1.0000 |
| V1 | Margin_vs_Full | 55 | 21 | 1 | 3 | -2 | 58 | 56 | -2.50 | 0.6250 | 1.0000 |
| V1 | BCAV10_vs_Margin | 54 | 22 | 2 | 2 | +0 | 56 | 56 | +0.00 | 1.0000 | 1.0000 |
| V2 | Full_vs_BCAVvote | 51 | 20 | 7 | 2 | +5 | 53 | 58 | +6.25 | 0.1797 | 1.0000 |
| V2 | Margin_vs_BCAVvote | 52 | 23 | 4 | 1 | +3 | 53 | 56 | +3.75 | 0.3750 | 1.0000 |
| V2 | Margin_vs_Full | 55 | 21 | 1 | 3 | -2 | 58 | 56 | -2.50 | 0.6250 | 1.0000 |
| V2 | BCAV10_vs_Margin | 56 | 23 | 1 | 0 | +1 | 56 | 57 | +1.25 | 1.0000 | 1.0000 |

### Main 分 benchmark 关键比较（Full vs vote；Margin vs Full）

| benchmark | 验证器 | 比较 | 都对 | 都错 | Repair | Regression | 净 | Δpp | McNemar p | Holm p |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| aime | ORM 0.6B | Full_vs_BCAVvote | 86 | 4 | 6 | 4 | +2 | +2.00 | 0.7539 | 1.0000 |
| aime | ORM 0.6B | Margin_vs_Full | 90 | 5 | 3 | 2 | +1 | +1.00 | 1.0000 | 1.0000 |
| aime | ORM 1.7B | Full_vs_BCAVvote | 87 | 5 | 5 | 3 | +2 | +2.00 | 0.7266 | 1.0000 |
| aime | ORM 1.7B | Margin_vs_Full | 90 | 6 | 2 | 2 | +0 | +0.00 | 1.0000 | 1.0000 |
| aime | PRM-Min | Full_vs_BCAVvote | 80 | 9 | 1 | 10 | -9 | -9.00 | 0.0117 | 1.0000 |
| aime | PRM-Min | Margin_vs_Full | 81 | 12 | 7 | 0 | +7 | +7.00 | 0.0156 | 1.0000 |
| aime | V1 | Full_vs_BCAVvote | 88 | 6 | 4 | 2 | +2 | +2.00 | 0.6875 | 1.0000 |
| aime | V1 | Margin_vs_Full | 90 | 7 | 1 | 2 | -1 | -1.00 | 1.0000 | 1.0000 |
| aime | V2 | Full_vs_BCAVvote | 86 | 4 | 6 | 4 | +2 | +2.00 | 0.7539 | 1.0000 |
| aime | V2 | Margin_vs_Full | 90 | 7 | 1 | 2 | -1 | -1.00 | 1.0000 | 1.0000 |
| olymmath-hard | ORM 0.6B | Full_vs_BCAVvote | 24 | 16 | 5 | 5 | +0 | +0.00 | 1.0000 | 1.0000 |
| olymmath-hard | ORM 0.6B | Margin_vs_Full | 28 | 17 | 4 | 1 | +3 | +6.00 | 0.3750 | 1.0000 |
| olymmath-hard | ORM 1.7B | Full_vs_BCAVvote | 21 | 17 | 4 | 8 | -4 | -8.00 | 0.3877 | 1.0000 |
| olymmath-hard | ORM 1.7B | Margin_vs_Full | 24 | 18 | 7 | 1 | +6 | +12.00 | 0.0703 | 1.0000 |
| olymmath-hard | PRM-Min | Full_vs_BCAVvote | 22 | 19 | 2 | 7 | -5 | -10.00 | 0.1797 | 1.0000 |
| olymmath-hard | PRM-Min | Margin_vs_Full | 23 | 24 | 2 | 1 | +1 | +2.00 | 1.0000 | 1.0000 |
| olymmath-hard | V1 | Full_vs_BCAVvote | 24 | 18 | 3 | 5 | -2 | -4.00 | 0.7266 | 1.0000 |
| olymmath-hard | V1 | Margin_vs_Full | 27 | 19 | 4 | 0 | +4 | +8.00 | 0.1250 | 1.0000 |
| olymmath-hard | V2 | Full_vs_BCAVvote | 24 | 16 | 5 | 5 | +0 | +0.00 | 1.0000 | 1.0000 |
| olymmath-hard | V2 | Margin_vs_Full | 27 | 18 | 3 | 2 | +1 | +2.00 | 1.0000 | 1.0000 |

### 结构桶拆分（pooled；vote 正确 / Full 正确 / Repair / Regression / Oracle）

**main**

| 桶 | 验证器 | n | vote | Full | Repair | Regression | 净 | Oracle |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| unanimous | ORM 0.6B | 49 | 46 | 46 | 0 | 0 | +0 | 46 |
| unanimous | ORM 1.7B | 49 | 46 | 46 | 0 | 0 | +0 | 46 |
| unanimous | PRM-Min | 49 | 46 | 46 | 0 | 0 | +0 | 46 |
| unanimous | V1 | 49 | 46 | 46 | 0 | 0 | +0 | 46 |
| unanimous | V2 | 49 | 46 | 46 | 0 | 0 | +0 | 46 |
| clear | ORM 0.6B | 72 | 62 | 58 | 3 | 7 | -4 | 69 |
| clear | ORM 1.7B | 72 | 62 | 56 | 3 | 9 | -6 | 69 |
| clear | PRM-Min | 72 | 62 | 54 | 1 | 9 | -8 | 69 |
| clear | V1 | 72 | 62 | 59 | 2 | 5 | -3 | 69 |
| clear | V2 | 72 | 62 | 62 | 4 | 4 | +0 | 69 |
| near | ORM 0.6B | 20 | 6 | 12 | 7 | 1 | +6 | 14 |
| near | ORM 1.7B | 20 | 6 | 11 | 5 | 0 | +5 | 14 |
| near | PRM-Min | 20 | 6 | 2 | 0 | 4 | -4 | 14 |
| near | V1 | 20 | 6 | 10 | 4 | 0 | +4 | 14 |
| near | V2 | 20 | 6 | 10 | 5 | 1 | +4 | 14 |
| tie | ORM 0.6B | 9 | 5 | 5 | 1 | 1 | +0 | 7 |
| tie | ORM 1.7B | 9 | 5 | 4 | 1 | 2 | -1 | 7 |
| tie | PRM-Min | 9 | 5 | 3 | 2 | 4 | -2 | 7 |
| tie | V1 | 9 | 5 | 4 | 1 | 2 | -1 | 7 |
| tie | V2 | 9 | 5 | 3 | 2 | 4 | -2 | 7 |

**repeat**

| 桶 | 验证器 | n | vote | Full | Repair | Regression | 净 | Oracle |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| unanimous | ORM 0.6B | 12 | 11 | 11 | 0 | 0 | +0 | 11 |
| unanimous | ORM 1.7B | 12 | 11 | 11 | 0 | 0 | +0 | 11 |
| unanimous | PRM-Min | 12 | 11 | 11 | 0 | 0 | +0 | 11 |
| unanimous | V1 | 12 | 11 | 11 | 0 | 0 | +0 | 11 |
| unanimous | V2 | 12 | 11 | 11 | 0 | 0 | +0 | 11 |
| clear | ORM 0.6B | 31 | 24 | 21 | 1 | 4 | -3 | 28 |
| clear | ORM 1.7B | 31 | 24 | 22 | 1 | 3 | -2 | 28 |
| clear | PRM-Min | 31 | 24 | 17 | 1 | 8 | -7 | 28 |
| clear | V1 | 31 | 24 | 21 | 1 | 4 | -3 | 28 |
| clear | V2 | 31 | 24 | 24 | 2 | 2 | +0 | 28 |
| near | ORM 0.6B | 4 | 1 | 1 | 0 | 0 | +0 | 2 |
| near | ORM 1.7B | 4 | 1 | 2 | 1 | 0 | +1 | 2 |
| near | PRM-Min | 4 | 1 | 0 | 0 | 1 | -1 | 2 |
| near | V1 | 4 | 1 | 1 | 0 | 0 | +0 | 2 |
| near | V2 | 4 | 1 | 2 | 1 | 0 | +1 | 2 |
| tie | ORM 0.6B | 3 | 0 | 0 | 0 | 0 | +0 | 2 |
| tie | ORM 1.7B | 3 | 0 | 0 | 0 | 0 | +0 | 2 |
| tie | PRM-Min | 3 | 0 | 0 | 0 | 0 | +0 | 2 |
| tie | V1 | 3 | 0 | 1 | 1 | 0 | +1 | 2 |
| tie | V2 | 3 | 0 | 1 | 1 | 0 | +1 | 2 |

**dev**

| 桶 | 验证器 | n | vote | Full | Repair | Regression | 净 | Oracle |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| unanimous | ORM 0.6B | 20 | 19 | 19 | 0 | 0 | +0 | 19 |
| unanimous | ORM 1.7B | 20 | 19 | 19 | 0 | 0 | +0 | 19 |
| unanimous | PRM-Min | 20 | 19 | 19 | 0 | 0 | +0 | 19 |
| unanimous | V1 | 20 | 19 | 19 | 0 | 0 | +0 | 19 |
| unanimous | V2 | 20 | 19 | 19 | 0 | 0 | +0 | 19 |
| clear | ORM 0.6B | 43 | 27 | 27 | 3 | 3 | +0 | 32 |
| clear | ORM 1.7B | 43 | 27 | 26 | 2 | 3 | -1 | 32 |
| clear | PRM-Min | 43 | 27 | 23 | 1 | 5 | -4 | 32 |
| clear | V1 | 43 | 27 | 29 | 3 | 1 | +2 | 32 |
| clear | V2 | 43 | 27 | 29 | 3 | 1 | +2 | 32 |
| near | ORM 0.6B | 11 | 5 | 4 | 1 | 2 | -1 | 10 |
| near | ORM 1.7B | 11 | 5 | 5 | 1 | 1 | +0 | 10 |
| near | PRM-Min | 11 | 5 | 2 | 0 | 3 | -3 | 10 |
| near | V1 | 11 | 5 | 7 | 4 | 2 | +2 | 10 |
| near | V2 | 11 | 5 | 8 | 4 | 1 | +3 | 10 |
| tie | ORM 0.6B | 6 | 2 | 1 | 1 | 2 | -1 | 6 |
| tie | ORM 1.7B | 6 | 2 | 2 | 1 | 1 | +0 | 6 |
| tie | PRM-Min | 6 | 2 | 0 | 0 | 2 | -2 | 6 |
| tie | V1 | 6 | 2 | 3 | 3 | 2 | +1 | 6 |
| tie | V2 | 6 | 2 | 2 | 0 | 0 | +0 | 6 |

**要点**：unanimous 桶 0 变化（验证器与投票选择同一答案）；clear 桶在 held-out 上普遍负收益（Main：ORM 0.6B −4、ORM 1.7B −6、PRM −8、V1 −3、V2 0；Repeat 同类）；near 桶多数验证器正收益（Main：ORM 0.6B +6、ORM 1.7B +5、V1 +4、V2 +4，PRM −4）；tie 桶混合偏负。不同验证器规律不同：PRM 在 near/tie 都差；V2 在 clear 中性、near 正；ORM 0.6B 在 near 收益最大。

## 6. 4.5 Margin-only 与 Full 的数学一致性

定义核实 `[已验证]`：触发组 = Margin-only 会验证的 `tie`/`near` 题（与冻结 `ALLOWED_BUCKETS` 一致）；未触发组 = `unanimous`/`clear`。恒等式 `C_Margin − C_Full = Regression(未触发, 基线 vote, 新 Full) − Repair(未触发, 同上)` 在 **45/45 单元格 PASS**（3 cohort × 3 scope × 5 验证器），逐题选择身份违规 0（触发题 Margin 与 Full 选同一答案；未触发题 Margin 选 vote）。

| Cohort | 验证器 | C_Margin | C_Full | LHS | N_reg | N_rep | RHS | diff | PASS | 触发题 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| dev | ORM 0.6B | 51 | 51 | 0 | 3 | 3 | 0 | 0 | PASS | 17 |
| dev | ORM 1.7B | 53 | 52 | 1 | 3 | 2 | 1 | 0 | PASS | 17 |
| dev | PRM-Min | 48 | 44 | 4 | 5 | 1 | 4 | 0 | PASS | 17 |
| dev | V1 | 56 | 58 | -2 | 1 | 3 | -2 | 0 | PASS | 17 |
| dev | V2 | 56 | 58 | -2 | 1 | 3 | -2 | 0 | PASS | 17 |
| main | ORM 0.6B | 125 | 121 | 4 | 7 | 3 | 4 | 0 | PASS | 29 |
| main | ORM 1.7B | 123 | 117 | 6 | 9 | 3 | 6 | 0 | PASS | 29 |
| main | PRM-Min | 113 | 105 | 8 | 9 | 1 | 8 | 0 | PASS | 29 |
| main | V1 | 122 | 119 | 3 | 5 | 2 | 3 | 0 | PASS | 29 |
| main | V2 | 121 | 121 | 0 | 4 | 4 | 0 | 0 | PASS | 29 |
| repeat | ORM 0.6B | 36 | 33 | 3 | 4 | 1 | 3 | 0 | PASS | 7 |
| repeat | ORM 1.7B | 37 | 35 | 2 | 3 | 1 | 2 | 0 | PASS | 7 |
| repeat | PRM-Min | 35 | 28 | 7 | 8 | 1 | 7 | 0 | PASS | 7 |
| repeat | V1 | 37 | 34 | 3 | 4 | 1 | 3 | 0 | PASS | 7 |
| repeat | V2 | 38 | 38 | 0 | 2 | 2 | 0 | 0 | PASS | 7 |

触发组规则差异核查 `[已验证]`：
- 无分回退：所有 cohort × benchmark × 验证器在触发题上 fallback_to_vote = 0。
- 候选级 vs 答案组级决胜：V1/V2 按冻结候选级规则（最大 `raw_score`，平票最早索引）；V3/V4 按冻结答案组级规则（组内可用候选最大分，平局取最早索引）。在 Main pooled 29 道触发题中，V1 18 题、V2 10 题的选中候选不等于其所在组的最早候选（候选级规则使然）；V3/V4 13 题不等于组内最早候选（组内最优成员使然）。这些是规则定义差异，不是恒等式或实现不一致。
- 未发现任何 Margin/Full 恒等式不一致，因此无 question_id/verifier/benchmark 级异常需追踪。

## 7. 4.6 Dev 与 Held-out 表现差异

### 7.1 历史记录核对（全部一致）

| 指标 | 历史记录 | 本次重算 | 一致 |
|---|---:|---:|---|
| Dev 80 题 BCAV vote | 53/80 | 53/80 | 是 |
| Dev Full V1 / V2 | 58 / 58 | 58 / 58 | 是 |
| Dev 旧 G-only V1/V2 @30% | 56 / 56 | 56 / 56 | 是 |
| Dev Full ORM 0.6B | 51/80 | 51/80 | 是 |
| Dev 旧 G-only ORM 0.6B @30/50% | 51 | 51 | 是 |
| Dev M2 D=4 adjusted | 61/80 | 61/80 | 是（逐题 depth-outcomes 80 行存在；来自冻结 m2-80.json） |
| Main 150 题 BCAV vote | 119/150 | 119/150 | 是 |
| Main Full V1 / V2 / ORM 0.6B | 119 / 121 / 121 | 119 / 121 / 121 | 是 |
| Main Margin V1 / V2 / ORM 0.6B | 122 / 121 / 125 | 122 / 121 / 125 | 是 |
| Main M2 D=4 | 最终论文 119/150 | 未独立复核 | `[缺材料]` 本次无 held-out M2 逐题材料；不写成 Main/Repeat 全部缺失 |

最终论文核对 `[已验证]`：`NLP_Final_Project___Group_174___Test_Time_Scaling.pdf` 的 Table 1（Main/Repeat × AIME/OlymMATH 的 M1、V1、V2-Min、ORM 0.6B/1.7B、PRM-Min、Oracle）28 格逐格一致；Table 8（Full + 5/10/30/50%）100 格一致；Table 9（实际验证率）16 格一致。关键叙述一致：Abstract/§5.1 的 BCAV@10% V2 121/150（AIME 91/100、Oly 30/50）与 Full V2 121/150（92/100、29/50）、127 vs 1,431 调用（91.1% 降幅）、Main AIME 11/100 eligible 饱和；D.2 的 BCAV vote 90/29/24/12 vs M1 90/30/24/12；D.1 的 V1/V2 可用率 1,625/1,912=85.0%、1,902/1,912=99.5%；D.3 的模拟本地调用降幅 64–96%（由 Table 9 实际验证率推得）。**未复核**：Table 7 成本/延时、138/320/48 族显著性结论（B.5/C.4/D.4）、D.3 的成本/GPU 时间百分比、§5.2 last-step aggregation、D.1 的成本/截断计数等；因此不能写“所有论文数字都验证”。

### 7.2 三个集合的关键指标（pooled）

| Cohort | 验证器 | M1 | BCAV vote | Full | Margin-only | BCAV@10% | Oracle |
|---|---|---:|---:|---:|---:|---:|---:|
| dev | ORM 0.6B | 53/80 | 53/80 | 51/80 | 51/80 | 52/80 | 67/80 |
| dev | ORM 1.7B | 53/80 | 53/80 | 52/80 | 53/80 | 53/80 | 67/80 |
| dev | PRM-Min | 53/80 | 53/80 | 44/80 | 48/80 | 51/80 | 67/80 |
| dev | V1 | 53/80 | 53/80 | 58/80 | 56/80 | 56/80 | 67/80 |
| dev | V2 | 53/80 | 53/80 | 58/80 | 56/80 | 57/80 | 67/80 |
| main | ORM 0.6B | 120/150 | 119/150 | 121/150 | 125/150 | 123/150 | 136/150 |
| main | ORM 1.7B | 120/150 | 119/150 | 117/150 | 123/150 | 122/150 | 136/150 |
| main | PRM-Min | 120/150 | 119/150 | 105/150 | 113/150 | 117/150 | 136/150 |
| main | V1 | 120/150 | 119/150 | 119/150 | 122/150 | 121/150 | 136/150 |
| main | V2 | 120/150 | 119/150 | 121/150 | 121/150 | 121/150 | 136/150 |
| repeat | ORM 0.6B | 36/50 | 36/50 | 33/50 | 36/50 | 36/50 | 43/50 |
| repeat | ORM 1.7B | 36/50 | 36/50 | 35/50 | 37/50 | 37/50 | 43/50 |
| repeat | PRM-Min | 36/50 | 36/50 | 28/50 | 35/50 | 35/50 | 43/50 |
| repeat | V1 | 36/50 | 36/50 | 34/50 | 37/50 | 37/50 | 43/50 |
| repeat | V2 | 36/50 | 36/50 | 38/50 | 38/50 | 38/50 | 43/50 |

### 7.3 分 benchmark（Dev vs Main vs Repeat；Full / Margin / Vote）

| Cohort | benchmark | 验证器 | vote | Full | ΔFull | Margin | ΔMargin | Oracle |
|---|---|---|---:|---:|---:|---:|---:|---:|
| dev | aime | ORM 0.6B | 45/50 | 42/50 | -3 | 44/50 | -1 | 49/50 |
| dev | aime | ORM 1.7B | 45/50 | 44/50 | -1 | 46/50 | +1 | 49/50 |
| dev | aime | PRM-Min | 45/50 | 39/50 | -6 | 43/50 | -2 | 49/50 |
| dev | aime | V1 | 45/50 | 45/50 | +0 | 46/50 | +1 | 49/50 |
| dev | aime | V2 | 45/50 | 45/50 | +0 | 46/50 | +1 | 49/50 |
| dev | olymmath | ORM 0.6B | 8/30 | 9/30 | +1 | 7/30 | -1 | 18/30 |
| dev | olymmath | ORM 1.7B | 8/30 | 8/30 | +0 | 7/30 | -1 | 18/30 |
| dev | olymmath | PRM-Min | 8/30 | 5/30 | -3 | 5/30 | -3 | 18/30 |
| dev | olymmath | V1 | 8/30 | 13/30 | +5 | 10/30 | +2 | 18/30 |
| dev | olymmath | V2 | 8/30 | 13/30 | +5 | 10/30 | +2 | 18/30 |
| main | aime | ORM 0.6B | 90/100 | 92/100 | +2 | 93/100 | +3 | 96/100 |
| main | aime | ORM 1.7B | 90/100 | 92/100 | +2 | 92/100 | +2 | 96/100 |
| main | aime | PRM-Min | 90/100 | 81/100 | -9 | 88/100 | -2 | 96/100 |
| main | aime | V1 | 90/100 | 92/100 | +2 | 91/100 | +1 | 96/100 |
| main | aime | V2 | 90/100 | 92/100 | +2 | 91/100 | +1 | 96/100 |
| main | olymmath-hard | ORM 0.6B | 29/50 | 29/50 | +0 | 32/50 | +3 | 40/50 |
| main | olymmath-hard | ORM 1.7B | 29/50 | 25/50 | -4 | 31/50 | +2 | 40/50 |
| main | olymmath-hard | PRM-Min | 29/50 | 24/50 | -5 | 25/50 | -4 | 40/50 |
| main | olymmath-hard | V1 | 29/50 | 27/50 | -2 | 31/50 | +2 | 40/50 |
| main | olymmath-hard | V2 | 29/50 | 29/50 | +0 | 30/50 | +1 | 40/50 |
| repeat | aime | ORM 0.6B | 24/25 | 23/25 | -1 | 24/25 | +0 | 24/25 |
| repeat | aime | ORM 1.7B | 24/25 | 24/25 | +0 | 24/25 | +0 | 24/25 |
| repeat | aime | PRM-Min | 24/25 | 20/25 | -4 | 23/25 | -1 | 24/25 |
| repeat | aime | V1 | 24/25 | 23/25 | -1 | 24/25 | +0 | 24/25 |
| repeat | aime | V2 | 24/25 | 23/25 | -1 | 24/25 | +0 | 24/25 |
| repeat | olymmath-hard | ORM 0.6B | 12/25 | 10/25 | -2 | 12/25 | +0 | 19/25 |
| repeat | olymmath-hard | ORM 1.7B | 12/25 | 11/25 | -1 | 13/25 | +1 | 19/25 |
| repeat | olymmath-hard | PRM-Min | 12/25 | 8/25 | -4 | 12/25 | +0 | 19/25 |
| repeat | olymmath-hard | V1 | 12/25 | 11/25 | -1 | 13/25 | +1 | 19/25 |
| repeat | olymmath-hard | V2 | 12/25 | 15/25 | +3 | 14/25 | +2 | 19/25 |

### 7.4 差异来源分解（Dev → Main）

对每个方法/验证器，Δ = Σ(w_main−w_dev)·acc_dev + Σ w_main·(acc_main−acc_dev)（构成效应 + 组内效应，pp）。

| 方法 | 验证器 | Dev | Main | Δpp | 构成效应 | 组内效应 |
|---|---|---:|---:|---:|---:|---:|
| BCAV vote | V1 | 0.6625 | 0.7933 | +13.08 | +2.64 | +10.44 |
| BCAV vote | V2 | 0.6625 | 0.7933 | +13.08 | +2.64 | +10.44 |
| BCAV vote | ORM 0.6B | 0.6625 | 0.7933 | +13.08 | +2.64 | +10.44 |
| BCAV vote | PRM-Min | 0.6625 | 0.7933 | +13.08 | +2.64 | +10.44 |
| Full Verification | V1 | 0.7250 | 0.7933 | +6.83 | +1.94 | +4.89 |
| Full Verification | V2 | 0.7250 | 0.8067 | +8.17 | +1.94 | +6.22 |
| Full Verification | ORM 0.6B | 0.6375 | 0.8067 | +16.92 | +2.25 | +14.67 |
| Full Verification | PRM-Min | 0.5500 | 0.7000 | +15.00 | +2.56 | +12.44 |
| Margin-only Verification | V1 | 0.7000 | 0.8133 | +11.33 | +2.44 | +8.89 |
| Margin-only Verification | V2 | 0.7000 | 0.8067 | +10.67 | +2.44 | +8.22 |
| Margin-only Verification | ORM 0.6B | 0.6375 | 0.8333 | +19.58 | +2.69 | +16.89 |
| Margin-only Verification | PRM-Min | 0.6000 | 0.7533 | +15.33 | +2.89 | +12.44 |
| BCAV @10% | V1 | 0.7000 | 0.8067 | +10.67 | +2.67 | +8.00 |
| BCAV @10% | V2 | 0.7125 | 0.8067 | +9.42 | +2.53 | +6.89 |
| BCAV @10% | ORM 0.6B | 0.6500 | 0.8200 | +17.00 | +2.78 | +14.22 |
| BCAV @10% | PRM-Min | 0.6375 | 0.7800 | +14.25 | +2.69 | +11.56 |

按结构桶分解（benchmark 内/桶内）：

| 方法 | 验证器 | Δpp | 桶构成效应 | 桶内效应 |
|---|---|---:|---:|---:|
| BCAV vote | V1 | +13.08 | +2.98 | +10.10 |
| BCAV vote | V2 | +13.08 | +2.98 | +10.10 |
| BCAV vote | ORM 0.6B | +13.08 | +2.98 | +10.10 |
| BCAV vote | PRM-Min | +13.08 | +2.98 | +10.10 |
| Full Verification | V1 | +6.83 | +2.39 | +4.44 |
| Full Verification | V2 | +8.17 | +2.60 | +5.56 |
| Full Verification | ORM 0.6B | +16.92 | +3.27 | +13.65 |
| Full Verification | PRM-Min | +15.00 | +4.13 | +10.87 |
| Margin-only Verification | V1 | +11.33 | +2.66 | +8.68 |
| Margin-only Verification | V2 | +10.67 | +2.87 | +7.80 |
| Margin-only Verification | ORM 0.6B | +19.58 | +3.27 | +16.31 |
| Margin-only Verification | PRM-Min | +15.33 | +3.60 | +11.74 |

**解读（描述性，不作因果归因）**：Main 的投票基线比 Dev 高 13.08pp，主要来自 OlymMATH 投票8/30→29/50；同时 Oracle 也更高（67/80→136/150），说明 Main 池整体更容易/候选质量更高，但投票提升幅度大于验证器提升幅度，导致 V1/V2 相对增益缩小。桶构成变化（unanimous 占比 25%→32.7%）只解释约 +2–3pp 的准确率差，不是反转主因。覆盖率与排序在三个集合相近；未发现实现或判分错误。有限样本波动不可忽略：Main 与 Repeat 的 25 道 OlymMATH 题是同一批题的重跑；matched 25 上 Main BCAV vote 16/25 (64.0%) vs Repeat 12/25 (48.0%)（discordant 4/0，精确 McNemar p=0.125），M1 17/25 (68.0%) vs 12/25 (48.0%)（5/0，p=0.0625）；AIME matched 25 为 23/25 (92.0%) vs 24/25 (96.0%)（0/1，p=1.0）。差异未达显著，但 n=25 样本很小；Dev 的 OlymMATH 只有 30 题。

### 7.5 覆盖率与可用性

| Cohort | 验证器 | parsed slots | usable slots | 可用率 | 有可用选择的题 |
|---|---|---:|---:|---:|---:|
| dev | ORM 0.6B | 772 | 766 | 95.8% | 80/80 |
| dev | ORM 1.7B | 772 | 766 | 95.8% | 80/80 |
| dev | PRM-Min | 772 | 739 | 92.4% | 80/80 |
| dev | V1 | 772 | 651 | 84.3% | 80/80 |
| dev | V2 | 772 | 771 | 99.9% | 80/80 |
| main | ORM 0.6B | 1431 | 1416 | 94.4% | 150/150 |
| main | ORM 1.7B | 1431 | 1416 | 94.4% | 150/150 |
| main | PRM-Min | 1431 | 1343 | 89.5% | 150/150 |
| main | V1 | 1431 | 1231 | 86.0% | 150/150 |
| main | V2 | 1431 | 1422 | 99.4% | 150/150 |
| repeat | ORM 0.6B | 481 | 476 | 95.2% | 50/50 |
| repeat | ORM 1.7B | 481 | 476 | 95.2% | 50/50 |
| repeat | PRM-Min | 481 | 448 | 89.6% | 50/50 |
| repeat | V1 | 481 | 394 | 81.9% | 50/50 |
| repeat | V2 | 481 | 480 | 99.8% | 50/50 |

### 7.6 M2 D=4

- Dev：逐题 `depth-outcomes.jsonl`（80 题 D=4）存在；冻结 `m2-80.json` 的 fallback-adjusted D=4 = 61/80，与历史记录一致。`[已验证]`
- Main：最终论文报告 M2 D=4 = 119/150；本次仓库中无 held-out M2 逐题材料，**未独立复核**（不写成 Main/Repeat 全部缺失）。`[缺材料]`（对本次独立复核而言）
- Repeat：本次无逐题材料；最终论文 Figure 5/Table 7 报告了 M2 D=4 的 repeat-minus-main 与成本/延时，本轮未复核。`[缺材料]`

## 8. 论文影响与建议

详见 `paper_impact.md`。核心结论：

- **数字**：最终论文 Table 1/8/9 与关键叙述（Abstract/§5.1 的 121/150、127 vs 1,431、11/100 eligible；D.2 vote vs M1；D.1 可用率；D.3 模拟调用降幅）与本次重算一致，无需改数字。**未复核**：Table 7 成本/延时、138/320/48 族显著性结论（B.5/C.4/D.4）、D.3 成本/GPU 时间百分比、§5.2 last-step aggregation；不能写“所有论文数字都验证”。
- **方法/统计描述**：最终论文 B.4 已写明 invalid singleton（本次核实 0 次无效组获胜/0 次最终输出无效），B.5 已声明 138 + 4×80 族（D.4 另有 48 个 gated-vs-ungated 比较），无需重复建议。可补充精度：D.2 的 90/29/24/12 vs 90/30/24/12 中，选中答案/正确性只在 Main OlymMATH `19-EN` 差 1 题（30/50 vs 29/50），但 parsed-value 划分在 Main OlymMATH 有 4 题不同（4/19/51/62-EN，其中 3 题不改选中答案）、Repeat 1 题（7-EN）；AIME 无差异。
- **统计结论**：held-out 四 panel 上的 `Margin vs vote`/`Margin vs Full` 等价于 BCAV@50% vs vote/Full，属于原 320/48 族，用论文原 Holm 结论（均不显著）；`Full vs vote`、`BCAV@10 vs Margin` 及 dev/pooled 的 Margin 行（共 140 个探索性检验）用本轮探索性 Holm，校正后无显著结果。PRM 的原始 p 值（Main pooled Full vs vote p=.0026、Margin vs Full p=.0215 等）仅作探索性描述。
- **局限性**：建议补充 (i) Dev in-sample + OlymMATH 小样本；Main↔Repeat matched 25 上 OlymMATH BCAV vote 16/25 (64.0%) vs 12/25 (48.0%)（4/0，p=0.125）、M1 17/25 (68.0%) vs 12/25 (48.0%)（5/0，p=0.0625），不能用 Main 全 50 题与 Repeat 25 题直接比；(ii) 评分 CSV 缺 `grading_version`/`grader_commit`；(iii) Main M2 D=4 119/150 见最终论文，但本次无逐题材料、未独立复核；(iv) 等价分组敏感性（19-EN 等）；(v) 探索性检验 Holm 后不显著；未复核项见 §9。

## 9. 局限、缺失与未验证项

- `[缺材料]` 评分 CSV 无 `grading_version`/`grader_commit`；无法追溯评分版本/提交，只能记录“未注明”。
- `[缺材料]` 最终论文给出 Main M2 D=4 = 119/150，但本次无 held-out M2 逐题材料，未独立复核；Dev M2 D=4 有逐题评估（61/80）已复核；Repeat M2 的论文结果（Figure 5/Table 7）本轮未复核。
- `[未复核]` 最终论文 Table 7 成本/延时、B.5/C.4/D.4 的 138/320/48 族显著性结论、D.3 的成本/GPU 时间百分比、§5.2 last-step aggregation、C.3 的 M1 N=12 等；本轮只核对了 Table 1/8/9 及与准确率/可用率/模拟调用降幅直接相关的叙述。因此不能写“所有论文数字都验证”。
- `[代码推断]` 反事实 B 预测来自上一轮审计脚本；反事实 gate（M1 分组）为本轮诊断计算，不是冻结口径。
- `[已验证]` 本报告表格中的重算数字均来自本轮实跑（脚本见 §10）；最终论文未复核项见上。

## 10. 交付物、复现命令与验证状态

scratch 目录：`C:/Users/24173/Documents/deepseek-harness/default-workspace/_scratch/a6-final-audit-20261224/`

| 文件 | 内容 |
|---|---|
| `report.md` | 本中文审计报告 |
| `english_summary.md` | 论文用英文结果摘要 |
| `paper_impact.md` | 论文数字/方法/统计/局限性影响 |
| `per_question.csv` | 逐 cohort × benchmark × question × verifier 选择/正确性/触发（1400 行） |
| `paired_comparisons.csv` | 全部配对统计（180 行：3 cohort × 3 scope × 5 验证器 × 4 比较） |
| `gate_ablation.csv` | A–E + BCAV@50% 消融（正确数、verified、调用） |
| `bucket_breakdown.csv` | 结构桶拆分（unanimous/clear/near/tie） |
| `identity_margin_full.csv` | Margin vs Full 恒等式（45 行，全部 PASS） |
| `m1_vs_bcav_vote.csv` | 4.1 逐题 M1 vs BCAV vote 差异与反事实 |
| `ab_changes.csv` | 4.2 A/B 全部变化明细（答案变化 + 同答案换候选） |
| `dev_vs_heldout.csv` | Dev/Main/Repeat × scope × verifier × method 准确率 |
| `summary.json` / `extra_checks.json` | 全部结构化结果与额外校验 |
| `inputs_manifest.json` | 输入文件、版本、SHA-256、字段说明（含最终论文 PDF） |
| `compute_m1.py` / `audit_analysis.py` / `extra_checks.py` / `make_deliverables.py` | 可复现脚本 |
| `m1_groups.json` / `m1_compare_cache.json` | M1 分组与符号比较缓存 |
| `SHA256SUMS.txt` | 全部交付文件哈希 |
| `a6-bcav-final-audit-20261224.zip` | 打包（附 `.sha256`） |

复现命令（Git Bash，仓库根目录）：

```bash
cd "D:/my_world/学习/NLP/a6"
PYTHONPATH=src ./.venv/Scripts/python.exe -u "<scratch>/compute_m1.py"
PYTHONPATH=src ./.venv/Scripts/python.exe -u "<scratch>/audit_analysis.py"
PYTHONPATH=src ./.venv/Scripts/python.exe -u "<scratch>/extra_checks.py"
PYTHONPATH=src ./.venv/Scripts/python.exe -u "<scratch>/make_deliverables.py"
```

`compute_m1.py` 使用冻结的 `SymbolicEvaluation().activate()` 与 `compare_candidates`（无超时覆盖，15/30/60 s 重试策略），1007 次 worker 比较、7289 次缓存命中、0 timeout/error；总耗时 668.8 s。`audit_analysis.py` 约 1 s（纯离线）。
