"use client";

import Link from "next/link";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { GlassCard } from "@/components/neo/glass-card";
import { Building2, GraduationCap, Landmark, Link2, Users, Cpu } from "lucide-react";
import { AchievementCard } from "@/components/transformation/achievement/achievement-card";
import type { ResearchAchievement, EnterpriseDemand } from "@/lib/types";

const CHAIN_NODES = [
  { key: "supply", label: "成果供给", desc: "高校科研团队发布可转化成果，展示技术成熟度与专利情况", icon: GraduationCap, color: "from-cyan-600/20 to-blue-600/15 border-cyan-400/20", accent: "text-cyan-300" },
  { key: "demand", label: "需求牵引", desc: "企业与园区发布技术需求，帮助科研团队判断应用方向", icon: Building2, color: "from-orange-600/20 to-red-600/15 border-orange-400/20", accent: "text-orange-300" },
  { key: "project", label: "项目撮合", desc: "平台基于 TAI/LSM 智能匹配，生成结构化合作方案建议", icon: Link2, color: "from-blue-600/20 to-cyan-600/15 border-blue-400/20", accent: "text-blue-300" },
  { key: "talent", label: "人才参与", desc: "学生参与技术验证与转化协同，积累跨领域实践经验", icon: Users, color: "from-green-600/20 to-emerald-600/15 border-green-400/20", accent: "text-green-300" },
  { key: "governance", label: "治理支撑", desc: "园区查看转化数据，识别堵点并协调资源", icon: Landmark, color: "from-slate-700/30 to-blue-600/15 border-blue-400/20", accent: "text-blue-300" },
];

const STATS_ITEMS = [
  { label: "收录成果", color: "text-cyan-300" },
  { label: "发布需求", color: "text-orange-300" },
  { label: "进行中项目", color: "text-blue-300" },
];

