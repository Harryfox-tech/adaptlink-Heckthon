import Link from "next/link";
export default function TransformationLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-dvh bg-slate-950">
      {/* Quantum glow background */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -left-40 -top-48 h-[560px] w-[560px] rounded-full bg-cyan-500/8 blur-3xl" />
        <div className="absolute -right-40 top-0 h-[480px] w-[480px] rounded-full bg-fuchsia-500/8 blur-3xl" />
        <div className="absolute bottom-0 left-1/3 h-[520px] w-[520px] rounded-full bg-blue-500/8 blur-3xl" />
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_25%_15%,rgba(34,211,191,0.07),transparent_55%),radial-gradient(ellipse_at_80%_10%,rgba(168,85,247,0.09),transparent_50%),radial-gradient(ellipse_at_65%_90%,rgba(59,130,246,0.07),transparent_55%)]" />
      </div>

      {/* Nav bar */}
      <header className="relative z-10 border-b border-white/10 bg-slate-950/95">
        <div className="mx-auto grid max-w-7xl grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-2 px-4 py-3 sm:px-6 lg:flex lg:gap-3 lg:py-4">
          <a href="/transformation" className="flex min-w-0 items-center gap-3 rounded-lg focus-visible:outline focus-visible:outline-2 focus-visible:outline-cyan-200">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-500 to-blue-600 shadow-[0_0_16px_rgba(34,211,238,0.25)]">
              <svg className="h-5 w-5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" />
              </svg>
            </div>
            <span className="truncate font-qdisplay text-base font-semibold text-white sm:text-xl">科技成果转化协同平台</span>
          </a>
          <nav aria-label="成果转化导航" className="mobile-nav-scroll col-span-2 row-start-2 flex items-center gap-1 overflow-x-auto whitespace-nowrap text-sm lg:ml-auto lg:gap-2">
            <a href="/transformation/browse" className="rounded-lg px-2.5 py-2 text-white/75 transition-colors hover:bg-white/10 hover:text-white">项目广场</a>
            <a href="/transformation/achievements" className="rounded-lg px-2.5 py-2 text-white/75 transition-colors hover:bg-white/10 hover:text-white">
              成果库
            </a>
            <Link href="/transformation/demands" className="rounded-lg px-2.5 py-2 text-white/75 transition-colors hover:bg-white/10 hover:text-white">
              需求广场
            </Link>
            <a href="/student/dashboard" className="rounded-lg px-2.5 py-2 text-white/75 transition-colors hover:bg-white/10 hover:text-white">
              技术人才
            </a>
            <a href="/school/park" className="rounded-lg px-2.5 py-2 text-white/75 transition-colors hover:bg-white/10 hover:text-white">
              治理平台
            </a>
          </nav>
          <div className="flex shrink-0 items-center gap-2 text-xs sm:text-sm">
            <a href="/login" className="rounded-lg border border-white/20 px-2.5 py-2 text-white/80 transition-colors hover:bg-white/10 hover:text-white">登录</a>
            <a href="/register" className="rounded-lg bg-cyan-300 px-2.5 py-2 font-semibold text-[#082932] transition-colors hover:bg-cyan-200">入驻</a>
          </div>
        </div>
      </header>

      {/* Page content */}
      <main className="relative z-10 mx-auto w-full max-w-7xl px-4 py-8 sm:px-6">{children}</main>

      {/* Footer */}
      <footer className="relative z-10 border-t border-white/5 bg-slate-950/80 py-8">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm text-white/65">
              © 2026 科技成果转化智能协同平台 — 高校 · 企业 · 政府园区
            </p>
            <div className="flex flex-wrap gap-x-5 gap-y-2">
              <a href="/transformation/achievements" className="text-xs text-white/70 hover:text-white">成果库</a>
              <Link href="/transformation/demands" className="text-xs text-white/70 hover:text-white">需求广场</Link>
              <a href="/student/dashboard" className="text-xs text-white/70 hover:text-white">技术人才</a>
              <a href="/school/park" className="text-xs text-white/70 hover:text-white">治理平台</a>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
