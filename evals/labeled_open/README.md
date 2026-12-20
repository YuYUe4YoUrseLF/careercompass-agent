# 开放题人工标注集（B13.1「开放题解析准确率」）

该指标需要人工标注，Agent 不得自行编造标注。请按以下格式在 `labeled.jsonl` 中写入至少 60 条：

```json
{"id": "lab01", "question_id": "o1", "text": "用户的开放回答原文", "labels": {"D2": 1, "D3": -1}, "interests": ["ai"]}
```

- `labels`：标注者认为这段回答明确体现的维度方向（1 为正极、-1 为负极），没体现的维度不写。
- `interests`：明确体现的兴趣领域。

标注完成后，配置 API Key 并运行 `python evals/run_eval.py --all`，脚本会比较解析器给出的方向与人工标注是否一致（目标 ≥ 85%）。

## 在表格中录入

将 `template.csv` 复制到 `private/answers.csv`。每行填写唯一 ID、真实题号（o1 或 o2）和已脱敏的回答。六个维度按下表填写，证据不足或相互矛盾时留空。兴趣栏填写明确表达的领域，用逗号分隔。

| 维度 | -1 | +1 |
| --- | --- | --- |
| D1 | 稳定 | 闯荡 |
| D2 | 研究 | 应用 |
| D3 | 偏技术对象 | 偏人际协作 |
| D4 | 底层 | 顶层 |
| D5 | 专精 | 广博 |
| D6 | 秩序 | 变化 |

兴趣代码为 ai、systems、product_web、data、security、game、finance、public、research。

- 教学正例。“我想验证一个算法背后的猜想，愿意做对照实验。”可标 D2=-1。仅说算法时不推定其属于 AI。
- 教学反例。“老师让我负责做实验，所以我照做了。”没有表达研究偏好，D2 留空。学位、学校及既往职位也不能自动换算为维度。
- 遇到含混标注时，请另一位标注者依据原句复核。教学例句和模型生成内容不进入正式数据。确认受访者同意且回答已脱敏后再提交给评测服务。

```sh
mkdir -p evals/labeled_open/private
cp evals/labeled_open/template.csv evals/labeled_open/private/answers.csv
# 填写 answers.csv 后运行
python scripts/open_labels.py evals/labeled_open/private/answers.csv --require-60 --output evals/labeled_open/labeled.jsonl
```

工具会检查字段、方向、兴趣值和重复，已有输出文件需先备份。正式评测默认读取生成的 JSONL。保留未经脱敏的原始数据和标注文件在本地。

## 复用已缓存的解析结果

已有逐条预测缓存时，可以直接用标注 CSV 计算对照结果，无需再次调用模型。用 `--reference draft` 标记未复核草案，用 `--reference human-reviewed` 标记至少 60 条经人工复核的标注。原文或题号变化时重新生成对应预测。

```sh
python scripts/score_cached_open_answers.py evals/labeled_open/private/answers_annotated.csv evals/labeled_open/private/deepseek-open-predictions.jsonl --reference human-reviewed
```


## 独立验证

新一轮收集尚未用于开发的参与者回答。用随机参与者 ID，两个开放题保持同一参与者前缀，并按参与者划分开发集和验证集。沿用模板，允许复核者记录「证据不足」或「双向冲突」的原因，并在比较模型之前锁定标签。记录真实作答来源和标注来源。正式评测至少 60 条，原文在获得参与者同意并脱敏后才交给评测服务。

职业推荐反馈可以通过本地表格记录参与者 ID、自主期望方向、Top-3 认可情况、满意度和原因。愿意重测的参与者保留相同 ID，并将两次结果标记为不同轮次。无需收集姓名、联系方式或学校。

`score_cached_open_answers.py` 的 `dimension_diagnostics` 分别统计已标注项命中、漏检、方向错误及空白标注上的预测数。空白混合了证据不足与冲突，现有标注不能据此估计精确率或 F1。若有第二份带相同指纹的缓存，可以通过 `--supplemental-d4` 进行只补缺失 D4 的开发诊断。此选项仅用于离线对照。


## 复现预测

将原文和带标签的表格分别保存。以下命令只读取没有标签的原文表，输出缓存不要提交。

```sh
python scripts/cache_open_predictions.py path/to/raw.csv --cache evals/labeled_open/private/d4-candidate.jsonl \
  --variant d4 --max-usd 0.20 --deepseek-no-thinking
python scripts/score_cached_open_answers.py path/to/annotated.csv \
  evals/labeled_open/private/d4-candidate.jsonl --reference human-reviewed
```

`--variant v1` 跑生产解析器，`--variant v3` 跑此前单独使用的 D4 候选，`--variant d4` 跑产品中的按需补判。按需补判与旧缓存直接合并是两种不同的实验。测试环境可用 `CAREERCOMPASS_D4_SUPPLEMENT=1` 启用补判。

如果有覆盖全部原留空记录的 D4 人工复核表，给计分命令追加 `--d4-review path/to/review.csv`。计分会校验题号、原文、方向和引文，并单独统计复核后仍缺信号的预测。D4 方向精确率按命中数除以已输出的方向数计算，原有总一致率仍以人工标注项为分母。两份原始 CSV 均保留原样。


`--variant d35` 运行在生产解析之后的 D3/D5 复核候选。有可核对的逐字证据才会替换对应维度，复核失败沿用第一轮。新版提示词应先用开发集，达到约定阈值后再对未用于改进的真人样本验证留空误报。

## 报告盲审与真人答卷回收

用 `scripts/prepare_report_review.py` 生成模拟会话的盲审表。只分享工作表，版本映射留在本地私有目录。人工回填后运行 `python scripts/score_human_report_review.py 原表.csv 回收表.csv 版本映射.json`，会校验事实和报告原文并按版本汇总。

真人职业匹配与重测使用标准模式的完整会话。填写匿名编号、轮次、是否同意、看结果前的首选职业、结果页地址末尾的会话编号、是否认可推荐、满意度和可选脱敏反馈。只用本地组织者持有的回收表运行 `python scripts/export_human_sessions.py 回收表.csv --output evals/labeled_open/private/human_sessions.jsonl`。输出不含原始会话编号，也不会提交到仓库。

如果反馈表里记录的是收集者自定义的代号，请另填三列补录表 participant_id、round、session_id，最后一列使用结果页末尾完整的 32 位会话编号。导出时用 `--session-map` 指定补录表，用 `--database` 选择实际生成答卷的测评实例所用数据库。导出器只读数据库。数据库找不到对应的已完成标准模式会话时，认可率和满意度只能作为回收表反馈，不能用来计算职业命中或重测一致率。

收到原测评实例导出的去标识化完整答卷后，使用当前题库同版本执行：

```sh
python scripts/score_human_sessions.py human_sessions.jsonl human_assessment_feedback_done.csv
```

计分只读本地文件。命令拒绝模拟标记和不兼容的导出格式，并逐条核验同意名单、首选方向、完整作答及重放排名。一致后才汇总首测命中与配对重测；题库版本差异需回原实例对应版本处理。此流程验证格式、名单和可重放性，真实收集仍由原实例导出者确认。
