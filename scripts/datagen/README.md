# 数据生成脚本

这些脚本是 `data/` 下 YAML 的初始生成器，保留用于追溯；**`data/` 中的 YAML 才是唯一数据源**，人工修改请直接改 YAML。

- `build_roles.py`：按 AGENTS.md B3/B5 生成 22 个职业（校准后的目标值另见 DECISIONS.md，已直接写入 YAML）
- `build_questions.py`：生成核心题与题池（**运行即覆盖** `data/questions/`，且不含 `discriminates` 标注与后续人工修改；只在从头重建时使用）
- `build_ips.py`：生成 23 个 IP 设定
- `tag_discriminates.py`：按 B7.5 区分度为题池标注 `discriminates`（修改题池后重新运行）
