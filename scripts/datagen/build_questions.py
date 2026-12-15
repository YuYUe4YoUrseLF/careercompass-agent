"""Generate data/questions/core.yaml and pool.yaml from the spec (AGENTS.md B6)."""

import sys
from pathlib import Path

import yaml

if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
    sys.exit(
        f"usage: python scripts/datagen/{Path(__file__).name} <output folder>   (writes YAML files there, overwriting existing ones)"
    )
OUT = Path(sys.argv[1])
ALL = ["quick", "standard", "deep"]
STD = ["standard", "deep"]
QUICK_CORE = {"c1", "c2", "c3", "c4", "c5", "c6", "c7", "c8", "g1", "g4", "l1", "l4", "t2", "f1", "f4"}


def opt(value, label, **kw):
    d = {"value": value, "label": label}
    d.update({k: v for k, v in kw.items() if v})
    return d


COND = {
    "C1": [
        ("ug_low", "本科大一大二"),
        ("ug_high", "本科大三大四"),
        ("master", "硕士在读"),
        ("phd", "博士在读"),
    ],
    "C2": [
        ("none", "无"),
        ("project", "参与过课题"),
        ("paper", "有论文在投或已发表"),
        ("top_paper", "有顶会顶刊一作"),
    ],
    "C3": [
        ("none", "无"),
        ("personal", "课程或个人项目"),
        ("intern1", "一段实习"),
        ("intern2", "两段以上实习或知名开源贡献"),
    ],
    "C4": [("weak", "薄弱"), ("ok", "一般"), ("solid", "扎实"), ("contest", "竞赛级")],
    "C5": [
        ("preparing", "已在准备"),
        ("serious", "认真考虑过"),
        ("maybe", "可以考虑"),
        ("never", "完全不考虑"),
    ],
    "C6": [
        ("decided", "已确定要读"),
        ("hesitant", "在犹豫"),
        ("lean_no", "倾向不读"),
        ("never", "完全不考虑"),
        ("in_phd", "已在读"),
    ],
    "C7": [("tier1", "一线城市"), ("newtier1", "新一线"), ("hometown", "家乡或指定城市"), ("any", "无所谓")],
    "C8": [("regular", "只接受规律作息"), ("some", "偶尔加班可以"), ("intense", "愿意高强度换高成长")],
}
C8_SCORE = {"regular": -2, "some": 0, "intense": 2}

core = []
prologue = [
    ("c1", "C1", "", "你现在的学业阶段是？"),
    ("c2", "C2", "", "你的研究经历是？"),
    ("c3", "C3", "", "你的工程或实习经历是？"),
    ("c4", "C4", "", "你对自己数学与算法基础的评价是？"),
    ("c5", "C5", "", "你对考公或选调的态度是？"),
    ("c6", "C6", "", "你对读博的态度是？"),
    ("c7", "C7", "", "你更想在哪里扎根？"),
    ("c8", "C8", "", "你对工作强度的接受度是？"),
]
for qid, cid, _flavor, st in prologue:
    q = {
        "id": qid,
        "chapter": "prologue",
        "type": "condition",
        "flavor": "",  # no narrative wrapper since the theme change (DECISIONS.md)
        "statement": st,
        "condition_id": cid,
        "options": [],
        "core": True,
    }
    for v, label in COND[cid]:
        o = opt(v, label)
        if cid == "C8":
            o["score"] = C8_SCORE[v]
        q["options"].append(o)
    if cid == "C8":
        q["loadings"] = {"D1": 0.8}
    core.append(q)


def lk(qid, chapter, _flavor, st, loadings, reverse, disc, core_=True, interest=None):
    q = {
        "id": qid,
        "chapter": chapter,
        "type": "likert7",
        "flavor": "",  # no narrative wrapper since the theme change (DECISIONS.md)
        "statement": st,
        "loadings": loadings,
        "reverse": reverse,
        "discriminates": disc,
        "core": core_,
    }
    if interest:
        q["interest_loadings"] = interest
    return q


