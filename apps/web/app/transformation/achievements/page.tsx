"use client";

import { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import { AchievementCard } from "@/components/transformation/achievement/achievement-card";
import { AchievementFilterBar } from "@/components/transformation/achievement/achievement-filter";
import type { ResearchAchievement } from "@/lib/types";


export default function AchievementsPage() {
  const router = useRouter();
  const [all, setAll] = useState<ResearchAchievement[]>([]);
  const [filtered, setFiltered] = useState<ResearchAchievement[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [domain, setDomain] = useState("all");
  const [achievementType, setAchievementType] = useState("all");
  const [ipStatus, setIpStatus] = useState("all");
  const [loadFailed, setLoadFailed] = useState(false);

  const fetchData = useCallback(async () => {
    setLoading(true);
    setLoadFailed(false);
    try {
      const qs = new URLSearchParams();
      if (domain !== "all") qs.set("domain", domain);
      if (achievementType !== "all") qs.set("achievement_type", achievementType);
      if (ipStatus !== "all") qs.set("ip_status", ipStatus);
      const res = await fetch(`/api/v1/achievements${qs.toString() ? `?${qs}` : ""}`);
      if (!res.ok) throw new Error("Achievements unavailable");
      const data = await res.json();
      setAll(data.achievements);
    } catch {
      setAll([]);
      setLoadFailed(true);
    } finally {
      setLoading(false);
    }
  }, [domain, achievementType, ipStatus]);

  useEffect(() => { fetchData(); }, [fetchData]);

  useEffect(() => {
    if (!search) { setFiltered(all); return; }
    const q = search.toLowerCase();
    setFiltered(all.filter((a) =>
      a.title.toLowerCase().includes(q) ||
      a.abstract.toLowerCase().includes(q) ||
      a.keywords.some((k) => k.toLowerCase().includes(q)) ||
      a.institutionName.toLowerCase().includes(q)
    ));
  }, [search, all]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="border-b border-white/5 pb-6">
        <div className="mb-1 flex items-center gap-2 font-quantum text-xs text-white/35">
          <a href="/transformation" className="hover:text-white/60">平台首页</a>
          <span>/</span>
          <span className="text-white/60">可转化成果库</span>
        </div>
        <h1 className="font-qdisplay text-3xl font-bold text-white/90">可转化成果库</h1>
        <p className="mt-1 font-quantum text-sm text-white/45">
          共收录 <span className="text-cyan-300/70">{filtered.length}</span> 项可转化科技成果
          {filtered.length !== all.length && `（共 ${all.length} 项）`}
        </p>
      </div>

      <AchievementFilterBar
        search={search} onSearchChange={setSearch}
        domain={domain} onDomainChange={setDomain}
        achievementType={achievementType} onTypeChange={setAchievementType}
        ipStatus={ipStatus} onIpStatusChange={setIpStatus}
      />

      {loadFailed ? (
        <p role="alert" className="rounded-xl border border-white/10 p-5 text-white/75">成果暂时无法读取，请稍后重试。</p>
      ) : loading ? (
        <div className="flex items-center justify-center py-20">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-cyan-400/30 border-t-cyan-400" />
          <span className="ml-3 text-sm text-white/60">加载中…</span>
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-[18px] border border-white/10 bg-white/[0.04] p-16 text-center backdrop-blur-md">
          <h3 className="mb-2 font-qdisplay text-xl font-semibold text-white/70">暂无符合条件的成果</h3>
          <p className="font-quantum text-sm text-white/40">试试调整筛选条件，或浏览全部成果</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          {filtered.map((a) => (
            <AchievementCard
              key={a.id}
              achievement={a}
              onClick={() => router.push(`/achievements/${a.id}`)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
