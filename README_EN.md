# CareerCompass (职向)

A career-direction assessment and planning agent for computer-science students (bachelor, master and PhD). It asks about 30 questions, follows up when two directions are close, clarifies contradictions, and recommends **exactly one** of 22 career directions with a written report, a 30-day action plan and a shareable poster. The product UI is in Chinese and follows a quiet, Apple-like visual style.

[![CI](https://github.com/<your-name>/careercompass-agent/actions/workflows/ci.yml/badge.svg)](.github/workflows/ci.yml) ![License: MIT](https://img.shields.io/badge/license-MIT-blue)

| Home | Question (phone) | Result | Poster |
| :---: | :---: | :---: | :---: |
| <img src="docs/images/home.png" width="300" alt="Home"> | <img src="docs/images/question.png" width="150" alt="Question"> | <img src="docs/images/result.png" width="300" alt="Result"> | <img src="docs/images/poster.png" width="150" alt="Poster"> |

> Demo GIF: record it as described in [docs/RECORDING.md](docs/RECORDING.md) and put it here.
>
> Chinese README: [README.md](README.md)

## The 22 directions

Placeholder avatars for now; the character art is generated from [assets/ip/PROMPTS.md](assets/ip/PROMPTS.md).

**私企 AI 技术**

| <img src="assets/ip/placeholder/octo.svg" width="88" alt="八爪调度师 · Octo"> | <img src="assets/ip/placeholder/loss.svg" width="88" alt="炼丹狐 · Loss"> | <img src="assets/ip/placeholder/kernel.svg" width="88" alt="熔炉獾 · Kernel"> | <img src="assets/ip/placeholder/rank.svg" width="88" alt="寻花蜂 · Rank"> |
| :---: | :---: | :---: | :---: |
| Agent 与大模型应用开发 | 大模型算法工程师 | AI Infra 工程师 | 搜索推荐广告算法工程师 |

**私企工程技术**

| <img src="assets/ip/placeholder/shell.svg" width="88" alt="承重龟 · Shell"> | <img src="assets/ip/placeholder/pixel.svg" width="88" alt="幻彩变色龙 · Pixel"> | <img src="assets/ip/placeholder/root.svg" width="88" alt="地心鼹鼠 · Root"> | <img src="assets/ip/placeholder/watchdog.svg" width="88" alt="守夜犬 · Watchdog"> |
| :---: | :---: | :---: | :---: |
| 后端与分布式工程师 | 前端与客户端工程师 | 系统底层与嵌入式工程师 | 测试开发与 SRE |

**私企专项技术**

| <img src="assets/ip/placeholder/query.svg" width="88" alt="矿脉松鼠 · Query"> | <img src="assets/ip/placeholder/exploit.svg" width="88" alt="白帽刺猬 · Exploit"> | <img src="assets/ip/placeholder/frame.svg" width="88" alt="造梦水獭 · Frame"> | <img src="assets/ip/placeholder/alpha.svg" width="88" alt="闪电猎豹 · Alpha"> |
| :---: | :---: | :---: | :---: |
| 数据开发与数据分析 | 安全工程师 | 游戏开发工程师 | 量化开发工程师 |

**私企产品与方案**

| <img src="assets/ip/placeholder/prism.svg" width="88" alt="瞭望狐獴 · Prism"> | <img src="assets/ip/placeholder/roadmap.svg" width="88" alt="筑巢河狸 · Roadmap"> | <img src="assets/ip/placeholder/bridge.svg" width="88" alt="架桥小象 · Bridge"> |
| :---: | :---: | :---: |
| AI 产品经理 | 产品经理（互联网与 B 端） | 解决方案架构师（技术售前） |

**体制内**

| <img src="assets/ip/placeholder/grid.svg" width="88" alt="守塔熊猫 · Grid"> | <img src="assets/ip/placeholder/ledger.svg" width="88" alt="镇账貔貅 · Ledger"> | <img src="assets/ip/placeholder/seal.svg" width="88" alt="青羽仙鹤 · Seal"> |
| :---: | :---: | :---: |
| 央国企技术岗 | 国有银行与金融机构科技岗 | 公务员与选调生 |

**学术科研**

| <img src="assets/ip/placeholder/paper.svg" width="88" alt="深潜鲸 · Paper"> | <img src="assets/ip/placeholder/lab.svg" width="88" alt="萤火虫 · Lab"> | <img src="assets/ip/placeholder/insight.svg" width="88" alt="破晓渡鸦 · Insight"> | <img src="assets/ip/placeholder/professor.svg" width="88" alt="执卷猫头鹰 · Professor"> |
| :---: | :---: | :---: | :---: |
| 继续读博深造 | 高校科研助理 | 企业研究院与科研院所研究员 | 高校教职与博士后 |

## Why it is an agent, not a questionnaire

| | Typical online test | CareerCompass |
| --- | --- | --- |
| Questions | Fixed order | After the core questions it asks the most discriminating follow-up when the top two are close, and asks you to clarify contradictory answers |
| Answers | Multiple choice | Likert, scenarios, ranking of fields, open answers; an LLM extracts evidence from open answers and every quote is checked against the text |
| Verdict | Plain sum | Work style (6 dimensions) × interests (9 domains) × real-world conditions; willingness and degree stage are hard gates |
| Trust | Untested | Independent oracle tests, distribution calibration, gate and determinism checks, proxy study, persona evaluation scripts |

The LLM only writes short section intros, parses open answers and writes the report. A pure scoring engine decides, so the same answers always give the same result, and a fixed tie-break rule guarantees uniqueness. Without an API key the whole product still works offline.

## Architecture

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

Each answer runs one step of a LangGraph state graph (parse → score → route → ask or resolve). State lives in SQLite, so the web app, the CLI, the MCP server and the Agent Skill share one code path.

## Evaluation (measured 2026-12-15)

| Check | Result |
| --- | --- |
| Engine vs. independent oracle (`tests/scoring/test_oracle.py`) | 300 random answer sheets identical; follow-up selection and tie-break identical on 160 each |
| Distribution calibration (3 × 10,000 random sheets, `scripts/calibrate.py`) | every direction 1.97–9.79% (standard), 1.92–9.71% (quick), within the required 1.5–10% |
| Hard gates / determinism | 0 violations in 3,000 sessions / 0 mismatches in 300 |
| Proxy study (simulated respondents, n = 660) | top-1 79.1%, same track 89.2% |
| Persona hit rate, retest stability, report faithfulness, injection resistance, latency and cost | pending (needs an API key) |

The proxy respondents are generated from the role prototypes, so they measure consistency, not real accuracy. They also show adaptive follow-ups beating random ones by only +0.8 points on average over five seeds (+4.4 points against no follow-up when only sessions that triggered one are counted); this is recorded as a known issue.

The release checks include 231 Python tests and three mobile end-to-end tests. See the [offline report](evals/reports/release-offline.md) and the [follow-up comparison](evals/reports/followup-comparison.md). Information gain improved Top-1 by 1.03 percentage points over random on independent seeds and by 0.09 points with equal question counts. The production selector remains in place.

![Proxy study confusion matrix](evals/reports/release-offline-proxy-confusion.png)

A worked change round (problem → change → before/after) is in [evals/reports/round-01-calibration.md](evals/reports/round-01-calibration.md).

## Quick start

```bash
uv sync --frozen --extra dev --extra eval       # installs the locked dependencies into .venv
source .venv/bin/activate              # or prefix commands with `uv run`
careercompass play --offline             # play in the terminal
uvicorn apps.api.main:app --port 8000                       # API
cd apps/web && pnpm install && pnpm build && pnpm start     # web on :3000
docker compose up --build              # everything
```

## Use it from an agent

- **MCP server**: run `python -m careercompass.mcp_server` (stdio) or add `--http --port 8765`. Tools: `start_quest`, `answer`, `get_result`, `list_classes`.
- **Agent Skill**: [skills/careercompass/SKILL.md](skills/careercompass/SKILL.md) lets any agent that can run commands guide a user through the quest with `careercompass start / answer / back / result`, relaying questions verbatim and submitting only the user's own answers.

## Cost

Estimated with DeepSeek `deepseek-flash` prices in December 2026 (peak: $0.30 per million input tokens, $1.20 per million output tokens; off-peak half price). Prices change; check the provider's pricing page.

| Scenario | Tokens (estimate) | Peak | Off-peak |
| --- | --- | --- | --- |
| One user session (deep mode: 7 section intros + 2 open-answer parses + 1 report) | ~15k in, ~4.4k out | ~$0.01 | ~$0.005 |
| One full evaluation (330 personas × 2 runs + reports + judging) | ~10M in, ~1.4M out | ~$4.7 | ~$2.4 |
| Offline CI evaluation | 0 | 0 | 0 |

Per-session and daily budgets in `config.yaml` switch the product to offline mode when exceeded.

## Roadmap

- [ ] Generate the 23 character images and replace the placeholders using the [batch handoff](assets/ip/HANDOFF.md)
- [ ] Run the LLM evaluation with an API key and publish the real numbers
- [ ] Label at least 60 open answers by hand for the parser accuracy metric
- [x] Document [recruitment and admissions sources](docs/career-sources.md) for all 22 directions, with direct-link checks still pending where marked
- [ ] Calibrate question discrimination with IRT and choose follow-ups by expected information gain
- [ ] Deploy an online demo and record the demo GIF

Full specification: [AGENTS.md](AGENTS.md). Every deviation from it is logged in [DECISIONS.md](DECISIONS.md). Contributions: [CONTRIBUTING.md](CONTRIBUTING.md).

Code: MIT. Artwork: see [assets/ip/LICENSE.md](assets/ip/LICENSE.md). Results are for reference only and are not career advice.
