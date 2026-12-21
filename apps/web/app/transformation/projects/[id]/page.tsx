"use client";

import { useState, useEffect } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { GlassCard } from "@/components/neo/glass-card";
import type { TransformationProject } from "@/lib/types";


const TYPE_LABELS: Record<string, string> = {
  achievement_push: "成果供给",
  demand_pull: "需求发布",
  collaborative: "合作机会",
};

const STATUS_LABELS: Record<string, { label: string; color: string }> = {
  open: { label: "对接中", color: "bg-green-500/15 border-green-400/20 text-green-200" },
  matched: { label: "已对接", color: "bg-blue-500/15 border-blue-400/20 text-blue-200" },
  closed: { label: "已关闭", color: "bg-white/8 border-white/10 text-white/40" },
};

type Tab = "overview" | "abilities" | "path";
type ApplicationUser = { id: string; role: "student" | "school" | "enterprise" };

export default function ProjectDetailPage() {
  const params = useParams();
  const id = params.id as string;
  const [activeTab, setActiveTab] = useState<Tab>("overview");
  const [project, setProject] = useState<TransformationProject | null>(null);
  const [appCount, setAppCount] = useState(0);
  const [acceptedCount, setAcceptedCount] = useState(0);
  const [applyMessage, setApplyMessage] = useState("");
  const [applyStatus, setApplyStatus] = useState<"idle" | "loading" | "success" | "error">("idle");
  const [existingApp, setExistingApp] = useState<string | null>(null);
  const [user, setUser] = useState<ApplicationUser | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setLoadFailed(false);
    setProject(null);
    fetch(`/api/v1/transformation/projects/${encodeURIComponent(id)}`, { signal: controller.signal })
      .then(async response => {
        if (response.status === 404) return;
        if (!response.ok) throw new Error("Record unavailable");
        const data = await response.json();
        if (!controller.signal.aborted) {
          setProject(data.project);
        setAppCount(data.application_count);
        setAcceptedCount(data.accepted_count);
        }
      })
      .catch(() => { if (!controller.signal.aborted) setLoadFailed(true); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [id]);

  useEffect(() => {
    fetch("/api/auth/me")
      .then((res) => res.ok ? res.json() : null)
      .then((data) => setUser(data?.user ?? null))
      .catch(() => setUser(null));
  }, []);

  useEffect(() => {
    if (!user || !project) return;
    fetch(`/api/v1/transformation/applications/check/${encodeURIComponent(project.id)}/${encodeURIComponent(user.id)}`)
      .then((res) => res.ok ? res.json() : null)
      .then((data) => setExistingApp(data?.status ?? null))
      .catch(() => setExistingApp(null));
  }, [user, project]);

  const handleApply = async () => {
    if (!project || !user || project.status !== "open") return;
    setApplyStatus("loading");
    try {
      const res = await fetch("/api/v1/transformation/applications", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          projectId: project.id,
          applicantId: user.id,
          applicantRole: user.role,
          message: applyMessage || null,
          abilities: [],
        }),
      });
      if (res.ok) {
        setApplyStatus("success");
        setExistingApp("pending");
      } else {
        setApplyStatus("error");
      }
    } catch {
      setApplyStatus("error");
    }
  };

  if (loadFailed) return <p role="alert" className="p-8 text-white/75">暂时无法读取，请稍后重试。</p>;
  if (loading) {
    return (
      <div className="flex items-center justify-center py-24">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-cyan-400/30 border-t-cyan-400" />
        <span className="ml-3 text-sm text-white/60">加载中…</span>
      </div>
    );
  }
  if (!project) return <div className="rounded-2xl border border-white/10 bg-slate-900 p-8"><h1 className="text-2xl font-semibold text-white">未找到这个项目</h1><p className="mt-2 text-white/70">项目可能已下线，请返回广场查看其他机会。</p><a href="/transformation/browse" className="mt-5 inline-flex text-cyan-200 hover:underline">返回项目广场</a></div>;

  const typeLabel = TYPE_LABELS[project.projectType] ?? project.projectType;
  const status = STATUS_LABELS[project.status] ?? STATUS_LABELS["open"];

  return (
    <div className="space-y-6">
      {/* Back */}
      <Link href="/transformation/browse" className="inline-flex min-h-11 items-center gap-2 text-sm text-white/70 hover:text-white">← 返回项目广场</Link>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Main content */}
        <div className="space-y-5 lg:col-span-2">
          {/* Title block */}
          <GlassCard className="bg-gradient-to-br from-cyan-900/20 to-blue-900/20 p-6">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <span className="rounded-full border border-cyan-400/20 bg-cyan-500/10 px-3 py-1 font-quantum text-xs text-cyan-200">
                {typeLabel}
              </span>
              <span className={`rounded-full border px-3 py-1 font-quantum text-xs ${status.color}`}>
                {status.label}
              </span>
              <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1 font-quantum text-xs text-white/50">
                {project.creatorRole === "school" ? "高校" : "企业"}
              </span>
            </div>
            <h1 className="mb-3 font-qdisplay text-2xl font-bold leading-snug text-white/95 md:text-3xl">
              {project.title}
            </h1>
            <div className="flex flex-wrap gap-4 font-quantum text-xs text-white/40">
              {project.domain && <span>{project.domain}</span>}
              {project.maturityLevel && <span>成熟度：{project.maturityLevel}</span>}
              {project.cooperationMode && <span>{project.cooperationMode}</span>}
              {project.budgetRange && <span>预算：{project.budgetRange}</span>}
            </div>
          </GlassCard>

          {/* Tabs */}
          <div role="tablist" aria-label="项目详情" className="flex gap-1 rounded-[14px] border border-white/10 bg-white/[0.04] p-1 backdrop-blur-md">
            {(["overview", "abilities", "path"] as Tab[]).map((tab) => (
              <button
                key={tab}
                role="tab"
                aria-selected={activeTab === tab}
                onClick={() => setActiveTab(tab)}
                className={`flex-1 rounded-[10px] px-4 py-2 font-quantum text-sm transition-all ${
                  activeTab === tab
                    ? "bg-cyan-500/15 text-cyan-200"
                    : "text-white/45 hover:text-white/70"
                }`}
              >
                {tab === "overview" ? "项目详情" : tab === "abilities" ? "能力要求" : "转化路径"}
              </button>
            ))}
          </div>

          {/* Tab content */}
          {activeTab === "overview" && (
            <GlassCard className="p-6">
              <h3 className="mb-4 font-qdisplay text-lg font-semibold text-white/90">项目概述</h3>
              <p className="whitespace-pre-wrap font-quantum text-sm leading-relaxed text-white/60">
                {project.description}
              </p>
              <div className="mt-6 grid grid-cols-2 gap-4 border-t border-white/5 pt-5">
                {[
                  { label: "申请数", value: appCount },
                  { label: "已对接", value: acceptedCount },
                  { label: "发布时间", value: new Date(project.createdAt).toLocaleDateString("zh-CN") },
                  { label: "合作模式", value: project.cooperationMode ?? "—" },
                ].map((item) => (
                  <div key={item.label} className="rounded-[12px] border border-white/8 bg-white/5 p-3">
                    <p className="font-quantum text-xs text-white/40">{item.label}</p>
                    <p className="mt-1 font-qdisplay text-base font-semibold text-white/80">{item.value}</p>
                  </div>
                ))}
              </div>
            </GlassCard>
          )}

          {activeTab === "abilities" && (
            <GlassCard className="p-6">
              <h3 className="mb-4 font-qdisplay text-lg font-semibold text-white/90">所需能力维度</h3>
              {project.requiredAbilities.length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {project.requiredAbilities.map((a) => (
                    <span key={a} className="rounded-[10px] border border-cyan-400/15 bg-cyan-500/10 px-3 py-1.5 font-quantum text-sm text-cyan-200">
                      {a}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="font-quantum text-sm text-white/40">暂无能力要求信息</p>
              )}
              <p className="mt-4 font-quantum text-xs text-white/35">
                * 以上能力标签与平台 TAI 能力评估体系对齐，系统将基于能力匹配度推荐合作候选人。
              </p>
            </GlassCard>
          )}

          {activeTab === "path" && (
            <GlassCard className="bg-gradient-to-br from-slate-800/30 to-blue-900/15 p-6">
              <h3 className="mb-2 font-qdisplay text-lg font-semibold text-white/90">转化路径参考</h3>
              <p className="mb-4 text-sm text-white/65">以下是通用合作步骤示例，实际进度以项目方沟通为准。</p>
              <div className="space-y-3">
                {[
                  { step: "第一步", title: "技术尽调", desc: "与项目方确认技术状态、知识产权和验证材料。" },
                  { step: "第二步", title: "商务谈判", desc: "协商合作模式、投入与成果归属。" },
                  { step: "第三步", title: "中试验证", desc: "共同制定验证范围、里程碑和验收标准。" },
                  { step: "第四步", title: "规模化应用", desc: "根据验证结果评估后续应用与推广。" },
                ].map((item) => (
                  <div key={item.step} className="flex items-start gap-3 rounded-[12px] border border-white/8 bg-white/5 p-3">
                    <div className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-white/15 bg-white/5 text-xs text-white/70">{item.step.slice(1, 2)}</div>
                    <div>
                      <p className="font-quantum text-xs text-white/40">{item.step}</p>
                      <p className="font-qdisplay text-sm font-semibold text-white/80">{item.title}</p>
                      <p className="mt-0.5 font-quantum text-xs text-white/45">{item.desc}</p>
                    </div>
                  </div>
                ))}
              </div>
            </GlassCard>
          )}
        </div>

        {/* Sidebar */}
        <div className="space-y-5">
          {/* Apply card */}
          <GlassCard className="p-5">
            <h3 className="mb-4 font-qdisplay text-base font-semibold text-white/90">
              {project.projectType === "demand_pull" ? "申请参与" : "申请对接"}
            </h3>

            {existingApp ? (
              <div className="space-y-3">
                <div className="rounded-[12px] border border-yellow-400/15 bg-yellow-500/10 p-3">
                  <p className="font-quantum text-sm text-yellow-200">
                    {existingApp === "pending" ? "⏳ 申请已提交，等待对方确认" : existingApp === "accepted" ? "✅ 已对接成功" : "❌ 申请已被拒绝"}
                  </p>
                </div>
                {project.contactEmail && <a href={`mailto:${project.contactEmail}`} className="inline-flex min-h-11 w-full items-center justify-center rounded-xl border border-white/20 px-4 text-sm text-white hover:bg-white/10">发送邮件联系</a>}
              </div>
            ) : project.status !== "open" ? (
              <p className="text-sm leading-6 text-white/70">项目当前不接受新申请。可浏览项目广场查找其他合作机会。</p>
            ) : (
              <div className="space-y-3">
                <div>
                  <label htmlFor="project-application-message" className="mb-1.5 block text-sm text-white/75">申请说明（选填）</label>
                  <textarea
                    id="project-application-message"
                    value={applyMessage}
                    onChange={(e) => setApplyMessage(e.target.value)}
                    placeholder="简要说明您的合作意向、团队优势或可提供的资源…"
                    className="min-h-[100px] w-full resize-none rounded-[12px] border border-white/10 bg-white/5 px-4 py-3 font-quantum text-sm text-white/80 placeholder:text-white/25 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300/30"
                  />
                </div>
                <Button
                  onClick={() => void handleApply()}
                  disabled={applyStatus === "loading"}
                  className="w-full"
                >
                  {applyStatus === "loading" ? "提交中…" : "提交申请"}
                </Button>
                {applyStatus === "error" && <p role="alert" className="text-sm text-amber-100">申请未提交，请稍后重试。</p>}
              </div>
            )}
          </GlassCard>

          {/* Contact card */}
          <GlassCard className="p-5">
            <h3 className="mb-4 font-qdisplay text-base font-semibold text-white/90">联系方式</h3>
            <div className="space-y-3">
              <div className="flex items-center gap-2">
                <div>
                  <p className="font-quantum text-xs text-white/40">联系人</p>
                  <p className="font-quantum text-sm text-white/80">{project.contactName}</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <div>
                  <p className="font-quantum text-xs text-white/40">邮箱</p>
                  {<a href={`mailto:${project.contactEmail}`} className="font-quantum text-sm text-cyan-300/80 hover:text-cyan-300">{project.contactEmail}</a>}
                </div>
              </div>
              {project.contactPhone && (
                <div className="flex items-center gap-2">
                  <div>
                    <p className="font-quantum text-xs text-white/40">电话</p>
                    {<a href={`tel:${project.contactPhone}`} className="font-quantum text-sm text-cyan-300/80 hover:text-cyan-300">{project.contactPhone}</a>}
                  </div>
                </div>
              )}
            </div>
          </GlassCard>

          {/* Share */}
          <GlassCard className="p-5">
            <h3 className="mb-3 font-qdisplay text-base font-semibold text-white/90">分享项目</h3>
            <div className="flex gap-2">
              <a href={`mailto:?subject=${encodeURIComponent(project.title)}&body=${encodeURIComponent(`推荐项目：${project.title}\n\n${project.description}\n\n链接：${typeof window !== "undefined" ? window.location.href : ""}`)}`} className="inline-flex min-h-10 items-center rounded-xl border border-white/20 px-4 text-sm text-white hover:bg-white/10">通过邮件分享</a>
            </div>
          </GlassCard>
        </div>
      </div>
    </div>
  );
}
