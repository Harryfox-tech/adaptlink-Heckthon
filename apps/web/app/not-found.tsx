import Link from "next/link";

export default function NotFoundPage() {
  return (
    <main className="flex min-h-[100dvh] items-center bg-[#0c1724] px-6 py-16 text-white">
      <div className="mx-auto w-full max-w-xl">
        <Link href="/login" className="inline-flex items-center gap-2.5 font-display text-base font-semibold text-white">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-cyan-300 text-lg font-bold text-[#082932]">A</span>AdaptLink
        </Link>
        <p className="mt-16 font-mono text-sm tabular-nums text-cyan-200">404</p>
        <h1 className="mt-3 font-display text-4xl font-semibold tracking-tight sm:text-5xl">找不到这个页面</h1>
        <p className="mt-5 max-w-[55ch] text-base leading-relaxed text-white/70">链接可能已更新。你可以返回登录页，再从工作台导航进入需要的功能。</p>
        <Link href="/login" className="mt-8 inline-flex min-h-11 items-center rounded-lg bg-cyan-200 px-5 text-sm font-semibold text-[#082932] hover:bg-cyan-100">返回登录页</Link>
      </div>
    </main>
  );
}
