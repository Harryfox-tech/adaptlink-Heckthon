"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  SidePanel,
  Status,
  TagsInput,
  useDebounced,
} from "@/components/organization/workspace-controls";
import { RefreshCw, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  WorkspaceEmpty,
  WorkspaceField,
  WorkspaceNotice,
  WorkspacePending,
  WorkspaceLoading,
} from "@/components/organization/workspace-feedback";
import { workspaceRequest } from "@/components/organization/workspace-request";

type PublishedJob = {
  job_id: string;
  title: string;
  location: string;
  required_skills: string[];
  description?: string | null;
};
export function EnterpriseJobPublisher() {
  const [open, setOpen] = useState(false);
  const [skills, setSkills] = useState<string[]>([]);
  const [keyword, setKeyword] = useState("");
  const query = useDebounced(keyword);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [countStatus, setCountStatus] = useState<
    "loading" | "ready" | "unavailable"
  >("loading");
  const [highlight, setHighlight] = useState("");
  const [jobs, setJobs] = useState<PublishedJob[]>([]);
  const [reading, setReading] = useState(true);
  const [readError, setReadError] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [tone, setTone] = useState<"success" | "error" | "warning">("success");
  const [published, setPublished] = useState(false);
  const request = useRef({ signature: "", key: "" });
  const formRef = useRef<HTMLFormElement>(null);
  async function refresh() {
    setReading(true);
    setReadError("");
    try {
      setJobs(
        await workspaceRequest<PublishedJob[]>("/api/v1/enterprise/jobs"),
      );
    } catch (error) {
      setReadError(
        error instanceof Error ? error.message : "岗位列表加载失败，请重试。",
      );
    } finally {
      setReading(false);
    }
  }
  useEffect(() => {
    void refresh();
    setOpen(new URLSearchParams(location.search).get("publish") === "1");
  }, []);
  useEffect(() => {
    let active = true;
    setCountStatus("loading");
    fetch("/api/v1/enterprise/job-application-counts", { cache: "no-store" })
      .then((r) => {
        if (!r.ok) throw new Error("投递数量暂未读取");
        return r.json();
      })
      .then((v: Record<string, { count: number }>) => {
        if (active) {
          setCounts(
            Object.fromEntries(
              jobs.map((j) => [j.job_id, v[j.job_id]?.count ?? 0]),
            ),
          );
          setCountStatus("ready");
        }
      })
      .catch(() => {
        if (active) {
          setCounts({});
          setCountStatus("unavailable");
        }
      });
    return () => {
      active = false;
    };
  }, [jobs]);
  useEffect(() => {
    if (!highlight) return;
    const t = setTimeout(() => setHighlight(""), 2000);
    return () => clearTimeout(t);
  }, [highlight]);
  async function publish(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || published) return;
    const fields = new FormData(event.currentTarget);
    const value = (name: string) => String(fields.get(name) ?? "").trim();
    const payload = {
      title: value("title"),
      location: value("location"),
      required_skills: value("skills")
        .split(/[,，、\n]/)
        .map((item) => item.trim())
        .filter(Boolean),
      description: value("description"),
    };
    if (!payload.title || !payload.location || !payload.description) {
      setTone("error");
      setMessage("请填写岗位名称、工作地点和岗位职责。");
      return;
    }
    const signature = JSON.stringify(payload);
    if (request.current.signature !== signature)
      request.current = { signature, key: crypto.randomUUID() };
    setBusy(true);
    setMessage("");
    try {
      const job = await workspaceRequest<PublishedJob>(
        "/api/v1/enterprise/jobs",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            ...payload,
            idempotency_key: request.current.key,
          }),
        },
      );
      if (!job.job_id)
        throw new Error("岗位尚未确认保存，请刷新岗位列表核对。");
      setPublished(true);
      try {
        const list = await workspaceRequest<PublishedJob[]>(
          "/api/v1/enterprise/jobs",
        );
        setJobs(list);
        setReadError("");
        if (!list.some((item) => item.job_id === job.job_id))
          throw new Error("待核验");
        setTone("success");
        setMessage("岗位已发布，并在本企业岗位列表中核验。");
        setHighlight(job.job_id);
        setOpen(false);
      } catch {
        setTone("warning");
        setMessage(
          "岗位已提交，列表暂未核验。请刷新岗位列表查看，避免重复发布。",
        );
      }
    } catch (error) {
      setTone("error");
      setMessage(
        error instanceof Error ? error.message : "岗位发布未完成，请重试。",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="space-y-4">
      <section className="organization-section">
        <div className="organization-section-head">
          <h2>在招职位{!reading && !readError && `（${jobs.length}）`}</h2>
          <div className="flex gap-2">
            <Button
              variant="outline"
              disabled={reading || busy}
              onClick={() => void refresh()}
              aria-label="刷新职位列表"
            >
              <RefreshCw size={14} />
            </Button>
            <Button onClick={() => setOpen(true)}>
              <Plus size={14} />
              发布职位
            </Button>
          </div>
        </div>
        <div className="organization-list-toolbar">
          <Input
            aria-label="搜索职位"
            placeholder="搜索职位名称或工作地点"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
          />
        </div>
        {reading ? (
          <WorkspaceLoading compact />
        ) : readError ? (
          <WorkspaceNotice tone="error">
            {readError}
            <button
              className="organization-text-link"
              onClick={() => void refresh()}
            >
              重试
            </button>
          </WorkspaceNotice>
        ) : !jobs.length ? (
          <WorkspaceEmpty
            title="还没有在招职位"
            description="发布第一个职位，开始接收学生投递。"
          >
            <button
              className="organization-primary"
              onClick={() => setOpen(true)}
            >
              发布职位
            </button>
          </WorkspaceEmpty>
        ) : !jobs.some((j) =>
            (j.title + j.location).toLowerCase().includes(query.toLowerCase()),
          ) ? (
          <WorkspaceEmpty
            title="没有符合条件的职位"
            description="试试其他关键词。"
          >
            <button
              className="organization-secondary"
              onClick={() => setKeyword("")}
            >
              清除筛选
            </button>
          </WorkspaceEmpty>
        ) : (
          <div data-ui="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>职位名称</th>
                  <th>地点</th>
                  <th>能力要求</th>
                  <th>投递</th>
                  <th>状态</th>
                </tr>
              </thead>
              <tbody>
                {jobs
                  .filter((j) =>
                    (j.title + j.location)
                      .toLowerCase()
                      .includes(query.toLowerCase()),
                  )
                  .map((j) => (
                    <tr
                      key={j.job_id}
                      style={
                        highlight === j.job_id
                          ? { background: "#eef2fd" }
                          : undefined
                      }
                    >
                      <td>
                        <Link
                          href={`/enterprise/applications?job_id=${encodeURIComponent(j.job_id)}`}
                          className="font-medium hover:underline"
                        >
                          {j.title}
                        </Link>
                      </td>
                      <td>{j.location}</td>
                      <td>
                        {j.required_skills.slice(0, 2).join(" · ") || "—"}
                        {j.required_skills.length > 2 &&
                          ` +${j.required_skills.length - 2}`}
                      </td>
                      <td>
                        {countStatus === "loading"
                          ? "读取中…"
                          : countStatus === "unavailable"
                            ? "暂未读取"
                            : counts[j.job_id] === undefined
                              ? "—"
                              : counts[j.job_id] === 0
                                ? "暂无投递"
                                : `${counts[j.job_id]} 份`}
                      </td>
                      <td>
                        <Status tone="info">在招</Status>
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {message && !open && (
        <WorkspaceNotice tone={tone}>{message}</WorkspaceNotice>
      )}
      <SidePanel
        open={open}
        title="发布职位"
        onClose={() => setOpen(false)}
        busy={busy}
      >
        <form
          ref={formRef}
          className="space-y-5"
          onSubmit={(event) => void publish(event)}
          onChange={() => {
            if (!busy) {
              setPublished(false);
              setMessage("");
            }
          }}
        >
          <div className="organization-section-head">
            <div>
              <h2>发布招聘岗位</h2>
              <p>
                发布后，学生可在平台内查看并投递。能力建模需在另一个标签中进行。
              </p>
            </div>
          </div>
          <fieldset disabled={busy} className="min-w-0 space-y-5">
            <div className="organization-form-grid">
              <WorkspaceField id="publish-job-title" label="岗位名称" required>
                <Input
                  id="publish-job-title"
                  name="title"
                  required
                  maxLength={120}
                  placeholder="如：产品运营实习生"
                />
              </WorkspaceField>
              <WorkspaceField
                id="publish-job-location"
                label="工作地点"
                required
              >
                <Input
                  id="publish-job-location"
                  name="location"
                  required
                  maxLength={100}
                  placeholder="如：杭州 / 远程"
                />
              </WorkspaceField>
            </div>
            <WorkspaceField id="publish-job-skills" label="必备能力">
              <TagsInput
                id="publish-job-skills"
                name="skills"
                value={skills}
                onChange={setSkills}
              />
            </WorkspaceField>
            <WorkspaceField
              id="publish-job-description"
              label="职责与招聘要求"
              required
            >
              <Textarea
                id="publish-job-description"
                name="description"
                required
                rows={5}
                placeholder="说明日常工作、目标、任职要求与可接受的经验范围。"
              />
            </WorkspaceField>
            <div className="organization-form-actions">
              <Button
                type="button"
                variant="outline"
                onClick={() => setOpen(false)}
              >
                取消
              </Button>
              <Button type="submit" disabled={busy || published}>
                {busy
                  ? "发布并核验中…"
                  : published
                    ? "该岗位已提交"
                    : "发布招聘岗位"}
              </Button>
              {published && (
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => {
                    formRef.current?.reset();
                    setPublished(false);
                    setMessage("");
                    request.current = { signature: "", key: "" };
                  }}
                >
                  准备另一个岗位
                </Button>
              )}
            </div>
          </fieldset>
          {busy && (
            <WorkspacePending>正在发布岗位并核对保存结果…</WorkspacePending>
          )}
          {message && (
            <div className="mt-4">
              <WorkspaceNotice tone={tone}>{message}</WorkspaceNotice>
            </div>
          )}
        </form>
      </SidePanel>
    </div>
  );
}
