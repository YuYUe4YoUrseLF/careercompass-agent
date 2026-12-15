# 码途转职所 CareerQuest

一个以 RPG「毕业转职」为世界观、会主动追问的求职方向测评 Agent。面向计算机类本科生、硕士生和博士生，8 分钟左右锁定**唯一**一个最适合的职业方向，并生成职业 IP 角色、转职报告和分享海报。

[![CI](https://github.com/<your-name>/careerquest-agent/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml) ![License: MIT](https://img.shields.io/badge/license-MIT-blue)

> 演示 GIF：按 [docs/RECORDING.md](docs/RECORDING.md) 录制后放在这里。
>
> English: [README_EN.md](README_EN.md)

## 22 种转职方向

| 赛道 | 职业（IP 角色） |
| --- | --- |
| 私企 AI 技术 | Agent 与大模型应用开发（八爪调度师）、大模型算法工程师（炼丹狐）、AI Infra 工程师（熔炉獾）、搜索推荐广告算法工程师（寻花蜂） |
| 私企工程技术 | 后端与分布式工程师（承重龟）、前端与客户端工程师（幻彩变色龙）、系统底层与嵌入式工程师（地心鼹鼠）、测试开发与 SRE（守夜犬） |
| 私企专项技术 | 数据开发与数据分析（矿脉松鼠）、安全工程师（白帽刺猬）、游戏开发工程师（造梦水獭）、量化开发工程师（闪电猎豹） |
| 私企产品与方案 | AI 产品经理（瞭望狐獴）、产品经理（筑巢河狸）、解决方案架构师（架桥小象） |
| 体制内 | 央国企技术岗（守塔熊猫）、国有银行与金融机构科技岗（镇账貔貅）、公务员与选调生（青羽仙鹤） |
| 学术科研 | 继续读博深造（深潜鲸）、高校科研助理（萤火虫）、企业研究院与科研院所研究员（破晓渡鸦）、高校教职与博士后（执卷猫头鹰） |

IP 形象目前使用占位卡，生图 Prompt 见 [assets/ip/PROMPTS.md](assets/ip/PROMPTS.md)。

## 为什么它不只是一个问卷

| 能力 | 普通在线测试 | 码途转职所 |
| --- | --- | --- |
| 出题 | 固定题序 | 核心题之后，前两名分数接近时按区分度追问；答案自相矛盾时请你澄清 |
| 回答 | 只有选择题 | 量表、情境、宝箱排序、开放题；开放题由大模型抽取证据，并逐字校验原文 |
| 判定 | 简单加总 | 性格倾向 × 兴趣领域 × 现实条件三层模型；学历与意愿参与门槛判断 |
| 可信度 | 无验证 | 独立 oracle 测试、分布校准、门槛与确定性检查、代理研究、合成人格评测脚本 |

核心原则：**大模型只负责理解与表达，判定由确定性计分引擎完成**。同一组答案永远得到同一个结果。

## 架构

```mermaid
flowchart TD
    Intake["开场 Intake"] --> Planner["出题 Planner<br/>核心题 / 追问 / 澄清"]
    Planner --> Narrator["旁白 Narrator · LLM<br/>按章节批量，题干不改"]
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

每次用户作答调用一次 LangGraph 状态图：解析 → 计分 → 路由 → 出题或结算。状态存在 SQLite，所以 Web、命令行、MCP Server 和 Agent Skill 共用同一套逻辑。没有 API Key 时，旁白用题库自带文本，开放题跳过，报告用模板生成，整个产品照常可用。

## 评测结果

以下数字由 `scripts/calibrate.py` 与 `evals/run_eval.py --offline` 实际运行得到（2026-12-15），完整报告见 [evals/reports/](evals/reports/)。

| 指标 | 结果 |
| --- | --- |
| 计分引擎与独立 oracle 实现比对 | 300 份随机答卷逐项一致；追问选题、平局规则各 160 份一致 |
| 分布校准（3 × 10,000 份随机答卷） | 标准模式各职业占比 1.97%–9.79%，快速模式 1.92%–9.71%，均在规格区间内 |
| 门槛正确性 | 3,000 个随机会话，违规 0 次 |
| 确定性 | 300 个会话重算，不一致 0 次 |
| 代理研究 Top-1 / 同赛道（模拟作答，660 人） | 79.1% / 89.2% |
| 合成人格命中率、重测稳定性、报告忠实度、注入防御 | 待运行（需要 API Key，命令见下） |

代理研究的作答者由职业原型加噪声模拟，存在自证循环，只用于回归监控，**不等于**真实准确率。另外，它显示自适应追问相对随机追问只提升 0.5 个百分点，作为已知问题记录在 `DECISIONS.md` 和评测报告中。

## 快速开始

```bash
# 1. 安装（Python 3.11+）
uv venv && uv pip install -e ".[dev]"

# 2. 命令行试玩（不需要任何 Key）
careerquest play --offline
careerquest play --offline --auto-answer 1   # 自动作答演示

# 3. Web 版
uvicorn apps.api.main:app --port 8000            # 后端
cd apps/web && pnpm install && pnpm build && pnpm start   # 前端 http://localhost:3000

# 4. 一键启动（需要 Docker）
docker compose up --build
```

可选配置在 `.env`（参考 `.env.example`）：`LLM_API_KEY` 开启大模型旁白、开放题与报告；`PUBLIC_REPO_URL` 让海报带上仓库二维码。海报需要系统中文字体（`fonts-noto-cjk`），`/api/health` 会显示字体与二维码是否可用。

## 在 Agent 中使用

**MCP Server**（stdio）：

```json
{
  "mcpServers": {
    "careerquest": {
      "command": "/path/to/careerquest-agent/.venv/bin/python",
      "args": ["-m", "careerquest.mcp_server"]
    }
  }
}
```

也可以用 `python -m careerquest.mcp_server --http --port 8765` 以 Streamable HTTP 方式运行。工具：`start_quest`、`answer`、`get_result`、`list_classes`。

**Agent Skill**：[skills/careerquest/SKILL.md](skills/careerquest/SKILL.md) 让任何能执行命令的 Agent 通过 `careerquest start / answer / back / result` 逐题带用户完成测评。

## 成本

以 DeepSeek `deepseek-flash` 2026 年 12 月的价格估算（价格会变动，以服务商价格页为准）：一次深度模式测评约 0.01 美元；一次完整评测（330 份人格 × 两轮作答 + 报告评审）约 2.4–4.7 美元。每次会话和每天都有预算上限（`config.yaml`），超出后自动切换为离线模式。

## 运行完整评测

```bash
python evals/run_eval.py --offline                 # 不需要 Key
python evals/run_eval.py --all --max-usd 6         # 合成人格、重测、报告忠实度、注入防御
```

## 端到端测试

先按「快速开始」启动后端（:8000）和前端（:3000），然后：

```bash
cd apps/web
pnpm exec playwright install chromium   # 或设置 PLAYWRIGHT_CHROME=/path/to/chrome 使用本机 Chrome
pnpm test:e2e
```

测试以 390×844 手机视口完成一次完整的标准试炼，检查结果页、海报下载和职业图鉴。

## 项目结构

```text
careerquest/   核心包：kb（数据与校验）、scoring（计分引擎）、graph（LangGraph）、llm、render、evaluation
apps/api       FastAPI        apps/web   Next.js
data/          22 个职业、83 道题、23 个 IP 设定（YAML，唯一数据源）
prompts/       带版本号的提示词       evals/   评测脚本与报告
AGENTS.md      完整规格与执行协议     DECISIONS.md   所有偏离规格的决定与理由
```

## 部署说明

API 按单进程部署（会话级锁在进程内）。需要多进程时，请把 `careerquest/store.py` 的会话锁改为数据库行锁。

## 贡献与许可

欢迎提交新的职业卡、题目和真实 JD 来源，见 [CONTRIBUTING.md](CONTRIBUTING.md)。代码使用 MIT 许可；美术资产单独声明，见 [assets/ip/LICENSE.md](assets/ip/LICENSE.md)。

结果仅供参考，不构成职业建议。
