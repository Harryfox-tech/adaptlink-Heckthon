import Link from "next/link";
import { cookies } from "next/headers";
import { AUTH_COOKIE_NAME } from "@/lib/auth-client";
import { ApiError, getEnterpriseCandidateDetail } from "@/lib/api/client";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { RecordError } from "@/components/organization/record-error";
import { WorkspaceNotice } from "@/components/organization/workspace-feedback";
import { Status } from "@/components/organization/workspace-controls";
import { CareerCard } from "@/components/profile/career-card";
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const token = (await cookies()).get(AUTH_COOKIE_NAME)?.value ?? null;
  let d;
  try {
    d = await getEnterpriseCandidateDetail(token, id);
  } catch (e) {
    const missing = e instanceof ApiError && [403, 404].includes(e.status);
    return (
      <RecordError
        people
        title={missing ? "找不到候选人" : "候选人读取失败"}
        description={
          missing
            ? "该候选人没有向本企业提供可访问的投递。"
            : "连接服务失败，请重试。"
        }
        backHref="/enterprise/applications"
        retryHref={missing ? undefined : `/enterprise/candidates/${id}`}
      />
    );
  }
  return (
    <div className="space-y-5">
      <OrganizationPageHeader
        title="候选人名片"
        description="查看候选人分享的项目和本企业收到的应聘材料。"
        backHref="/enterprise/applications"
      />
      <CareerCard name={d.name} data={d.careerCard ?? {
        target_role: "", school: "", major: "", introduction: "", skills: [], projects: [], share_with_application_companies: false,
      }} />
      <div className="organization-overview-grid">
        <section className="organization-section !mt-0">
          <h2>本企业收到的投递</h2>
          {d.applicationPackages.map((p) => (
            <div key={p.applicationId} className="organization-list-row">
              <div>
                <Link
                  className="font-medium hover:underline"
                  href={`/enterprise/applications/${p.applicationId}`}
                >
                  {p.jobTitle}
                </Link>
                <p>
                  投递于 {p.submittedAt.slice(0, 10)}
                </p>
              </div>
              <Status>{p.status}</Status>
            </div>
          ))}
        </section>
        <section className="organization-section !mt-0">
          <h2>招聘资料</h2>
          {!d.careerCard && <div className="mt-4"><WorkspaceNotice>候选人尚未分享个人名片，可以先查看本企业收到的材料。</WorkspaceNotice></div>}
          {d.applicationPackages.map(p => <div className="organization-list-row" key={p.applicationId}>
            <div><strong>{p.resumeName || "简历"}</strong><p>{p.jobTitle}{p.trainingShareId ? " · 附授权训练报告" : ""}</p></div>
            <Link className="organization-text-link" href={`/enterprise/applications/${p.applicationId}`}>查看材料</Link>
          </div>)}
        </section>
      </div>
    </div>
  );
}