core += [
    lk(
        "g1",
        "guild",
        "",
        "一个机会回报很高、失败的可能也很大，我会认真考虑接受它。",
        {"D1": 1.0},
        False,
        ["quant_dev", "agent_dev", "soe_tech", "civil_service"],
    ),
    lk(
        "g2",
        "guild",
        "",
        "我更想要一份五年后大概能看清样子的生活。",
        {"D1": 1.0},
        True,
        ["soe_tech", "bank_tech", "civil_service", "gamedev"],
    ),
    lk(
        "g3",
        "guild",
        "",
        "比起成熟的大公司，我更愿意加入刚起步、变化很快的小团队。",
        {"D1": 0.8, "D6": 0.3},
        False,
        ["agent_dev", "soe_tech"],
    ),
    lk(
        "g4",
        "guild",
        "",
        "任务说明很模糊时，我反而觉得有发挥空间。",
        {"D6": 1.0},
        False,
        ["agent_dev", "qa_sre", "bank_tech"],
    ),
    lk(
        "g5",
        "guild",
        "",
        "有明确流程和审批的工作，让我做起来更安心。",
        {"D6": 1.0},
        True,
        ["qa_sre", "bank_tech", "agent_dev"],
    ),
    lk(
        "g6",
        "guild",
        "",
        "每隔几个月就要学一套新工具，我觉得很带劲。",
        {"D6": 0.8, "D1": 0.2},
        False,
        ["agent_dev", "soe_tech"],
    ),
    lk(
        "l1",
        "library",
        "",
        "一个方法突然有效了，我更想先弄懂为什么，而不是马上用起来。",
        {"D2": 1.0},
        True,
        ["llm_algo", "agent_dev", "phd"],
    ),
    lk(
        "l2",
        "library",
        "",
        "写出别人第二天就能用上的东西，比发表一篇论文更让我兴奋。",
        {"D2": 1.0},
        False,
        ["agent_dev", "phd", "industry_researcher"],
    ),
    lk(
        "l3",
        "library",
        "",
        "我能接受花一两年研究一个问题，即使很久看不到成果。",
        {"D2": 1.0},
        True,
        ["phd", "faculty_postdoc", "agent_dev"],
    ),
    lk(
        "l4",
        "library",
        "",
        "我宁愿成为某个领域最懂的人，也不想什么都会一点。",
        {"D5": 1.0},
        True,
        ["systems", "security", "solution_arch"],
    ),
    lk(
        "l5",
        "library",
        "",
        "我喜欢把不同领域的东西串起来，做出一个完整的作品。",
        {"D5": 1.0},
        False,
        ["solution_arch", "ai_pm", "systems"],
    ),
    lk(
        "l6",
        "library",
        "",
        "一个项目从设计到上线都由我一个人搞定，这种感觉很爽。",
        {"D5": 0.8, "D2": 0.3},
        False,
        ["agent_dev", "frontend", "llm_algo"],
    ),
    lk(
        "t1",
        "tavern",
        "",
        "连续开一下午会，我结束时反而更有精神。",
        {"D3": 1.0},
        False,
        ["pm", "civil_service", "systems"],
    ),
    lk(
        "t2",
        "tavern",
        "",
        "一个人专注写一整天代码，是我理想中的工作日。",
        {"D3": 1.0},
        True,
        ["ai_infra", "systems", "pm", "solution_arch"],
    ),
    lk(
        "t3",
        "tavern",
        "",
        "说服别人接受我的方案，比自己把它实现出来更有成就感。",
        {"D3": 1.0},
        False,
        ["ai_pm", "agent_dev", "solution_arch"],
    ),
    lk(
        "f1",
        "forge",
        "",
        "把一段程序的延迟从 20ms 降到 5ms，会让我开心一整天。",
        {"D4": 1.0},
        True,
        ["ai_infra", "quant_dev", "frontend"],
    ),
    lk(
        "f2",
        "forge",
        "",
        "我很在意一个按钮放在哪里、用户第一眼能不能看懂。",
        {"D4": 1.0},
        False,
        ["frontend", "pm", "backend"],
    ),
    lk(
        "f3",
        "forge",
        "",
        "我好奇按下一个键后，数据在硬件和系统里经历了什么。",
        {"D4": 1.0},
        True,
        ["systems", "ai_infra", "frontend"],
    ),
]
core.append(
    {
        "id": "f4",
        "chapter": "forge",
        "type": "rank",
        "flavor": "",
        "statement": "按兴趣从高到低，选出你最想深入的三个领域。",
        "core": True,
        "options": [
            opt("ai", "人工智能与大模型"),
            opt("systems", "系统与基础设施"),
            opt("product_web", "产品、交互与前端"),
            opt("data", "数据与分析"),
            opt("security", "网络安全"),
            opt("game", "游戏"),
            opt("finance", "金融科技"),
            opt("public", "公共服务与政务"),
            opt("research", "学术研究"),
        ],
    }
)


