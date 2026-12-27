"""Optional conservative lexical evidence for Chinese open answers."""

import re

RULES = {
    "D3": (
        r"独自|独立钻研|一个人(?:写|研究|调试)|埋头|排查故障|调试代码|追踪调用栈",
        r"用户访谈|访谈用户|需求沟通|协调团队|向客户讲解|组织讨论|主持会议|技术分享|给.{1,6}讲解",
    ),
    "D4": (
        r"底层|硬件|内核|驱动程序|操作系统|寄存器|内存管理|基础设施|编译器|缓存一致性|汇编指令",
        r"用户体验|用户界面|交互设计|页面布局|产品原型|业务流程|用户反馈|用户需求|产品设计",
    ),
    "D5": (
        r"专精|深耕|钻深|深入钻研|只做一个方向|精通一门|钻研到底|研究透|吃透",
        r"跨领域|跨学科|全栈|多面手|广泛涉猎|从前端到后端|前后端都|不同领域|多种技术栈",
    ),
}


def explicit_signals(text: str) -> dict[str, tuple[int, str]]:
    evidence = {}
    conflicts = set()
    for clause in re.split(r"[。！？；\n]", text):
        quote = clause.strip()
        if len("".join(quote.split())) < 4:
            continue
        for dim, pair in RULES.items():
            for sign, pattern in zip((-1, 1), pair, strict=True):
                if not re.search(pattern, quote):
                    continue
                if re.search(r"不|没有|拒绝|讨厌|避免|排斥|无需|反感|别再", quote):
                    conflicts.add(dim)
                elif dim in evidence and evidence[dim][0] != sign:
                    conflicts.add(dim)
                else:
                    evidence[dim] = (sign, quote)
    return {k: v for k, v in evidence.items() if k not in conflicts}
