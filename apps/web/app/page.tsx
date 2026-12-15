"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Ping } from "@/components/Ping";
import { Token } from "@/components/Token";
import { TrackLabel } from "@/components/TrackLabel";
import { api, savedSession, type ClassInfo } from "@/lib/api";

const MODES = [
  { mode: "quick", title: "快速试炼", time: "约 3 分钟", note: "18 题左右，结果较粗略" },
  { mode: "standard", title: "标准试炼", time: "约 8 分钟", note: "30 题左右，推荐", primary: true },
  { mode: "deep", title: "深度试炼", time: "约 12 分钟", note: "多两道开放题，需要服务器配置大模型" },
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
    <div className="grid gap-10 lg:grid-cols-[1.1fr_1fr] lg:items-start">
      <section className="grid gap-7 pt-4">
        {deleted && (
          <p role="status" className="rounded-xl border-2 border-ink bg-paper-deep px-3 py-2 text-sm">
            你的答题记录和结果已经删除。
          </p>
        )}
        <Ping>转职季到了，冒险者。回答一些问题，我来帮你找到最适合的转职方向。本科、硕士、博士都可以来。</Ping>
        <h1 className="display text-5xl leading-tight sm:text-6xl">
          码途转职所
          <span className="mt-2 block text-2xl text-ink-soft sm:text-3xl">计算机专业求职方向测评</span>
        </h1>
        <div className="grid gap-3">
          {MODES.map((m) => (
            <Link
              key={m.mode}
              href={`/quest?mode=${m.mode}`}
              className={`sticker flex items-center justify-between gap-4 px-5 py-4 transition-transform active:translate-x-1 active:translate-y-1 ${
                m.primary ? "bg-gold" : ""
              }`}
              style={m.primary ? { background: "var(--color-gold)" } : undefined}
            >
              <span>
                <span className="display block text-2xl">{m.title}</span>
                <span className={`text-sm ${m.primary ? "text-ink" : "text-ink-soft"}`}>{m.note}</span>
              </span>
              <span className="shrink-0 text-sm font-semibold">{m.time}</span>
            </Link>
          ))}
          {resumeId && (
            <Link href="/quest?resume=1" className="link justify-center text-sm">
              继续上次没答完的试炼
            </Link>
          )}
        </div>
        <div className="text-sm leading-relaxed text-ink-soft">
          <p>结果仅供参考，不构成职业建议。答题记录只用于生成你的结果，可以在结果页一键删除。</p>
          <Link href="/about" className="link -ml-1 text-ink">
            了解测评方法
          </Link>
        </div>
      </section>

      <section aria-labelledby="codex" className="sticker p-5">
        <div className="flex items-baseline justify-between">
          <h2 id="codex" className="display text-2xl">
            22 种转职方向
          </h2>
          <Link href="/classes" className="link text-sm">
            查看图鉴
          </Link>
        </div>
        {error && <p className="mt-4 text-sm text-alert">{error}</p>}
        {!classes && !error && <p className="mt-4 text-sm text-ink-soft">正在翻开图鉴……</p>}
        <div className="mt-4 grid gap-4">
          {tracks.map(([name, list]) => (
            <div key={name}>
              <h3 className="mb-2 text-sm font-semibold">
                <TrackLabel name={name} color={list[0].track_color} />
              </h3>
              <ul className="flex flex-wrap gap-2">
                {list.map((c) => (
                  <li key={c.id}>
                    <Link href={`/classes#${c.id}`} title={`${c.name}：${c.ip.name}`} className="block rounded-full">
                      <Token glyph={c.ip.glyph} color={c.ip.main_color} art={c.ip.art} size={44} label={`${c.name}：${c.ip.name}`} />
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
