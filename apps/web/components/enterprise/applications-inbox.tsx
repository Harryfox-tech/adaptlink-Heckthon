"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Input } from "@/components/ui/input";
import {
  CopyId,
  Status,
  useDebounced,
} from "@/components/organization/workspace-controls";
import {
  WorkspaceEmpty,
  WorkspaceLoading,
  WorkspaceNotice,
} from "@/components/organization/workspace-feedback";
type Item = {
  application_id: string;
  student_id: string;
  student_name?: string;
  job_title: string;
  status: string;
  applied_at: string;
  resume_fit_score?: number;
  assessment_score?: number;
};
export function ApplicationsInbox() {
  const [keyword, setKeyword] = useState("");
  const query = useDebounced(keyword);
  const [job, setJob] = useState("");
  const [status, setStatus] = useState("");
  const [sort, setSort] = useState("latest");
  const [page, setPage] = useState(0);
  const [jobs, setJobs] = useState<{ job_id: string; title: string }[]>([]);
  const [data, setData] = useState<{
    items: Item[];
    total: number;
    status_counts: Record<string, number>;
  } | null>(null);
  const [error, setError] = useState("");
  const [code, setCode] = useState(0);
  const [refresh, setRefresh] = useState(0);
  const [initialized, setInitialized] = useState(false);
  useEffect(() => {
    const p = new URLSearchParams(location.search);
    setKeyword(p.get("keyword") ?? "");
    setJob(p.get("job_id") ?? p.get("jobId") ?? "");
    setStatus(p.get("status") ?? "");
    setInitialized(true);
    fetch("/api/v1/enterprise/jobs", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : []))
      .then(setJobs)
      .catch(() => setJobs([]));
  }, []);
  useEffect(() => {
    if (!initialized || query !== keyword) return;
    const c = new AbortController();
    setData(null);
    setError("");
    setCode(0);
    const p = new URLSearchParams({
      limit: "50",
      offset: String(page * 50),
      sort,
    });
    if (query) p.set("keyword", query);
    if (job) p.set("job_id", job);
    if (status) p.set("status", status);
    const url = new URL(location.href);
    url.search = p.toString();
    history.replaceState(null, "", url);
    fetch(`/api/v1/enterprise/applications?${p}`, {
      cache: "no-store",
      signal: c.signal,
    })
      .then(async (r) => {
        if (!r.ok) {
          setCode(r.status);
          throw new Error(
            r.status === 403
              ? "当前企业账号尚未绑定企业，暂不能查看投递。"
              : "投递列表读取失败，请重试。",
          );
        }
        return r.json();
      })
      .then(setData)
      .catch((e) => {
        if (!c.signal.aborted) setError(e.message);
      });
    return () => c.abort();
  }, [query, keyword, job, status, sort, page, refresh, initialized]);
  const filtered = Boolean(query || job || status);
  function clear() {
    setKeyword("");
    setJob("");
    setStatus("");
    setPage(0);
  }
  return (
    <section className="organization-section">
      <div className="organization-list-toolbar">
        <Input
          aria-label="搜索候选人或岗位"
          value={keyword}
          onChange={(e) => {
            setKeyword(e.target.value);
            setPage(0);
          }}
          placeholder="搜索候选人姓名或职位"
        />
        <select
          aria-label="筛选职位"
          value={job}
          onChange={(e) => {
            setJob(e.target.value);
            setPage(0);
          }}
        >
          <option value="">全部职位</option>
          {jobs.map((j) => (
            <option key={j.job_id} value={j.job_id}>
              {j.title}
            </option>
          ))}
        </select>
        <select
          aria-label="投递排序"
          value={sort}
          onChange={(e) => {
            setSort(e.target.value);
            setPage(0);
          }}
        >
          <option value="latest">最新投递优先</option>
          <option value="fit">简历匹配度优先</option>
        </select>
      </div>
      <div className="organization-tabs" role="tablist" aria-label="投递状态">
        {["", "已投递", "面试中", "已录用", "未录用"].map((s) => (
          <button
            key={s}
            role="tab"
            aria-selected={status === s}
            onClick={() => {
              setStatus(s);
              setPage(0);
            }}
          >
            {s || "全部"}
            {data &&
              ` ${s ? (data.status_counts[s] ?? 0) : Object.values(data.status_counts).reduce((a, b) => a + b, 0)}`}
          </button>
        ))}
      </div>
      {filtered && (
        <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
          <span>
            {[
              query && `搜索：${query}`,
              job &&
                `职位：${jobs.find((j) => j.job_id === job)?.title ?? job}`,
              status,
            ]
              .filter(Boolean)
              .join(" · ")}
          </span>
          <button className="organization-text-link" onClick={clear}>
            清除筛选
          </button>
        </div>
      )}
      <div className="mt-4">
        {error ? (
          <WorkspaceNotice tone={code === 403 ? "info" : "error"}>
            {error}
            <button
              className="organization-text-link"
              onClick={() => setRefresh((v) => v + 1)}
            >
              重新读取
            </button>
          </WorkspaceNotice>
        ) : !data ? (
          <WorkspaceLoading />
        ) : !data.items.length ? (
          <WorkspaceEmpty
            title={filtered ? "没有符合条件的投递" : "等待第一份投递"}
            description={
              filtered
                ? "调整搜索条件或清除筛选。"
                : "学生向本企业职位提交后，材料将汇总到这里。"
            }
          >
            {filtered ? (
              <button className="organization-secondary" onClick={clear}>
                清除筛选
              </button>
            ) : (
              <Link
                className="organization-primary"
                href="/enterprise/jobs?publish=1"
              >
                发布职位
              </Link>
            )}
          </WorkspaceEmpty>
        ) : (
          <>
            <div data-ui="table-wrap" className="organization-desktop-table">
              <table>
                <thead>
                  <tr>
                    <th>候选人</th>
                    <th>职位</th>
                    <th className="text-right">简历匹配</th>
                    <th className="text-right">测评</th>
                    <th>状态</th>
                    <th>投递时间</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((i) => (
                    <tr key={i.application_id}>
                      <td>
                        <Link
                          className="font-medium text-foreground hover:underline"
                          href={`/enterprise/applications/${encodeURIComponent(i.application_id)}`}
                        >
                          {i.student_name || `候选人·${i.student_id.slice(-4)}`}
                        </Link>
                        <div className="flex flex-wrap items-center gap-2">
                          <CopyId value={i.student_id} />
                          <Link className="organization-text-link" href={`/enterprise/candidates/${encodeURIComponent(i.student_id)}`}>
                            查看名片
                          </Link>
                        </div>
                      </td>
                      <td>{i.job_title}</td>
                      <td className="text-right">
                        {i.resume_fit_score ?? "—"}
                      </td>
                      <td className="text-right">
                        {i.assessment_score ?? "—"}
                      </td>
                      <td>
                        <Status
                          tone={
                            i.status === "已录用"
                              ? "success"
                              : i.status === "面试中"
                                ? "info"
                                : "neutral"
                          }
                        >
                          {i.status}
                        </Status>
                      </td>
                      <td>
                        {new Date(i.applied_at).toLocaleDateString("zh-CN")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="organization-mobile-list">
              {data.items.map((i) => (
                <article
                  key={i.application_id}
                  className="organization-mobile-inbox-row"
                >
                  <div>
                    <strong>
                      {i.student_name || `候选人·${i.student_id.slice(-4)}`}
                    </strong>
                    <Status
                      tone={
                        i.status === "已录用"
                          ? "success"
                          : i.status === "面试中"
                            ? "info"
                            : "neutral"
                      }
                    >
                      {i.status}
                    </Status>
                  </div>
                  <p>
                    <span>{i.job_title}</span>
                    <span>
                      匹配 {i.resume_fit_score ?? "—"} ·{" "}
                      {i.applied_at.slice(5, 10)}
                    </span>
                  </p>
                  <div className="mt-2">
                    <Link className="organization-text-link" href={`/enterprise/candidates/${encodeURIComponent(i.student_id)}`}>
                      查看名片
                    </Link>
                    <Link className="organization-text-link" href={`/enterprise/applications/${encodeURIComponent(i.application_id)}`}>
                      查看投递
                    </Link>
                  </div>
                </article>
              ))}
            </div>
            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-xs text-muted-foreground">
              <span>
                共 {data.total} 条 · 第 {page + 1} 页
              </span>
              {data.total > 50 && (
                <div className="flex gap-2">
                  <button
                    className="organization-secondary"
                    disabled={!page}
                    onClick={() => setPage((v) => v - 1)}
                  >
                    上一页
                  </button>
                  <button
                    className="organization-secondary"
                    disabled={(page + 1) * 50 >= data.total}
                    onClick={() => setPage((v) => v + 1)}
                  >
                    下一页
                  </button>
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </section>
  );
}
