"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AuthAlert } from "@/components/auth/auth-alert";
import { AuthShell } from "@/components/auth/auth-shell";
import { AuthInput, FormField } from "@/components/auth/form-field";
import { Button } from "@/components/ui/button";

export default function RegisterCompanyPage() {
  const router = useRouter();
  const [name, setName] = React.useState("");
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [result, setResult] = React.useState<{ company_id: string; name: string } | null>(null);
  const [copied, setCopied] = React.useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!name.trim()) {
      setError("请填写企业名称。");
      return;
    }
    setLoading(true);
    try {
      const res = await fetch("/api/auth/company/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: name.trim() }),
      });
      const data = (await res.json()) as { company_id?: string; name?: string; error?: string };
      if (!res.ok) throw new Error(data.error || "公司注册失败");
      if (!data.company_id) throw new Error("未返回 company id");
      setResult({ company_id: data.company_id, name: data.name ?? name });
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "公司注册失败");
    } finally {
      setLoading(false);
    }
  }

  function goEnterpriseRegister() {
    if (!result) return;
    const qp = new URLSearchParams();
    qp.set("role", "enterprise");
    qp.set("companyId", result.company_id);
    router.push(`/register?${qp.toString()}`);
  }

  return (
    <AuthShell
      title="先登记企业，再创建账号"
      description="完成企业登记后会获得企业编号。创建企业账号时需要填写这个编号。"
    >
      <div className="space-y-5">
        <div>
          <h2 className="font-display text-2xl font-semibold tracking-tight text-white">登记企业</h2>
          <p className="mt-2 text-sm text-white/70">已有企业编号？可以直接创建企业账号。</p>
        </div>

        {!result ? (
          <form onSubmit={onSubmit} onChange={() => { if (error) setError(null); }} className="space-y-4">
            <FormField label="公司名称">
              <AuthInput required name="organization" maxLength={120} value={name} onChange={(e) => setName(e.target.value)} placeholder="输入企业全称" autoComplete="organization" />
            </FormField>

            {error ? <AuthAlert tone="error">{error}</AuthAlert> : null}

            <Button
              disabled={loading}
              className="w-full active:scale-[0.98]"
              type="submit"
            >
              {loading ? "登记中…" : "登记企业并获取编号"}
            </Button>

            <p className="text-center text-sm text-white/50">
              <Link className="text-cyan-300 hover:text-cyan-200" href="/login?role=enterprise">
                返回企业端登录
              </Link>
              <span className="mx-2 text-white/30">/</span>
              <Link className="text-cyan-300 hover:text-cyan-200" href="/register?role=enterprise">
                创建企业账号
              </Link>
            </p>
          </form>
        ) : (
          <div className="space-y-4">
            <AuthAlert tone="success">
              <p className="font-medium">公司「{result.name}」已创建</p>
              <p className="mt-2 text-sm">企业编号：<code className="select-all break-all font-mono font-semibold">{result.company_id}</code></p>
            </AuthAlert>
            <button type="button" onClick={() => { void navigator.clipboard.writeText(result.company_id).then(() => setCopied(true)).catch(() => setCopied(false)); }} className="min-h-10 rounded-lg border border-white/20 px-4 text-sm font-medium text-white/85 hover:bg-white/5">
              {copied ? "编号已复制" : "复制企业编号"}
            </button>
            <Button type="button" className="w-full active:scale-[0.98]" onClick={goEnterpriseRegister}>
              用这个编号创建企业账号
            </Button>
            <Link
              href={`/login?role=enterprise&companyId=${encodeURIComponent(result.company_id)}`}
              className="block text-center text-sm text-cyan-300 hover:text-cyan-200"
            >
              已有企业账号？去登录
            </Link>
          </div>
        )}
      </div>
    </AuthShell>
  );
}
