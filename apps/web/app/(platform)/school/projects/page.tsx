import { getSchoolProjectsData } from "@/lib/api/client";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { SchoolProjectsWorkbench } from "@/components/school/projects-workbench";
import { cookies } from "next/headers";
import { AUTH_COOKIE_NAME } from "@/lib/auth-client";

export default async function SchoolProjectsPage() {
  const token = (await cookies()).get(AUTH_COOKIE_NAME)?.value ?? null;
  const data = await getSchoolProjectsData(token).catch(() => null);

  return (
    <div className="space-y-4">
      <OrganizationPageHeader
        title="实践项目"
        description="发布实践机会，管理项目招募记录。"
      />
      <SchoolProjectsWorkbench
        initialProjects={data?.projects ?? []}
        initialReadFailed={!data}
      />
    </div>
  );
}
