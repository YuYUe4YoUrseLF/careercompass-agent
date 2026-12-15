# CareerQuest (码途转职所)

An RPG-themed career-direction assessment agent for computer-science students (bachelor, master and PhD). In about eight minutes it settles on **exactly one** career direction out of 22, with a character card, a written report and a shareable poster. The product UI is in Chinese.

> Chinese README: [README.md](README.md)

## What makes it an agent rather than a questionnaire

- **Adaptive follow-ups.** After the core questions, if the top two directions are too close, the agent asks the pool question that best separates them; contradictory answers trigger a clarification.
- **Deterministic verdict.** An LLM only narrates, parses open answers (with verbatim quote checks) and writes the report. A pure scoring engine decides, so the same answers always give the same result. A fixed tie-break rule guarantees uniqueness.
- **Three-layer model.** Work style (6 dimensions) × interests (9 domains) × real-world conditions (degree, experience, willingness to take civil-service exams or a PhD). Willingness is a hard gate; ability only adjusts feasibility.
- **Offline first.** Without an API key the whole product still works: bank flavour text, templated reports.
- **Four entry points.** Web app, CLI, MCP server (stdio / Streamable HTTP) and an Agent Skill.

## Evaluation (measured 2026-12-15)

| Check | Result |
| --- | --- |
| Engine vs. independent oracle | 300 random answer sheets identical; follow-up selection and tie-break identical on 160 each |
| Distribution calibration (3 × 10,000 random sheets) | every direction 1.97–9.79% (standard), 1.92–9.71% (quick) |
| Hard gates / determinism | 0 violations in 3,000 sessions / 0 mismatches in 300 |
| Proxy study (simulated respondents, n = 660) | top-1 79.1%, same track 89.2% |
| Persona hit rate, retest stability, report faithfulness, injection resistance | pending (needs an API key) |

The proxy respondents are generated from the role prototypes, so they measure consistency, not real accuracy. The proxy study also shows adaptive follow-ups beating random ones by only 0.5 points; this is recorded as a known issue.

## Quick start

```bash
uv venv && uv pip install -e ".[dev]"
careerquest play --offline                      # play in the terminal
uvicorn apps.api.main:app --port 8000            # API
cd apps/web && pnpm install && pnpm build && pnpm start   # web on :3000
docker compose up --build                        # everything
```

MCP (stdio): run `python -m careerquest.mcp_server` from the project's virtualenv. Tools: `start_quest`, `answer`, `get_result`, `list_classes`.

Full specification: [AGENTS.md](AGENTS.md). Every deviation from it is logged in [DECISIONS.md](DECISIONS.md).

Code: MIT. Artwork: see [assets/ip/LICENSE.md](assets/ip/LICENSE.md). Results are for reference only and are not career advice.
