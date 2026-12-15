"use client";

import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import { api } from "@/lib/api";

/** Streams the class-change report over SSE. A "reset" event means: discard what arrived, the
 *  server is falling back to the offline report. */
export function Report({ sessionId }: { sessionId: string }) {
  const [text, setText] = useState("");
  const [state, setState] = useState<"loading" | "streaming" | "done" | "error">("loading");

  useEffect(() => {
    const es = new EventSource(api.reportUrl(sessionId));
    es.addEventListener("chunk", (e) => {
      setState("streaming");
      const { text: piece } = JSON.parse((e as MessageEvent).data) as { text: string };
      setText((t) => t + piece);
    });
    es.addEventListener("reset", () => setText(""));
    es.addEventListener("done", () => {
      setState("done");
      es.close();
    });
    es.onerror = () => {
      es.close();
      setState((s) => (s === "done" ? s : "error"));
    };
    return () => es.close();
  }, [sessionId]);

  return (
    <div aria-live="polite" aria-busy={state !== "done"}>
      {state === "loading" && <p className="text-ink-soft">Ping 正在为你撰写转职报告……</p>}
      {state === "error" && !text && <p className="text-alert">报告暂时没能生成。刷新页面可以重试。</p>}
      <div className="report max-w-[68ch]">
        <ReactMarkdown>{text}</ReactMarkdown>
      </div>
    </div>
  );
}
