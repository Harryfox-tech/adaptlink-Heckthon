"use client";

import * as React from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Building2, CheckCircle2 } from "lucide-react";
import type { EnterpriseDemand } from "@/lib/types";

export default function DemandDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [demand, setDemand] = React.useState<EnterpriseDemand | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [loadFailed, setLoadFailed] = React.useState(false);

  React.useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setLoadFailed(false);
    setDemand(null);
    fetch(`/api/v1/demands/${encodeURIComponent(id)}`, { signal: controller.signal })
      .then(async response => {
        if (response.status === 404) return;
        if (!response.ok) throw new Error("Demand unavailable");
        const { demand } = await response.json();
        if (!controller.signal.aborted) setDemand(demand);
      })
      .catch(() => { if (!controller.signal.aborted) setLoadFailed(true); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [id]);

  if (loadFailed) return <p role="alert" className="p-8 text-white/75">暂时无法读取需求，请稍后重试。</p>;
  if (loading) return <p className="py-20 text-center text-white/70">正在加载需求…</p>;
  if (!demand) return (
    <div className="rounded-2xl border border-white/10 bg-slate-900/85 p-8">
      <h1 className="text-2xl font-semibold text-white">未找到这条需求</h1>
      <p className="mt-2 text-white/70">需求可能已下线，请返回需求广场查看其他合作机会。</p>
      <Link href="/transformation/demands" className="mt-6 inline-flex text-cyan-200 hover:underline">返回需求广场</Link>
    </div>
  );

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <Link href="/transformation/demands" className="inline-flex items-center gap-2 rounded-lg text-sm text-white/70 hover:text-white">
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />返回需求广场
      </Link>
      <header className="rounded-2xl border border-white/10 bg-slate-900/85 p-6 sm:p-8">
        <div className="mb-4 flex flex-wrap gap-2 text-xs">
          <span className="rounded-full bg-orange-400/15 px-3 py-1 text-orange-200">{demand.domain}</span>
          <span className="rounded-full bg-white/10 px-3 py-1 text-white/75">{demand.cooperationMode}</span>
          <span className="rounded-full bg-white/10 px-3 py-1 text-white/75">{demand.urgencyLevel}</span>
        </div>
        <h1 className="max-w-[22ch] text-2xl font-semibold leading-tight tracking-tight text-white sm:text-4xl">{demand.title}</h1>
        <p className="mt-5 flex items-center gap-2 text-sm text-white/70"><Building2 className="h-4 w-4" aria-hidden="true" />{demand.enterpriseName}</p>
      </header>
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_260px]">
        <div className="space-y-6">
          <section className="rounded-2xl border border-white/10 bg-slate-900/85 p-6 sm:p-8">
            <h2 className="text-lg font-semibold text-white">需求说明</h2>
            <p className="mt-3 max-w-[70ch] whitespace-pre-wrap text-sm leading-7 text-white/75">{demand.description}</p>
            {demand.technicalRequirements && <><h3 className="mt-7 font-semibold text-white">技术要求</h3><p className="mt-2 whitespace-pre-wrap text-sm leading-7 text-white/75">{demand.technicalRequirements}</p></>}
          </section>
          {demand.verificationTasks?.length > 0 && <section className="rounded-2xl border border-white/10 bg-slate-900/85 p-6 sm:p-8">
            <h2 className="text-lg font-semibold text-white">验证任务</h2>
            <ul className="mt-4 space-y-3">{demand.verificationTasks.map((task) => <li key={task} className="flex gap-3 text-sm leading-6 text-white/75"><CheckCircle2 className="mt-1 h-4 w-4 shrink-0 text-cyan-300" aria-hidden="true" />{task}</li>)}</ul>
          </section>}
          {demand.achievementAttribution && <section className="rounded-2xl border border-white/10 bg-slate-900/85 p-6 sm:p-8">
            <h2 className="text-lg font-semibold text-white">成果归属说明</h2>
            <p className="mt-3 whitespace-pre-wrap text-sm leading-7 text-white/75">{demand.achievementAttribution}</p>
          </section>}
        </div>
        <aside className="h-fit rounded-2xl border border-white/10 bg-slate-900/85 p-6">
          <h2 className="font-semibold text-white">合作概况</h2>
          <dl className="mt-4 space-y-4 text-sm">
            <div><dt className="text-white/65">预算区间</dt><dd className="mt-1 font-medium text-white">{demand.budgetRange || "待商议"}</dd></div>
            {demand.targetTrl != null && <div><dt className="text-white/65">期望技术成熟度</dt><dd className="mt-1 font-medium text-white">TRL {demand.targetTrl}</dd></div>}
            {demand.industrySector && <div><dt className="text-white/65">所属行业</dt><dd className="mt-1 font-medium text-white">{demand.industrySector}</dd></div>}
            {demand.enterpriseScale && <div><dt className="text-white/65">企业规模</dt><dd className="mt-1 font-medium text-white">{demand.enterpriseScale}</dd></div>}
            <div><dt className="text-white/65">所需能力</dt><dd className="mt-2 flex flex-wrap gap-2">{demand.requiredAbilities.map((ability) => <span key={ability} className="rounded-lg border border-white/10 px-2 py-1 text-white/80">{ability}</span>)}</dd></div>
          </dl>
          <div className="mt-6 border-t border-white/10 pt-5">
            <h3 className="font-semibold text-white">联系发布方</h3>
            <p className="mt-2 text-sm text-white/75">{demand.contactName}</p>
            <a className="mt-3 inline-flex min-h-11 w-full items-center justify-center rounded-xl bg-cyan-300 px-4 text-sm font-semibold text-[#082932] hover:bg-cyan-200" href={`mailto:${demand.contactEmail}?subject=${encodeURIComponent(`咨询技术需求：${demand.title}`)}`}>发送合作邮件</a>
            <p className="mt-2 break-all text-xs text-white/60">{demand.contactEmail}</p>
            {demand.contactPhone && <a className="mt-2 block break-all text-sm text-cyan-200 hover:underline" href={`tel:${demand.contactPhone}`}>{demand.contactPhone}</a>}
          </div>
        </aside>
      </div>
    </div>
  );
}
