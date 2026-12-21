import Link from "next/link";
import { platformNavMap, platformRoleName } from "@/lib/platform-nav";
import { PlatformRole } from "@/lib/types";
import { cn } from "@/lib/utils";

export function AppSidebar({ role, pathname }: { role: PlatformRole; pathname: string }) {
  return (
    <aside className="workspace-sidebar sticky top-[6.5rem] hidden h-[calc(100dvh-8rem)] w-[232px] shrink-0 flex-col rounded-xl border border-white/10 bg-[#102033] p-3 lg:flex" aria-label={`${platformRoleName[role]}侧边栏`}>
      <div className="px-3 pb-3 pt-2">
        <p className="text-sm font-semibold text-white">{platformRoleName[role]}</p>
        <p className="mt-1 text-xs text-white/55">工作导航</p>
      </div>

      <nav aria-label={`${platformRoleName[role]}导航`} className="flex flex-1 flex-col gap-1 overflow-y-auto border-t border-white/10 pt-3">
        {platformNavMap[role].map((item) => {
          const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "flex min-h-10 items-center rounded-lg px-3 text-sm font-medium transition-colors",
                active
                  ? "bg-cyan-300 text-slate-950"
                  : "text-white/70 hover:bg-white/[0.06] hover:text-white",
              )}
              aria-current={active ? "page" : undefined}
            >
              {item.label}
            </Link>
          );
        })}
      </nav>

      <p className="border-t border-white/10 px-3 pt-3 text-xs leading-relaxed text-white/50">在顶部账号菜单中管理个人信息。</p>
    </aside>
  );
}
