import Link from "next/link";

export const metadata = { title: "测评方法 · 码途转职所" };

export default function About() {
  return (
    <article className="mx-auto max-w-[68ch] leading-relaxed">
      <Link href="/" className="text-sm underline">
        回到转职所
      </Link>
      <h1 className="display mt-4 text-4xl">测评是怎么算的</h1>

      <h2 className="display mt-8 text-2xl">三层模型</h2>
      <p className="mt-2">
        你的结果由三部分共同决定：性格倾向（你怎么工作，6 个维度）、兴趣领域（你想做什么，9 个领域）和现实条件（学历阶段、经历、对考公和读博的意愿）。
        意愿是硬门槛，比如你明确不考虑考公，就不会得到「公务员与选调生」；能力只影响匹配度，不会直接排除任何方向。
      </p>

      <h2 className="display mt-8 text-2xl">为什么会追问</h2>
      <p className="mt-2">
        答完核心题后，如果前两名的分数太接近，Agent 会从题库中挑出最能区分它们的一道题来问你，最多 6 次。
        如果你对两道意思相反的题都给出了强烈同意，它也会请你在两句话里选出更像你的一句。
      </p>

      <h2 className="display mt-8 text-2xl">结果为什么唯一</h2>
      <p className="mt-2">
        判定由固定的计分规则完成，同一组答案永远得到同一个结果；大模型只负责写旁白、理解开放题和撰写报告，不参与判定。
        追问结束后仍然难分高下时，会按固定的平局规则决定。
      </p>

      <h2 className="display mt-8 text-2xl">隐私</h2>
      <p className="mt-2">
        答题记录只用于生成你的结果。你可以在结果页删除全部记录，删除后无法恢复。开放题的原文只在深度模式下发送给大模型服务商。
      </p>

      <p className="mt-10 rounded-xl border-2 border-ink bg-paper-deep px-4 py-3">结果仅供参考，不构成职业建议。</p>
    </article>
  );
}
