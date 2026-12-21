"use client";

import Link from "next/link";

export default function ErrorPage({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <main className="flex min-h-[100dvh] items-center bg-[#0c1724] px-6 py-16 text-white">
      <div className="mx-auto w-full max-w-xl">
        <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-cyan-300 font-display text-lg font-bold text-[#082932]">A</div>
        <h1 className="mt-12 font-display text-4xl font-semibold tracking-tight sm:text-5xl">页面暂时无法显示</h1>
        <p className="mt-5 max-w-[55ch] text-base leading-relaxed text-white/70">请重试。如果问题仍然存在，可以返回工作台重新进入。</p>
        <div className="mt-8 flex flex-wrap gap-3">
          <button type="button" onClick={() => reset()} className="min-h-11 rounded-lg bg-cyan-200 px-5 text-sm font-semibold text-[#082932] hover:bg-cyan-100">重试</button>
          <Link href="/login" className="inline-flex min-h-11 items-center rounded-lg border border-white/20 px-5 text-sm font-medium text-white/85 hover:bg-white/5">返回登录页</Link>
        </div>
      </div>
    </main>
  );
}
