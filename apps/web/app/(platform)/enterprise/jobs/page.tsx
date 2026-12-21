import { getEnterpriseJobsCenterData } from "@/lib/api/client";
import { EnterpriseJobsCenterWorkbench } from "@/components/enterprise/jobs-center-workbench";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { cookies } from "next/headers";
import { AUTH_COOKIE_NAME } from "@/lib/auth-client";

export default async function EnterpriseJobsPage() {
  const token = (await cookies()).get(AUTH_COOKIE_NAME)?.value ?? null;
  const data = await getEnterpriseJobsCenterData(token);

  return (
    <div className="space-y-4">
      <OrganizationPageHeader
        title="职位"
        description="管理在招职位与岗位能力模型。"
      />
      <EnterpriseJobsCenterWorkbench initialData={data} />
    </div>
  );
}
