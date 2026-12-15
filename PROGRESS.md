# PROGRESS
能力自检：shell ✅ / 网络（pip、npm 镜像）✅ / LLM Key ❌ / 生图 ❌ / 浏览器 待确认
当前 Phase：P3 Agent 编排、LLM 层与命令行

## 已完成
- [x] P0 初始化
- [x] P1 数据层（验收智能体审查后已按报告修复：/home/claude/reviews/P1.md）

## 进行中
- [x] P2 计分引擎（验收进行中）
- [ ] P3 Agent 编排、LLM 层与命令行

## 阻塞
- （无）

## 需人工执行
- 审核 `data/questions/pool.yaml` 中 `author: agent` 的题目，以及 s1–s3、o1–o2 的 flavor
- 为 `data/roles/*.yaml` 补充 `knowledge.sources`（真实 JD 或官方公告链接）
