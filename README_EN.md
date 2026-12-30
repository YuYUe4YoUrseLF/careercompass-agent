# CareerCompass (职向)

A career-direction assessment and planning agent for computer-science students (bachelor, master and PhD). It asks about 30 questions, follows up when two directions are close, clarifies contradictions, and recommends **exactly one** of 22 career directions with a written report, a 30-day action plan and a shareable poster. The product UI is in Chinese and follows a quiet, Apple-like visual style.

[![CI](https://github.com/YuYUe4YoUrseLF/careercompass-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/YuYUe4YoUrseLF/careercompass-agent/actions/workflows/ci.yml) ![License: MIT](https://img.shields.io/badge/license-MIT-blue)

| Home | Question (phone) | Result | Poster |
| :---: | :---: | :---: | :---: |
| <img src="docs/images/home.png" width="300" alt="Home"> | <img src="docs/images/question.png" width="150" alt="Question"> | <img src="docs/images/result.png" width="300" alt="Result"> | <img src="docs/images/poster.png" width="150" alt="Poster"> |

<img src="docs/images/demo.gif" width="240" alt="CareerCompass mobile walkthrough">

> Chinese README: [README.md](README.md)

## The 22 directions

The 22 career avatars are shown below. Ping the orange tabby is the project mascot. See the [character prompts](assets/ip/PROMPTS.md).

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

## Evaluation

### Standard-mode participant pilot

Thirty people independently completed the assessment and 12 returned for a retest. All 42 exported sessions matched consenting feedback records. Replaying every answer with the current question bank reproduced all 42 ordered Top 3 lists.

| Measure | Result |
| --- | --- |
| Stated preference ranked first | 21/26 (80.8%) |
| Stated preference in the top three | 26/26 (100%) |
| First-round recommendation accepted | 27/30 (90%) |
| Mean first-round satisfaction | 4.13/5 (30 respondents) |
| Same first recommendation on retest | 9/12 (75%) |

Four participants had no stated preference and were excluded only from the first two measures. Agreement with preferences does not predict employment outcomes. Three of the 12 retest participants received a different first recommendation. Only aggregates are public. Authorized administrators can replay the private exports locally.

`python scripts/score_human_sessions.py human_sessions_verified.jsonl human_assessment_feedback_done1.csv`

### Offline and model evaluations

| Check | Result |
| --- | --- |
| Engine vs. independent oracle (`tests/scoring/test_oracle.py`) | 300 random answer sheets identical; follow-up selection and tie-break identical on 160 each |
| Distribution calibration (3 × 10,000 random sheets, `scripts/calibrate.py`) | every direction 1.97–9.79% (standard), 1.92–9.71% (quick), within the required 1.5–10% |
| Hard gates / determinism | 0 violations in 3,000 sessions / 0 mismatches in 300 |
| Proxy study (simulated respondents, n = 660) | top-1 79.1%, same track 89.2% |
| DeepSeek synthetic personas (64 valid sessions) | Top-1 46.9%, same track 59.4%, retest agreement 73.4% |
| DeepSeek follow-ups | Top-1 46.9% with follow-ups and 42.2% without, a 4.7 percentage-point difference |
| DeepSeek report faithfulness and injection resistance | The judge flagged 20.9% of sentences as unsupported. All 50 injection tests preserved the result. |
| DeepSeek deep mode (5 sessions) | P95 step wait 1.8s, P95 report generation 4.7s |
| Open answers against human-reviewed labels (60 responses) | 59/60 responses parsed. Agreement on annotated items was 77.7% (146/188), below the 85% target. |

On the same 60 development answers, the two standalone parser candidates reached 50.8% (96/189) and 50.3% (95/189). Filling missing D4 values from a second prediction cache gave 88.8% (167/188) in an exploratory replay and produced 16 predictions on blank human D4 labels. Production still uses the original parser.

On 60 separately collected answers from 30 respondents, the original parser scored 70.6% (154/218). The D4 candidate alone scored 43.7% (94/215, one failed response). The offline replay that used the second cache only for missing D4 values reached 80.3% (175/218), below the 85% target. Correct D4 values increased from 8/36 to 29/36. Predictions on blank D4 labels increased from 5 to 14.

On six seeded random sessions, the same original judge found 37/150 unsupported statements (24.7%) in v2 reports and 14/136 (10.3%) in v3 reports. The new judge scored the old and new generators at 26/108 (24.1%, one of six judgments failed) and 4/80 (5.0%, six valid judgments), respectively. Neither generator fell back. The candidate remains opt-in pending independent and human validation.

The paired report diagnostic is available as `python scripts/compare_reports.py --samples 6 --max-usd 0.25`. The five new seeded one-question proxy runs found a mean oracle ceiling of +3.82 percentage points above random under the current trigger. This ceiling applies to the specified simulation and budget.

The [first DeepSeek run](evals/reports/deepseek-flash-2026-12-19.md) used non-thinking mode and generated 66 synthetic personas across 22 directions. Persona hit rate, retest agreement, and report faithfulness fell short of their targets. For open answers, dimension agreement was 67.5% (83/123) and interest agreement was 96.9% (63/65). One failed response with one annotation was excluded. Unlabeled dimensions and interests are outside this metric, so it does not measure false positives for extra labels.

The optional runtime D4 supplement makes a second request only when the original parser leaves D4 missing. The revised supplement reached 88.0% (161/183) on the historical development answers, or 85.2% (161/189) including failed parses in the denominator. On the same 60 validation answers, the runtime supplement scored 76.6% (167/218), with zero failed parses. It matched 26/36 D4 labels and returned a direction on 19 of the 24 blank D4 labels. It remains disabled by default.

A second human review confirmed that all 24 blank D4 labels lacked sufficient evidence. The original parser, offline D4 replay, and runtime supplement assigned directions to 5, 14, and 19 of those answers. Directional precision was 47.1%, 60.4%, and 50.0%, respectively. Correcting every D4 label alone would lift the original parser to at most 83.5% (182/218) on the existing agreement metric, below the 85% target. The original parser matched 26/41 D3 labels and 4/13 D5 labels.

On the previously evaluated 60-answer cohort, targeted D3/D5 review increased D3 matches from 26/41 to 34/41 and reduced direction errors from 9 to 5. D5 matches rose from 4/13 to 5/13. Standalone runtime agreement was 73.9% (161/218). An exploratory combination with the original D4 cache reached 83.9% (183/218), below the 85% target. The runtime option remains off by default.

Report v4 selects from catalog skills and actions while the application renders the assessment facts. On eight new seeded random sessions, the shared-context judge flagged 8/96 statements for v3 and 3/84 for v4 (one v4 judgment failed). The original judge flagged 17/187 and 22/124, respectively. Neither generator fell back, and v4 remains opt-in. Prioritizing follow-ups by disagreement between trait and interest scores showed an average change of approximately −0.06 percentage points versus random across 3,300 proxy sessions at the same question budget. The production trigger remains in place.

A blinded human review covered 12 reports from simulated sessions, four per generator. Reviewers marked 22/67 statements unsupported for v2, and 0/44 each for v3 and v4. The v3 samples were closer in length to v2, while v4 used a shorter checklist format. This pilot does not establish the population-level 2% target. The production default remains unchanged.

The proxy respondents are generated from the role prototypes, so they measure consistency, not real accuracy. They also show adaptive follow-ups beating random ones by only +0.8 points on average over five seeds (+4.4 points against no follow-up when only sessions that triggered one are counted); this is recorded as a known issue.

The release checks include Python tests and three mobile end-to-end tests. See the [offline report](evals/reports/release-offline.md) and the [follow-up comparison](evals/reports/followup-comparison.md). Information gain improved Top-1 by 1.03 percentage points over random on independent seeds and by 0.09 points with equal question counts. The production selector remains in place.

![Proxy study confusion matrix](evals/reports/release-offline-proxy-confusion.png)

A worked change round (problem → change → before/after) is in [evals/reports/round-01-calibration.md](evals/reports/round-01-calibration.md).

### Additional fixed-budget experiment

Run `python scripts/compare_followups.py --equal-budget --seeds 7 8 9 10 11 107 109 113 127 131`. On the last five independent seeds (3,300 proxy sessions), mean Top-1 was 78.33% for random, 78.61% for production and 78.55% for both information gain and expected maximum posterior. The latter had 84.73% retest agreement. Production remains unchanged.

Cached scoring with `--explicit-fill` improved the second historical sample from 154/218 to 157/218 and D3/D5 review from 161/218 to 164/218, entirely through D4. Development data showed two additional predictions on blank D4 items. Runtime flag `CAREERCOMPASS_EXPLICIT_FILL=1` remains off by default pending independent validation.

Build the quick and standard demo with `docker build -f Dockerfile.demo -t career-demo . && docker run --rm -p 8080:8080 career-demo`. Quick and standard modes run offline. A server-side `LLM_API_KEY` enables deep mode, sending open answers and assessment summaries to DeepSeek. The demo allows two parser attempts and one report per session, with 30 attempts per UTC day per instance and a $0.10 estimated spend cutoff. Replacing the container resets local counters unless the budget directory is persisted. Use health path `/api/health`.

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

- [x] Integrate the 22 career illustrations and the orange cat mascot
- [ ] Expand the DeepSeek evaluation beyond the first measured sample
- [x] Evaluate the parser on 60 human-reviewed open answers
- [x] Document [recruitment and admissions sources](docs/career-sources.md) for all 22 directions
- [x] Analyze feedback from 30 participants and 12 retests
- [ ] Calibrate question discrimination with IRT and choose follow-ups by expected information gain
- [x] Deploy the [online demo](https://careercompass-production-24c88804.up.railway.app)

Full specification: [AGENTS.md](AGENTS.md). Every deviation from it is logged in [DECISIONS.md](DECISIONS.md). Contributions: [CONTRIBUTING.md](CONTRIBUTING.md).

Code: MIT. Artwork: see [assets/ip/LICENSE.md](assets/ip/LICENSE.md). Results are for reference only and are not career advice.