export default function TransformationHubPage() {
  const router = useRouter();
  const [achievements, setAchievements] = useState<ResearchAchievement[]>([]);
  const [demands, setDemands] = useState<EnterpriseDemand[]>([]);
  const [stats, setStats] = useState({ achievements: "—", demands: "—", projects: "—" });

  useEffect(() => {
    fetch("/api/v1/achievements")
      .then((r) => r.ok ? r.json() : null)
      .then((d) => {
        if (d?.achievements) {
          setAchievements(d.achievements.slice(0, 3));
          setStats((s) => ({ ...s, achievements: String(d.achievements.length) }));
        }
      })
      .catch(() => {});
    fetch("/api/v1/demands")
      .then((r) => r.ok ? r.json() : null)
      .then((d) => {
        if (d?.demands) {
          setDemands(d.demands.slice(0, 3));
          setStats((s) => ({ ...s, demands: String(d.demands.length) }));
        }
      })
      .catch(() => {});
    fetch("/api/v1/transformation/stats")
      .then((r) => r.ok ? r.json() : null)
      .then((d) => {
        if (d) setStats((s) => ({
          ...s,
          projects: String(d.open_projects ?? "—"),
        }));
      })
      .catch(() => {});
  }, []);

  return (
    <div className="space-y-14 lg:space-y-20">

      {/* ── Hero ── */}
      <section className="grid gap-10 overflow-hidden rounded-3xl border border-white/10 bg-slate-900/80 px-6 py-12 sm:px-10 lg:grid-cols-[minmax(0,1fr)_280px] lg:items-center lg:gap-12 lg:px-14 lg:py-16">
        <div className="max-w-3xl">
          <h1 className="mb-5 font-qdisplay text-[clamp(2.3rem,5vw,4.5rem)] font-semibold leading-[1.12] tracking-tight text-white">
            科研成果，<br />走向真实应用
          </h1>
          <p className="mb-8 max-w-[65ch] text-base leading-relaxed text-white/70 md:text-lg">
            高校 · 企业 · 政府园区 · 学生 · 平台五方协同，基于 TAI 能力评估与 LSM 路径仿真，
            构建从「实验室成果」到「生产线落地」的完整转化链路。
          </p>
          <div className="flex flex-wrap gap-3">
            <a href="/transformation/achievements" className="inline-flex min-h-11 items-center rounded-xl bg-cyan-300 px-6 font-semibold text-[#082932] transition-colors hover:bg-cyan-200">浏览成果库</a>
            <Link href="/transformation/demands" className="inline-flex min-h-11 items-center rounded-xl border border-white/20 px-6 font-semibold text-white transition-colors hover:bg-white/10">查看需求广场</Link>
            <a href="/register" className="inline-flex min-h-11 items-center rounded-xl px-4 font-medium text-white/75 hover:text-white">立即入驻</a>
          </div>
        </div>
        <aside className="border-t border-white/10 pt-6 lg:border-l lg:border-t-0 lg:pl-8 lg:pt-0" aria-label="合作入口">
          <h2 className="mb-4 text-base font-semibold text-white">从你的任务开始</h2>
          <div className="space-y-2">
            {[
              { href: "/transformation/achievements", title: "寻找可转化成果", detail: "按领域与知识产权筛选" },
              { href: "/transformation/demands", title: "查看企业技术需求", detail: "了解合作目标和预算" },
              { href: "/transformation/browse", title: "浏览合作项目", detail: "发现成果与需求的对接机会" },
            ].map((item) => <a key={item.href} href={item.href} className="group block rounded-xl border border-white/10 bg-white/[0.04] p-3 transition-colors hover:border-cyan-300/30 hover:bg-white/[0.08]"><span className="block text-sm font-semibold text-white group-hover:text-cyan-100">{item.title} →</span><span className="mt-1 block text-xs text-white/60">{item.detail}</span></a>)}
          </div>
        </aside>
      </section>

      {/* ── Stats ── */}
      <section aria-label="平台概况" className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        {[
          { ...STATS_ITEMS[0], value: stats.achievements },
          { ...STATS_ITEMS[1], value: stats.demands },
          { ...STATS_ITEMS[2], value: stats.projects },
        ].map((s) => (
          <GlassCard key={s.label} className="p-4 sm:p-5">
            <div className={`font-qdisplay text-2xl font-semibold tabular-nums sm:text-3xl ${s.color}`}>{s.value}</div>
            <div className="mt-2 text-xs text-white/70 sm:text-sm">{s.label}</div>
          </GlassCard>
        ))}
      </section>

      {/* ── 5-Chain Mechanism ── */}
      <section>
        <div className="mb-2 text-center">
          <div className="mb-2 inline-flex items-center gap-2 rounded-full border border-fuchsia-400/20 bg-fuchsia-500/10 px-4 py-1 font-quantum text-xs text-fuchsia-300">
            核心机制
          </div>
        </div>
        <h2 className="mb-2 text-center font-qdisplay text-2xl font-bold text-white/90">
          成果转化协同链路
        </h2>
        <p className="mb-8 text-center font-quantum text-sm text-white/40">
          五大环节双向驱动，可从成果侧或需求侧任意节点进入
        </p>

        <div className="relative">
          {/* Bidirectional arrows hint */}
          <div className="mb-6 flex items-center justify-center gap-4">
            <div className="flex items-center gap-2 rounded-full border border-cyan-400/15 bg-cyan-500/8 px-4 py-1.5 font-quantum text-xs text-cyan-300">
              <span>⬇</span> 成果驱动路径
            </div>
            <div className="h-px w-12 bg-white/10" />
            <div className="flex items-center gap-2 rounded-full border border-orange-400/15 bg-orange-500/8 px-4 py-1.5 font-quantum text-xs text-orange-300">
              <span>⬆</span> 需求拉动路径
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {CHAIN_NODES.map((node, idx) => (
              <GlassCard key={node.key} className={`relative overflow-hidden bg-gradient-to-br p-5 ${node.color}`}>
                {/* Step number */}
                <div className="absolute right-3 top-3 font-qdisplay text-5xl font-bold text-white/8">
                  0{idx + 1}
                </div>
                <node.icon className={`mb-3 h-7 w-7 ${node.accent}`} aria-hidden="true" />
                <h3 className="mb-2 font-qdisplay text-base font-semibold text-white/90">{node.label}</h3>
                <p className="font-quantum text-xs leading-relaxed text-white/50">{node.desc}</p>
                {/* Arrow between nodes */}
                {idx < CHAIN_NODES.length - 1 && (
                  <div className="absolute -right-4 top-1/2 z-10 hidden md:flex -translate-y-1/2 items-center">
                    <div className="flex h-8 w-8 items-center justify-center rounded-full border border-white/15 bg-slate-900/80 backdrop-blur-md">
                      <span className="font-quantum text-xs text-white/50">⟷</span>
                    </div>
                  </div>
                )}
              </GlassCard>
            ))}
          </div>
        </div>
      </section>

      {/* ── 4-Role Cards ── */}
      <section>
        <h2 className="mb-6 font-qdisplay text-2xl font-bold text-white/90">五方协同，共建转化生态</h2>
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
          {/* 高校 */}
          <GlassCard className="bg-gradient-to-br from-cyan-600/20 to-blue-600/15 p-6">
            <div className="mb-4 flex items-center gap-3">
              <GraduationCap className="h-9 w-9 text-cyan-200" aria-hidden="true" />
              <div>
                <h3 className="font-qdisplay text-base font-bold text-white/90">高校</h3>
                <p className="font-quantum text-xs text-white/45">成果持有方</p>
              </div>
            </div>
            <ul className="mb-5 space-y-2">
              {["发布待转化科技成果", "展示技术成熟度（TRL）", "对接企业投资方", "获得 LSM 路径建议"].map((f) => (
                <li key={f} className="flex items-start gap-2 font-quantum text-xs text-white/60">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-cyan-400/60" />
                  {f}
                </li>
              ))}
            </ul>
            <a href="/school/achievements/publish" className="inline-flex min-h-11 w-full items-center justify-center rounded-xl border border-cyan-300/25 bg-cyan-300/10 px-4 text-sm font-semibold text-cyan-100 transition-colors hover:bg-cyan-300/20">发布成果</a>
          </GlassCard>

          {/* 企业 */}
          <GlassCard className="bg-gradient-to-br from-orange-600/20 to-red-600/15 p-6">
            <div className="mb-4 flex items-center gap-3">
              <Building2 className="h-9 w-9 text-orange-200" aria-hidden="true" />
              <div>
                <h3 className="font-qdisplay text-base font-bold text-white/90">企业</h3>
                <p className="font-quantum text-xs text-white/45">需求合作方</p>
              </div>
            </div>
            <ul className="mb-5 space-y-2">
              {["发布真实技术合作需求", "浏览高校科技成果库", "发布技术验证任务", "跟踪对接转化进度"].map((f) => (
                <li key={f} className="flex items-start gap-2 font-quantum text-xs text-white/60">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-orange-400/60" />
                  {f}
                </li>
              ))}
            </ul>
            <a href="/enterprise/dashboard" className="inline-flex min-h-11 w-full items-center justify-center rounded-xl border border-orange-300/25 bg-orange-300/10 px-4 text-sm font-semibold text-orange-100 transition-colors hover:bg-orange-300/20">企业工作台</a>
          </GlassCard>

          {/* 政府园区 */}
          <GlassCard className="bg-gradient-to-br from-slate-700/30 to-blue-600/15 p-6">
            <div className="mb-4 flex items-center gap-3">
              <Landmark className="h-9 w-9 text-blue-200" aria-hidden="true" />
              <div>
                <h3 className="font-qdisplay text-base font-bold text-white/90">政府园区</h3>
                <p className="font-quantum text-xs text-white/45">治理支撑方</p>
              </div>
            </div>
            <ul className="mb-5 space-y-2">
              {["掌握区域转化全景数据", "TRL 分布与堵点诊断", "精准投放政策激励", "治理报告一键导出"].map((f) => (
                <li key={f} className="flex items-start gap-2 font-quantum text-xs text-white/60">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-purple-400/60" />
                  {f}
                </li>
              ))}
            </ul>
            <a href="/school/park" className="inline-flex min-h-11 w-full items-center justify-center rounded-xl border border-purple-300/25 bg-purple-300/10 px-4 text-sm font-semibold text-purple-100 transition-colors hover:bg-purple-300/20">治理视图</a>
          </GlassCard>

          {/* 学生 */}
          <GlassCard className="bg-gradient-to-br from-green-600/20 to-emerald-600/15 p-6">
            <div className="mb-4 flex items-center gap-3">
              <Users className="h-9 w-9 text-green-200" aria-hidden="true" />
              <div>
                <h3 className="font-qdisplay text-base font-bold text-white/90">学生</h3>
                <p className="font-quantum text-xs text-white/45">技术验证与转化人才</p>
              </div>
            </div>
            <ul className="mb-5 space-y-2">
              {["参与成果技术验证任务", "加入协同转化项目", "TAI 能力成长追踪", "LSM 路径规划与复盘"].map((f) => (
                <li key={f} className="flex items-start gap-2 font-quantum text-xs text-white/60">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-green-400/60" />
                  {f}
                </li>
              ))}
            </ul>
            <a href="/student/dashboard" className="inline-flex min-h-11 w-full items-center justify-center rounded-xl border border-green-300/25 bg-green-300/10 px-4 text-sm font-semibold text-green-100 transition-colors hover:bg-green-300/20">学生工作台</a>
          </GlassCard>
        </div>
      </section>

      {/* ── Featured Achievements ── */}
      <section>
        <div className="mb-6 flex items-center justify-between">
          <h2 className="font-qdisplay text-2xl font-bold text-white/90">可转化成果</h2>
          <a href="/transformation/achievements" className="font-quantum text-sm text-cyan-400/70 transition-colors hover:text-cyan-300">
            进入成果库 →
          </a>
        </div>
        {!achievements.length && <p className="text-sm text-white/70">{stats.achievements === "—" ? "正在读取，或资料暂不可用。" : "暂无公开成果。"}</p>}
        <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
          {achievements.map((a) => (
            <AchievementCard
              key={a.id}
              achievement={a}
              onClick={() => router.push(`/achievements/${a.id}`)}
            />
          ))}
        </div>
      </section>

      {/* ── Featured Demands ── */}
      <section>
        <div className="mb-6 flex items-center justify-between">
          <h2 className="font-qdisplay text-2xl font-bold text-white/90">企业技术需求</h2>
          <Link href="/transformation/demands" className="font-quantum text-sm text-orange-400/70 transition-colors hover:text-orange-300">
            进入需求广场 →
          </Link>
        </div>
        {!demands.length && <p className="text-sm text-white/70">{stats.demands === "—" ? "正在读取，或资料暂不可用。" : "暂无公开需求。"}</p>}
        <div className="grid grid-cols-1 gap-5 md:grid-cols-3" id="featured-demands">
          {demands.map((d) => (
            <GlassCard key={d.id} className="cursor-pointer p-5 transition-colors hover:border-orange-400/30" onClick={() => router.push(`/transformation/demands/${d.id}`)} role="link" tabIndex={0} aria-label={`查看需求：${d.title}`} onKeyDown={(event) => { if (event.key === "Enter") router.push(`/transformation/demands/${d.id}`); }}>
              <div className="mb-3 flex flex-wrap gap-2">
                <span className="rounded-full border border-orange-400/20 bg-orange-500/10 px-3 py-1 font-quantum text-xs text-orange-200">
                  {d.domain}
                </span>
                <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1 font-quantum text-xs text-white/50">
                  预算 {d.budgetRange ?? "待定"}
                </span>
              </div>
              <h3 className="mb-3 font-qdisplay text-base font-semibold leading-snug text-white/90">
                {d.title}
              </h3>
              <div className="mb-3 flex flex-wrap gap-1.5">
                {(d.requiredAbilities ?? []).slice(0, 3).map((a) => (
                  <span key={a} className="rounded-[8px] border border-white/8 bg-white/5 px-2 py-0.5 font-quantum text-xs text-white/45">
                    {a}
                  </span>
                ))}
              </div>
              <div className="border-t border-white/5 pt-3">
                <div className="flex items-center justify-between">
                  <span className="font-quantum text-xs text-white/40">{d.enterpriseName}</span>
                  <span className="font-quantum text-xs text-white/30">{d.cooperationMode}</span>
                </div>
              </div>
            </GlassCard>
          ))}
        </div>
      </section>

      {/* ── TAI × LSM Banner ── */}
      <GlassCard className="bg-gradient-to-r from-cyan-900/20 to-blue-900/20 p-8">
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2 md:items-center">
          <div>
            <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-cyan-400/20 bg-cyan-500/10 px-3 py-1 font-quantum text-xs text-cyan-300">
              <Cpu className="h-4 w-4" aria-hidden="true" />智能内核
            </div>
            <h3 className="mb-3 font-qdisplay text-2xl font-bold text-white/90">
              TAI 能力评估 × LSM 路径仿真
            </h3>
            <p className="font-quantum text-sm leading-relaxed text-white/55">
              平台内置 TAI 能力维度评估体系，可对学生与团队的核心转化能力进行量化分析；
              LSM 仿真引擎模拟真实转化路径，提前识别风险节点，生成结构化转化方案建议。
            </p>
          </div>
          <div className="space-y-3">
            {[
              { label: "能力维度量化", desc: "8 大核心能力维度，量化成果转化竞争力", color: "text-cyan-300" },
              { label: "路径仿真推演", desc: "多阶段仿真，模拟政策/市场/技术三重不确定性", color: "text-blue-300" },
              { label: "智能推荐匹配", desc: "基于能力标签与项目需求，精准推荐合作候选方", color: "text-fuchsia-300" },
            ].map((item) => (
              <div key={item.label} className="flex items-start gap-3 rounded-[12px] border border-white/8 bg-white/5 p-3">
                <div className={`mt-0.5 h-2 w-2 shrink-0 rounded-full ${item.color.replace('text-', 'bg-')}`} />
                <div>
                  <p className="font-qdisplay text-sm font-semibold text-white/80">{item.label}</p>
                  <p className="font-quantum text-xs text-white/45">{item.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </GlassCard>

    </div>
  );
}
