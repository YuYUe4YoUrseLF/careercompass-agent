# 开放题人工标注集（B13.1「开放题解析准确率」）

该指标需要人工标注，Agent 不得自行编造标注。请按以下格式在 `labeled.jsonl` 中写入至少 60 条：

```json
{"id": "lab01", "question_id": "o1", "text": "用户的开放回答原文", "labels": {"D2": 1, "D3": -1}, "interests": ["ai"]}
```

- `labels`：标注者认为这段回答明确体现的维度方向（1 为正极、-1 为负极），没体现的维度不写。
- `interests`：明确体现的兴趣领域。

标注完成后，配置 API Key 并运行 `python evals/run_eval.py --all`，脚本会比较解析器给出的方向与人工标注是否一致（目标 ≥ 85%）。
