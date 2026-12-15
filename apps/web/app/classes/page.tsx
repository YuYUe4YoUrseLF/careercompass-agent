"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Token } from "@/components/Token";
import { api, type ClassInfo } from "@/lib/api";

export default function ClassesPage() {
  const [classes, setClasses] = useState<ClassInfo[] | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .classes()
      .then((r) => setClasses(r.classes))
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
      <Link href="/" className="text-sm underline">
        回到转职所
      </Link>
      <h1 className="display mt-4 text-4xl">转职图鉴</h1>
      <p className="mt-2 max-w-[60ch] text-ink-soft">6 条赛道，22 种转职方向。每次试炼只会揭晓其中一种。</p>
      {error && <p className="mt-6 text-alert">{error}</p>}
      <div className="mt-8 grid gap-10">
        {Object.entries(groups).map(([track, list]) => (
          <section key={track} aria-labelledby={`t-${track}`}>
            <h2 id={`t-${track}`} className="display mb-4 text-2xl" style={{ color: list[0].track_color }}>
              {track}
            </h2>
            <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {list.map((c) => (
                <li key={c.id}>
                  <button
                    type="button"
                    aria-expanded={open === c.id}
                    onClick={() => setOpen(open === c.id ? null : c.id)}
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
                  {open === c.id && (
                    <div className="mt-2 rounded-2xl border-2 border-ink bg-[#fffaf0] p-4 text-sm leading-relaxed">
                      <p>{c.knowledge.summary}</p>
                      <p className="mt-2 text-ink-soft">细分方向：{c.subfields}</p>
                      <p className="mt-2 text-ink-soft">技能：{c.ip.skills.join("、")}</p>
                      {c.knowledge.thresholds.length > 0 && (
                        <p className="mt-2 text-ink-soft">门槛提示：{c.knowledge.thresholds.join(" ")}</p>
                      )}
                    </div>
                  )}
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    </div>
  );
}
