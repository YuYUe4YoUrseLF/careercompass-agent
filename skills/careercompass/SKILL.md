---
name: careercompass
description: Run the CareerCompass (职向) career-direction assessment for a computer-science student (bachelor, master or PhD) in Chinese, one question at a time, and present the single resulting career direction with its report. Use when the user asks which CS job direction suits them, wants a 求职方向 / 职业方向 测评, or mentions 码途转职所 or CareerCompass.
---

# 职向 CareerCompass 职业方向测评

This skill drives the CareerCompass command line. You relay each question to the user exactly as given and submit the user's own answer. You never answer for the user, never rephrase a question, and never hint at an option.

## Setup (once)

From the repository root:

```bash
uv sync                      # creates .venv with the locked dependencies and installs careercompass
uv run careercompass --help    # check that it works
```

Run every command below from the repository root with `uv run careercompass …`. (If the project's virtual environment is activated, `careercompass …` alone also works.) Every call prints exactly one JSON object.

**Offline mode.** If no LLM API key is configured (no `LLM_API_KEY` in `.env`), add `--offline` to every command. Options such as `--offline` and `--mode` always go **right after the sub-command name, before any other argument**:

```bash
uv run careercompass start --offline --mode standard
uv run careercompass answer --offline <session_id> <question_id> -- <json value>
```

## Loop

1. Start: `uv run careercompass start --mode standard` (or `--mode quick` for about 3 minutes; `--mode deep` needs an LLM key). Keep the returned `session_id`.
2. If the event has a non-empty `notices` list, show each notice to the user once (for example, that deep mode fell back to standard mode).
3. Show the event:
   - `transition`: show `payload.chapter_name` and `payload.text`, then the question in `payload.question`.
   - `question`: show `payload.flavor` (if any), then `payload.statement`, then the options.
   - `clarify`: show `payload.intro`, then `payload.statement`, then the two statements in `payload.options` and ask which one is more like them.
4. Show the options by type, and wait for the user's reply:
   - `likert7`: the seven choices from `payload.scale`, from 完全不像我 (-3) to 完全就是我 (3).
   - `condition`, `scenario`, `clarify`: the option labels, numbered.
   - `rank`: the nine field labels; the user picks three in order of interest.
   - `open`: a free-text answer (they may skip with an empty answer; answers shorter than 15 characters are not scored).
5. Submit exactly what the user chose:
   ```bash
   uv run careercompass answer <session_id> <question_id> -- <json value>
   ```
   The value is JSON after `--`: an integer for likert (`-- -2`), a quoted option value for condition/scenario/clarify (`-- '"master"'`), a list for rank (`-- '["ai","data","game"]'`), a quoted string for open answers (`-- '"我做过……"'`). The `--` lets negative numbers through.
6. If the output has `"type": "error"`, show `message` and the same question again (it is in `current`) and ask the user to answer again.
7. To go back one question: `uv run careercompass back <session_id>`.
8. Repeat from step 2 until the event type is `result`.

## Presenting the result

From the `result` payload, show:

- `role.name`, `role.track_name`, `ip.name` and `ip.catchphrase`
- `gene_code`, `fit_percent`, `confidence`
- every item in `warnings` (for example, a note that the answers looked uniform)
- the report in `payload.report_md` (Markdown), as given
- the disclaimer in `disclaimer`: 结果仅供参考，不构成职业建议。

Show only the single result. Do not speculate about other roles or rankings. To show the result again later: `uv run careercompass result <session_id>`.
