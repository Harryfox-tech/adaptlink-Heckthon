"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import type { DashboardMetric, TransformationProject } from "@/lib/types";
import {
  OrganizationPageHeader,
  WorkspaceMetrics,
} from "@/components/organization/organization-page-header";
import {
  WorkspaceEmpty,
  WorkspaceNotice,
  WorkspacePending,
} from "@/components/organization/workspace-feedback";
import { workspaceRequest } from "@/components/organization/workspace-request";
import { Button } from "@/components/ui/button";
type Dashboard = {
  metrics: DashboardMetric[];
  projects: TransformationProject[];
};
const statuses: Record<string, string> = {
  open: "开放对接",
  matched: "已对接",
  closed: "已关闭",
};
export default function SchoolTransformationDashboard() {
  const [data, setData] = useState<Dashboard | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    setData(null);
    try {
      const { user } = await workspaceRequest<{
        user: null | { id: string; role: string };
      }>("/api/auth/me");
      if (!user || user.role !== "school")
        throw new Error("请使用高校账号登录后查看合作项目。");
      setData(
        await workspaceRequest<Dashboard>(
          "/api/v1/transformation/dashboard/" +
            encodeURIComponent(user.id) +
            "/school",
        ),
      );
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "项目读取失败，请重试。",
      );
    } finally {
      setBusy(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);
  return (
    <div className="space-y-6">
      <OrganizationPageHeader
        title="成果合作"
        description="查看当前账号参与的合作项目与对接记录。"
        scene="science"
      >
        <Link
          href="/school/achievements/publish"
          className="organization-primary"
        >
          发布成果
        </Link>
        <Link
          href="/transformation/achievements"
          target="_blank"
          rel="noopener noreferrer"
          className="organization-secondary"
        >
          浏览成果库（新页面）
        </Link>
      </OrganizationPageHeader>
      <div className="organization-section-head">
        <h2>合作项目记录</h2>
        <Button variant="outline" disabled={busy} onClick={() => void load()}>
          刷新项目
        </Button>
      </div>
      {busy && <WorkspacePending>正在核对当前账号的合作项目…</WorkspacePending>}
      {error && <WorkspaceNotice tone="error">{error}</WorkspaceNotice>}
      {data && (
        <>
          {data.metrics.some((m) => Number(m.value) > 0) && (
            <WorkspaceMetrics metrics={data.metrics} />
          )}
          {data.projects.length ? (
            <section className="organization-section">
              {data.projects.map((project) => (
                <article
                  key={project.id}
                  className="flex flex-wrap items-start justify-between gap-4 border-b border-border py-5 last:border-0"
                >
                  <div className="min-w-0 flex-1">
                    <p className="mb-2 text-xs text-muted-foreground">
                      {statuses[project.status] ?? project.status} ·{" "}
                      {project.domain}
                    </p>
                    <h3 className="text-lg font-semibold">{project.title}</h3>
                    <p className="mt-2 text-sm text-muted-foreground">
                      {[project.maturityLevel, project.cooperationMode]
                        .filter(Boolean)
                        .join(" · ") || "转化条件未填写"}
                    </p>
                  </div>
                  <Link
                    href={
                      "/transformation/projects/" +
                      encodeURIComponent(project.id)
                    }
                    className="organization-secondary"
                    aria-label={"查看合作项目：" + project.title}
                  >
                    查看详情
                  </Link>
                </article>
              ))}
            </section>
          ) : (
            <WorkspaceEmpty
              scene="science"
              title="还没有成果合作项目"
              description="浏览公开需求与合作机会，找到合适的项目后发起对接。科技成果发布后可在成果库查看，不会自动成为一条合作记录。"
              href="/transformation/browse"
              action="浏览合作机会"
            />
          )}
        </>
      )}
    </div>
  );
}
