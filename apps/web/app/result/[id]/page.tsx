"use client";

import { motion, useReducedMotion } from "framer-motion";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Report } from "@/components/Report";
import { Token } from "@/components/Token";
import { TrackLabel } from "@/components/TrackLabel";
import { api, savedSession, type Result } from "@/lib/api";

function Stat({ label, value, mono = false }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="flex flex-col-reverse">
      <dt className="mt-1 text-[14px] text-ink-2">{label}</dt>
      <dd className={`text-[28px] font-semibold tracking-tight sm:text-[34px] ${mono ? "tabular-nums" : ""}`}>{value}</dd>
    </div>
  );
}

function Dimensions({ r }: { r: Result }) {
  return (
    <ul className="grid gap-5">
      {r.dimensions.map((d) => {
        const pct = Math.round(Math.abs(d.value) * 50);
        return (
          <li key={d.id}>
            <div className="flex justify-between text-[14px] text-ink-2">
              <span className={d.value < 0 ? "font-medium text-ink" : ""}>{d.neg}</span>
              <span className={d.value >= 0 ? "font-medium text-ink" : ""}>{d.pos}</span>
            </div>
            <div
              className="relative mt-2 h-1.5 rounded-full bg-fill"
              role="img"
              aria-label={`${d.name}：偏向「${d.value >= 0 ? d.pos : d.neg}」，强度 ${Math.round(Math.abs(d.value) * 100)}%`}
            >
              <span aria-hidden className="absolute left-1/2 top-[-3px] h-3 w-px bg-line" />
              <span
                aria-hidden
                className="absolute top-0 h-full rounded-full bg-ink"
                style={{ width: `${pct}%`, left: d.value >= 0 ? "50%" : `${50 - pct}%` }}
              />
            </div>
          </li>
        );
      })}
    </ul>
  );
}

