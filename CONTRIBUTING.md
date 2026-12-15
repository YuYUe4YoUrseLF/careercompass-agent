# 贡献指南

欢迎贡献！最有价值的贡献是：真实的岗位信息来源、更好的题目、更好看的 IP 形象。

## 开发环境

```bash
uv sync --extra dev --extra eval && source .venv/bin/activate
pytest -q -m "not slow"
ruff check . && ruff format --check .
python -m careercompass.kb validate
```

## 修改数据

`data/` 下的 YAML 是唯一数据源。

- **职业知识卡**（`data/roles/<id>.yaml`）：可以补充 `knowledge.sources`（真实 JD 或官方公告链接）与 `thresholds`（定性描述，并注明来源）。不要写入未经核实的薪资或录取要求。
- **题目**（`data/questions/pool.yaml`）：遵守 AGENTS.md B6.3 的出题规则（两极都正面表述、不超过 40 字、一题只测一件事、不默认用户是本科生）。新增或修改题池后，运行：
  ```bash
  python scripts/datagen/tag_discriminates.py .
  python -m careercompass.kb validate
  python scripts/calibrate.py --n 10000 --seeds 1 2 3
  ```
  校准要求每个职业在可参与样本中占 1.5%–10%。
- **职业原型参数**（`trait_target` 等）：修改后必须重新校准，并在 `DECISIONS.md` 记录前后值与原因。

## 修改提示词

提示词在 `prompts/`，文件名带版本号。改动请新建版本（如 `report.v2.md`），并在评测报告中对比前后效果。

## 提交规范

使用 Conventional Commits，例如 `feat(questions): add two discriminators for pm / solution_arch`。
