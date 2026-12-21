"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Button } from "@/components/ui/button";
import { OrganizationPageHeader } from "./organization-page-header";
import { WorkspaceNotice } from "./workspace-feedback";
export function WorkspaceError({ reset }: { reset: () => void }) {
  const pathname = usePathname();
  const role = pathname.startsWith("/school") ? "school" : "enterprise";
  return <div><OrganizationPageHeader title="工作台暂时无法加载" description="可能是网络连接中断，或当前记录已不可访问。请重试加载；如果登录已过期，可重新登录后继续。" /><section className="organization-section"><WorkspaceNotice tone="error">页面尚未加载完成，不代表业务操作已成功或数据已经丢失。</WorkspaceNotice><div className="organization-form-actions mt-5"><Button onClick={reset}>重新加载</Button><Link className="organization-secondary" href={"/" + role + "/dashboard"}>返回工作总览</Link><Link className="organization-text-link" href={"/login?role=" + role}>重新登录</Link></div></section></div>;
}
