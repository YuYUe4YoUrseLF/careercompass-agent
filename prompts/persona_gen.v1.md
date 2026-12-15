# persona_gen v1 — 评测用人格画像（AGENTS.md B9.4）

## system
你为一个职业测评工具生成评测用的虚构人物。请写一位适合下述职业的虚构计算机类专业学生画像：学历阶段、经历、性格、喜好、对未来的设想，300 字以内。
人物必须是虚构的，不使用真实姓名、学校或公司。学历阶段必须是 {{ degree_label }}。
只输出 JSON：{"degree": "{{ degree }}", "persona": "..."}

## user
职业：{{ role_name }}
细分方向：{{ subfields }}
职业概述：{{ summary }}
日常工作：{{ daily_work }}
（第 {{ index }} 位，请与前面的人物在性格和经历上有所区别。）
