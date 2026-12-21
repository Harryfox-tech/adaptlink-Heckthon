"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { ArrowLeft } from "lucide-react";
import { AppHeader } from "@/components/layout/app-header";
import { FloatingAgent } from "@/components/agent/floating-agent";
import { WorkspaceDesktop } from "@/components/student/student-desktop";
import { ResumeWidget } from "@/components/student/student-desktop-widgets";
import type { AuthUser } from "@/lib/auth-client";
import { apps, groups, type OrganizationRole } from "./organization-apps";
import styles from "@/components/student/student-desktop.module.css";
import "./organization.css";

export function OrganizationShell({ role, user, children }: {
  role: OrganizationRole;
  user: AuthUser;
  children: ReactNode;
}) {
  const pathname = usePathname();
  const home = `/${role}/dashboard`;
  const desktop = pathname === home;
  const recentKey = `adaptlink:last-${role}-app:${user.id}`;
  const catalog = apps[role];
  const current = catalog.find(app => pathname === app.href || pathname.startsWith(app.href + "/"));
  useEffect(() => {
    if (!current) return;
    try {
      sessionStorage.setItem(recentKey, current.href);
    } catch { /* Browsers with storage disabled can still navigate. */ }
  }, [recentKey, current]);

  return (
    <div className={styles.workspace} data-student-desktop={desktop}>
      <a className="organization-skip" href="#platform-content">跳转到主要内容</a>
      <AppHeader role={role} title={role === "school" ? "高校工作区" : "企业工作区"}
        pathname={pathname} initialAccount={user} showNavigation={false} desktopChrome />
      {desktop ? (
        <main id="platform-content">
          <WorkspaceDesktop role={role} accountId={user.id} groups={groups[role]} apps={catalog}
            recentKey={recentKey} widgets={recent => (
              <aside className={styles.widgets} aria-label="工作小组件">
                {children}
                {recent && <ResumeWidget app={recent} label="继续上次" />}
              </aside>
            )} />
        </main>
      ) : (
        <div className="organization-workspace" data-role={role}>
          <div className={styles.appFrame}>
            <div className={styles.pageNavigation}>
              <Link className={styles.back} href={home} prefetch={false}>
                <ArrowLeft size={16} aria-hidden="true" /> 返回桌面
              </Link>
            </div>
            <main id="platform-content" className={`organization-main ${styles.appMain}`}>{children}</main>
          </div>
        </div>
      )}
      <FloatingAgent role={role} initialAccountId={user.id} desktopStyle />
    </div>
  );
}