export default function ResultPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const reduce = useReducedMotion();
  const [r, setR] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const deleteButton = useRef<HTMLButtonElement>(null);
  const confirmButton = useRef<HTMLButtonElement>(null);
  const firstRender = useRef(true);

  useEffect(() => {
    api
      .result(id)
      .then((res) => {
        setR(res);
        savedSession.clear();
      })
      .catch((e: Error) => setError(e.message));
  }, [id]);

  // keep keyboard focus on the delete controls when they swap
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    (confirmDelete ? confirmButton.current : deleteButton.current)?.focus();
  }, [confirmDelete]);

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(process.env.NEXT_PUBLIC_DEMO === "1" ? location.origin + "/" : location.href);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setError("复制失败，请重试。");
    }
  }

  async function remove() {
    try {
      await api.remove(id);
      router.push("/?deleted=1");
    } catch (e) {
      setError((e as Error).message);
    }
  }

  if (error && !r) {
    return (
      <div className="mx-auto max-w-md px-5 py-28 text-center">
        <h1 className="headline text-[28px]">无法打开这份结果</h1>
        <p className="mt-3 text-ink-2">{error}</p>
        <div className="mt-8 flex flex-wrap justify-center gap-3">
          {error.includes("还没有完成") && (
            <Link href="/quest?resume=1" className="btn btn-primary">
              回去答完
            </Link>
          )}
          <Link href="/" className="btn btn-secondary">
            回到首页
          </Link>
        </div>
      </div>
    );
  }
  if (!r) {
    return (
      <p role="status" className="py-28 text-center text-ink-2">
        正在生成你的结果……
      </p>
    );
  }

  return (
    <>
      <section className="mx-auto max-w-3xl px-5 pb-16 pt-14 text-center sm:pb-20 sm:pt-20">
        <motion.div
          initial={reduce ? false : { opacity: 0, y: 16, scale: 0.98 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ duration: 0.7, ease: [0.2, 0.7, 0.2, 1] }}
        >
          <p className="text-[15px] text-ink-2">你的方向</p>
          <div className="mt-6 flex justify-center">
            <Token glyph={r.ip.glyph} color={r.ip.main_color} art={r.ip.art} size={148} label={r.ip.name} />
          </div>
          <h1 className="headline mt-6 text-[40px] sm:text-[56px]">{r.role.name}</h1>
          <p className="mt-3 text-[15px] text-ink-2">
            <TrackLabel name={r.role.track_name} color={r.role.track_color} />
            <span className="mx-2">·</span>
            {r.ip.name}
          </p>
          <p className="mx-auto mt-5 max-w-[30em] text-[19px] text-ink-2">「{r.ip.catchphrase}」</p>
        </motion.div>

        <dl className="mx-auto mt-12 grid max-w-xl grid-cols-3 gap-4 border-y border-line/70 py-6">
          <Stat label="契合度" value={`${r.fit_percent}%`} mono />
          <Stat label="风格代码" value={r.gene_code} mono />
          <Stat label="置信度" value={r.confidence.replace("（经追问确定）", "")} />
        </dl>
        {r.confidence.includes("经追问") && <p className="mt-3 text-[13px] text-ink-2">置信度在追问后确定</p>}

        <div className="mt-10 flex flex-wrap items-center justify-center gap-3">
          {/* the API answers ?download=1 with Content-Disposition: attachment, which works across origins */}
          <a className="btn btn-primary" href={api.posterDownloadUrl(id)}>
            下载结果海报
          </a>
          <button type="button" className="btn btn-secondary" onClick={copyLink}>
            {copied ? "已复制" : process.env.NEXT_PUBLIC_DEMO === "1" ? "复制测评首页链接" : "复制结果链接"}
          </button>
        </div>
        <p className="mt-2">
          <Link href="/quest?mode=standard" className="link text-[15px]">
            重新测评
          </Link>
        </p>
      </section>

      {[...r.warnings, ...r.notices].length > 0 && (
        <div className="mx-auto mb-10 grid max-w-3xl gap-2 px-5">
          {[...r.warnings, ...r.notices].map((w) => (
            <p key={w} className="rounded-[14px] bg-mist px-4 py-3 text-[15px] text-ink-2">
              {w}
            </p>
          ))}
        </div>
      )}

      <section aria-labelledby="dims" className="bg-mist">
        <div className="mx-auto grid max-w-3xl gap-10 px-5 py-16 sm:grid-cols-[1fr_1.2fr] sm:py-20">
          <div>
            <h2 id="dims" className="headline text-[28px]">
              你的工作倾向
            </h2>
            <p className="mt-3 text-ink-2">六个维度上你更靠近哪一端。没有好坏之分，只是不同的工作方式。</p>
            <p className="mt-6 text-[15px] text-ink-2">
              最感兴趣的领域
              <span className="mt-1 block text-[17px] font-medium text-ink">
                {r.top_interests.map((i) => i.name).join("、")}
              </span>
            </p>
          </div>
          <Dimensions r={r} />
        </div>
      </section>

      <section aria-label="方向报告" className="mx-auto max-w-3xl px-5 py-16 sm:py-20">
        <Report sessionId={id} />
      </section>

      <section className="mx-auto max-w-3xl px-5 pb-20">
        <details className="group border-t border-line/70 pt-4">
          <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between font-medium">
            Agent 的决策记录
            <span aria-hidden className="text-ink-2 transition-transform group-open:rotate-90">
              ›
            </span>
          </summary>
          <p className="mt-2 text-[14px] text-ink-2">
            职向的 Agent 每一步做了什么决定。其他候选方向只以代号显示，你的回答原文不会出现在这里。
          </p>
          <ol className="mt-4 grid list-decimal gap-1.5 pl-5 text-[15px] text-ink-2">
            {r.trace.map((t, i) => (
              <li key={`${i}-${t}`} className="break-words">
                {t}
              </li>
            ))}
          </ol>
        </details>

        <div className="mt-10 border-t border-line/70 pt-6 text-[14px] text-ink-2">
          {!confirmDelete ? (
            <button ref={deleteButton} type="button" className="link" onClick={() => setConfirmDelete(true)}>
              删除我的答题记录
            </button>
          ) : (
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <span>删除后这个结果链接将无法打开，且不能恢复。</span>
              <button ref={confirmButton} type="button" className="btn btn-secondary text-alert" onClick={remove}>
                确认删除
              </button>
              <button type="button" className="link min-w-11 justify-center px-2" onClick={() => setConfirmDelete(false)}>
                取消
              </button>
            </div>
          )}
          {error && <p className="mt-2 text-alert">{error}</p>}
        </div>
      </section>
    </>
  );
}
