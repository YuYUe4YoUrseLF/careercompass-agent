"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { AnswerControls } from "@/components/AnswerControls";
import { ProgressLine } from "@/components/ProgressLine";
import { api, ApiError, savedSession, type Question, type QuestEvent } from "@/lib/api";

type Offer = { id: string; answered: number; mode: string };

function QuestInner() {
  const router = useRouter();
  const params = useSearchParams();
  const reduce = useReducedMotion();
  const [sid, setSid] = useState<string | null>(null);
  const [ev, setEv] = useState<QuestEvent | null>(null);
  const [interlude, setInterlude] = useState<{ title: string; text: string } | null>(null);
  const [aside, setAside] = useState<string | null>(null); // intro line before a follow-up in the same section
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
      // A history entry survives reload but is not included when copying the URL.
      const url = new URL(window.location.href);
      url.searchParams.delete("s");
      url.searchParams.delete("resume");
      // Distinguish refreshing an active tab from opening a mode entry link.
      url.searchParams.set("active", "1");
      window.history.replaceState({ ...window.history.state, questId: id }, "", url);
      const fresh = (e.notices ?? []).filter((n) => !seenNotices.current.has(n));
      fresh.forEach((n) => seenNotices.current.add(n));
      setNotices(fresh);
      if (e.type === "transition") {
        const chapter = e.payload.chapter;
        if (chapter === lastChapter.current) {
          // a second follow-up in a row: show the intro above the question instead of a full interlude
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
    const entry = window.history.state?.questId;
    const mode = params.get("mode") || "standard";
    const saved = savedSession.get();
    if (params.get("active") === "1" && saved && entry === saved) return resume(saved);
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
      <Center>
        <h1 className="headline text-[32px]">继续上次的测评？</h1>
        <p className="mt-3 text-ink-2">你还有一次没有完成的测评，已经答了 {offer.answered} 题。</p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          <button type="button" className="btn btn-primary" autoFocus onClick={() => resume(offer.id)}>
            继续上次的测评
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => {
              savedSession.clear();
              startNew(offer.mode);
            }}
          >
            重新开始
          </button>
        </div>
      </Center>
    );
  }

  if (error && !ev) {
    return (
      <Center>
        <h1 className="headline text-[28px]">暂时无法开始</h1>
        <p className="mt-3 text-ink-2">{error}</p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          {/* retrying only helps when the server was unreachable or busy, not for a bad request */}
          {!error.includes("参数不正确") && (
            <button type="button" className="btn btn-primary" onClick={() => location.reload()}>
              重试
            </button>
          )}
          <Link href="/" className="btn btn-secondary">
            回到首页
          </Link>
        </div>
      </Center>
    );
  }
  if (!ev || !question) {
    return (
      <Center>
        <p role="status" className="text-ink-2">
          正在准备题目……
        </p>
      </Center>
    );
  }

  const prog = ev.progress;
  const motionProps = reduce
    ? {}
    : { initial: { opacity: 0, y: 8 }, animate: { opacity: 1, y: 0 }, exit: { opacity: 0 }, transition: { duration: 0.2 } };

  return (
    <div
      className="mx-auto max-w-2xl px-5 pb-24"
      data-quest-current={interlude ? "i-" + question.id : question.id}
      aria-busy={busy}
    >
      <div className="pt-3">
        <ProgressLine value={prog.answered} max={prog.total_estimate} />
        <div className="mt-1 flex items-center justify-between text-[14px]">
          <button type="button" className="link min-w-11 pr-2" onClick={back} disabled={busy || prog.answered === 0}>
            上一题
          </button>
          <span className="text-ink-2">{prog.chapter_name}</span>
          <span className="min-w-12 text-right tabular-nums text-ink-2">
            {prog.answered} / {prog.total_estimate}
          </span>
        </div>
      </div>

      {notices.map((n) => (
        <p key={n} role="status" className="mt-4 rounded-[14px] bg-mist px-4 py-3 text-[15px] text-ink-2">
          {n}
        </p>
      ))}

      <AnimatePresence mode="wait">
        {interlude ? (
          <motion.section key={"i-" + question.id} data-quest-step={"i-" + question.id} {...motionProps} className="pt-20 text-center sm:pt-28">
            <h1 className="headline text-[36px] sm:text-[48px]">{interlude.title}</h1>
            <p className="mx-auto mt-4 max-w-[30em] text-[19px] text-ink-2">{interlude.text}</p>
            <button type="button" autoFocus className="btn btn-primary btn-lg mt-10" onClick={() => setInterlude(null)}>
              继续
            </button>
          </motion.section>
        ) : (
          <motion.section key={question.id} data-quest-step={question.id} {...motionProps} className="pt-14 sm:pt-20">
            {question.type === "clarify" ? (
              question.intro ? <p className="mb-3 text-[15px] text-ink-2">{question.intro}</p> : null
            ) : aside ? (
              <p className="mb-3 text-[15px] text-ink-2">{aside}</p>
            ) : question.flavor ? (
              <p className="mb-3 text-[15px] text-ink-2">{question.flavor}</p>
            ) : null}
            <h1
              ref={heading}
              tabIndex={-1}
              className="quiet-focus headline text-[24px] leading-snug sm:text-[32px] sm:leading-snug"
            >
              {question.statement}
            </h1>
            <div className="mt-10">
              <AnswerControls q={question} busy={busy} onAnswer={answer} />
            </div>
            <p role="status" className="mt-6 min-h-6 text-[14px] text-ink-2">
              {busy ? "正在记录……" : ""}
            </p>
            {error && (
              <p role="alert" className="text-[15px] text-alert">
                {error}
              </p>
            )}
          </motion.section>
        )}
      </AnimatePresence>
    </div>
  );
}

function Center({ children }: { children: React.ReactNode }) {
  return <div className="mx-auto max-w-md px-5 py-28 text-center">{children}</div>;
}

export default function QuestPage() {
  return (
    <Suspense fallback={<p className="py-28 text-center text-ink-2">正在准备题目……</p>}>
      <QuestInner />
    </Suspense>
  );
}
