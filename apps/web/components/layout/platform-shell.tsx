import * as React from "react";
import { AppHeader } from "@/components/layout/app-header";
import { AppSidebar } from "@/components/layout/app-sidebar";
import { PlatformRole } from "@/lib/types";
import { FloatingAgent } from "@/components/agent/floating-agent";

export function PlatformShell({
  role,
  pathname,
  title,
  children,
}: {
  role: PlatformRole;
  pathname: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="workspace-shell min-h-[100dvh]">
      <a href="#platform-content" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-cyan-200 focus:px-4 focus:py-2 focus:text-slate-950">跳转到主要内容</a>
      <AppHeader role={role} title={title} pathname={pathname} />
      <div className="relative mx-auto flex w-full max-w-[1480px] gap-7 px-4 pb-12 pt-[8.75rem] sm:px-6 lg:pt-[6.5rem] xl:px-8">
        <AppSidebar role={role} pathname={pathname} />
        <main id="platform-content" className="min-w-0 flex-1 pb-8">{children}</main>
      </div>
      <FloatingAgent role={role} />
    </div>
  );
}
