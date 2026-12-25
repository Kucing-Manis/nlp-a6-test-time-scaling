# 一页摘要 — A6 分组规则消融（post-hoc exploratory）

**设置**：仓库 HEAD `873dd0e` / 冻结 `484ddba`；6 版本（A/B/C1/C2/D1/D2）× 5 验证器 × 7 方法 × 3 cohorts（Dev 80 / Main 150 / Repeat 50）× 3 scopes；只读、零 API、零新推理、零 Git 提交；标签仅用于选择后判分。统计方案先写死：F_primary 945、F_mechanism 1260、F_method 1080、matched 630、2×2 交互 630；精确 McNemar + paired bootstrap 20,000/seed 20261206 + Holm。

**验收**：A 冻结 held-out 4000/4000 逐行复现（Main 3000 + Repeat 1000，0 差异）；A/B 与上一轮审计 Main/Repeat 0 差异；Dev 仅 PRM 有 25 行/9 题差异，原因是上一轮审计 dev 用 PRM mean 文件而冻结 PRM-Min 用 v4min（换 mean 后 1600/1600 复现）；D Vote 逐题对齐 Core M1（280 题 0 差异，D1=D2，Dev 与最终审计 80/80 交叉检查通过）；Margin 恒等式 270/270；BCAV@50%=Margin 90/90；unresolved/issues/ambig 全 0。

**主要结果**：
- 版本差异很小：1890 格中 D2 vs A 仅 40 格正确数变化（单格≤2 题）；C1=C2、D1=D2 观测零差异；F_primary/F_mechanism 无 raw p<0.05；F_method 48 个 raw p<0.05 但 Holm 后 0 个显著；2×2 交互全 0。
- D2 Vote = Core M1：Main pooled Vote 119→120（OlymMATH-HARD 29→30，仅 OlymMATH-19 一题），Repeat 36 不变，Dev 53 不变；论文 Table 1 的 M1 行（90/60/96/48）不变。
- 统一 M1 后 BCAV 非普遍正收益：180 格中 A 92 正/47 负/41 零，D2 81 正/53 负/46 零；Main pooled ORM0.6 +1~+5、ORM1.7 +2~+3、PRM 全负（-2~-5）、V1/V2 @5% -1、@10% 0、@30/50 +1/+2。
- Main 第一层闸门保护仍在：D2 Main pooled Margin−Full：V1 +3、V2 0、ORM0.6 +4、ORM1.7 +6、PRM +10；AIME 上 V1/V2 为 -1，OlymMATH 全正；不显著。
- Near 高/Tie 低在 Main pooled 对 V1/V2/ORM 仍成立（Near +4~+5，Tie 0~-3），PRM Near 为负；Repeat/Dev 混合；不据此升 Near-only。
- 论文 headline：V2@10% vs Full V2 由 121=121 变为 120 vs 121（不再相等）；调用 127→135，降幅 91.1%→90.6%；ORM0.6 @10%/50% 仍 123/125；Margin-only 相对 Full 仍正贡献（4/5 验证器）；BCAV Vote 现等于 M1（Main Oly 29→30），Figure 3 “BCAV vote 与 ungated V2 在 OlymMATH 一致”不再成立。

**若 D2 成标准**：Table 1 不变；Table 8 改 13 格（Main AIME 3 个 5% 格，Main Oly 10 格）；Table 9 改 3 格（Main AIME 30/50→10，Main Oly 50→32）；Figure 3 标注/曲线/实现率、Abstract/§5.1/D.2 的 121/127/91.1%/60% 等数字、§3.2.3/B.3/B.4 方法文字、B.5/D.4 显著性重算、Limitations 需更新；Figure 5 的 M1 N=12/M2/V1/V2 不变；D.1 不变；Table 7 不变。当前论文 A 结果有效，D2 不得写成论文已报告结果。

**产物**：`report.md`、`A-B-C-D-comparison.csv`、`per-question.csv`、`paired-comparisons.csv`、`bucket-breakdown.csv`、`matched-main-repeat.csv`、`paper-impact.md`、`english-summary.md`、`validation.md`、`inputs_manifest.json`、`reproduce.md`、ZIP 与 `SHA256SUMS.txt`。
