"use client";
import Link from "next/link";
import { useEffect, useState } from "react";

type Context = {
  next_task: { title: string; reason: string; url: string; source_url?: string };
  reports: { report_id: string; title: string; url: string; criteria: { criterion_id: string; label: string; independent_level: number | null; assisted_level: number | null }[] }[];
};

export function TrainingFollowup({ detailed = false }: { detailed?: boolean }) {
  const [context, setContext] = useState<Context | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const capability = await fetch("/api/v1/simulator-v2/capabilities", { cache: "no-store" });
        if (!capability.ok || !(await capability.json()).enabled) return;
        const response = await fetch("/api/v1/simulator-v2/context", { cache: "no-store" });
        if (!response.ok) throw new Error("unavailable");
        const data = await response.json();
        if (active) setContext(data);
      } catch { if (active) setError(true); }
    }
    void load();
    return () => { active = false; };
  }, []);
  if (!context) return error ? <p role="status">新版训练记录暂时无法读取，稍后刷新可恢复。</p> : null;
  return <section className="student-section" aria-label="有依据的下一步训练">
    <div className="student-section-head"><h2>{context.next_task.title}</h2></div>
    <p>{context.next_task.reason}</p>
    <div className="mt-4 flex flex-wrap gap-4">
      <Link className="student-primary" href={context.next_task.url}>进入训练</Link>
      {context.next_task.source_url && <Link className="student-text-link" href={context.next_task.source_url}>查看建议依据</Link>}
    </div>
    {detailed && context.reports.map(report => <article key={report.report_id} className="mt-6 border-t border-slate-200 pt-4">
      <h3 className="font-semibold">{report.title}</h3>
      <dl className="mt-3 grid gap-3 sm:grid-cols-3">{report.criteria.map(c => <div key={c.criterion_id}><dt>{c.label}</dt><dd className="mt-1 text-sm text-slate-600">独立：{c.independent_level === null ? "尚未观察" : "等级 " + c.independent_level}{c.assisted_level !== null ? " / 辅助：等级 " + c.assisted_level : ""}</dd></div>)}</dl>
      <Link className="student-text-link mt-3 inline-block" href={report.url}>查看任务表现与原文依据</Link>
    </article>)}
  </section>;
}
