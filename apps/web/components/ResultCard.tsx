"use client";

import { motion, useReducedMotion } from "framer-motion";
import type { Result } from "@/lib/api";
import { Token } from "./Token";
import { TrackLabel } from "./TrackLabel";

/** The class card. Flips once from its back (the guild crest) to its face: the page's single reveal. */
export function ResultCard({ r }: { r: Result }) {
  const reduce = useReducedMotion();
  return (
    <div className="mx-auto w-full max-w-sm [perspective:1200px]">
      <motion.div
        initial={reduce ? false : { rotateY: 180 }}
        animate={{ rotateY: 0 }}
        transition={{ duration: 0.9, ease: [0.2, 0.7, 0.2, 1], delay: 0.2 }}
        className="relative [transform-style:preserve-3d]"
      >
        {/* face */}
        <article
          className="rounded-[22px] border-2 border-ink p-2 shadow-[6px_7px_0_var(--color-ink)] [backface-visibility:hidden]"
          style={{ background: r.role.track_color }}
        >
          <div className="rounded-[16px] bg-[#fffaf0] px-5 pb-6 pt-5 text-center">
            <p className="text-sm font-semibold">
              <TrackLabel name={r.role.track_name} color={r.role.track_color} />
            </p>
            <div className="my-4 flex justify-center">
              <Token glyph={r.ip.glyph} color={r.ip.main_color} art={r.ip.art} size={168} label={r.ip.name} />
            </div>
            <h1 className="display text-3xl leading-snug">{r.role.name}</h1>
            <p className="mt-1 text-ink-soft">{r.ip.name}</p>
            <p className="mt-3 text-[15px]">「{r.ip.catchphrase}」</p>
            <dl className="mt-5 grid grid-cols-3 gap-2 border-t-2 border-dashed border-ink/25 pt-4 text-center">
              <div>
                <dt className="text-xs text-ink-soft">基因码</dt>
                <dd className="pixel text-lg">{r.gene_code}</dd>
              </div>
              <div>
                <dt className="text-xs text-ink-soft">契合度</dt>
                <dd className="pixel text-lg">{r.fit_percent}%</dd>
              </div>
              <div>
                <dt className="text-xs text-ink-soft">把握</dt>
                <dd className="text-sm font-semibold">{r.confidence}</dd>
              </div>
            </dl>
          </div>
        </article>
        {/* back */}
        <div
          aria-hidden
          className="absolute inset-0 flex items-center justify-center rounded-[22px] border-2 border-ink bg-ink [backface-visibility:hidden] [transform:rotateY(180deg)]"
        >
          <span className="display text-6xl text-gold">转职</span>
        </div>
      </motion.div>
    </div>
  );
}

export function DimensionBars({ r }: { r: Result }) {
  return (
    <ul className="grid gap-3">
      {r.dimensions.map((d) => {
        const pct = Math.round(Math.abs(d.value) * 50);
        return (
          <li key={d.id} className="grid grid-cols-[3.5rem_1fr_3.5rem] items-center gap-2 text-sm">
            <span className="text-right text-ink-soft">{d.neg}</span>
            <span
              className="relative h-3 rounded-full border-2 border-ink bg-paper-deep"
              role="img"
              aria-label={`${d.name}：${d.value >= 0 ? d.pos : d.neg} ${Math.round(Math.abs(d.value) * 100)}%`}
            >
              <span className="absolute left-1/2 top-[-6px] h-5 w-[2px] bg-ink" aria-hidden />
              <span
                className="absolute top-0 h-full rounded-full"
                style={{
                  background: r.role.track_color,
                  width: `${pct}%`,
                  left: d.value >= 0 ? "50%" : `${50 - pct}%`,
                }}
              />
            </span>
            <span className="text-ink-soft">{d.pos}</span>
          </li>
        );
      })}
    </ul>
  );
}
