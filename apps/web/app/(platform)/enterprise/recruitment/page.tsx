import {
  getEnterpriseRecruitmentData,
  getEnterpriseApplications,
} from "@/lib/api/client";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { EnterpriseRecruitmentWorkbench } from "@/components/enterprise/recruitment-workbench";
import { cookies } from "next/headers";
import { AUTH_COOKIE_NAME } from "@/lib/auth-client";

export default async function EnterpriseRecruitmentPage() {
  const token = (await cookies()).get(AUTH_COOKIE_NAME)?.value ?? null;
  const [data, applications] = await Promise.all([
    getEnterpriseRecruitmentData(token),
    getEnterpriseApplications(token, { limit: 80 }),
  ]);

  return (
    <div className="space-y-4">
      <OrganizationPageHeader
        title="面试评价"
        description="根据本次回答记录能力表现与观察依据。"
      />
      <EnterpriseRecruitmentWorkbench
        initialData={data}
        applications={applications}
      />
    </div>
  );
}
