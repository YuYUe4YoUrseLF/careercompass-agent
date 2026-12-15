# 修改轮次 01：职业分布校准（问题 → 修改 → 前后对比）

**发现的问题：** P2 验收在提交 `b72bd84` 上重跑全量校准（3 × 10,000 份随机答卷），标准模式下 `gamedev` 在种子 3 占 10.05%，快速模式下 `security` 在种子 2 占 10.56%，超出 B7.8 的 1.5%–10% 要求。

**修改：** 共两处（对比 `git diff b72bd84 HEAD -- data/roles data/questions/pool.yaml`）：

1. 职业参数：`gamedev` 兴趣权重 product_web 0.5 → 0.6；`security` 性格目标 D1 0.3 → 0.4、D3 −0.6 → −0.7、D5 −0.6 → −0.7，兴趣权重 systems 0.5 → 0.7；`llm_algo` D2 由 −0.3 恢复为规格中的 −0.5（P2 验收指出的偏离）。每处都记录在 `DECISIONS.md`，并由 `tests/kb/test_spec_regression.py` 的 OVERRIDES 锁定。
2. 题池的 `discriminates` 标注按 P2 验收意见重新计算（每个必需职业对取区分度最高的 3 道题），这会改变追问选题，从而影响少量会话的结果。

**复现方法：** 修改前的数字由 `git worktree add /tmp/before b72bd84` 后在该目录运行 `python scripts/calibrate.py --n 10000 --seeds 1 2 3 --mode <mode>` 得到，原始输出见 `round-01-before-standard.md`、`round-01-before-quick.md`；修改后的数字来自 `calibration-standard.md`、`calibration-quick.md`。

## standard 模式

| 指标 | 修改前（b72bd84） | 修改后 |
| --- | --- | --- |
| 各职业占比范围（3 个种子） | 1.86%–10.05% | 1.97%–9.79% |
| 超出 1.5%–10% 的职业 | gamedev | 无 |
| 结论 | 不通过 | 通过 |

变化较大的职业（最大占比变化 ≥ 0.3 个百分点）：

- `rec_algo`：5.17%–5.54% → 5.52%–5.85%
- `data_dev`：6.63%–6.90% → 6.99%–7.24%
- `security`：9.06%–9.60% → 8.09%–8.37%
- `gamedev`：9.22%–10.05% → 9.36%–9.54%
- `civil_service`：4.51%–4.78% → 4.47%–5.15%
- `research_assistant`：8.08%–9.17% → 8.45%–9.79%
- `industry_researcher`：1.86%–2.06% → 1.97%–2.42%

## quick 模式

| 指标 | 修改前（b72bd84） | 修改后 |
| --- | --- | --- |
| 各职业占比范围（3 个种子） | 1.87%–10.56% | 1.92%–9.71% |
| 超出 1.5%–10% 的职业 | security | 无 |
| 结论 | 不通过 | 通过 |

变化较大的职业（最大占比变化 ≥ 0.3 个百分点）：

- `data_dev`：5.80%–5.95% → 5.96%–6.30%
- `security`：9.66%–10.56% → 9.34%–9.71%
- `research_assistant`：7.12%–8.29% → 7.11%–8.61%
