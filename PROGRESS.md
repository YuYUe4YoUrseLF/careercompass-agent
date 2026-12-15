# PROGRESS
能力自检：shell ✅ / 网络（pip、npm 镜像）✅ / LLM Key ❌ / 生图 ❌ / 浏览器（本机 google-chrome）✅
当前 Phase：P6 IP 资产管线 / P7 评测

## 已完成
- [x] P0 初始化
- [x] P1 数据层 —— 验收报告 /home/claude/reviews/P1.md，已全部处理
- [x] P2 计分引擎 —— 验收报告 /home/claude/reviews/P2.md（结论「不通过」的原因：旧提交上 gamedev 校准 10.05%）。已调参并重跑全量校准，结果见 `evals/reports/calibration-*.md`；变异体问题已用独立 oracle 测试覆盖
- [x] P3 LLM 层、LangGraph、命令行 —— 验收报告 /home/claude/reviews/P3.md，13 项重要问题已修复（见 DECISIONS.md）
- [x] P4 API 与 MCP —— 验收报告 /home/claude/reviews/P4.md，已修复（见 DECISIONS.md）

## 进行中
- [x] P5 Web 前端 —— Playwright E2E（390×844）通过；验收进行中

## 阻塞
- （无）

## 需人工执行
- 配置 `.env` 中的 `LLM_API_KEY` 后，运行 `careerquest play --auto-answer 1` 验证真实模型的旁白、开放题解析与报告（本环境无 Key，只用假模型验证过）
- 审核 `data/questions/pool.yaml` 中 `author: agent` 的题目，以及 s1–s3、o1–o2 的 flavor
- 为 `data/roles/*.yaml` 补充 `knowledge.sources`（真实 JD 或官方公告链接）
- 按 `assets/ip/PROMPTS.md` 生成 23 个 IP 形象
- 接入 Langfuse（可选）
