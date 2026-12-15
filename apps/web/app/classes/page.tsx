"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Token } from "@/components/Token";
import { TrackLabel } from "@/components/TrackLabel";
import { api, type ClassInfo } from "@/lib/api";

function Section({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <div className="mt-3">
      <h4 className="font-semibold">{title}</h4>
      <ul className="mt-1 list-disc pl-5">
        {items.map((t) => (
          <li key={t}>{t}</li>
        ))}
      </ul>
    </div>
  );
}

export default function ClassesPage() {
  const [classes, setClasses] = useState<ClassInfo[] | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .classes()
      .then((r) => {
        setClasses(r.classes);
        const hash = window.location.hash.slice(1);
        if (hash && r.classes.some((c) => c.id === hash)) {
          setOpen(hash);
          setTimeout(() => document.getElementById(hash)?.scrollIntoView({ block: "start" }), 150);
        }
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  const groups = classes
    ? classes.reduce<Record<string, ClassInfo[]>>((acc, c) => {
        (acc[c.track_name] ||= []).push(c);
        return acc;
      }, {})
    : {};

  return (
    <div>
      <Link href="/" className="link text-sm">
        回到转职所
      </Link>
      <h1 className="display mt-2 text-4xl">转职图鉴</h1>
      <p className="mt-2 max-w-[60ch] text-ink-soft">6 条赛道，22 种转职方向。每次试炼只会揭晓其中一种。点开卡片查看这个方向的日常、技能和入门任务。</p>
      {error && <p className="mt-6 text-alert">{error}</p>}
      {!classes && !error && <p className="mt-6 text-ink-soft">正在翻开图鉴……</p>}
      <div className="mt-8 grid gap-10">
        {Object.entries(groups).map(([track, list]) => (
          <section key={track} aria-labelledby={`t-${list[0].track}`}>
            <h2 id={`t-${list[0].track}`} className="display mb-4 text-2xl">
              <TrackLabel name={track} color={list[0].track_color} />
            </h2>
            <ul className="grid items-start gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {list.map((c) => {
                const k = c.knowledge;
                const isOpen = open === c.id;
                return (
                  <li key={c.id} id={c.id} className={isOpen ? "sm:col-span-2 lg:col-span-3" : ""}>
                    <button
                      type="button"
                      aria-expanded={isOpen}
                      aria-controls={`k-${c.id}`}
                      onClick={() => setOpen(isOpen ? null : c.id)}
                      className="sticker flex w-full items-start gap-4 p-4 text-left"
                      style={{ borderTop: `6px solid ${c.track_color}` }}
                    >
                      <Token glyph={c.ip.glyph} color={c.ip.main_color} art={c.ip.art} size={56} label={c.ip.name} />
                      <span className="min-w-0">
                        <span className="block font-semibold">{c.name}</span>
                        <span className="block text-sm text-ink-soft">{c.ip.name}</span>
                        <span className="mt-1 block text-sm">「{c.ip.catchphrase}」</span>
                      </span>
                    </button>
                    {isOpen && (
                      <div
                        id={`k-${c.id}`}
                        className="mt-2 grid gap-x-8 rounded-2xl border-2 border-ink bg-[#fffaf0] p-4 text-sm leading-relaxed lg:grid-cols-2"
                      >
                        <div>
                          <p>{k.summary}</p>
                          <p className="mt-3">
                            <span className="font-semibold">细分方向：</span>
                            {c.subfields}
                          </p>
                          <Section title="日常工作" items={k.daily_work} />
                          <Section title="核心技能" items={k.core_skills} />
                        </div>
                        <div>
                          <Section title="成长路径" items={k.growth_path} />
                          <Section title="门槛提示" items={k.thresholds} />
                          <Section title="新手任务" items={k.starter_quests} />
                          <p className="mt-3 text-ink-soft">
                            {c.ip.name} 的招式：{c.ip.skills.join("、")}
                          </p>
                          <p className="mt-1 text-ink-soft">资料更新：{k.updated_at}</p>
                        </div>
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          </section>
        ))}
      </div>
    </div>
  );
}
