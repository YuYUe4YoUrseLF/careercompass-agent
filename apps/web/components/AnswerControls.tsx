"use client";

import { useState } from "react";
import type { Question } from "@/lib/api";

type Props = { q: Question; busy: boolean; onAnswer: (value: unknown) => void };

/** Open answers shorter than this are not scored (matches the server's MIN_OPEN_CHARS). */
const MIN_OPEN_CHARS = 15;

/** Likert: seven outlined circles, slightly larger at the ends; each cell is a full-width button at
 *  least 44px wide on a 390px phone. The chosen circle fills with the accent while the answer is sent. */
function Likert({ q, busy, onAnswer }: Props) {
  const scale = q.scale ?? [];
  const sizes = [42, 36, 30, 26, 30, 36, 42];
  const [chosen, setChosen] = useState<number | null>(null);
  return (
    <div>
      <div role="group" aria-label={q.statement} className="grid grid-cols-7">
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
              className="group flex h-14 w-full min-w-11 items-center justify-center rounded-full"
            >
              <span
                className={`block rounded-full border-[1.5px] transition-colors duration-150 ${
                  on ? "border-accent bg-accent" : "border-[#86868b] group-hover:bg-mist"
                }`}
                style={{ width: sizes[i], height: sizes[i] }}
              />
            </button>
          );
        })}
      </div>
      <div className="mt-1 flex justify-between text-[14px] text-ink-2">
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
          data-option
          disabled={busy}
          aria-pressed={busy && chosen === o.value}
          onClick={() => {
            setChosen(o.value);
            onAnswer(o.value);
          }}
          className="option"
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

/** Field ranking: pick three in order of interest; tap again to undo. */
function Fields({ q, busy, onAnswer }: Props) {
  const [picked, setPicked] = useState<string[]>([]);
  const need = q.select ?? 3;
  const toggle = (v: string) =>
    setPicked((p) => (p.includes(v) ? p.filter((x) => x !== v) : p.length < need ? [...p, v] : p));
  return (
    <div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {q.options.map((o) => {
          const idx = picked.indexOf(o.value);
          return (
            <button
              key={o.value}
              type="button"
              aria-pressed={idx >= 0}
              disabled={busy}
              onClick={() => toggle(o.value)}
              className="option relative min-h-16 pr-9 text-[15px]"
            >
              <span>{o.label}</span>
              {idx >= 0 && (
                <span
                  aria-hidden
                  className="absolute right-2.5 top-2.5 flex h-5 w-5 items-center justify-center rounded-full bg-accent text-[12px] font-semibold text-white"
                >
                  {idx + 1}
                </span>
              )}
            </button>
          );
        })}
      </div>
      <div className="mt-6 flex items-center justify-between gap-3">
        <span className="text-[14px] text-ink-2" aria-live="polite">
          已选 {picked.length} / {need}
        </span>
        <button
          type="button"
          className="btn btn-primary"
          disabled={busy || picked.length !== need}
          onClick={() => onAnswer(picked)}
        >
          确认这三个领域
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
      {process.env.NEXT_PUBLIC_DEMO === "1" && (
        <p className="mb-3 text-[14px] text-ink-2">提交后由 DeepSeek 解析回答并生成报告。请隐去姓名、联系方式等信息。每份测评最多解析两次，重答也计入次数。</p>
      )}
      <label htmlFor={`open-${q.id}`} className="sr-only">
        你的回答
      </label>
      <textarea
        id={`open-${q.id}`}
        value={text}
        maxLength={max}
        rows={6}
        aria-describedby={`open-hint-${q.id}`}
        onChange={(e) => setText(e.target.value)}
        placeholder="写几句就好，越具体越准确。"
        className="w-full rounded-[14px] border border-line bg-white p-4 leading-relaxed outline-none transition-colors focus:border-accent"
      />
      <p id={`open-hint-${q.id}`} className="mt-2 text-[14px] text-ink-2" aria-live="polite">
        {short
          ? `已写 ${len} 字。少于 ${MIN_OPEN_CHARS} 字的回答不会计入结果，可以再多写几句。`
          : `已写 ${len} 字。至少 ${MIN_OPEN_CHARS} 字才会计入结果；不想写可以跳过。`}
      </p>
      <div className="mt-4 flex items-center justify-between gap-3">
        <button type="button" className="link text-[15px]" disabled={busy} onClick={() => onAnswer("")}>
          跳过这题
        </button>
        <button type="button" className="btn btn-primary" disabled={busy || !text.trim()} onClick={() => onAnswer(text)}>
          {busy ? "正在理解你的回答……" : "提交"}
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
      return <Fields key={props.q.id} {...props} />;
    case "open":
      return <OpenText key={props.q.id} {...props} />;
    default:
      return <Choices key={props.q.id} {...props} />;
  }
}
