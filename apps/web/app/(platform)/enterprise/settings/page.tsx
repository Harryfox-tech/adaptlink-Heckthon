import { getEnterpriseSettingsData } from "@/lib/api/client";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { EnterpriseSettingsWorkbench } from "@/components/enterprise/settings-workbench";
import { cookies } from "next/headers";
import { AUTH_COOKIE_NAME } from "@/lib/auth-client";

export default async function EnterpriseSettingsPage() {
  const token = (await cookies()).get(AUTH_COOKIE_NAME)?.value ?? null;
  const data = await getEnterpriseSettingsData(token);

  return (
    <div className="space-y-4">
      <OrganizationPageHeader
        title="权限与治理"
        description="管理角色分工与数据使用规则。"
      />
      <EnterpriseSettingsWorkbench initialData={data} />
    </div>
  );
}
