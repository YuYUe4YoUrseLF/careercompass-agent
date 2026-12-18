# 正式美术批量交接

`batch-prompts.jsonl` 包含 22 个职业角色和橘猫各一条完整提示词。字段 `output` 指定放回仓库的 PNG 路径。先出橘猫，将选中的全身图作为其他角色的风格参考。使用支持按行导入的工具时，将提示词、负向提示、参考图和尺寸字段映射到该工具。生成前确认服务条款允许按 [资产许可](LICENSE.md) 发布。

```sh
python scripts/process_assets.py batch
# 把选中的 PNG 放到各行 output 指定的位置
python scripts/process_assets.py process
python scripts/check_assets.py --strict
```

逐张检查边缘、道具、裁切和尺寸。Web 与海报会选用通过资产流程落盘的图。发布正式图后，将 README 头像引用改为对应的 `assets/ip/avatar/<id>.png`。
