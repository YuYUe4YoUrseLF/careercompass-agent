import Link from "next/link";

export const metadata = { title: "测评方法 · 码途转职所" };

export default function About() {
  return (
    <article className="mx-auto max-w-[68ch] leading-relaxed">
      <Link href="/" className="link text-sm">
        回到转职所
      </Link>
      <h1 className="display mt-2 text-4xl">测评是怎么算的</h1>

      <h2 className="display mt-8 text-2xl">三层模型</h2>
      <p className="mt-2">
        你的结果由三部分共同决定：性格倾向（你怎么工作，6 个维度）、兴趣领域（你想做什么，9 个领域）和现实条件（学历阶段、科研经历、对考公和读博的意愿等）。
      </p>
      <p className="mt-2">
        现实条件里有两类硬门槛：一是你的意愿，比如你明确不考虑考公，就不会得到「公务员与选调生」；二是学历阶段，比如「高校教职与博士后」只对博士生开放，已在读博的同学不会再被推荐「继续读博深造」。其余条件（例如有没有论文、实习）只影响匹配度，不会直接排除任何方向。
      </p>

      <h2 className="display mt-8 text-2xl">为什么会追问</h2>
      <p className="mt-2">
        答完核心题后，如果前两名的分数太接近，Agent 会从题库中挑出最能区分它们的一道题来问你。标准和深度模式最多追问 6 次，快速模式最多 3 次。如果你对两道意思相反的题都给出了强烈同意，它也会请你在两句话里选出更像你的一句。
      </p>

      <h2 className="display mt-8 text-2xl">结果为什么唯一</h2>
      <p className="mt-2">
        判定由固定的计分规则完成，同一组答案永远得到同一个结果；大模型只负责写旁白、理解开放题和撰写报告，不参与判定。追问结束后仍然难分高下时，会按固定的平局规则决定。
      </p>

      <h2 className="display mt-8 text-2xl">评测结果</h2>
      <p className="mt-2">以下数字来自项目仓库中的自动评测（2026 年 12 月 15 日运行）：</p>
      <ul className="mt-2 list-disc pl-5">
        <li>计分引擎与一份独立编写的参考实现逐项比对，300 份随机答卷结果完全一致。</li>
        <li>3 万份随机答卷中，每个方向在有资格获得它的答卷里占 1.9%–9.8%，没有方向被冷落或独占。</li>
        <li>3000 次随机测评中，被硬门槛排除的方向一次也没有胜出；300 次重算结果全部一致。</li>
        <li>
          用「职业原型加随机噪声」模拟的作答者，有 79.1% 测回了原型对应的方向，89.2% 落在同一赛道。这只说明算法前后一致，不等于对真人的准确率。
        </li>
      </ul>
      <p className="mt-2">
        用大模型生成的虚拟人格测试命中率、重测稳定性和报告忠实度的评测脚本已经写好，尚未运行，没有结果之前这里不写数字。
      </p>

      <h2 className="display mt-8 text-2xl">隐私</h2>
      <p className="mt-2">
        答题记录只用于生成你的结果。你可以在结果页删除全部记录，删除后无法恢复。开放题的原文只在深度模式下发送给大模型服务商。
      </p>

      <p className="mt-10 rounded-xl border-2 border-ink bg-paper-deep px-4 py-3">结果仅供参考，不构成职业建议。</p>
    </article>
  );
}
