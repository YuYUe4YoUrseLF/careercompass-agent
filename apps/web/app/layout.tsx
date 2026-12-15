import type { Metadata, Viewport } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "职向 CareerCompass · 计算机职业方向测评",
  description: "回答约 30 个问题，从 22 个计算机职业方向中找到最适合你的一个，并获得 30 天行动计划。",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#ffffff",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body>
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 btn btn-secondary"
        >
          跳到正文
        </a>
        <header className="sticky top-0 z-40 border-b border-black/5 bg-white/80 backdrop-blur-xl backdrop-saturate-150">
          <nav aria-label="主导航" className="mx-auto flex h-12 max-w-5xl items-center justify-between px-5">
            <Link href="/" className="flex min-h-11 items-center gap-2 font-semibold tracking-tight">
              <svg aria-hidden width="18" height="18" viewBox="0 0 20 20" className="text-ink">
                <circle cx="10" cy="10" r="8.5" fill="none" stroke="currentColor" strokeWidth="1.6" />
                <path d="M12.8 7.2 11 11 7.2 12.8 9 9z" fill="currentColor" />
              </svg>
              职向
            </Link>
            <div className="flex items-center gap-5 text-[14px] text-ink-2">
              <Link href="/classes" className="flex min-h-11 items-center hover:text-ink">
                方向一览
              </Link>
              <Link href="/about" className="flex min-h-11 items-center hover:text-ink">
                测评方法
              </Link>
            </div>
          </nav>
        </header>
        <main id="main">{children}</main>
        <footer className="border-t border-line/60 bg-mist">
          <div className="mx-auto max-w-5xl px-5 py-6 text-[12px] leading-relaxed text-ink-2">
            <p>结果仅供参考，不构成职业建议。职业信息以官方公告和招聘要求为准。</p>
            <p className="mt-1">职向 CareerCompass · 开源项目，代码采用 MIT 许可</p>
          </div>
        </footer>
      </body>
    </html>
  );
}
