"use client";

import { ArrowDownRight, ArrowRight, Minus } from "lucide-react";
import { AbilityDimension } from "@/lib/types";
import { NeoAbilityRadar } from "@/components/neo/neo-ability-radar";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

function trendText(trend: AbilityDimension["trend"]) {
  if (trend === "up") return "上升";
  if (trend === "down") return "下降";
  return "平稳";
}

function TrendGlyph({ trend }: { trend: AbilityDimension["trend"] }) {
  if (trend === "up") return <ArrowRight className="h-3.5 w-3.5 text-emerald-400" aria-hidden />;
  if (trend === "down") return <ArrowDownRight className="h-3.5 w-3.5 text-rose-400" aria-hidden />;
  return <Minus className="h-3.5 w-3.5 text-white/35" aria-hidden />;
}

export function AbilityScoreCards({ abilities }: { abilities: AbilityDimension[] }) {
  const radarData = abilities.map((a) => ({
    subject: a.label.length > 5 ? `${a.label.slice(0, 5)}…` : a.label,
    score: a.score,
  }));
  const avg = Math.round(abilities.reduce((s, a) => s + a.score, 0) / Math.max(1, abilities.length));

  return (
    <Card className="overflow-hidden">
      <CardHeader className="border-b border-white/[0.06] pb-6">
        <div className="flex flex-wrap items-end justify-between gap-6">
          <div className="space-y-1">
            <CardTitle className="text-xl tracking-tight">多维能力评估</CardTitle>
            <p className="text-sm text-white/50">模拟结束后的能力画像与结构分布</p>
          </div>
          <div className="text-right">
            <p className="text-xs font-medium text-white/50">综合指数</p>
            <p className="mt-1 font-mono text-4xl font-bold tabular-nums text-cyan-200 md:text-5xl">
              {avg}
            </p>
          </div>
        </div>
      </CardHeader>
      <CardContent className="grid gap-6 pt-6 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
        <div className="rounded-[20px] border border-white/10 bg-white/[0.04] p-4">
          <NeoAbilityRadar title="能力雷达" data={radarData} className="h-[280px]" />
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          {abilities.map((ability) => (
            <div
              key={ability.key}
              className="rounded-[14px] border border-white/10 bg-white/[0.04] p-3 transition-colors hover:bg-white/[0.06]"
            >
              <div className="mb-2 flex items-start justify-between gap-2">
                <p className="text-[13px] font-medium leading-snug text-white/90">{ability.label}</p>
                <span className="flex items-center gap-1 rounded-full border border-white/10 bg-black/20 px-2 py-0.5 text-xs text-white/55">
                  <TrendGlyph trend={ability.trend} />
                  {trendText(ability.trend)}
                </span>
              </div>
              <div className="mb-1 flex items-baseline justify-between">
                <span className="font-mono text-2xl font-semibold tabular-nums text-white">{ability.score}</span>
                <span className="text-xs text-white/50">/ 100</span>
              </div>
              <div className="h-1.5 overflow-hidden rounded-full bg-white/[0.07]">
                <div
                  className="h-full rounded-full bg-cyan-300"
                  style={{ width: `${ability.score}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
