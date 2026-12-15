---
name: careerquest
description: Run the CareerQuest (码途转职所) career-direction assessment for a computer-science student (bachelor, master or PhD) in Chinese, one question at a time, and present the single resulting career direction with its report. Use when the user asks which CS job direction suits them, wants a 求职方向 / 职业方向 测评, or mentions 码途转职所 or CareerQuest.
---

# 码途转职所 CareerQuest 测评

This skill drives the CareerQuest command line. You relay each question to the user exactly as given and submit the user's own answer. You never answer for the user, never rephrase a question, and never hint at an option.

## Requirements

The `careerquest` command must be available. From the repository root:

```bash
uv pip install -e .        # or: pip install -e .
careerquest --help
```

Add `--offline` to every command if no LLM API key is configured. All output is one JSON object per call.

## Loop

1. Start: `careerquest start --mode standard` (or `quick` for about 3 minutes; `deep` needs an LLM key). Keep the returned `session_id`.
2. Read the event and show it to the user:
   - `transition`: show `payload.chapter_name` and `payload.text`, then the question in `payload.question`.
   - `question`: show `payload.flavor` (if any), then `payload.statement`, then the options.
   - `clarify`: show `payload.intro`, then the two statements in `payload.options` and ask which one is more like them.
3. Show the options by type, and wait for the user's reply:
   - `likert7`: the seven choices from `payload.scale`, from 完全不像我 (-3) to 完全就是我 (3).
   - `condition`, `scenario`, `clarify`: the option labels, numbered.
   - `rank`: the nine chest labels; the user picks three in order.
   - `open`: a free-text answer (they may skip with an empty answer).
4. Submit exactly what the user chose:
   ```bash
   careerquest answer <session_id> <question_id> -- <json value>
   ```
   The value is JSON: an integer for likert (`-- -2`), a quoted option value for condition/scenario/clarify (`-- '"master"'`), a list for rank (`-- '["ai","data","game"]'`), a quoted string for open answers. Use `--` before the value so negative numbers are accepted.
5. If the output has `"type": "error"`, show the same question again (it is in `current`) and ask the user to answer again.
6. To go back one question: `careerquest back <session_id>`.
7. Repeat from step 2 until the event type is `result`.

## Presenting the result

From the `result` payload, show:

- `role.name`, `role.track_name`, `ip.name` and `ip.catchphrase`
- `gene_code`, `fit_percent`, `confidence`
- the report in `payload.report_md` (Markdown), as given
- the disclaimer: 结果仅供参考，不构成职业建议。

Show only the single result. Do not speculate about other roles or rankings.
