"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

export type CloudWord = { word: string; size: number; tone: "good" | "warn" | "neutral" };

const tabs = [
  { id: "good", label: "优势标签" },
  { id: "warn", label: "待提升" },
  { id: "neutral", label: "建议方向" },
] as const;

export function QuantumWordCloud({ words }: { words: CloudWord[] }) {
  const [active, setActive] = React.useState<(typeof tabs)[number]["id"]>("good");
  const filtered = words.filter((w) => w.tone === active);

  return (
    <div className="relative overflow-hidden rounded-[18px] border border-white/10 bg-white/[0.04] p-4">
      <div className="relative z-[1]">
        <p className="mb-3 font-display text-base font-semibold text-white">能力关键词</p>
        <div className="mb-4 inline-flex rounded-xl border border-white/10 bg-black/20 p-1" role="tablist" aria-label="能力关键词分类">
          {tabs.map((t) => (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={active === t.id}
              onClick={() => setActive(t.id)}
              className={cn(
                "rounded-lg px-3 py-1.5 text-xs transition",
                active === t.id
                  ? "bg-white/10 text-white"
                  : "text-white/55 hover:text-white/80",
              )}
            >
              {t.label}
            </button>
          ))}
        </div>

        <div className="relative min-h-[190px] overflow-hidden rounded-[14px] border border-white/[0.08] bg-black/20 p-4">
          <div className="relative z-[1] flex flex-wrap items-center gap-x-4 gap-y-3 leading-none">
            {(filtered.length ? filtered : words.slice(0, 10)).map((item, idx) => (
              <span
                key={`${item.word}-${idx}`}
                className={cn(
                  "font-display",
                  item.tone === "good"
                    ? "font-semibold text-cyan-200/90"
                    : item.tone === "warn"
                      ? "font-semibold text-orange-200/85"
                      : "font-medium text-violet-200/80",
                )}
                style={{ fontSize: `${item.size}px` }}
              >
                {item.word}
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
