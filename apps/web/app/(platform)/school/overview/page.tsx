import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { schoolWorkspaces } from "@/lib/platform-nav";

export default function SchoolDashboardPage() {
  const [academic, ...otherWorkspaces] = schoolWorkspaces;
  return (
    <>
      <OrganizationPageHeader
        title="高校工作台"
        description="选择要处理的业务。"
      />
      <section className="organization-section organization-school-academic">
        <div>
          <h2>{academic.label}</h2>
          <ol className="organization-school-steps" aria-label="专业调整流程">
            <li>研判产业需求</li>
            <li>核对培养方案与政策</li>
            <li>起草并复核调整建议</li>
          </ol>
        </div>
        <Link href={academic.href} className="organization-primary">
          {academic.action} <ArrowUpRight size={16} aria-hidden="true" />
        </Link>
      </section>
      <div className="organization-overview-grid">
        {otherWorkspaces.map(({ href, label, description, action, icon: Icon }) => (
          <section className="organization-section organization-school-entry" key={href}>
            <Icon size={21} aria-hidden="true" />
            <h2>{label}</h2>
            <p>{description}</p>
            <Link className="organization-text-link" href={href}>
              {action} <ArrowUpRight size={16} aria-hidden="true" />
            </Link>
          </section>
        ))}
      </div>
    </>
  );
}
