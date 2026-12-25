# 复现说明

## 环境

- 仓库：`D:/my_world/学习/NLP/a6`
- 解释器：`./.venv/Scripts/python.exe`（venv，含 numpy 2.5.5）；`PYTHONPATH=src`
- 仅读取冻结 artifacts；所有输出只写本 scratch 目录。

## 命令

```bash
cd "D:/my_world/学习/NLP/a6"

# 1) Dev 80 题 Core M1 重算（已运行；耗时约 314s；复用 scratch 内 m1_compare_cache.json 副本）
PYTHONPATH=src ./.venv/Scripts/python.exe -u   "C:/Users/24173/Documents/deepseek-harness/default-workspace/_scratch/a6-grouping-rule-ablation-20261224/m1_dev.py"

# 2) 六版本完整网格、验证、统计、CSV/JSON 输出（约 16s）
PYTHONPATH=src ./.venv/Scripts/python.exe -u   "C:/Users/24173/Documents/deepseek-harness/default-workspace/_scratch/a6-grouping-rule-ablation-20261224/run_ablation.py"

# 3) 附加诊断/交叉检查/后处理
PYTHONPATH=src ./.venv/Scripts/python.exe -u   "C:/Users/24173/Documents/deepseek-harness/default-workspace/_scratch/a6-grouping-rule-ablation-20261224/diag_dev_prm.py"
PYTHONPATH=src ./.venv/Scripts/python.exe -u   "C:/Users/24173/Documents/deepseek-harness/default-workspace/_scratch/a6-grouping-rule-ablation-20261224/crosscheck_dev_m1.py"
PYTHONPATH=src ./.venv/Scripts/python.exe -u   "C:/Users/24173/Documents/deepseek-harness/default-workspace/_scratch/a6-grouping-rule-ablation-20261224/postprocess.py"

# 4) 报告与清单（make_reports.py / make_manifest.py 仅读取已生成结果）
PYTHONPATH=src ./.venv/Scripts/python.exe -u   "C:/Users/24173/Documents/deepseek-harness/default-workspace/_scratch/a6-grouping-rule-ablation-20261224/make_reports.py"
PYTHONPATH=src ./.venv/Scripts/python.exe -u   "C:/Users/24173/Documents/deepseek-harness/default-workspace/_scratch/a6-grouping-rule-ablation-20261224/make_manifest.py"
```

## 脚本

- `ablation_core.py`：加载 dev/held-out，构造 A/B/C1/C2/D1/D2 版本、闸门、验证器选择与逐题记录。
- `run_ablation.py`：完整网格、复现/对齐/恒等式校验、配对统计、matched Main-vs-Repeat、bucket、变化汇总、CSV/JSON 输出。
- `m1_dev.py`：用最终审计 Core M1 逻辑重算 dev 80 题 M1 分组（使用 scratch 内缓存副本）。
- `diag_dev_prm.py`：定位 dev PRM mean vs v4min 差异并验证换源复现。
- `crosscheck_dev_m1.py`：dev M1 与最终审计 `m1_vs_bcav_vote.csv` 交叉检查。
- `postprocess.py`：从 `summary.json` 展平 `change-details.csv` 与 `verified-set-changes.csv`。
- `make_reports.py` / `make_manifest.py`：由结果生成报告与输入哈希清单。

## 配置与统计参数

- 统计方案见 `statistical-plan.md`：精确双侧 McNemar；paired bootstrap 20,000 次、seed `20261206`、percentile；F_primary 945 / F_mechanism 1260 / F_method 1080 / matched 630 / 2×2 交互 630；全部 post-hoc exploratory。
- 版本与验证器规则见 `handoff.md` 与 `report.md` §1。
- 输入文件与 SHA256 见 `inputs_manifest.json`；输出文件哈希见 `SHA256SUMS.txt`。
- **打包说明**：ZIP 包含全部报告/CSV/脚本/日志/清单；不包含 `_cells_dump.txt`（临时调试输出），也不包含中间文件 `m1_compare_cache.json` 与 `m1_groups_dev.json`（含 parsed 候选答案表示，为遵守“不打包参考答案/候选内容”未打包；两者保留在本 scratch，重跑 `m1_dev.py` 可重建）。若从 ZIP 直接重跑 `run_ablation.py`，请先将本 scratch 的 `m1_groups_dev.json` 放回同目录；`summary.json` 中的 dev 预测差异明细已改为答案哈希（`mine_sha12`/`prior_sha12`），不保存原始答案值。
