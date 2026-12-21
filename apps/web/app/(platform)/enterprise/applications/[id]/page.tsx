import Link from "next/link";
import { cookies } from "next/headers";
import { Check, CircleAlert } from "lucide-react";
import { AUTH_COOKIE_NAME } from "@/lib/auth-client";
import {
  ApiError,
  getEnterpriseApplicationPackage,
  getEnterpriseCandidateDetail,
} from "@/lib/api/client";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { CopyId, Status } from "@/components/organization/workspace-controls";
import { RecordError } from "@/components/organization/record-error";
import { ReceivedReports } from "@/components/simulator/report-sharing";
import { labelSimulationType } from "@/lib/ui-labels";
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const token = (await cookies()).get(AUTH_COOKIE_NAME)?.value ?? null;
  let pkg;
  try {
    pkg = await getEnterpriseApplicationPackage(token, id);
  } catch (e) {
    return (
      <RecordError
        title={
          e instanceof ApiError && [403, 404].includes(e.status)
            ? "找不到投递材料"
            : "材料读取失败"
        }
        description={
          e instanceof ApiError && [403, 404].includes(e.status)
            ? "记录不存在或当前账号没有访问权限。"
            : "服务连接未完成，请重试。"
        }
        backHref="/enterprise/applications"
        retryHref={
          e instanceof ApiError && [403, 404].includes(e.status)
            ? undefined
            : `/enterprise/applications/${id}`
        }
      />
    );
  }
  if (!pkg)
    return (
      <RecordError
        title="找不到投递材料"
        description="记录不存在或当前账号没有访问权限。"
        backHref="/enterprise/applications"
      />
    );
  const detail = await getEnterpriseCandidateDetail(token, pkg.studentId).catch(
    () => null,
  );
  const name = detail?.name || `候选人·${pkg.studentId.slice(-4)}`;
  const feedback = `/enterprise/recruitment?application_id=${encodeURIComponent(id)}`;
  return (
    <div className="space-y-6">
      <OrganizationPageHeader
        title={name}
        description={`${pkg.jobTitle} · 投递于 ${pkg.submittedAt.slice(0, 10)}`}
        backHref="/enterprise/applications"
      >
        <Link href={feedback} className="organization-primary">
          记录面试评价
        </Link>
      </OrganizationPageHeader>
      <div className="flex flex-wrap gap-4 items-center">
        <Status tone={pkg.status === "已录用" ? "success" : "info"}>
          {pkg.status}
        </Status>
        <CopyId value={pkg.applicationId} />
        <Link
          className="organization-text-link"
          href={`/enterprise/candidates/${encodeURIComponent(pkg.studentId)}`}
        >
          查看候选人名片
        </Link>
      </div>
      <div className="organization-overview-grid">
        <div className="space-y-6">
          <section className="organization-section">
            <div className="organization-section-head">
              <h2>简历匹配证据</h2>
              <strong className="text-xl tabular-nums">
                {pkg.resumeAnalysis.analysis.fitScore}
                <span className="text-xs font-normal text-muted-foreground">
                  {" "}
                  /100
                </span>
              </strong>
            </div>
            <p className="text-sm text-muted-foreground">
              {pkg.resumeAnalysis.analysis.fitSummary}
            </p>
            <p className="text-xs text-muted-foreground mt-2">
              分数描述简历与职位要求的相关性。
            </p>
            {[
              ["匹配亮点", pkg.resumeAnalysis.analysis.highlights],
              ["需要核实", pkg.resumeAnalysis.analysis.risks],
            ].map(
              ([title, items]) =>
                (items as string[]).length > 0 && (
                  <section key={title as string} className="mt-5">
                    <h3>{title}</h3>
                    <ul className="mt-2 space-y-2">
                      {(items as string[]).map((v) => (
                        <li
                          key={v}
                          className="flex gap-2 text-sm text-muted-foreground"
                        >
                          {title === "匹配亮点" ? (
                            <Check size={15} className="shrink-0 mt-1" />
                          ) : (
                            <CircleAlert size={15} className="shrink-0 mt-1" />
                          )}
                          {v}
                        </li>
                      ))}
                    </ul>
                  </section>
                ),
            )}
          </section>
          <section className="organization-section">
            <h2>简历原文</h2>
            <p className="mt-3 whitespace-pre-wrap text-sm leading-6 text-muted-foreground line-clamp-6">
              {pkg.resumeText || "未提供原文"}
            </p>
            {pkg.resumeText && (
              <details className="mt-3">
                <summary className="cursor-pointer text-sm text-primary">
                  展开完整简历
                </summary>
                <p className="whitespace-pre-wrap text-sm leading-6 mt-3">
                  {pkg.resumeText}
                </p>
              </details>
            )}
          </section>
          {(pkg.assessmentResult.dimensions.length > 0 ||
            pkg.assessmentResult.overallScore != null) && (
            <section className="organization-section">
              <h2>岗位测评</h2>
              <p className="text-sm text-muted-foreground mt-2">
                {pkg.assessmentResult.summary}
              </p>
              {pkg.assessmentResult.dimensions.map((d) => (
                <div key={d.dimension} className="organization-list-row">
                  <div>
                    <strong>{d.dimension}</strong>
                    <p>{d.comment}</p>
                  </div>
                  <span>{d.score}</span>
                </div>
              ))}
            </section>
          )}
          {!!pkg.simulationDigest.length && (
            <section className="organization-section">
              <h2>已附模拟记录</h2>
              {pkg.simulationDigest.map((d) => (
                <div key={d.sessionId} className="organization-list-row">
                  <div>
                    <strong>
                      {labelSimulationType(d.simulationType)} · {d.overallScore}
                    </strong>
                    <p>{d.summary}</p>
                  </div>
                  <time className="text-xs text-muted-foreground">
                    {d.createdAt.slice(0, 10)}
                  </time>
                </div>
              ))}
            </section>
          )}
          {pkg.trainingShareId && (
            <section className="organization-section">
              <h2 className="mb-4">授权训练摘要</h2>
              <ReceivedReports workspace shareId={pkg.trainingShareId} />
            </section>
          )}
        </div>
        <aside className="space-y-6">
          <section className="organization-section">
            <h2>投递材料</h2>
            <dl className="mt-4 space-y-4 text-sm">
              <div>
                <dt className="text-xs text-muted-foreground">简历文件</dt>
                <dd>{pkg.resumeName}</dd>
              </div>
              <div>
                <dt className="text-xs text-muted-foreground">训练摘要</dt>
                <dd>{pkg.trainingShareId ? "已附，读取时核验授权" : "未附"}</dd>
              </div>
              {!!pkg.simulationDigest.length && (
                <div>
                  <dt className="text-xs text-muted-foreground">模拟记录</dt>
                  <dd>{pkg.simulationDigest.length} 条</dd>
                </div>
              )}
            </dl>
          </section>
          {!!pkg.assessmentResult.recommendations.length && (
            <section className="organization-section">
              <h2>面试追问参考</h2>
              <ul className="mt-3 list-disc pl-4 text-sm text-muted-foreground space-y-3">
                {pkg.assessmentResult.recommendations.map((v) => (
                  <li key={v}>{v}</li>
                ))}
              </ul>
            </section>
          )}
        </aside>
      </div>
      <div className="organization-mobile-record-action">
        <Link href={feedback} className="organization-primary">
          记录面试评价
        </Link>
      </div>
    </div>
  );
}
