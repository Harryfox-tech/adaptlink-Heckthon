"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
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
type Stats = {
  total_projects: number;
  open_projects: number;
  matched_projects: number;
  total_applications: number;
  accepted_applications: number;
};
export default function ParkOverviewPage() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    setStats(null);
    try {
      setStats(await workspaceRequest<Stats>("/api/v1/transformation/stats"));
    } catch {
      setError("公开项目统计暂时无法读取，请稍后刷新重试。");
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
        title="平台合作动态"
        description="统计范围：全平台公开合作项目。"
        scene="science"
      >
        <Link href="/transformation/browse" className="organization-primary">
          浏览公开项目
        </Link>
        <Button variant="outline" disabled={busy} onClick={() => void load()}>
          刷新统计
        </Button>
      </OrganizationPageHeader>
      {busy && <WorkspacePending>正在读取平台公开项目统计…</WorkspacePending>}
      {error && <WorkspaceNotice tone="error">{error}</WorkspaceNotice>}
      {stats && Object.values(stats).some((v) => v > 0) && (
        <WorkspaceMetrics
          metrics={[
            {
              title: "平台项目总数",
              value: String(stats.total_projects),
              delta: "",
              hint: "合作项目累计",
            },
            {
              title: "开放项目",
              value: String(stats.open_projects),
              delta: "",
              hint: "当前可发起对接",
            },
            {
              title: "已完成对接",
              value: String(stats.matched_projects),
              delta: "",
              hint: "项目状态为已对接",
            },
            {
              title: "申请记录",
              value: String(stats.total_applications),
              delta: "",
              hint: "平台合作申请累计",
            },
          ]}
        />
      )}
      {stats && stats.total_projects === 0 && (
        <WorkspaceEmpty
          title="暂无平台合作项目"
          description="平台公开项目发布后，统计会更新。"
          href="/transformation/browse"
          action="浏览合作机会"
        />
      )}
    </div>
  );
}
