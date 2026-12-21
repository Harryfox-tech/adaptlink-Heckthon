import { getSchoolSettingsData } from "@/lib/api/client";
import { cookies } from "next/headers";
import { AUTH_COOKIE_NAME } from "@/lib/auth-client";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { SchoolSettingsWorkbench } from "@/components/school/settings-workbench";

export default async function SchoolSettingsPage() {
  const token = (await cookies()).get(AUTH_COOKIE_NAME)?.value ?? null;
  const data = await getSchoolSettingsData(token);

  return (
    <div className="space-y-4">
      <OrganizationPageHeader
        title="权限与治理"
        description="管理角色分工与数据使用规则。"
      />
      <SchoolSettingsWorkbench initialData={data} />
    </div>
  );
}
