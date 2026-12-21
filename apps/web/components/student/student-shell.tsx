"use client";

import Link from "next/link";
import { useEffect } from "react";
import { usePathname } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { AppHeader } from "@/components/layout/app-header";
import { FloatingAgent } from "@/components/agent/floating-agent";
import type { AuthUser } from "@/lib/auth-client";
import { STUDENT_DESKTOP, studentApps, studentRecentAppKey } from "./desktop-apps";
import styles from "./student-desktop.module.css";

export function StudentShell({ children, user }: { children: React.ReactNode; user: AuthUser }) {
  const pathname = usePathname();
  const desktop = pathname === STUDENT_DESKTOP;
  const app = studentApps.find((item) => item.href === pathname);

  useEffect(() => {
    if (!app) return;
    try {
      sessionStorage.setItem(studentRecentAppKey(user.id), app.href);
    } catch { /* Working without session storage only hides the recent shortcut. */ }
  }, [app, user.id]);

  return (
    <div className={`student-workspace ${styles.workspace}`} data-student-desktop={desktop}>
      <a className="student-skip" href="#platform-content">跳转到主要内容</a>
      <AppHeader role="student" title="学生工作区" pathname={pathname} initialAccount={user} showNavigation={false} desktopChrome />
      {desktop ? (
        <main id="platform-content">{children}</main>
      ) : (
        <div className={styles.appFrame}>
          <div className={styles.pageNavigation}>
            <Link className={styles.back} href={STUDENT_DESKTOP} prefetch={false}>
              <ArrowLeft size={16} aria-hidden="true" /> 返回桌面
            </Link>
          </div>
          <main id="platform-content" className={`student-main ${styles.appMain}`}>{children}</main>
        </div>
      )}
      <FloatingAgent role="student" initialAccountId={user.id} desktopStyle />
    </div>
  );
}
