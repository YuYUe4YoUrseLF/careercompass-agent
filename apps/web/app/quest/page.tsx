"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { AnswerControls } from "@/components/AnswerControls";
import { ExpBar } from "@/components/ExpBar";
import { Ping } from "@/components/Ping";
import { api, ApiError, savedSession, type Question, type QuestEvent } from "@/lib/api";

type Offer = { id: string; answered: number; mode: string };

function QuestInner() {
  const router = useRouter();
  const params = useSearchParams();
  const reduce = useReducedMotion();
  const [sid, setSid] = useState<string | null>(null);
  const [ev, setEv] = useState<QuestEvent | null>(null);
  const [interlude, setInterlude] = useState<{ title: string; text: string } | null>(null);
  const [aside, setAside] = useState<string | null>(null); // Ping's line before a follow-up in the same chapter
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notices, setNotices] = useState<string[]>([]);
  const [offer, setOffer] = useState<Offer | null>(null);
  const started = useRef(false);
  const seenNotices = useRef(new Set<string>());
  const lastChapter = useRef<string | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);

  const accept = useCallback(
    (id: string, e: QuestEvent) => {
      setSid(id);
      savedSession.set(id);
      if (e.type === "result") {
        router.push(`/result/${id}`);
        return;
      }
      // keep the session in the address bar so a refresh or a bookmarked tab resumes it
      if (new URLSearchParams(window.location.search).get("s") !== id) {
        window.history.replaceState(null, "", `/quest?s=${encodeURIComponent(id)}`);
      }
      const fresh = (e.notices ?? []).filter((n) => !seenNotices.current.has(n));
      fresh.forEach((n) => seenNotices.current.add(n));
      setNotices(fresh);
      if (e.type === "transition") {
        const chapter = e.payload.chapter;
        if (chapter === lastChapter.current) {
          // a second follow-up in a row: Ping speaks above the question instead of a full interlude
          setAside(e.payload.text);
          setInterlude(null);
        } else {
          setAside(null);
          setInterlude({ title: e.payload.chapter_name, text: e.payload.text });
        }
        lastChapter.current = chapter;
      } else {
        setAside(null);
        lastChapter.current = e.payload.chapter;
      }
      setEv(e);
    },
    [router],
  );

  const startNew = useCallback(
    (mode: string) => {
      setOffer(null);
      api
        .start(mode)
        .then((r) => accept(r.session_id, r.event))
        .catch((e: Error) => setError(e.message));
    },
    [accept],
  );

  const resume = useCallback(
    (id: string) => {
      setOffer(null);
      api
        .current(id)
        .then((r) => accept(r.session_id, r.event))
        .catch((e: Error) => {
          savedSession.clear();
          setError(e.message);
        });
    },
    [accept],
  );

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const fromUrl = params.get("s");
    const mode = params.get("mode") || "standard";
    if (fromUrl) return resume(fromUrl);
    const saved = savedSession.get();
    if (params.get("resume") === "1" && saved) return resume(saved);
    if (!saved) return startNew(mode);
    // an unfinished quest exists: ask before replacing it
    api
      .current(saved)
      .then((r) => {
        if (r.event.type === "result") {
          savedSession.clear();
          startNew(mode);
        } else {
          setOffer({ id: saved, answered: r.event.progress.answered, mode });
        }
      })
      .catch(() => {
        savedSession.clear();
        startNew(mode);
      });
  }, [params, resume, startNew]);

  const question: Question | null =
    !ev || ev.type === "result" ? null : ev.type === "transition" ? ev.payload.question : ev.payload;

  // move focus to the new question so screen readers announce it
  const qid = question?.id;
  useEffect(() => {
    if (qid && !interlude) heading.current?.focus();
  }, [qid, interlude]);

  async function answer(value: unknown) {
    if (!sid || !question) return;
    setBusy(true);
    setError(null);
    try {
      const r = await api.answer(sid, question.id, value);
      accept(r.session_id, r.event);
    } catch (e) {
      setError((e as Error).message);
      // the question changed elsewhere (another tab) or the quest is over: show the current state
      if (e instanceof ApiError && (e.status === 400 || e.status === 409)) {
        api
          .current(sid)
          .then((r) => accept(r.session_id, r.event))
          .catch(() => undefined);
      }
    } finally {
      setBusy(false);
    }
  }

  async function back() {
    if (!sid) return;
    setBusy(true);
    setError(null);
    try {
      const r = await api.back(sid);
      accept(r.session_id, r.event);
      setInterlude(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (offer) {
    return (
      <div className="mx-auto mt-12 grid max-w-md gap-6">
        <Ping>你还有一场没打完的试炼（已答 {offer.answered} 题）。要接着打，还是重新开始？</Ping>
        <div className="flex flex-wrap gap-3">
          <button type="button" className="btn btn-gold" autoFocus onClick={() => resume(offer.id)}>
            继续上次的试炼
          </button>
          <button
            type="button"
            className="btn"
            onClick={() => {
              savedSession.clear();
              startNew(offer.mode);
            }}
          >
            重新开始
          </button>
        </div>
      </div>
    );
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
    return (
      <p role="status" className="mt-24 text-center text-ink-soft">
        Ping 正在翻找你的登记表……
      </p>
    );
  }

  const prog = ev.progress;
  const motionProps = reduce
    ? {}
    : { initial: { opacity: 0, y: 14 }, animate: { opacity: 1, y: 0 }, exit: { opacity: 0, y: -10 }, transition: { duration: 0.22 } };

  return (
    <div className="mx-auto max-w-2xl">
      <header className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
        <button type="button" className="link text-sm" onClick={back} disabled={busy || prog.answered === 0}>
          上一题
        </button>
        <span className="display text-lg">{prog.chapter_name}</span>
        <ExpBar value={prog.answered} max={prog.total_estimate} />
      </header>

      {notices.map((n) => (
        <p key={n} role="status" className="mt-4 rounded-xl border-2 border-ink bg-paper-deep px-3 py-2 text-sm">
          {n}
        </p>
      ))}

      <AnimatePresence mode="wait">
        {interlude ? (
          <motion.section key={`i-${question.id}`} {...motionProps} className="sticker mt-10 grid gap-6 p-8 text-center">
            <h1 className="display text-4xl">{interlude.title}</h1>
            <Ping>{interlude.text}</Ping>
            <button type="button" autoFocus className="btn btn-gold mx-auto" onClick={() => setInterlude(null)}>
              继续前进
            </button>
          </motion.section>
        ) : (
          <motion.section key={question.id} {...motionProps} className="mt-8 grid gap-6">
            {question.type === "clarify" ? (
              question.intro ? <Ping>{question.intro}</Ping> : null
            ) : aside ? (
              <Ping compact>{aside}</Ping>
            ) : question.flavor ? (
              <Ping compact>{question.flavor}</Ping>
            ) : null}
            <div className="sticker p-5 sm:p-7">
              <h1 ref={heading} tabIndex={-1} className="quiet-focus mb-6 text-xl font-semibold leading-relaxed sm:text-2xl">
                {question.statement}
              </h1>
              <AnswerControls q={question} busy={busy} onAnswer={answer} />
            </div>
            <p role="status" className="min-h-6 text-sm text-ink-soft">
              {busy ? "Ping 正在记录你的选择……" : ""}
            </p>
            {error && (
              <p role="alert" className="text-sm text-alert">
                {error}
              </p>
            )}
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
