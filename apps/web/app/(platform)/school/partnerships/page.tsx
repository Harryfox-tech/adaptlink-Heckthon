import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { WorkspaceNotice } from "@/components/organization/workspace-feedback";
export default function Page() {
  return (
    <>
      <OrganizationPageHeader
        title="校企协同"
        description="明确合作问题、交付成果与双方投入。"
      />
      <WorkspaceNotice>
        合作关系与过程反馈尚未接入，暂不能展示协同进度。
      </WorkspaceNotice>
      <div className="grid gap-6 md:grid-cols-2 mt-6">
        <section className="organization-section">
          <h2>发布实践项目</h2>
          <p className="mt-2 mb-4 text-sm text-muted-foreground">
            整理合作目标与要求，发布可供对接的信息。
          </p>
          <Link
            href="/school/projects?publish=1"
            className="organization-secondary"
          >
            发布实践项目
          </Link>
        </section>
        <section className="organization-section !mt-0">
          <h2>浏览企业需求</h2>
          <p className="mt-2 mb-4 text-sm text-muted-foreground">
            查看平台公开信息，了解潜在合作方向。
          </p>
          <Link
            href="/transformation/demands"
            target="_blank"
            rel="noopener noreferrer"
            className="organization-secondary"
          >
            浏览企业需求
            <ArrowUpRight size={14} />
            （新页面）
          </Link>
        </section>
      </div>
    </>
  );
}
