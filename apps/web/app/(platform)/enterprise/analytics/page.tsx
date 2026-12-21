import { getEnterpriseAnalyticsData } from "@/lib/api/client";
import { EnterpriseAnalyticsWorkbench } from "@/components/enterprise/analytics-workbench";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { cookies } from "next/headers";
import { AUTH_COOKIE_NAME } from "@/lib/auth-client";
import { AdaptationWorkspace } from "@/components/organization/adaptation-workspace";
import { PROCESS_STAGES, type StageId } from "@/lib/adaptation";

export default async function EnterpriseAnalyticsPage({
  searchParams,
}: {
  searchParams: Promise<{ stage?: string }>;
}) {
  const { stage } = await searchParams;
  const selectedStage = PROCESS_STAGES.some((item) => item.id === stage)
    ? (stage as StageId)
    : "demand";
  const token = (await cookies()).get(AUTH_COOKIE_NAME)?.value ?? null;
  const data = await getEnterpriseAnalyticsData(token);

  return (
    <div className="space-y-4">
      <OrganizationPageHeader
        title="产教适配"
        description="准备需求、课程与产业资料，逐步完成协同分析。"
        scene="partnerships"
      />
      <AdaptationWorkspace role="enterprise" initialStage={selectedStage} />
    </div>
  );
}
