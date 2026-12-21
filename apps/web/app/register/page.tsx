"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import type { PlatformRole } from "@/lib/types";
import { AuthAlert } from "@/components/auth/auth-alert";
import { AuthShell } from "@/components/auth/auth-shell";
import { AuthInput, FormField } from "@/components/auth/form-field";
import { RoleSelector } from "@/components/auth/role-selector";
import { Button } from "@/components/ui/button";

const roleOptions: { key: PlatformRole; label: string; hint: string }[] = [
  { key: "student", label: "学生端", hint: "成长/求职训练与简历投递" },
  { key: "enterprise", label: "企业端", hint: "人才库/招聘与分析看板" },
  { key: "school", label: "高校端", hint: "学生画像/培养诊断与干预" },
];

export default function RegisterPage() {
  return (
    <React.Suspense
      fallback={
        <main className="flex min-h-[100dvh] items-center justify-center px-4">
          <p className="text-sm text-white/50">加载中…</p>
        </main>
      }
    >
      <RegisterPageInner />
    </React.Suspense>
  );
}

function RegisterPageInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const preRole = searchParams.get("role") as PlatformRole | null;
  const preCompanyId = searchParams.get("companyId") ?? "";

  const [role, setRole] = React.useState<PlatformRole>(
    preRole && ["student", "enterprise", "school"].includes(preRole) ? preRole : "student",
  );
  const [displayName, setDisplayName] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [companyId, setCompanyId] = React.useState(preCompanyId);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    const cid = searchParams.get("companyId");
    if (cid) setCompanyId(cid);
  }, [searchParams]);

  const roleMeta = roleOptions.find((r) => r.key === role)!;

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await fetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          role,
          email: email.trim(),
          password,
          displayName: displayName.trim(),
          ...(role === "enterprise" ? { companyId: companyId.trim() } : {}),
        }),
      });
      const data = (await res.json()) as { error?: string };
      if (!res.ok) throw new Error(data.error || "注册失败");

      const qp = new URLSearchParams();
      qp.set("role", role);
      if (email.trim()) qp.set("email", email.trim());
      qp.set("registered", "1");
      router.replace(`/login?${qp.toString()}`);
      router.refresh();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "注册失败");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthShell
      title="创建你的工作台账号"
      description="选择你的身份，填写基本信息。注册后使用同一身份登录。"
    >
      <div className="space-y-5">
        <div>
          <h2 className="font-display text-2xl font-semibold tracking-tight text-white">注册</h2>
          <p className="mt-2 text-sm text-white/70">
            {roleMeta.label}：{roleMeta.hint}
          </p>
        </div>

        <RoleSelector value={role} onChange={(nextRole) => { setRole(nextRole); setError(null); }} />

        <form onSubmit={onSubmit} onChange={() => { if (error) setError(null); }} className="space-y-4">
          <FormField label="显示名称" hint="其他人会在工作台中看到这个名称。">
            <AuthInput
              required
              maxLength={60}
              name="displayName"
              autoComplete="name"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              placeholder="输入你的姓名或常用名称"
            />
          </FormField>

          <FormField label="邮箱">
            <AuthInput
              type="email"
              required
              name="email"
              spellCheck={false}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="name@example.com"
              autoComplete="email"
            />
          </FormField>

          <FormField label="密码">
            <AuthInput
              required
              minLength={6}
              name="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              type="password"
              placeholder="至少 6 位"
              autoComplete="new-password"
            />
          </FormField>

          {role === "enterprise" ? (
            <FormField
              label="企业编号（Company ID）"
              hint={
                <>
                  还没有企业编号？{" "}
                  <Link className="text-cyan-300 hover:underline" href="/register/company">
                    先注册公司
                  </Link>
                </>
              }
            >
              <AuthInput
                required
                name="companyId"
                spellCheck={false}
                value={companyId}
                onChange={(e) => setCompanyId(e.target.value)}
                placeholder="输入注册公司后获得的编号"
                autoComplete="off"
                className="font-quantum text-sm"
              />
            </FormField>
          ) : null}

          {error ? <AuthAlert tone="error">{error}</AuthAlert> : null}

          <Button disabled={loading} className="w-full active:scale-[0.98]" type="submit">
            {loading ? "创建中…" : "创建账号"}
          </Button>

          <p className="text-center text-sm text-white/50">
            已有账号？{" "}
            <Link className="font-medium text-cyan-300 hover:text-cyan-200" href={`/login?role=${role}`}>
              去登录
            </Link>
          </p>
        </form>
      </div>
    </AuthShell>
  );
}