def sc(qid, chapter, flavor, st, options, disc, core_=True):
    out = []
    for letter, (label, loads) in zip("ABCD", options, strict=False):
        dims = {k: v for k, v in loads.items() if k.startswith("D")}
        ints = {k: v for k, v in loads.items() if not k.startswith("D")}
        out.append(opt(letter, label, loadings=dims, interest_loadings=ints))
    return {
        "id": qid,
        "chapter": chapter,
        "type": "scenario",
        "flavor": "",  # no narrative wrapper since the theme change (DECISIONS.md)
        "statement": st,
        "options": out,
        "discriminates": disc,
        "core": core_,
    }


core += [
    sc(
        "s1",
        "fate",
        "",
        "有人带着一个模糊的需求来找你，你的第一反应是？",
        [
            ("先问清他到底想解决什么问题", {"D3": 0.6, "D4": 0.4}),
            ("先看他现有系统的架构图", {"D3": -0.5, "D4": -0.5}),
            ("直接动手做一个原型", {"D2": 0.6, "D6": 0.4}),
            ("先查阅前人是怎么解决的", {"D2": -0.6, "research": 0.2}),
        ],
        ["pm", "backend", "agent_dev", "phd"],
    ),
    sc(
        "s2",
        "fate",
        "",
        "如果有一年完全自由的时间，你会？",
        [
            ("跟一位导师做前沿课题", {"D2": -0.7, "research": 0.3}),
            ("加入一家快速成长的新公司", {"D1": 0.7, "D6": 0.4}),
            ("备考一场重要考试，换一个稳定的未来", {"D1": -0.8, "D6": -0.3, "public": 0.2}),
            ("独立做一个产品并上线", {"D2": 0.5, "D5": 0.5, "D1": 0.3}),
        ],
        ["phd", "agent_dev", "civil_service", "soe_tech"],
    ),
    sc(
        "s3",
        "fate",
        "",
        "团队项目里，你最常扮演的角色是？",
        [
            ("定方向、协调大家的人", {"D3": 0.7, "D5": 0.3}),
            ("啃最硬核模块的人", {"D3": -0.5, "D5": -0.6, "D4": -0.3}),
            ("把各部分拼起来、保证能跑的人", {"D5": 0.5, "D2": 0.4}),
            ("检查细节、找出问题的人", {"D6": -0.5, "D3": -0.2}),
        ],
        ["pm", "systems", "agent_dev", "qa_sre"],
    ),
]
core += [
    {
        "id": "o1",
        "chapter": "trial",
        "type": "open",
        "flavor": "",
        "statement": "讲一件你做过的、最有成就感的事：你做了什么？最享受的是哪一步？",
        "core": True,
        "modes": ["deep"],
    },
    {
        "id": "o2",
        "chapter": "trial",
        "type": "open",
        "flavor": "",
        "statement": "想象五年后一个普通的周二下午：你在哪里、在做什么、和谁一起？",
        "core": True,
        "modes": ["deep"],
    },
]
AGENT_FLAVOR = {
    "s1",
    "s2",
    "s3",
    "o1",
    "o2",
}  # statements are from the spec, flavors were written by the agent
for q in core:
    q.setdefault("author", "agent" if q["id"] in AGENT_FLAVOR else "spec")
    if "modes" not in q:
        q["modes"] = ALL if q["id"] in QUICK_CORE else STD

