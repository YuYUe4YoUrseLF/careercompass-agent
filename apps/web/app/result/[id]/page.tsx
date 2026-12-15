"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Ping } from "@/components/Ping";
import { Report } from "@/components/Report";
import { DimensionBars, ResultCard } from "@/components/ResultCard";
import { api, savedSession, type Result } from "@/lib/api";

export default function ResultPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [r, setR] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);

  useEffect(() => {
    api
      .result(id)
      .then((res) => {
        setR(res);
        savedSession.clear();
      })
      .catch((e: Error) => setError(e.message));
  }, [id]);

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(location.href);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setError("复制失败，请手动复制地址栏中的链接。");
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
      <div className="mx-auto mt-16 max-w-md">
        <Ping>{error}</Ping>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link href="/" className="btn">
            回到首页
          </Link>
          {error.includes("还没有完成") && (
            <Link href={`/quest?s=${encodeURIComponent(id)}`} className="btn btn-gold">
              回去答完
            </Link>
          )}
        </div>
      </div>
    );
  }
  if (!r) return <p className="mt-24 text-center text-ink-soft">正在揭晓你的转职结果……</p>;

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,22rem)_1fr] lg:items-start">
      <aside className="grid gap-6 lg:sticky lg:top-6">
        <ResultCard r={r} />
        <div className="grid grid-cols-2 gap-3">
          {/* the API answers ?download=1 with Content-Disposition: attachment, which works across origins
              (the download attribute is ignored for cross-origin links) */}
          <a className="btn btn-gold col-span-2" href={api.posterDownloadUrl(id)}>
            下载结果海报
          </a>
          <button type="button" className="btn" onClick={copyLink}>
            {copied ? "已复制" : "复制结果链接"}
          </button>
          <Link href="/quest?mode=standard" className="btn">
            再测一次
          </Link>
        </div>
      </aside>

      <section className="grid gap-8">
        {[...r.warnings, ...r.notices].map((w) => (
          <p key={w} className="rounded-xl border-2 border-ink bg-paper-deep px-3 py-2 text-sm">
            {w}
          </p>
        ))}
        <div className="sticker p-5 sm:p-6">
          <h2 className="display mb-4 text-2xl">你的六项属性</h2>
          <DimensionBars r={r} />
          <p className="mt-4 text-sm text-ink-soft">
            最感兴趣的领域：{r.top_interests.map((i) => i.name).join("、")}
          </p>
        </div>

        <div className="sticker p-5 sm:p-7">
          <Report sessionId={id} />
        </div>

        <details className="rounded-2xl border-2 border-dashed border-ink/40 p-4">
          <summary className="flex min-h-11 cursor-pointer items-center font-semibold">Agent 的决策记录</summary>
          <p className="mt-2 text-sm text-ink-soft">
            转职所的 Agent 每一步做了什么决定。其他候选职业只以代号显示，你的回答原文不会出现在这里。
          </p>
          <ol className="mt-3 grid list-decimal gap-1 pl-5 text-sm">
            {r.trace.map((t, i) => (
              <li key={`${i}-${t}`} className="break-words">
                {t}
              </li>
            ))}
          </ol>
        </details>

        <div className="text-sm text-ink-soft">
          <p>{r.disclaimer}</p>
          {!confirmDelete ? (
            <button type="button" className="link mt-1" onClick={() => setConfirmDelete(true)}>
              删除我的答题记录
            </button>
          ) : (
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <span>删除后这个结果链接将无法打开，且不能恢复。</span>
              <button type="button" className="btn" onClick={remove} style={{ borderColor: "var(--color-alert)" }}>
                确认删除
              </button>
              <button type="button" className="link" onClick={() => setConfirmDelete(false)}>
                取消
              </button>
            </div>
          )}
          {error && <p className="mt-2 text-alert">{error}</p>}
        </div>
      </section>
    </div>
  );
}
