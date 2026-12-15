"use client";

import { useEffect, useState } from "react";
import { Token } from "@/components/Token";
import { TrackLabel } from "@/components/TrackLabel";
import { api, type ClassInfo } from "@/lib/api";

function Section({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <div className="mt-5">
      <h4 className="text-[15px] font-semibold">{title}</h4>
      <ul className="mt-1.5 list-disc pl-5 text-ink-2">
        {items.map((t) => (
          <li key={t} className="mt-1">
            {t}
          </li>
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
    <>
      <section className="mx-auto max-w-5xl px-5 pb-12 pt-16 sm:pt-20">
        <h1 className="headline text-[40px] sm:text-[56px]">22 个方向</h1>
        <p className="mt-4 max-w-[34em] text-[19px] text-ink-2">
          6 条赛道。点开任意一个方向，看看日常工作、核心技能、成长路径和可以马上开始的入门任务。
        </p>
      </section>
      <div className="bg-mist">
        <div className="mx-auto grid max-w-5xl gap-14 px-5 py-14 sm:py-20">
          {error && <p className="text-alert">{error}</p>}
          {!classes && !error && <p className="text-ink-2">正在加载……</p>}
          {Object.entries(groups).map(([track, list]) => (
            <section key={track} aria-labelledby={`t-${list[0].track}`}>
              <h2 id={`t-${list[0].track}`} className="headline mb-5 text-[24px]">
                <TrackLabel name={track} color={list[0].track_color} />
              </h2>
              <ul className="grid items-start gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {list.map((c) => {
                  const isOpen = open === c.id;
                  return (
                    <li key={c.id} id={c.id} className="scroll-mt-20">
                      <button
                        type="button"
                        data-card
                        aria-expanded={isOpen}
                        aria-controls={`k-${list[0].track}`}
                        onClick={() => setOpen(isOpen ? null : c.id)}
                        className={`flex w-full items-start gap-4 rounded-[18px] bg-white p-5 text-left ring-accent transition-shadow ${
                          isOpen ? "ring-2" : ""
                        }`}
                      >
                        <Token glyph={c.ip.glyph} color={c.ip.main_color} art={c.ip.art} size={48} label={c.ip.name} />
                        <span className="min-w-0 flex-1">
                          <span className="block font-semibold tracking-tight">{c.name}</span>
                          <span className="mt-0.5 block text-[14px] text-ink-2">{c.subfields}</span>
                        </span>
                        <span aria-hidden className={`mt-1 text-ink-2 transition-transform ${isOpen ? "rotate-90" : ""}`}>
                          ›
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
              {/* details open below the track's cards, so no card moves under the pointer or the keyboard focus */}
              <div id={`k-${list[0].track}`} aria-live="polite">
                {list
                  .filter((c) => c.id === open)
                  .map((c) => {
                    const k = c.knowledge;
                    return (
                      <div key={c.id} className="mt-4 grid gap-x-12 rounded-[18px] bg-white px-6 pb-6 pt-1 lg:grid-cols-2">
                        <div>
                          <h3 className="mt-5 text-[19px] font-semibold tracking-tight">{c.name}</h3>
                          <p className="mt-2">{k.summary}</p>
                          <Section title="日常工作" items={k.daily_work} />
                          <Section title="核心技能" items={k.core_skills} />
                        </div>
                        <div>
                          <Section title="成长路径" items={k.growth_path} />
                          <Section title="门槛提示" items={k.thresholds} />
                          <Section title="入门任务" items={k.starter_quests} />
                          <p className="mt-5 text-[14px] text-ink-2">
                            代表形象：{c.ip.name}「{c.ip.catchphrase}」
                            <br />
                            资料更新：{k.updated_at}，以官方公告和招聘要求为准
                          </p>
                        </div>
                      </div>
                    );
                  })}
              </div>
            </section>
          ))}
        </div>
      </div>
    </>
  );
}
