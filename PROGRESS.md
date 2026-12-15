# PROGRESS
能力自检：shell ✅ / 网络（pip、npm 镜像）✅ / LLM Key ❌ / 生图 ❌ / 浏览器（本机 google-chrome）✅
当前 Phase：全部阶段已实现，等待总验收

## 已完成
- [x] P0 初始化
- [x] P1 数据层 —— 验收报告 /home/claude/reviews/P1.md，已全部处理
- [x] P2 计分引擎 —— 验收报告 /home/claude/reviews/P2.md（结论「不通过」的原因：旧提交上 gamedev 校准 10.05%）。已调参并重跑全量校准，结果见 `evals/reports/calibration-*.md`；变异体问题已用独立 oracle 测试覆盖
- [x] P3 LLM 层、LangGraph、命令行 —— 验收报告 /home/claude/reviews/P3.md，13 项重要问题已修复（见 DECISIONS.md）
- [x] P4 API 与 MCP —— 验收报告 /home/claude/reviews/P4.md，已修复（见 DECISIONS.md）

## 进行中
- [x] P6 IP 资产管线 —— 23 个角色的生图 Prompt（assets/ip/PROMPTS.md）、处理与检查脚本；当前全部使用占位卡（本环境无法生图）
- [x] P7 评测 —— 离线指标已运行（evals/reports/2026-12-15.md）；大模型指标脚本已就绪并用假模型测试，待配置 Key 后运行
- [x] P5 Web 前端 —— Playwright E2E（390×844）通过；验收进行中

- [x] P8 发布 —— Dockerfile、docker-compose、GitHub Actions、中英文 README、CONTRIBUTING；Docker 镜像在本环境无法构建（无法访问 Docker Hub），已用相同命令在干净环境中验证 API 与 standalone Web
- [x] P9 Agent Skill —— skills/careerquest/SKILL.md + `careerquest start/answer/back/result`

## 阻塞
- （无）

## 需人工执行
- 在有 Docker 的机器上运行 `docker compose up --build` 并访问 http://localhost:3000
- 推送到 GitHub 后确认 CI 全绿；把 README 徽章中的 `<your-name>` 换成你的用户名，并设置 `PUBLIC_REPO_URL`
- 录制演示 GIF（docs/RECORDING.md）
- 配置 `.env` 中的 `LLM_API_KEY` 后，运行 `careerquest play --auto-answer 1` 验证真实模型的旁白、开放题解析与报告（本环境无 Key，只用假模型验证过）
- 审核 `data/questions/pool.yaml` 中 `author: agent` 的题目，以及 s1–s3、o1–o2 的 flavor
- 为 `data/roles/*.yaml` 补充 `knowledge.sources`（真实 JD 或官方公告链接）
- 按 `assets/ip/PROMPTS.md` 生成 23 个 IP 形象
- 接入 Langfuse（可选）
- 运行 `python evals/run_eval.py --all --max-usd 6` 得到合成人格命中率、重测稳定性、报告忠实度、注入防御的真实数值
- 人工标注 ≥60 条开放回答（evals/labeled_open/README.md）
- 已知问题：代理研究中自适应追问相对随机追问只有 +0.5 个百分点（目标 +5），需要用合成人格评测确认，并考虑按期望信息增益或 IRT 重写选题
