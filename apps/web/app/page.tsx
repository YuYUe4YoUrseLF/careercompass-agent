"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Token } from "@/components/Token";
import { TrackLabel } from "@/components/TrackLabel";
import { api, savedSession, type ClassInfo } from "@/lib/api";

const POINTS = [
  {
    title: "会追问，而不是只加总",
    text: "答完核心题后，如果两个方向非常接近，职向会挑一道最能区分它们的题再问你；回答前后矛盾时也会请你确认。",
  },
  {
    title: "结果唯一，同样的回答结果不变",
    text: "判定由固定的计分规则完成。大模型只负责引导语、理解开放题和撰写报告，不参与判定。",
  },
  {
    title: "本科、硕士、博士都适用",
    text: "学业阶段、科研与实习经历、读博与考公的意愿都会纳入判断，不会推荐你明确不考虑的方向。",
  },
];

export default function Home() {
  const [classes, setClasses] = useState<ClassInfo[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [resumeId, setResumeId] = useState<string | null>(null);
  const [deleted, setDeleted] = useState(false);

  useEffect(() => {
    setResumeId(savedSession.get());
    setDeleted(new URLSearchParams(window.location.search).get("deleted") === "1");
    api
      .classes()
      .then((r) => setClasses(r.classes))
      .catch((e: Error) => setError(e.message));
  }, []);

  const tracks = classes
    ? Object.entries(
        classes.reduce<Record<string, ClassInfo[]>>((acc, c) => {
          (acc[c.track_name] ||= []).push(c);
          return acc;
        }, {}),
      )
    : [];

  return (
    <>
      <section className="mx-auto max-w-5xl px-5 pb-20 pt-16 text-center sm:pb-28 sm:pt-24">
        {deleted && (
          <p role="status" className="mx-auto mb-8 w-fit rounded-full bg-mist px-4 py-2 text-[14px] text-ink-2">
            你的答题记录和结果已经删除。
          </p>
        )}
        <h1 className="headline text-[40px] sm:text-[64px]">
          找到适合你的
          <br />
          计算机职业方向。
        </h1>
        <p className="mx-auto mt-6 max-w-[32em] text-[19px] leading-relaxed text-ink-2 sm:text-[21px]">
          回答约 30 个问题，职向会从 22 个方向中为你推荐最适合的一个，并给出 30 天行动计划。本科、硕士、博士都适用。
        </p>
        <div className="mt-10 flex flex-wrap items-center justify-center gap-3">
          <Link href="/quest?mode=standard" className="btn btn-primary btn-lg">
            开始测评
          </Link>
          <Link href="/quest?mode=quick" className="btn btn-secondary btn-lg">
            快速版
          </Link>
        </div>
        <p className="mt-4 text-[14px] text-ink-2">标准版约 8 分钟；快速版约 3 分钟，结果更粗略</p>
        <div className="mt-2 flex flex-col items-center text-[14px]">
          {process.env.NEXT_PUBLIC_DEMO === "1" ? (
            <p>演示版仅提供选择题。进度仅限当前浏览器恢复，邀请朋友请分享首页。</p>
          ) : <Link href="/quest?mode=deep" className="link text-balance text-center">
            深度版：多两道开放题，需要配置大模型
          </Link>}
          {resumeId && (
            <Link href="/quest?resume=1" className="link">
              继续上次没有完成的测评
            </Link>
          )}
        </div>
      </section>

      <section aria-labelledby="directions" className="bg-mist">
        <div className="mx-auto max-w-5xl px-5 py-16 sm:py-24">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <h2 id="directions" className="headline text-[32px] sm:text-[40px]">
                22 个方向，6 条赛道。
              </h2>
              <p className="mt-3 max-w-[36em] text-ink-2">
                从大模型、系统到产品、体制内和学术科研。每次测评只为你推荐其中一个。
              </p>
            </div>
            <Link href="/classes" className="link">
              查看全部方向
            </Link>
          </div>
          {error && <p className="mt-8 text-alert">{error}</p>}
          {!classes && !error && <p className="mt-8 text-ink-2">正在加载……</p>}
          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {tracks.map(([name, list]) => (
              <div key={name} className="rounded-[18px] bg-white p-6">
                <h3 className="text-[15px] font-semibold">
                  <TrackLabel name={name} color={list[0].track_color} />
                </h3>
                <ul className="mt-3 grid">
                  {list.map((c) => (
                    <li key={c.id}>
                      <Link href={`/classes#${c.id}`} className="flex min-h-11 items-center gap-3 text-[15px] hover:text-link">
                        <Token glyph={c.ip.glyph} color={c.ip.main_color} art={c.ip.art} size={30} label={c.ip.name} />
                        {c.name}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section aria-labelledby="how" className="mx-auto max-w-5xl px-5 py-16 sm:py-24">
        <h2 id="how" className="headline text-[32px] sm:text-[40px]">
          不只是一份问卷。
        </h2>
        <div className="mt-10 grid gap-10 sm:grid-cols-3">
          {POINTS.map((p) => (
            <div key={p.title}>
              <h3 className="text-[19px] font-semibold tracking-tight">{p.title}</h3>
              <p className="mt-2 text-ink-2">{p.text}</p>
            </div>
          ))}
        </div>
        <p className="mt-8">
          <Link href="/about" className="link">
            了解测评方法和评测结果
          </Link>
        </p>
      </section>
    </>
  );
}
