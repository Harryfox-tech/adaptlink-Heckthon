import * as React from "react";
import { cn } from "@/lib/utils";

export function Textarea({ className, ...props }: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea data-ui="textarea"
      className={cn(
        "flex min-h-[100px] w-full rounded-xl border border-white/20 bg-slate-950/65 px-4 py-3 text-sm text-white transition-colors",
        "placeholder:text-white/55 hover:border-white/35 focus-visible:border-cyan-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300/40",
        className,
      )}
      {...props}
    />
  );
}
