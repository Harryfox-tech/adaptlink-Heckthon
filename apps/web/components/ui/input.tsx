import * as React from "react";
import { cn } from "@/lib/utils";

export function Input({ className, ...props }: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input data-ui="input"
      className={cn(
        "flex h-11 w-full rounded-xl border border-white/20 bg-slate-950/65 px-4 py-2 text-sm text-white transition-colors duration-200",
        "ring-offset-background file:border-0 file:bg-transparent file:text-sm file:font-medium file:text-white/80",
        "placeholder:text-white/55 focus-visible:border-cyan-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300/40",
        "hover:border-white/35",
        className,
      )}
      {...props}
    />
  );
}
