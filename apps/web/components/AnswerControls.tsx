"use client";

import { useState } from "react";
import type { Question } from "@/lib/api";

type Props = { q: Question; busy: boolean; onAnswer: (value: unknown) => void };

/** Open answers shorter than this are not scored (matches the server's MIN_OPEN_CHARS). */
const MIN_OPEN_CHARS = 15;

/** Likert: seven circles in a 7-column grid (fits a 320px card), largest at both ends, labels only at the ends.
 *  Every cell is a full-width button at least 44px tall; the chosen circle stays filled while the answer is sent. */
function Likert({ q, busy, onAnswer }: Props) {
  const scale = q.scale ?? [];
  const sizes = [40, 34, 28, 24, 28, 34, 40];
  const [chosen, setChosen] = useState<number | null>(null);
  return (
    <div>
      <div role="group" aria-label={q.statement} className="grid grid-cols-7 gap-0.5 sm:gap-2">
        {scale.map((s, i) => {
          const on = chosen === s.value && busy;
          return (
            <button
              key={s.value}
              type="button"
              aria-label={s.label}
              aria-pressed={on}
              title={s.label}
              disabled={busy}
              onClick={() => {
                setChosen(s.value);
                onAnswer(s.value);
              }}
              className="flex h-12 w-full min-w-0 items-center justify-center rounded-full"
            >
              <span
                className="block rounded-full border-2 border-ink transition-transform hover:scale-110"
                style={{
                  width: sizes[i],
                  height: sizes[i],
                  background: on ? "var(--color-ink)" : s.value < 0 ? "#cfc6e4" : s.value > 0 ? "#f3d68a" : "#fffaf0",
                }}
              />
            </button>
          );
        })}
      </div>
      <div className="mt-2 flex justify-between text-sm text-ink-soft">
        <span>完全不像我</span>
        <span>完全就是我</span>
      </div>
    </div>
  );
}

function Choices({ q, busy, onAnswer }: Props) {
  const [chosen, setChosen] = useState<string | null>(null);
  return (
    <div className="grid gap-3">
      {q.options.map((o) => (
        <button
          key={o.value}
          type="button"
          disabled={busy}
          aria-pressed={busy && chosen === o.value}
          onClick={() => {
            setChosen(o.value);
            onAnswer(o.value);
          }}
          className="btn justify-start rounded-2xl text-left font-normal"
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** Treasure chests: pick three in order; tap again to undo. */
function Chests({ q, busy, onAnswer }: Props) {
  const [picked, setPicked] = useState<string[]>([]);
  const need = q.select ?? 3;
  const toggle = (v: string) =>
    setPicked((p) => (p.includes(v) ? p.filter((x) => x !== v) : p.length < need ? [...p, v] : p));
  return (
    <div>
      <div className="grid grid-cols-3 gap-2 sm:gap-3">
        {q.options.map((o) => {
          const idx = picked.indexOf(o.value);
          return (
            <button
              key={o.value}
              type="button"
              aria-pressed={idx >= 0}
              disabled={busy}
              onClick={() => toggle(o.value)}
              className={`relative min-h-20 rounded-2xl border-2 border-ink p-2 text-sm leading-snug transition-colors ${
                idx >= 0 ? "bg-gold" : "bg-[#fffaf0]"
              }`}
            >
              {idx >= 0 && (
                <span
                  aria-hidden
                  className="absolute -right-2 -top-2 flex h-7 w-7 items-center justify-center rounded-full border-2 border-ink bg-ink text-sm font-bold text-paper"
                >
                  {idx + 1}
                </span>
              )}
              {o.label}
            </button>
          );
        })}
      </div>
      <div className="mt-4 flex items-center justify-between gap-3">
        <span className="text-sm text-ink-soft" aria-live="polite">
          已选 {picked.length} / {need}
        </span>
        <button
          type="button"
          className="btn btn-gold"
          disabled={busy || picked.length !== need}
          onClick={() => onAnswer(picked)}
        >
          打开这三个宝箱
        </button>
      </div>
    </div>
  );
}

function OpenText({ q, busy, onAnswer }: Props) {
  const [text, setText] = useState("");
  const max = q.max_length ?? 2000;
  const len = [...text.trim()].length;
  const short = len > 0 && len < MIN_OPEN_CHARS;
  return (
    <div>
      <label htmlFor={`open-${q.id}`} className="sr-only">
        你的回答
      </label>
      <textarea
        id={`open-${q.id}`}
        value={text}
        maxLength={max}
        rows={5}
        aria-describedby={`open-hint-${q.id}`}
        onChange={(e) => setText(e.target.value)}
        placeholder="写几句就好，越具体越准。"
        className="w-full rounded-2xl border-2 border-ink bg-[#fffaf0] p-3 leading-relaxed"
      />
      <p id={`open-hint-${q.id}`} className="mt-1 text-sm text-ink-soft" aria-live="polite">
        {short
          ? `已写 ${len} 字。少于 ${MIN_OPEN_CHARS} 字的回答不会计入结果，可以再多写几句。`
          : `已写 ${len} 字。至少 ${MIN_OPEN_CHARS} 字才会计入结果；不想写可以跳过。`}
      </p>
      <div className="mt-2 flex items-center justify-between gap-3">
        <button type="button" className="link text-sm text-ink-soft" disabled={busy} onClick={() => onAnswer("")}>
          跳过这题
        </button>
        <button type="button" className="btn btn-gold" disabled={busy || !text.trim()} onClick={() => onAnswer(text)}>
          {busy ? "Ping 正在读你的回答……" : "提交回答"}
        </button>
      </div>
    </div>
  );
}

export function AnswerControls(props: Props) {
  switch (props.q.type) {
    case "likert7":
      return <Likert key={props.q.id} {...props} />;
    case "rank":
      return <Chests key={props.q.id} {...props} />;
    case "open":
      return <OpenText key={props.q.id} {...props} />;
    default:
      return <Choices key={props.q.id} {...props} />;
  }
}
