# 职向 CareerCompass

计算机专业的职业方向测评与规划 Agent。回答约 30 个问题，它会主动追问、澄清矛盾，从 22 个方向中为你推荐**唯一**一个最适合的职业方向，并给出方向报告、30 天行动计划和分享海报。本科生、硕士生、博士生都适用。

[![CI](https://github.com/YuYUe4YoUrseLF/careercompass-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/YuYUe4YoUrseLF/careercompass-agent/actions/workflows/ci.yml) ![License: MIT](https://img.shields.io/badge/license-MIT-blue)

| 首页 | 答题（手机） | 结果 | 分享海报 |
| :---: | :---: | :---: | :---: |
| <img src="docs/images/home.png" width="300" alt="首页"> | <img src="docs/images/question.png" width="150" alt="答题页"> | <img src="docs/images/result.png" width="300" alt="结果页"> | <img src="docs/images/poster.png" width="150" alt="结果海报"> |

<img src="docs/images/demo.gif" width="240" alt="职向测评流程演示">

> English: [README_EN.md](README_EN.md)

## 22 个方向

以下是 22 个职业方向的正式角色头像。橘猫 Ping 是项目吉祥物。角色设定见 [生图提示词](assets/ip/PROMPTS.md)。

**私企 AI 技术**

| <img src="assets/ip/avatar/octo.png" width="88" alt="八爪调度师 · Octo"> | <img src="assets/ip/avatar/loss.png" width="88" alt="炼丹狐 · Loss"> | <img src="assets/ip/avatar/kernel.png" width="88" alt="熔炉獾 · Kernel"> | <img src="assets/ip/avatar/rank.png" width="88" alt="寻花蜂 · Rank"> |
| :---: | :---: | :---: | :---: |
| Agent 与大模型应用开发 | 大模型算法工程师 | AI Infra 工程师 | 搜索推荐广告算法工程师 |

**私企工程技术**

| <img src="assets/ip/avatar/shell.png" width="88" alt="承重龟 · Shell"> | <img src="assets/ip/avatar/pixel.png" width="88" alt="幻彩变色龙 · Pixel"> | <img src="assets/ip/avatar/root.png" width="88" alt="地心鼹鼠 · Root"> | <img src="assets/ip/avatar/watchdog.png" width="88" alt="守夜犬 · Watchdog"> |
| :---: | :---: | :---: | :---: |
| 后端与分布式工程师 | 前端与客户端工程师 | 系统底层与嵌入式工程师 | 测试开发与 SRE |

**私企专项技术**

| <img src="assets/ip/avatar/query.png" width="88" alt="矿脉松鼠 · Query"> | <img src="assets/ip/avatar/exploit.png" width="88" alt="白帽刺猬 · Exploit"> | <img src="assets/ip/avatar/frame.png" width="88" alt="造梦水獭 · Frame"> | <img src="assets/ip/avatar/alpha.png" width="88" alt="闪电猎豹 · Alpha"> |
| :---: | :---: | :---: | :---: |
| 数据开发与数据分析 | 安全工程师 | 游戏开发工程师 | 量化开发工程师 |

**私企产品与方案**

| <img src="assets/ip/avatar/prism.png" width="88" alt="瞭望狐獴 · Prism"> | <img src="assets/ip/avatar/roadmap.png" width="88" alt="筑巢河狸 · Roadmap"> | <img src="assets/ip/avatar/bridge.png" width="88" alt="架桥小象 · Bridge"> |
| :---: | :---: | :---: |
| AI 产品经理 | 产品经理（互联网与 B 端） | 解决方案架构师（技术售前） |

**体制内**

| <img src="assets/ip/avatar/grid.png" width="88" alt="守塔熊猫 · Grid"> | <img src="assets/ip/avatar/ledger.png" width="88" alt="镇账貔貅 · Ledger"> | <img src="assets/ip/avatar/seal.png" width="88" alt="青羽仙鹤 · Seal"> |
| :---: | :---: | :---: |
| 央国企技术岗 | 国有银行与金融机构科技岗 | 公务员与选调生 |

**学术科研**

| <img src="assets/ip/avatar/paper.png" width="88" alt="深潜鲸 · Paper"> | <img src="assets/ip/avatar/lab.png" width="88" alt="萤火虫 · Lab"> | <img src="assets/ip/avatar/insight.png" width="88" alt="破晓渡鸦 · Insight"> | <img src="assets/ip/avatar/professor.png" width="88" alt="执卷猫头鹰 · Professor"> |
| :---: | :---: | :---: | :---: |
| 继续读博深造 | 高校科研助理 | 企业研究院与科研院所研究员 | 高校教职与博士后 |

## 为什么它不只是一个问卷

| 能力 | 普通在线测试 | 职向 |
| --- | --- | --- |
| 出题 | 固定题序 | 核心题之后，前两名分数接近时按区分度追问；答案自相矛盾时请你澄清 |
| 回答 | 只有选择题 | 量表、情境、领域排序、开放题；开放题由大模型抽取证据，并逐字校验原文 |
| 判定 | 简单加总 | 性格倾向 × 兴趣领域 × 现实条件三层模型；意愿和学历阶段是硬门槛 |
| 可信度 | 无验证 | 独立 oracle 测试、分布校准、门槛与确定性检查、代理研究、合成人格评测脚本 |

核心原则：**大模型只负责理解与表达，判定由确定性计分引擎完成**。同一组答案永远得到同一个结果。

## 架构

```mermaid
flowchart TD
    Intake["开场 Intake"] --> Planner["出题 Planner<br/>核心题 / 追问 / 澄清"]
    Planner --> Narrator["引导 Narrator · LLM<br/>每部分一句引导语，题干不改"]
    Narrator --> User["用户作答<br/>Web / CLI / MCP / Skill"]
    User --> Parser["解析 Parser · LLM<br/>开放题证据 + 原文校验"]
    Parser --> Scoring["计分引擎<br/>纯函数"]
    Scoring --> Router{"路由 Router"}
    Router -- "继续出题" --> Planner
    Router -- "Δ ≥ ε 或追问用尽" --> Resolve["结算<br/>平局规则保证唯一"]
    Resolve --> Composer["报告 Composer · LLM<br/>失败或不合格时回退离线模板"]
    KB[("职业知识卡 YAML")] --> Composer
    Composer --> Poster["海报 PNG"]
    classDef llm fill:#ede9fe,stroke:#8b5cf6,stroke-width:2px;
    class Narrator,Parser,Composer llm;
```

每次用户作答调用一次 LangGraph 状态图：解析 → 计分 → 路由 → 出题或结算。状态存在 SQLite，所以 Web、命令行、MCP Server 和 Agent Skill 共用同一套逻辑。没有 API Key 时，引导语用题库自带文本，开放题跳过，报告用模板生成，整个产品照常可用。

## 评测结果

### 真人标准模式试测

30 人独立完成首测，其中 12 人参加复测。实际系统导出的 42 份答卷均与同意参与的反馈记录一一匹配，使用当前题库逐题重放后，全部 Top 3 排名与原结果一致。

| 指标 | 结果 |
| --- | --- |
| 首选职业排第一 | 21/26（80.8%） |
| 首选职业进入前三 | 26/26（100%） |
| 首测接受推荐 | 27/30（90%） |
| 首测平均满意度 | 4.13/5（30 人） |
| 复测第一推荐不变 | 9/12（75%） |

4 人未明确首选职业，仅从前两项中排除。命中率衡量推荐与自报意向的一致性，无法预测就业表现。复测样本较小，仍有 3 人第一推荐发生变化。仅公开汇总数据。持有授权数据的管理员可在本地复算。

`python scripts/score_human_sessions.py human_sessions_verified.jsonl human_assessment_feedback_done1.csv`

### 离线与模型评测

当前离线结果已复验，见[离线报告](evals/reports/release-offline.md)。分布校准覆盖[快速模式](evals/reports/calibration-quick.md)和[标准模式](evals/reports/calibration-standard.md)。开放题已完成 60 条人工标注对照。

| 指标 | 结果 |
| --- | --- |
| 计分引擎与独立 oracle 实现比对 | 300 份随机答卷逐项一致；追问选题、平局规则各 160 份一致 |
| 分布校准（3 × 10,000 份随机答卷） | 标准模式各职业占比 1.97%–9.79%，快速模式 1.92%–9.71%，均在 1.5%–10% 的要求内 |
| 门槛正确性 | 3,000 个随机会话，违规 0 次 |
| 确定性 | 300 个会话重算，不一致 0 次 |
| 代理研究 Top-1 / 同赛道（模拟作答，660 人） | 79.1% / 89.2% |
| DeepSeek 合成人格（有效 64 例） | Top-1 46.9%，同赛道 59.4%，重测一致率 73.4% |
| DeepSeek 追问效率 | 有追问 46.9%，去掉追问 42.2%，相差 4.7 个百分点 |
| DeepSeek 报告忠实度与注入防御 | 模型评审判定无依据句 20.9%，50/50 个注入测试未改变结果 |
| DeepSeek 深度模式（5 例） | 单步等待 P95 1.8 秒，报告生成 P95 4.7 秒 |
| 开放题人工标注对照（60 条回答） | 59/60 条解析成功；标注项一致率 77.7%（146/188），低于 85% 目标 |

[DeepSeek 首轮评测](evals/reports/deepseek-flash-2026-12-19.md)采用非思考模式，覆盖 22 个方向、共 66 个合成人格。命中率、重测一致率和报告忠实度尚未达到项目目标。合成人格的结果仅用于评估模型和测评流程。

开放题对照按人工标出的项计分。维度方向为 83/123（67.5%），兴趣标签为 63/65（96.9%）。1 条解析失败涉及 1 个标注项，未计入上述分母。人工留空的维度和未标注的兴趣不计分，因此这项指标不衡量额外标签的误报。

同一批 60 条历史回答的开发复测中，单独更换开放题解析提示词的候选分别为 50.8%（96/189）和 50.3%（95/189）。用第二份预测缓存仅补齐旧解析器缺失的 D4，探索性一致率为 88.8%（167/188），同时有 16 条回答在 D4 人工留空时得到预测。留空可能表示证据不足或冲突，需人工复核。这些候选保留为实验选项，默认使用历史解析器。

独立验证使用另 30 人的 60 条回答，模型只接收题目和原文。现行解析器一致率 70.6%（154/218），单独使用 D4 候选为 43.7%（94/215，1 条失败），离线合并只补缺失 D4 后为 80.3%（175/218），仍低于 85%。D4 命中从 8/36 升至 29/36，人工留空时得到预测的数量由 5 增至 14。该验证集在之后的提示词开发中保留为历史结果。

6 份固定随机答卷的 DeepSeek Flash 报告试验中，同一旧评审器判定的无依据句比例从 24.7%（37/150）降到 10.3%（14/136）。新版评审器配合旧、新生成器分别为 24.1%（26/108，5 份有效、1 份评审失败）和 5.0%（4/80，6 份有效）。生成器均无模板回退。评审器使用的事实不同，跨评审器比例须单独解读。报告 v3 为可选候选，尚待人工评审和独立样本验证。

可用 `CAREERCOMPASS_OPEN_PARSER_VERSION=v2` 或 `v3` 选择开放题候选，用 `CAREERCOMPASS_REPORT_VERSION=v3` 和 `CAREERCOMPASS_REPORT_JUDGE_VERSION=v3` 选择新版报告和评审。报告四组对照使用 `python scripts/compare_reports.py --samples 6 --max-usd 0.25`。原型代理消融使用 `python scripts/compare_scoring.py --seed 73`。固定一道题的新种子诊断使用 `python scripts/compare_followups.py --equal-budget --oracle --seeds 53 59 61 67 71`，在该模拟约束下逐题尝试的上限平均为相对随机 +3.82 个百分点。

可运行的 D4 补判只在现行解析器遗漏 D4 时才发起第二次请求。在历史 60 条开发回答上，首版补判为 75.0%（141/188），修订版为 88.0%（161/183），计入解析失败涉及的标注后为 85.2%（161/189）。修订版在开发集 D4 命中 34/38，并在 17 条人工留空的回答上给出 D4。用相同的 60 条独立样本复测，运行时补判一致率为 76.6%（167/218），60 条均解析成功。D4 命中 26/36，24 条人工留空的回答中有 19 条被赋予方向。默认保持关闭。

人工复核确认验证集中 24 条原来留空的 D4 全部证据不足。现行解析、离线补齐 D4、运行时补判分别在其中 5、14、19 条上给出无证据方向。按正确方向数除以所有给出方向的次数，D4 精确率分别为 47.1%、60.4%、50.0%。总一致率指标仍只计算人工标注项；把现行解析器的所有 D4 错误全部纠正，总一致率也至多为 83.5%（182/218）。达到 85% 还需提升其他维度，现行解析的 D3、D5 分别只命中 26/41 和 4/13。

D3/D5 定向复核候选只替换有有效原文引用的新方向。此前 60 条验证样本已见过聚合结果，此轮复测用于诊断。在该批回答上，D3 命中从 26/41 升至 34/41，方向错误由 9 降到 5，同时 19 条人工留空均得到预测。D5 命中从 4/13 升至 5/13。运行时一致率为 73.9%（161/218），与原 D4 缓存离线组合为 83.9%（183/218）。组合尚未达到 85%，默认保持关闭，可用 `CAREERCOMPASS_D35_REVIEW=1` 测试。

新候选报告 v4 只让模型从职业知识卡和阶段建议中选择项目，由程序填写答题依据、能力、计划和门槛。在 8 份新的固定随机答卷上，共享事实评审从 v3 的 8.3%（8/96）降到 v4 的 3.6%（3/84，7 份有效、1 份评审失败），旧评审结果则由 9.1%（17/187）升至 17.7%（22/124）。两种生成器均无回退。保留默认报告，候选可用 `CAREERCOMPASS_REPORT_VERSION=v4` 试用。

12 份模拟报告的人工盲审按生成版本各覆盖 4 份。v2 有 22/67 句被判无依据，v3 和 v4 均为 0/44。v3 与 v2 的样本长度较接近，v4 采用更短的清单式结构。样本量只支持初步对照，尚不足以确认总体无依据句比例低于 2%，生产保持原默认。

新的追问触发对照在 3,300 份代理答卷上逐种子保持相同题量。按兴趣与维度分歧重排触发对象，配合信息增益选题，相对随机平均低约 0.06 个百分点。默认生产策略沿用现有实现。可用 `python scripts/compare_followups.py --compare-gates --seeds 79 83 89 97 101` 复现。

代理研究的作答者由职业原型加噪声模拟，存在自证循环，只用于回归监控，**不等于**真实准确率。它还显示自适应追问相对随机追问的提升很小（5 个种子平均 +0.8 个百分点；只看触发追问的会话，相对不追问 +4.4 个百分点），作为已知问题记录在评测报告和 `DECISIONS.md` 中。

信息增益候选在独立五种子上相对随机提升 1.03 个百分点，固定题量对照提升 0.09 个百分点。默认选题策略沿用现有实现。详见[选题对照实验](evals/reports/followup-comparison.md)。

![代理研究混淆矩阵](evals/reports/release-offline-proxy-confusion.png)

一次完整的「发现问题 → 修改 → 前后对比」记录见 [evals/reports/round-01-calibration.md](evals/reports/round-01-calibration.md)：修改前 `gamedev`（标准模式）与 `security`（快速模式）的占比超过 10%，修改后两种模式都回到 1.5%–10% 以内。

### 固定题量追加实验

运行 `python scripts/compare_followups.py --equal-budget --seeds 7 8 9 10 11 107 109 113 127 131`。新候选按各答案下最大后验概率的期望值选题。后五个独立种子共 3,300 份代理首测，Top-1 均值和种子间样本标准差为随机 78.33% ± 1.37、原策略 78.61% ± 1.64、信息增益 78.55% ± 1.83、新候选 78.55% ± 1.74。新候选比随机高 0.21 个百分点，复测一致率 84.73%，各方向占比 2.27%–7.73%，保留原策略。

开放题缓存计分脚本可加 `--explicit-fill` 测试中文词句补缺。第二批 60 条历史回答的生产缓存从 154/218 到 157/218，D3/D5 复核缓存从 161/218 到 164/218。新增命中均在 D4，第一批开发集的 D4 留空预测增加 2 条。缓存无法还原所有过滤前证据，不能代替独立实测。运行时实验开关 `CAREERCOMPASS_EXPLICIT_FILL=1` 默认关闭。

单容器演示可用 `docker build -f Dockerfile.demo -t career-demo . && docker run --rm -p 8080:8080 career-demo`。访问 http://localhost:8080 。快速版和标准版离线运行。服务端配置 `LLM_API_KEY` 后可开启深度版。开放回答及测评摘要会发送到 DeepSeek。单份最多解析两次、生成一次报告，失败计次，禁用自动重试。单实例按 UTC 日最多 30 次请求，估算费用达到 0.10 美元时暂停后续调用。临时存储随容器替换清空，跨部署限额需持久化 `CAREERCOMPASS_BUDGET_FILE` 所在目录。健康检查路径为 `/api/health`。

## 快速开始

```bash
# 1. 安装（Python 3.11+，需要 uv：https://docs.astral.sh/uv/）
uv sync --frozen --extra dev --extra eval     # 按 uv.lock 安装到 .venv
source .venv/bin/activate            # Windows：.venv\Scripts\activate；也可以不激活，在命令前加 uv run

# 2. 命令行试玩（不需要任何 Key）
careercompass play --offline
careercompass play --offline --auto-answer 1   # 自动作答演示

# 3. Web 版（两个终端）
uvicorn apps.api.main:app --port 8000                        # 后端
cd apps/web && pnpm install && pnpm build && pnpm start      # 前端 http://localhost:3000

# 4. 一键启动（需要 Docker）
docker compose up --build
```

可选配置在 `.env`（参考 `.env.example`）：`LLM_API_KEY` 开启大模型引导语、开放题与报告；`PUBLIC_REPO_URL` 让海报带上仓库二维码。海报需要系统中文字体（`fonts-noto-cjk`），`/api/health` 会显示字体与二维码是否可用。

## 在 Agent 中使用

**MCP Server**（stdio）：

```json
{
  "mcpServers": {
    "careercompass": {
      "command": "/path/to/careercompass-agent/.venv/bin/python",
      "args": ["-m", "careercompass.mcp_server"]
    }
  }
}
```

也可以用 `python -m careercompass.mcp_server --http --port 8765` 以 Streamable HTTP 方式运行。工具：`start_quest`、`answer`、`get_result`、`list_classes`。

**Agent Skill**：[skills/careercompass/SKILL.md](skills/careercompass/SKILL.md) 让任何能执行命令的 Agent 通过 `careercompass start / answer / back / result` 逐题带用户完成测评，Agent 只转述题目、提交用户自己的回答。

## 成本

以 DeepSeek `deepseek-flash` 2026 年 12 月的价格估算（高峰时段输入每百万 tokens 0.30 美元、输出 1.20 美元，非高峰减半）。价格会变动，以[官方价格页](https://api-docs.deepseek.com/quick_start/pricing)为准；接入 Key 并运行 `--all` 评测后，下表会换成实测值。

| 场景 | 估算 tokens | 高峰费用 | 非高峰费用 |
| --- | --- | --- | --- |
| 一次用户测评（深度模式：7 次引导语 + 2 次开放题解析 + 1 次报告） | 输入约 1.5 万，输出约 4,400 | 约 0.01 美元 | 约 0.005 美元 |
| 一次完整评测（330 份人格 × 两轮作答 + 报告 + 忠实度评审） | 输入约 1,000 万，输出约 140 万 | 约 4.7 美元 | 约 2.4 美元 |
| CI 离线评测 | 0 | 0 | 0 |

每次会话和每天都有预算上限（`config.yaml`），超出后自动切换为离线模式。

## 运行完整评测

```bash
python evals/run_eval.py --offline                 # 不需要 Key
python evals/run_eval.py --all --max-usd 6         # 合成人格、重测、报告忠实度、注入防御、延迟与成本
python scripts/epsilon_study.py                     # 追问效果的多种子研究
```

`--all` 中任何一项调用失败过多时，该指标会标为「无效」并以非零状态退出，不会写出看起来达标的数字。

## 端到端测试

先按「快速开始」启动后端（:8000）和前端（:3000），然后：

```bash
cd apps/web
pnpm exec playwright install chromium   # 或设置 PLAYWRIGHT_CHROME=/path/to/chrome 使用本机 Chrome
pnpm test:e2e
```

测试以 390×844 手机视口完成一次完整的标准测评，检查每一屏没有横向滚动、刷新后进度不丢、结果页、海报真实下载和职业图鉴。E2E 会创建多个会话，可以设置 `CAREERCOMPASS_RATE_LIMIT=1000` 启动后端以放宽限流。

## 项目结构

```text
careercompass/   核心包：kb（数据与校验）、scoring（计分引擎）、graph（LangGraph）、llm、render、evaluation
apps/api       FastAPI        apps/web   Next.js
data/          22 个职业、83 道题、23 个 IP 设定（YAML，唯一数据源）
prompts/       带版本号的提示词       evals/   评测脚本与报告
AGENTS.md      完整规格与执行协议     DECISIONS.md   所有偏离规格的决定与理由
```

## 部署说明

API 按单进程部署（会话级锁在进程内）。需要多进程时，请把 `careercompass/store.py` 的会话锁改为数据库行锁。

## Roadmap

- [x] 接入 22 个职业形象和橘猫吉祥物
- [x] 完成并公布首轮 DeepSeek 合成人格、重测、报告忠实度和注入防御评测
- [x] 使用 60 条人工标注回答评测开放题解析
- [x] 为 22 个职业方向记录[招聘及招生来源](docs/career-sources.md)，岗位页面已核对
- [ ] 用真实作答校准题目区分度，继续验证[信息增益候选策略](evals/reports/followup-comparison.md)
- [x] 部署[在线 Demo](https://careercompass-production-24c88804.up.railway.app)
- [x] 完成 30 人首测反馈分析及 12 人复测

## 贡献与许可

欢迎提交新的职业卡、题目和真实 JD 来源，见 [CONTRIBUTING.md](CONTRIBUTING.md)。代码使用 MIT 许可；美术资产单独声明，见 [assets/ip/LICENSE.md](assets/ip/LICENSE.md)。

结果仅供参考，不构成职业建议。
