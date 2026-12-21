"use client";

import { Sparkles } from "lucide-react";
import type { RecalledMemory } from "@/lib/types";
import { cn } from "@/lib/utils";

export function RecalledMemoriesPanel({
  memories,
  className,
}: {
  memories: RecalledMemory[];
  className?: string;
}) {
  if (!memories.length) return null;

  return (
    <div className={cn("space-y-2", className)}>
      <div className="flex items-center gap-2 text-xs font-medium text-cyan-200/80">
        <Sparkles className="h-3.5 w-3.5" />
        过往回响
      </div>
      {memories.map((mem) => (
        <div
          key={mem.memoryId}
          className={cn(
            "rounded-xl border bg-white/5 px-3 py-2 text-sm text-white/75",
            mem.reflectedInStory ? "border-cyan-300/25" : "border-white/10",
          )}
        >
          <span className="mr-1">💭</span>
          {mem.text}
        </div>
      ))}
    </div>
  );
}
