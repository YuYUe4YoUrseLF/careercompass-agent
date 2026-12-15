"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { AnswerControls } from "@/components/AnswerControls";
import { ExpBar } from "@/components/ExpBar";
import { Ping } from "@/components/Ping";
import { api, savedSession, type Question, type QuestEvent } from "@/lib/api";

function QuestInner() {
  const router = useRouter();
  const params = useSearchParams();
  const reduce = useReducedMotion();
  const [sid, setSid] = useState<string | null>(null);
  const [ev, setEv] = useState<QuestEvent | null>(null);
  const [interlude, setInterlude] = useState<{ title: string; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notices, setNotices] = useState<string[]>([]);
  const started = useRef(false);

  const accept = useCallback(
    (id: string, e: QuestEvent) => {
      setSid(id);
      savedSession.set(id);
      if (e.type === "result") {
        router.push(`/result/${id}`);
        return;
      }
      if (e.notices?.length) setNotices(e.notices);
      if (e.type === "transition") setInterlude({ title: e.payload.chapter_name, text: e.payload.text });
      setEv(e);
    },
    [router],
  );

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const resume = params.get("resume") === "1" ? savedSession.get() : null;
    const mode = params.get("mode") || "standard";
    (resume ? api.current(resume) : api.start(mode))
      .then((r) => accept(r.session_id, r.event))
      .catch((e: Error) => {
        if (resume) savedSession.clear();
        setError(e.message);
      });
  }, [params, accept]);

  const question: Question | null =
    !ev || ev.type === "result" ? null : ev.type === "transition" ? ev.payload.question : ev.payload;

  async function answer(value: unknown) {
    if (!sid || !question) return;
    setBusy(true);
    setError(null);
    try {
      const r = await api.answer(sid, question.id, value);
      accept(r.session_id, r.event);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function back() {
    if (!sid) return;
    setBusy(true);
    try {
      const r = await api.back(sid);
      setInterlude(null);
      accept(r.session_id, r.event);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (error && !ev) {
    return (
      <div className="mx-auto mt-16 max-w-md">
        <Ping>{error}</Ping>
        <div className="mt-6 flex gap-3">
          <button type="button" className="btn btn-gold" onClick={() => location.reload()}>
            重试
          </button>
          <Link href="/" className="btn">
            回到首页
          </Link>
        </div>
      </div>
    );
  }
  if (!ev || !question) {
    return <p className="mt-24 text-center text-ink-soft">Ping 正在翻找你的登记表……</p>;
  }

  const prog = ev.progress;
  const motionProps = reduce
    ? {}
    : { initial: { opacity: 0, y: 14 }, animate: { opacity: 1, y: 0 }, exit: { opacity: 0, y: -10 }, transition: { duration: 0.22 } };

  return (
    <div className="mx-auto max-w-2xl">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <button type="button" className="text-sm underline disabled:opacity-40" onClick={back} disabled={busy || prog.answered === 0}>
          上一题
        </button>
        <span className="display text-lg">{prog.chapter_name}</span>
        <ExpBar value={prog.answered} max={prog.total_estimate} />
      </header>

      {notices.map((n) => (
        <p key={n} className="mt-4 rounded-xl border-2 border-ink bg-paper-deep px-3 py-2 text-sm">
          {n}
        </p>
      ))}

      <AnimatePresence mode="wait">
        {interlude ? (
          <motion.section key={`i-${interlude.title}`} {...motionProps} className="sticker mt-10 grid gap-6 p-8 text-center">
            <h1 className="display text-4xl">{interlude.title}</h1>
            <Ping>{interlude.text}</Ping>
            <button type="button" autoFocus className="btn btn-gold mx-auto" onClick={() => setInterlude(null)}>
              继续前进
            </button>
          </motion.section>
        ) : (
          <motion.section key={question.id} {...motionProps} className="mt-8 grid gap-6">
            {question.type === "clarify" ? (
              <Ping>{question.intro || "这两句话，哪一句更像你？"}</Ping>
            ) : question.flavor ? (
              <Ping compact>{question.flavor}</Ping>
            ) : null}
            <div className="sticker p-5 sm:p-7">
              <h1 className="mb-6 text-xl font-semibold leading-relaxed sm:text-2xl">{question.statement}</h1>
              <AnswerControls q={question} busy={busy} onAnswer={answer} />
            </div>
            {error && <p className="text-sm text-alert">{error}</p>}
          </motion.section>
        )}
      </AnimatePresence>
    </div>
  );
}

export default function QuestPage() {
  return (
    <Suspense fallback={<p className="mt-24 text-center text-ink-soft">正在打开转职所的大门……</p>}>
      <QuestInner />
    </Suspense>
  );
}
