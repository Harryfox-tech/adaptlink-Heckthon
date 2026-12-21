"use client";

import * as React from "react";
import Link from "next/link";
import { GlassCard } from "@/components/neo/glass-card";
import { cn } from "@/lib/utils";

export function AuthShell({
  title,
  description,
  children,
  className,
}: {
  title: string;
  description: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <main className={cn("relative flex min-h-[100dvh] items-center bg-[#0c1724] px-4 py-8 md:py-14", className)}>
      <div className="relative mx-auto grid w-full max-w-6xl grid-cols-1 items-center gap-8 md:grid-cols-[minmax(0,1fr)_minmax(340px,440px)] lg:gap-20">
        <section className="md:flex md:flex-col md:justify-center">
          <Link href="/login" className="inline-flex w-fit items-center gap-2.5 rounded-md font-display text-base font-semibold text-white"><span className="flex h-9 w-9 items-center justify-center rounded-lg bg-cyan-300 text-lg font-bold text-[#082932]">A</span>AdaptLink</Link>
          <h1 className="mt-9 max-w-lg font-display text-[clamp(2rem,5vw,3.5rem)] font-semibold leading-[1.12] tracking-tight text-white">
            {title}
          </h1>
          <p className="mt-5 max-w-md text-sm leading-relaxed text-white/75 md:text-base">{description}</p>
          <ul className="mt-10 hidden max-w-md divide-y divide-white/10 border-t border-white/15 text-sm md:block">
            <li className="flex gap-5 py-3.5"><span className="w-12 shrink-0 font-semibold text-white">学生</span><span className="text-white/70">记录成长、练习求职、管理投递</span></li>
            <li className="flex gap-5 py-3.5"><span className="w-12 shrink-0 font-semibold text-white">企业</span><span className="text-white/70">建立岗位、筛选人才、跟进招聘</span></li>
            <li className="flex gap-5 py-3.5"><span className="w-12 shrink-0 font-semibold text-white">高校</span><span className="text-white/70">了解学生发展、分析培养与就业</span></li>
          </ul>
        </section>

        <GlassCard className="px-5 py-6 sm:px-7 md:py-8">{children}</GlassCard>
      </div>
    </main>
  );
}
