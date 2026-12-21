import { requireRoleSession } from "@/lib/auth-server";
import { OrganizationShell } from "@/components/organization/organization-shell";

export default async function EnterpriseLayout({ children }: { children: React.ReactNode }) {
  const { user } = await requireRoleSession("enterprise");
  return <OrganizationShell key={user.id} user={user} role="enterprise">{children}</OrganizationShell>;
}
