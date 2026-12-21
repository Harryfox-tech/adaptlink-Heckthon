"use client";

import Image from "next/image";
import Link from "next/link";
import * as React from "react";
import { PlatformRole } from "@/lib/types";

const roleText: Record<PlatformRole, string> = {
  student: "学生",
  enterprise: "企业",
  school: "高校",
};

export function NeoWelcomeCard({
  role,
  imageSrc = "/pic/new1.png",
}: {
  role: PlatformRole;
  imageSrc?: string;
}) {
  const [me, setMe] = React.useState<{ user: { role: PlatformRole; email: string; display_name: string } | null } | null>(null);

  React.useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch("/api/auth/me", { cache: "no-store" });
        const data = (await res.json()) as any;
        if (!cancelled) setMe(data);
      } catch {
        if (!cancelled) setMe({ user: null });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const displayName = me?.user?.display_name || "欢迎回来";
  const ctaHref = role === "student" ? "/student/applications" : role === "enterprise" ? "/enterprise/jobs" : "/school/students";

  return (
    <section className="relative flex min-h-[188px] items-center justify-between overflow-hidden rounded-xl border border-cyan-200/20 bg-[#1a3546] px-6 py-7 sm:px-8">
      <div className="relative z-10 min-w-0 max-w-[520px]">
        <p className="mb-2 text-xs font-medium text-cyan-100/75">{roleText[role]}端工作台</p>
        <h2 className="font-display text-2xl font-semibold tracking-tight text-white sm:text-3xl">你好，{displayName}！</h2>
        <p className="mt-3 max-w-[52ch] text-sm leading-relaxed text-white/80">
          查看你的成长记录、训练反馈和投递进度，选择今天最需要完成的一步。
        </p>
        <Link href={ctaHref} className="mt-5 inline-flex min-h-10 items-center rounded-lg bg-cyan-200 px-4 text-sm font-semibold text-slate-950 hover:bg-cyan-100">
          查看投递进度
        </Link>
      </div>
      <div className="pointer-events-none relative hidden h-40 w-44 shrink-0 opacity-70 sm:block md:w-56">
        <Image src={imageSrc} alt="" fill sizes="224px" className="object-contain object-center" />
      </div>
    </section>
  );
}
