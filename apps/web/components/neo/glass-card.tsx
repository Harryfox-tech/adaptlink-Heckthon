"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

export type GlassCardProps = React.ComponentPropsWithoutRef<"div">;

export const GlassCard = React.forwardRef<HTMLDivElement, GlassCardProps>(
  ({ className, children, ...props }, ref) => {
    return (
      <div
        ref={ref} data-ui="glass-card"
        className={cn(
          "rounded-xl border border-white/[0.12] bg-[#152438]",
          "shadow-[0_10px_32px_rgba(1,10,20,0.18)]",
          className,
        )}
        {...props}
      >
        {children}
      </div>
    );
  },
);
GlassCard.displayName = "GlassCard";
