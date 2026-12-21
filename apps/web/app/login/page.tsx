"use client";

import * as React from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import type { PlatformRole } from "@/lib/types";
import { AuthAlert } from "@/components/auth/auth-alert";
import { AuthShell } from "@/components/auth/auth-shell";
import { AuthInput, FormField } from "@/components/auth/form-field";
import { RoleSelector } from "@/components/auth/role-selector";
import { Button } from "@/components/ui/button";

const roleOptions: { key: PlatformRole; label: string; hint: string; defaultPath: string }[] = [
  { key: "student", label: "学生端", hint: "成长/求职训练与简历投递", defaultPath: "/student/dashboard" },
  { key: "enterprise", label: "企业端", hint: "人才库/招聘与分析看板", defaultPath: "/enterprise/dashboard" },
  { key: "school", label: "高校端", hint: "学生画像/培养诊断与干预", defaultPath: "/school/dashboard" },
];

export default function LoginPage() {
  return (
    <React.Suspense
      fallback={
        <main className="flex min-h-[100dvh] items-center justify-center px-4">
          <p className="text-sm text-white/50">加载中…</p>
        </main>
      }
    >
      <LoginPageInner />
    </React.Suspense>
  );
}

function LoginPageInner() {
  const searchParams = useSearchParams();
  const preRole = searchParams.get("role") as PlatformRole | null;
  const requestedNext = searchParams.get("next");
  const next = requestedNext?.startsWith("/") && !requestedNext.startsWith("//") ? requestedNext : null;
  const justRegistered = searchParams.get("registered") === "1";
  const preEmail = searchParams.get("email") ?? "";
  const preCompanyId = searchParams.get("companyId") ?? "";

  const [role, setRole] = React.useState<PlatformRole>(
    preRole && ["student", "enterprise", "school"].includes(preRole) ? preRole : "student",
  );
  const [email, setEmail] = React.useState(preEmail);
  const [password, setPassword] = React.useState("");
  const [companyId, setCompanyId] = React.useState(preCompanyId);
  const [loading, setLoading] = React.useState(false);
  const [redirecting, setRedirecting] = React.useState(false);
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
    setRedirecting(false);
    try {
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          role,
          email,
          password,
          ...(role === "enterprise" ? { companyId: companyId.trim() } : {}),
        }),
      });
      const data = (await res.json()) as { error?: string };
      if (!res.ok) throw new Error(data.error || "登录失败");

      setRedirecting(true);
      const destination = new URL(next || roleMeta.defaultPath, window.location.origin);
      window.location.replace(destination.origin === window.location.origin ? destination.href : roleMeta.defaultPath);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "登录失败");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthShell
      title="继续你的下一步"
      description="选择身份，进入你的学习、招聘或教学工作台。"
    >
      <div className="space-y-5">
        <div>
          <h2 className="font-display text-2xl font-semibold tracking-tight text-white">登录</h2>
          <p className="mt-2 text-sm text-white/70">
            {roleMeta.label}：{roleMeta.hint}
          </p>
        </div>

        <RoleSelector value={role} onChange={(nextRole) => { setRole(nextRole); setError(null); }} />

        {justRegistered ? <AuthAlert tone="success">账号已创建，请登录继续。</AuthAlert> : null}

        <form onSubmit={onSubmit} onChange={() => { if (error) setError(null); }} className="space-y-4">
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
              name="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              type="password"
              placeholder="至少 6 位"
              autoComplete="current-password"
            />
          </FormField>

          {role === "enterprise" ? (
            <FormField
              label="企业编号（Company ID）"
              hint={
                <>
                  还没有公司编号？{" "}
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
                placeholder="输入注册企业账号时绑定的编号"
                autoComplete="off"
                className="font-quantum text-sm"
              />
            </FormField>
          ) : null}

          {error ? <AuthAlert tone="error">{error}</AuthAlert> : null}
          {redirecting ? (
            <AuthAlert tone="success">登录成功，正在跳转至{roleMeta.label}首页…</AuthAlert>
          ) : null}

          <Button disabled={loading || redirecting} className="w-full active:scale-[0.98]" type="submit">
            {redirecting ? "跳转中..." : loading ? "登录中..." : "登录"}
          </Button>

          <p className="text-center text-sm text-white/50">
            还没有账号？{" "}
            <Link className="font-medium text-cyan-300 hover:text-cyan-200" href={`/register?role=${role}`}>
              去注册
            </Link>
            {role === "enterprise" ? (
              <>
                {" · "}
                <Link className="font-medium text-cyan-300 hover:text-cyan-200" href="/register/company">
                  注册公司
                </Link>
              </>
            ) : null}
          </p>
        </form>
      </div>
    </AuthShell>
  );
}