# ------------------------------------------------------------------ pool (agent-authored)
P = []
likert_pool = {
    "D1": [
        ("", "我愿意加入一条前景不明、但可能开辟新方向的路线。", False),
        ("", "稳定的收入和可预期的晋升，对我来说比快速成长更重要。", True),
        ("", "我愿意为了一个有前景的机会，去一座陌生的城市重新开始。", False),
        ("", "我更希望先找到安稳的落脚点，再考虑其他可能。", True),
        (
            "",
            "收入波动大但上限高的工作，比收入稳定、可预期的工作更吸引我。",
            False,
        ),
        ("", "我更愿意在一个历史悠久、体系成熟的单位里长期发展。", True),
    ],
    "D2": [
        ("", "读到一篇有意思的论文时，我会忍不住去推导它的公式。", True),
        ("", "我更关心一个方案能不能用，而不是它是否新颖。", False),
        ("", "做实验时，我会追着一个反常现象一直查下去。", True),
        ("", "比起提出新方法，我更喜欢把现有方法用好、用稳。", False),
        ("", "发表论文、在学术圈得到认可，对我很有吸引力。", True),
        ("", "我更喜欢能在几天内看到结果的工作节奏。", False),
    ],
    "D3": [
        ("", "我喜欢向别人讲解技术，并看着对方听懂。", False),
        ("", "比起和客户沟通需求，我更愿意专心解决技术难题。", True),
        ("", "协调好几方的利益、推动大家达成一致，让我很有成就感。", False),
        ("", "我更喜欢通过文档和代码交流，而不是开会。", True),
        ("", "我喜欢和不同背景的人打交道，了解他们的想法。", False),
        ("", "沟通少一些、能整块专注的日子，我的状态最好。", True),
    ],
    "D4": [
        ("", "我喜欢研究内存、缓存、指令这些离硬件更近的东西。", True),
        ("", "我更关心用户看到的效果，而不是底层怎么实现。", False),
        (
            "",
            "让一个模型在同样的显卡上跑得更快，比改进它的效果更吸引我。",
            True,
        ),
        ("", "我会被设计精美的界面和流畅的动画打动。", False),
        ("", "我愿意花时间读操作系统或数据库的源码。", True),
        ("", "我更喜欢思考业务流程该怎么设计，而不是性能怎么优化。", False),
    ],
    "D5": [
        ("", "我的学习计划通常围绕一个方向展开，很少分心到别的领域。", True),
        ("", "我享受同时学习好几种不同的技术栈。", False),
        ("", "我愿意把同一个模块反复打磨，直到成为团队里最懂它的人。", True),
        ("", "比起负责一个模块，我更想对整个系统从头到尾负责。", False),
        ("", "我希望成为大家遇到某类难题时第一个想到的人。", True),
        ("", "遇到问题时，我习惯同时从好几个领域找思路。", False),
    ],
    "D6": [
        ("", "我更愿意待在技术路线频繁更新的领域。", False),
        ("", "我做事习惯先制定详细计划，再严格执行。", True),
        ("", "我喜欢在没有标准答案的问题上探索。", False),
        ("", "我喜欢先把规则弄清楚，再开始动手。", True),
        ("", "我更喜欢需求不断变化、可以边做边调整的项目。", False),
        ("", "我喜欢按部就班、一步一个脚印地推进工作。", True),
    ],
}
for d, items in likert_pool.items():
    for i, (flavor, st, rev) in enumerate(items, start=1):
        P.append(lk(f"p_{d.lower()}_{i:02d}", "followup", flavor, st, {d: 1.0}, rev, [], core_=False))

interest_pool = [
    ("ai", "", "我会主动关注最新的大模型论文和开源项目。"),
    ("systems", "系统与基础设施发出低沉的嗡鸣。", "我对操作系统、网络、分布式系统的原理很感兴趣。"),
    ("product_web", "", "用一个新 App 时，我会琢磨它为什么这样设计。"),
    ("data", "", "我喜欢从一堆数据里分析出有价值的结论。"),
    ("security", "", "看到安全漏洞的分析文章，我会读得津津有味。"),
    ("game", "", "玩游戏时，我常常好奇它是怎么做出来的。"),
    ("finance", "", "我对股票、交易和金融市场的运作方式很感兴趣。"),
    ("public", "", "我会主动关注政务服务、城市治理这类公共事务。"),
    ("research", "", "我享受做研究、把未知问题弄清楚的过程。"),
]
for k, flavor, st in interest_pool:
    q = lk(f"p_int_{k}", "followup", flavor, st, {}, False, [], core_=False, interest={k: 1.0})
    del q["loadings"]
    P.append(q)

