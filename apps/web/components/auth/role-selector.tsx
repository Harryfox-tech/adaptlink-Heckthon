"use client";

import type { PlatformRole } from "@/lib/types";
import { cn } from "@/lib/utils";

const roles: { key: PlatformRole; label: string }[] = [
  { key: "student", label: "学生端" },
  { key: "enterprise", label: "企业端" },
  { key: "school", label: "高校端" },
];

export function RoleSelector({
  value,
  onChange,
}: {
  value: PlatformRole;
  onChange: (role: PlatformRole) => void;
}) {
  return (
    <div role="group" aria-label="选择登录身份" className="grid grid-cols-3 gap-1 rounded-xl border border-white/15 bg-slate-950/40 p-1">
      {roles.map((item) => (
        <button
          key={item.key}
          type="button"
          aria-pressed={value === item.key}
          onClick={() => onChange(item.key)}
          className={cn(
            "rounded-lg px-2 py-2.5 text-sm font-medium transition-colors duration-200",
            "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400/40",
            value === item.key
              ? "bg-cyan-300 text-[#082932]"
              : "text-white/70 hover:bg-white/5 hover:text-white",
          )}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}
