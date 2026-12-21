import Link from "next/link";
import { cookies } from "next/headers";
import { AUTH_COOKIE_NAME } from "@/lib/auth-client";
import {
  getEnterpriseDashboardData,
  getEnterpriseApplications,
} from "@/lib/api/client";
import {
  OrganizationPageHeader,
  WorkspaceMetrics,
} from "@/components/organization/organization-page-header";
import {
  WorkspaceEmpty,
  WorkspaceNotice,
} from "@/components/organization/workspace-feedback";
import { AdaptationWorkspace } from "@/components/organization/adaptation-workspace";
import { Status } from "@/components/organization/workspace-controls";
export default async function Page() {
  const token = (await cookies()).get(AUTH_COOKIE_NAME)?.value ?? null;
  const [data, applications] = await Promise.all([
    getEnterpriseDashboardData(token),
    getEnterpriseApplications(token, { status: "已投递", limit: 5 }).catch(
      () => null,
    ),
  ]);
  const max = Math.max(1, ...data.funnel.map((v) => v.value));
  return (
    <>
      <OrganizationPageHeader
        title="招聘总览"
        description="处理新投递，查看职位与面试进展。"
      >
        <Link
          href="/enterprise/jobs?publish=1"
          className="organization-primary"
        >
          发布职位
        </Link>
      </OrganizationPageHeader>
      <WorkspaceMetrics
        metrics={data.metrics}
        links={{
          在招岗位: "/enterprise/jobs",
          收到投递: "/enterprise/applications",
          面试中: "/enterprise/applications?status=面试中",
          已录用: "/enterprise/applications?status=已录用",
        }}
      />
      {data.warnings.length > 0 && (
        <div className="space-y-2 mb-6">
          {data.warnings.map((w) => (
            <WorkspaceNotice key={w.message}>{w.message}</WorkspaceNotice>
          ))}
        </div>
      )}
      <div className="organization-overview-grid">
        <section className="organization-section">
          <div className="organization-section-head">
            <h2>待处理投递</h2>
            <Link
              href="/enterprise/applications?status=已投递"
              className="organization-text-link"
            >
              全部投递
            </Link>
          </div>
          {applications === null ? (
            <WorkspaceNotice>
              投递列表暂未读取，请进入收件箱重试。
            </WorkspaceNotice>
          ) : !applications.length ? (
            <WorkspaceEmpty
              title="暂无待处理投递"
              description="职位发布后，学生可向本企业提交材料。"
              href="/enterprise/jobs?publish=1"
              action="发布职位"
            />
          ) : (
            applications.map((a) => (
              <div key={a.applicationId} className="organization-list-row">
                <div>
                  <Link
                    className="font-medium hover:underline"
                    href={`/enterprise/applications/${a.applicationId}`}
                  >
                    {a.studentName || `候选人·${a.studentId.slice(-4)}`}
                  </Link>
                  <p>
                    {a.jobTitle} · {a.appliedAt.slice(0, 10)}
                  </p>
                </div>
                <Status tone="info">{a.status}</Status>
              </div>
            ))
          )}
        </section>
        <section className="organization-section !mt-0">
          <div className="organization-section-head">
            <h2>招聘进展</h2>
            <Link
              className="organization-text-link"
              href="/enterprise/recruitment-analytics"
            >
              统计
            </Link>
          </div>
          <p className="text-xs text-muted-foreground mb-4">
            范围：本企业累计收到的投递
          </p>
          {data.funnel.map((v) => (
            <div key={v.stage} className="mb-4">
              <div className="flex justify-between text-sm mb-2">
                <span>{v.stage}</span>
                <span className="tabular-nums">{v.value}</span>
              </div>
              <div className="h-2 rounded bg-muted">
                <div
                  className="h-2 rounded bg-primary"
                  style={{ width: `${(Math.max(0, v.value) / max) * 100}%` }}
                />
              </div>
            </div>
          ))}
        </section>
      </div>
      <div className="mt-6">
        <EnterpriseDashboardJobs />
      </div>
      <div className="mt-6">
        <AdaptationWorkspace role="enterprise" compact />
      </div>
    </>
  );
}
import { EnterpriseDashboardJobs } from "@/components/enterprise/dashboard-jobs";
