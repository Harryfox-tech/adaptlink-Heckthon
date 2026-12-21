"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import {
  WorkspaceEmpty,
  WorkspaceNotice,
  WorkspacePending,
  WorkspaceLoading,
} from "@/components/organization/workspace-feedback";
export function EnterpriseDashboardJobs() {
  const [jobs, setJobs] = useState<
    { job_id: string; title: string; location: string }[] | null
  >(null);
  const [counts, setCounts] = useState<Record<
    string,
    { count: number; latest_at: string }
  > | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    let active = true;
    fetch("/api/v1/enterprise/jobs", { cache: "no-store" })
      .then(async (r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((v) => {
        if (active) setJobs(v);
      })
      .catch(() => {
        if (active) setError(true);
      });
    fetch("/api/v1/enterprise/job-application-counts", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : null))
      .then((v) => {
        if (active) setCounts(v);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);
  return (
    <section className="organization-section">
      <div className="organization-section-head">
        <h2>在招职位</h2>
        <Link className="organization-text-link" href="/enterprise/jobs">
          全部职位
        </Link>
      </div>
      {error ? (
        <WorkspaceNotice>职位列表暂未读取，请进入职位页重试。</WorkspaceNotice>
      ) : !jobs ? (
        <WorkspaceLoading compact />
      ) : !jobs.length ? (
        <>
          <WorkspaceEmpty
            title="开始第一次招聘"
            description="发布职位，等待学生投递，再核对材料与记录面试观察。"
            href="/enterprise/jobs?publish=1"
            action="发布第一个职位"
          />
          <ol className="mt-4 flex flex-wrap gap-6 text-xs text-muted-foreground list-decimal pl-4">
            <li>发布职位</li>
            <li>接收学生投递</li>
            <li>复核材料与记录评价</li>
          </ol>
        </>
      ) : (
        jobs.slice(0, 5).map((j) => (
          <div key={j.job_id} className="organization-list-row">
            <div>
              <Link
                className="font-medium hover:underline"
                href={`/enterprise/applications?job_id=${encodeURIComponent(j.job_id)}`}
              >
                {j.title}
              </Link>
              <p>
                {j.location}
                {counts?.[j.job_id]?.latest_at &&
                  ` · 最近投递 ${counts[j.job_id].latest_at.slice(0, 10)}`}
              </p>
            </div>
            <span className="text-xs text-muted-foreground">
              {counts
                ? counts[j.job_id]?.count
                  ? `${counts[j.job_id].count} 份投递`
                  : "暂无投递"
                : "投递量未读取"}
            </span>
          </div>
        ))
      )}
    </section>
  );
}
