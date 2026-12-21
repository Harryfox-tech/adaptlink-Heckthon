import { cn } from "@/lib/utils";
import type { HTMLAttributes } from "react";

export function Progress({ value = 0, className, ...props }: HTMLAttributes<HTMLDivElement> & { value?: number }) {
  const bounded = Number.isFinite(value) ? Math.max(0, Math.min(value, 100)) : 0;
  return (
    <div data-ui="progress" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={bounded} className={cn("h-2 w-full overflow-hidden rounded-full bg-white/10", className)} {...props}>
      <div
        className="h-full rounded-full bg-gradient-to-r from-cyan-300 via-emerald-300 to-blue-400 transition-all"
        style={{ width: `${bounded}%` }}
      />
    </div>
  );
}
