# PROGRESS
能力自检：shell ✅ / 网络（pip、npm 镜像）✅ / LLM Key ❌ / 生图 ❌ / 浏览器（本机 google-chrome）✅
当前 Phase：按用户要求改名「职向 CareerCompass」、换成职业规划主题、界面改为苹果式简约风格；修复最终复验 N1–N10；新一轮验收 REDESIGN.md 与复验 RECHECK.md 的问题均已修复

## 已完成（每个阶段都由独立的验收智能体检查，报告在 /home/claude/reviews/）
- [x] P0 初始化 —— `7f2d1ea`
- [x] P1 数据层 —— `a96705e`、`b72bd84`；验收 P1.md，已全部处理
- [x] P2 计分引擎 —— `b72bd84`、`e09bcb0`；验收 P2.md（旧提交上 gamedev 校准 10.05%），已调参并重跑全量校准；变异体问题用独立 oracle 测试覆盖
- [x] P3 LLM 层、LangGraph、命令行 —— `1db413d`、`e09bcb0`；验收 P3.md，13 项重要问题已修复
- [x] P4 API 与 MCP —— `d00caa0`、`9bfb2f0`；验收 P4.md，已修复
- [x] P5 Web 前端 —— `09c6b85`、`9b5f705`；验收 P5.md 的 2 项阻断（量表在 390px 溢出、刷新丢进度）和 11 项重要问题已修复，E2E 增加了逐屏溢出、刷新恢复、真实下载
- [x] P6 IP 资产管线 —— `a38383b` 及本轮修复；验收 P67.md 的抠图与检查缺陷已修复并加回归测试；当前全部使用占位卡（本环境无法生图）
- [x] P7 评测 —— `a38383b` 及本轮修复；验收 P67.md 的 2 项阻断（失败调用被算成成功、评审受产品日预算影响）已修复；离线指标已运行，大模型指标待配置 Key
- [x] P8 发布 —— `8b4fd5e` 及本轮修复；验收 P89.md 的问题已修复。Docker 镜像在本环境无法构建（无法访问 Docker Hub），已用相同命令在干净环境中验证 API 与 Web
- [x] P9 Agent Skill —— `8b4fd5e` 及本轮修复；已在全新克隆中按 SKILL.md 走完一次快速测评

- [x] 改名与换主题 —— `87c933b`：包名、命令、各部分名称、题目文字、排序题、提示词 v2、报告用语、IP 美术方向、AGENTS.md v3
- [x] 界面与海报重做 —— 苹果式简约风格；README 加入真实截图（docs/images）
- [x] 最终复验 N1–N10 —— 见 DECISIONS.md；修改轮次记录 evals/reports/round-01-calibration.md

## 阻塞
- （无）

## 需人工执行
- 在有 Docker 的机器上运行 `docker compose up --build` 并访问 http://localhost:3000
- 推送到 GitHub 后确认 CI 全绿；把 README 徽章中的 `<your-name>` 换成你的用户名，并设置 `PUBLIC_REPO_URL`
- README 手机实际答题演示已更新，包括结果及下载的海报。
- 配置 `.env` 中的 `LLM_API_KEY` 后，运行 `careercompass play --auto-answer 1` 验证真实模型的旁白、开放题解析与报告（本环境无 Key，只用假模型验证过）
- 审核 `data/questions/pool.yaml` 中 `author: agent` 的题目，以及 s1–s3、o1–o2 的 flavor
- 为 `data/roles/*.yaml` 补充 `knowledge.sources`（真实 JD 或官方公告链接）
- 接入 Langfuse（可选）
- 运行 `python evals/run_eval.py --all --max-usd 6` 得到合成人格命中率、重测稳定性、报告忠实度、注入防御的真实数值
- 人工标注 ≥60 条开放回答（evals/labeled_open/README.md）
- 已知问题：代理研究中自适应追问相对随机追问 5 个种子平均只有 +0.8 个百分点（目标 +5；见 evals/reports/epsilon-study.md），需要用合成人格评测确认，并考虑按期望信息增益或 IRT 重写选题
- 确认生图工具的服务条款允许按 CC BY-NC 4.0 发布美术资产
- 抽检约 10% 的合成人格，确认它们像真实学生

## 2026-12-19 交付复验

- T1 原始仓库 226 项 Python 测试全部通过。复验离线基线，标准代理 Top-1 为 79.1%。
- T2 完成 51 道追问题审核，更新题干并记录 22 个方向的官方资料。其中原先未能打开的招聘直链已换为可查阅的官方招聘公告，见 docs/career-sources.md。
- T3 已比较随机、原策略、信息增益候选。固定题量相对随机 +0.09 个百分点，保留原默认策略。见 evals/reports/followup-comparison.md。
- T4 已接入标注 CSV 导入、JSONL 校验和评测入口。待提交至少 60 条脱敏的真实人工标注。
- T5 已接入用户提供的 23 张角色图。全部生成透明正式图和头像，严格资产检查通过。生图服务的公开发布许可仍需由项目负责人确认。
- T6 离线评测已复验。缺少 LLM_API_KEY，合成人格、真实重测、报告忠实度、注入防御、解析准确率及延迟和成本待实测。
- T7 231 项 Python 测试、3 项 390px Playwright 测试、CLI、MCP 和数据资产校验通过。Docker 未安装，Compose 配置已静态检查，待 GitHub CI 运行容器构建与健康检查。
- T8 中英文文档和发布配置已整理。未确认 GitHub 远端和发布授权，未推送。