P += [
    sc(
        "p_sc_01",
        "followup",
        "",
        "你的项目上线后出了严重故障，你更想做的是？",
        [
            ("第一时间定位根因并修复", {"D4": -0.4, "D3": -0.2}),
            ("建立监控和预案，避免再次发生", {"D6": -0.6}),
            ("安抚受影响的用户并协调各方", {"D3": 0.7}),
            ("复盘后推动架构层面的长期改进", {"D5": 0.4, "D2": 0.2}),
        ],
        [],
        core_=False,
    ),
    sc(
        "p_sc_02",
        "followup",
        "",
        "如果能免费旁听一门课，你会选？",
        [
            ("高级机器学习理论", {"D2": -0.6, "ai": 0.3, "research": 0.2}),
            ("分布式系统实践", {"D4": -0.4, "systems": 0.3}),
            ("用户体验设计", {"D4": 0.6, "D3": 0.3, "product_web": 0.3}),
            ("公共政策与治理", {"D3": 0.3, "public": 0.4}),
        ],
        [],
        core_=False,
    ),
    sc(
        "p_sc_03",
        "followup",
        "",
        "一个模型上线后效果不如预期，你更想？",
        [
            ("去读最新论文，找新方法", {"D2": -0.6}),
            ("分析数据和日志，找出问题", {"D2": 0.2, "data": 0.3}),
            ("优化推理速度和成本", {"D4": -0.6}),
            ("和用户聊聊，重新定义需求", {"D3": 0.6, "D4": 0.4}),
        ],
        [],
        core_=False,
    ),
    sc(
        "p_sc_04",
        "followup",
        "",
        "如果只看工作内容，你最想做哪一件？",
        [
            ("探索一个还没人做过的课题", {"D2": -0.6, "research": 0.3}),
            ("维护一套每天处理海量交易的系统", {"D6": -0.5, "D1": -0.3, "finance": 0.3}),
            ("为一个地区的公共设施做数字化", {"D1": -0.4, "public": 0.3}),
            ("在实验室里协助完成研究项目", {"D2": -0.4, "D1": -0.3, "research": 0.3}),
        ],
        [],
        core_=False,
    ),
    sc(
        "p_sc_05",
        "followup",
        "",
        "被派去和一位重要客户开会，你最期待的是？",
        [
            ("了解他的业务痛点", {"D3": 0.6, "D4": 0.4}),
            ("现场演示一套技术方案", {"D3": 0.5, "D5": 0.5}),
            ("搞清楚他系统的技术细节", {"D3": -0.3, "D4": -0.4}),
            ("把需求带回去，专心把方案做扎实", {"D3": -0.7}),
        ],
        [],
        core_=False,
    ),
    sc(
        "p_sc_06",
        "followup",
        "",
        "做出一项新成果后，你最想接着做什么？",
        [
            ("写成论文，和同行交流", {"D2": -0.5, "research": 0.3}),
            ("把它做成能上线的产品原型", {"D2": 0.5, "ai": 0.2}),
            ("把它训练成更大更强的版本", {"D4": -0.3, "ai": 0.3}),
            ("讲给学生听，带他们继续做", {"D3": 0.6, "research": 0.2}),
        ],
        [],
        core_=False,
    ),
]
for q in P:
    q["modes"] = ALL
    q["author"] = "agent"

OUT.mkdir(parents=True, exist_ok=True)
dump = lambda x: yaml.safe_dump(x, allow_unicode=True, sort_keys=False, width=200)  # noqa: E731
(OUT / "core.yaml").write_text(dump(core), encoding="utf-8")
(OUT / "pool.yaml").write_text(dump(P), encoding="utf-8")
print(len(core), "core,", len(P), "pool (discriminates to be tagged by tag_discriminates.py)")
