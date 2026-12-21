import { cookies } from "next/headers";
import { AUTH_COOKIE_NAME } from "@/lib/auth-client";
import { getEnterpriseAnalyticsData } from "@/lib/api/client";
import { EnterpriseAnalyticsWorkbench } from "@/components/enterprise/analytics-workbench";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
export default async function Page() {
  const token = (await cookies()).get(AUTH_COOKIE_NAME)?.value ?? null;
  return (
    <>
      <OrganizationPageHeader
        title="招聘统计"
        description="统计范围为本企业已收到的投递与招聘记录。"
        backHref="/enterprise/overview"
      />
      <EnterpriseAnalyticsWorkbench
        initialData={await getEnterpriseAnalyticsData(token)}
      />
    </>
  );
}
