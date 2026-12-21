"use client";

import Link from "next/link";

import { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import { TransformationProjectCard } from "@/components/transformation/browse/project-card";
import { FilterBar } from "@/components/transformation/browse/filter-bar";
import type { TransformationProject } from "@/lib/types";


export default function BrowsePage() {
  const router = useRouter();
  const [allProjects, setAllProjects] = useState<TransformationProject[]>([]);
  const [filteredProjects, setFilteredProjects] = useState<TransformationProject[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [domain, setDomain] = useState("all");
  const [projectType, setProjectType] = useState("all");
  const [total, setTotal] = useState(0);
  const [loadFailed, setLoadFailed] = useState(false);

  const fetchProjects = useCallback(async () => {
    setLoading(true);
    setLoadFailed(false);
    try {
      const params: Record<string, string> = {};
      if (domain !== "all") params.domain = domain;
      if (projectType !== "all") params.project_type = projectType;
      const qs = new URLSearchParams(params).toString();
      const res = await fetch(`/api/v1/transformation/projects${qs ? `?${qs}` : ""}`);
      if (!res.ok) throw new Error("Projects unavailable");
      const data = await res.json();
      setAllProjects(data.projects);
      setTotal(data.total);
    } catch {
      setAllProjects([]);
      setTotal(0);
      setLoadFailed(true);
    } finally {
      setLoading(false);
    }
  }, [domain, projectType]);

  useEffect(() => {
    fetchProjects();
  }, [fetchProjects]);

  useEffect(() => {
    let result = allProjects;
    if (search) {
      const q = search.toLowerCase();
      result = result.filter(
        (p) =>
          p.title.toLowerCase().includes(q) ||
          p.description.toLowerCase().includes(q) ||
          p.domain.toLowerCase().includes(q)
      );
    }
    setFilteredProjects(result);
  }, [search, allProjects]);

  return (
    <div className="space-y-6">
      <div className="border-b border-white/5 pb-6">
        <h1 className="font-qdisplay text-3xl font-bold text-white/90">成果/需求广场</h1>
        <p className="mt-1 font-quantum text-sm text-white/45">
          共找到 <span className="text-cyan-300/70">{filteredProjects.length}</span> 个项目
          {total !== filteredProjects.length && `（共 ${total} 个）`}
        </p>
      </div>
      <FilterBar
        search={search}
        onSearchChange={setSearch}
        domain={domain}
        onDomainChange={setDomain}
        projectType={projectType}
        onTypeChange={setProjectType}
      />
      {loadFailed ? (
        <p role="alert" className="rounded-xl border border-white/10 p-5 text-white/75">项目暂时无法读取，请稍后重试。</p>
      ) : loading ? (
        <div className="flex items-center justify-center py-20">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-cyan-400/30 border-t-cyan-400" />
          <span className="ml-3 font-quantum text-sm text-white/60">加载中…</span>
        </div>
      ) : filteredProjects.length === 0 ? (
        <div className="rounded-[18px] border border-white/10 bg-white/[0.04] p-8 text-center sm:p-16">
          <h3 className="mb-2 font-qdisplay text-xl font-semibold text-white">暂无符合条件的项目</h3>
          <p className="text-sm text-white/65">可调整筛选条件，或先浏览成果和需求。</p>
          <div className="mt-5 flex flex-wrap justify-center gap-3"><a href="/transformation/achievements" className="inline-flex min-h-11 items-center rounded-xl border border-white/20 px-4 text-sm text-white hover:bg-white/10">浏览成果</a><Link href="/transformation/demands" className="inline-flex min-h-11 items-center rounded-xl border border-white/20 px-4 text-sm text-white hover:bg-white/10">浏览需求</Link></div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          {filteredProjects.map((p) => (
            <TransformationProjectCard
              key={p.id}
              project={p}
              onClick={() => router.push(`/transformation/projects/${p.id}`)}
            />
          ))}
        </div>
      )}
    </div>
  );
}
