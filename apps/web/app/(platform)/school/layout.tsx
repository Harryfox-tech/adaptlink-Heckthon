import { requireRoleSession } from "@/lib/auth-server";
import { OrganizationShell } from "@/components/organization/organization-shell";

export default async function SchoolLayout({ children }: { children: React.ReactNode }) {
  const { user } = await requireRoleSession("school");
  return <OrganizationShell key={user.id} user={user} role="school">{children}</OrganizationShell>;
}
