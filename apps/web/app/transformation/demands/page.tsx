"use client";

import { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import { DemandCard } from "@/components/transformation/demand/demand-card";
import { DemandFilterBar } from "@/components/transformation/demand/demand-filter";
import type { EnterpriseDemand } from "@/lib/types";

export default function DemandsPage() {
  const router = useRouter();
  const [all, setAll] = useState<EnterpriseDemand[]>([]);
  const [filtered, setFiltered] = useState<EnterpriseDemand[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [domain, setDomain] = useState("all");
  const [cooperationMode, setCooperationMode] = useState("all");
  const [budgetRange, setBudgetRange] = useState("all");
  const [loadFailed, setLoadFailed] = useState(false);

  const fetchData = useCallback(async () => {
    setLoading(true);
    setLoadFailed(false);
    try {
      const qs = new URLSearchParams();
      if (search) qs.set("keyword", search);
      if (domain !== "all") qs.set("domain", domain);
      if (cooperationMode !== "all") qs.set("cooperation_mode", cooperationMode);
      if (budgetRange !== "all") qs.set("budget_range", budgetRange);
      const res = await fetch(`/api/v1/demands${qs.toString() ? `?${qs}` : ""}`);
      if (!res.ok) throw new Error("Demands unavailable");
      const data = await res.json();
      setAll(data.demands);
    } catch {
      setAll([]);
      setLoadFailed(true);
    } finally {
      setLoading(false);
    }
  }, [search, domain, cooperationMode, budgetRange]);

  useEffect(() => { fetchData(); }, [fetchData]);

  // Local client-side filter for sub-filtering when search changes rapidly
  // (also handles case where API doesn't yet support keyword)
  useEffect(() => {
    if (!search) { setFiltered(all); return; }
    const q = search.toLowerCase();
    setFiltered(all.filter((d) =>
      d.title.toLowerCase().includes(q) ||
      d.description.toLowerCase().includes(q) ||
      d.requiredAbilities.some((a) => a.toLowerCase().includes(q)) ||
      d.enterpriseName.toLowerCase().includes(q) ||
      d.domain.toLowerCase().includes(q)
    ));
  }, [search, all]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="border-b border-white/5 pb-6">
        <div className="mb-1 flex items-center gap-2 font-quantum text-xs text-white/35">
          <a href="/transformation" className="hover:text-white/60">平台首页</a>
          <span>/</span>
          <span className="text-white/60">企业技术需求广场</span>
        </div>
        <h1 className="font-qdisplay text-3xl font-bold text-white/90">企业技术需求广场</h1>
        <p className="mt-1 font-quantum text-sm text-white/45">
          共收录 <span className="text-orange-300/70">{filtered.length}</span> 项企业技术需求
          {filtered.length !== all.length && `（共 ${all.length} 项）`}，可发布验证任务邀请学生参与
        </p>
        <div className="mt-5"><a href="/enterprise/demands/new" className="inline-flex min-h-11 items-center rounded-xl bg-cyan-300 px-5 text-sm font-semibold text-[#082932] hover:bg-cyan-200">企业发布需求</a></div>
      </div>

      <DemandFilterBar
        search={search} onSearchChange={setSearch}
        domain={domain} onDomainChange={setDomain}
        cooperationMode={cooperationMode} onCooperationModeChange={setCooperationMode}
        budgetRange={budgetRange} onBudgetRangeChange={setBudgetRange}
      />

      {loadFailed ? (
        <p role="alert" className="rounded-xl border border-white/10 p-5 text-white/75">技术需求暂时无法读取，请稍后重试。</p>
      ) : loading ? (
        <div className="flex items-center justify-center py-20">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-orange-400/30 border-t-orange-400" />
          <span className="ml-3 text-sm text-white/60">加载中…</span>
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-[18px] border border-white/10 bg-white/[0.04] p-8 text-center sm:p-16">
          <h3 className="mb-2 text-xl font-semibold text-white">{all.length ? "暂无符合条件的需求" : "需求广场还没有发布内容"}</h3>
          <p className="text-sm text-white/65">{all.length ? "试试调整筛选条件，或浏览全部需求。" : "企业可以发布首条技术需求，邀请合作方共同验证。"}</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          {filtered.map((d) => (
            <DemandCard
              key={d.id}
              demand={d}
              onClick={() => router.push(`/transformation/demands/${d.id}`)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
