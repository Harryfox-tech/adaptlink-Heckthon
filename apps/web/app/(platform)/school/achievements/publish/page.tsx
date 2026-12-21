"use client";

import Link from "next/link";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import {
  WorkspaceNotice,
  WorkspacePending,
} from "@/components/organization/workspace-feedback";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { LongFormFrame } from "@/components/organization/long-form-frame";
import { TagsInput } from "@/components/organization/workspace-controls";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

const DOMAINS = [
  "人工智能",
  "新材料",
  "新能源",
  "智能制造",
  "生物医药",
  "电子信息",
  "现代农业",
  "航空航天",
  "节能环保",
  "数字经济",
];

const ACHIEVEMENT_TYPES = [
  "专利",
  "软件著作权",
  "学术论文",
  "技术原型",
  "算法模型",
  "工艺方法",
  "设备装置",
];

const IP_STATUSES = ["已授权", "申请中", "无专利", "软件著作权", "开源"];

const PATENT_TYPES = ["发明专利", "实用新型", "外观设计"];

const COOPERATION_MODES = ["技术转让", "许可生产", "作价入股", "联合开发"];

const BUDGET_RANGES = ["10万以下", "10-50万", "50-200万", "200万+"];

const TRL_OPTIONS = Array.from({ length: 9 }, (_, i) => ({
  value: i + 1,
  label: `TRL ${i + 1} — ${["基础原理观测", "技术概念形成", "概念验证实验", "实验室验证", "相关环境验证", "相关环境演示", "运行环境演示", "系统完整验证", "实际系统验证"][i]}`,
}));

interface FormData {
  // 基本信息
  title: string;
  abstract: string;
  achievementType: string;
  domain: string;
  keywords: string;
  applicationScenario: string;
  // 知识产权
  ipStatus: string;
  patentNumbers: string;
  patentType: string;
  publicationLink: string;
  // 技术参数
  trlLevel: string;
  maturityDesc: string;
  cooperationMode: string;
  budgetRange: string;
  requiredAbilities: string;
  // 联系方式
  teamName: string;
  institutionName: string;
  contactName: string;
  contactEmail: string;
  contactPhone: string;
}

const INIT: FormData = {
  title: "",
  abstract: "",
  achievementType: "",
  domain: "",
  keywords: "",
  applicationScenario: "",
  ipStatus: "",
  patentNumbers: "",
  patentType: "",
  publicationLink: "",
  trlLevel: "",
  maturityDesc: "",
  cooperationMode: "",
  budgetRange: "",
  requiredAbilities: "",
  teamName: "",
  institutionName: "",
  contactName: "",
  contactEmail: "",
  contactPhone: "",
};

export default function PublishAchievementPage() {
  const router = useRouter();
  const [form, setForm] = useState<FormData>(INIT);
  const [submitting, setSubmitting] = useState(false);
  const [published, setPublished] = useState(false);
  const [hint, setHint] = useState<{
    type: "success" | "error";
    msg: string;
  } | null>(null);

  const update =
    (field: keyof FormData) =>
    (
      e: React.ChangeEvent<
        HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement
      >,
    ) => {
      setForm((f) => ({ ...f, [field]: e.target.value }));
      setHint(null);
      setPublished(false);
    };

  const handleSubmit = async () => {
    if (submitting || published) return;
    if (!form.title.trim()) {
      setHint({ type: "error", msg: "请填写成果名称" });
      return;
    }
    if (!form.abstract.trim()) {
      setHint({ type: "error", msg: "请填写成果摘要" });
      return;
    }
    if (!form.institutionName.trim()) {
      setHint({ type: "error", msg: "请填写所属机构" });
      return;
    }
    if (!form.contactName.trim() || !form.contactEmail.trim()) {
      setHint({ type: "error", msg: "请填写完整联系方式" });
      return;
    }

    setSubmitting(true);
    try {
      const res = await fetch("/api/v1/achievements", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: form.title,
          abstract: form.abstract,
          achievementType: form.achievementType,
          domain: form.domain,
          keywords: form.keywords
            .split(/[,，]/)
            .map((s) => s.trim())
            .filter(Boolean),
          applicationScenario: form.applicationScenario || null,
          ipStatus: form.ipStatus,
          patentNumbers: (["已授权", "申请中"].includes(form.ipStatus)
            ? form.patentNumbers
            : ""
          )
            .split(/[,，\n]/)
            .map((s) => s.trim())
            .filter(Boolean),
          patentType:
            form.achievementType === "专利" ? form.patentType || null : null,
          publicationLink: form.publicationLink || null,
          trlLevel: form.trlLevel ? parseInt(form.trlLevel) : null,
          maturityDesc: form.maturityDesc || null,
          cooperationMode: form.cooperationMode,
          budgetRange: form.budgetRange || null,
          requiredAbilities: form.requiredAbilities
            .split(/[,，]/)
            .map((s) => s.trim())
            .filter(Boolean),
          teamName: form.teamName || null,
          institutionName: form.institutionName,
          contactName: form.contactName,
          contactEmail: form.contactEmail,
          contactPhone: form.contactPhone || null,
        }),
      });
      if (res.ok) {
        const data = await res.json();
        if (!data.achievement_id) throw new Error("发布结果未核验");
        setPublished(true);
        setHint({ type: "success", msg: "成果已发布，可前往成果库查看。" });
      } else {
        setHint({ type: "error", msg: "发布失败，请重试" });
      }
    } catch {
      setHint({ type: "error", msg: "网络错误，请重试" });
    } finally {
      setSubmitting(false);
    }
  };

  const fieldCls = "flex flex-col gap-1.5";
  const labelCls = "text-xs text-muted-foreground";
  const selectCls =
    "flex h-10 w-full cursor-pointer rounded-[12px] border border-border bg-muted/60 px-4 py-2 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300/30";
  const textareaCls =
    "w-full resize-none rounded-[12px] border border-border bg-muted/60 px-4 py-3 text-sm text-foreground placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300/30";
  const sectionTitle =
    "border-b border-border pb-2 font-qdisplay text-base font-semibold text-primary";

  return (
    <div className="space-y-5">
      <OrganizationPageHeader
        title="发布成果"
        description="把技术、知识产权和合作条件说清楚，发布到成果库供合作方浏览。标记 * 的信息必填。"
        scene="science"
        backHref="/school/transformation/dashboard"
        backLabel="返回成果合作项目"
      />

      <LongFormFrame
        role="school"
        kind="achievement"
        groups={[
          { id: "achievement-basics", label: "基本信息" },
          { id: "achievement-ip", label: "知识产权" },
          { id: "achievement-technical", label: "技术与转化" },
          { id: "achievement-team-group", label: "团队与联系" },
        ]}
        onRestore={(v) => setForm({ ...INIT, ...v })}
      >
        <div className="organization-section">
          <form
            aria-busy={submitting}
            className="space-y-8"
            onSubmit={(event) => {
              event.preventDefault();
              void handleSubmit();
            }}
          >
            <fieldset disabled={submitting} className="min-w-0 space-y-8">
              {/* 基本信息 */}
              <section id="achievement-basics" className="space-y-5">
                <h2 className={sectionTitle}>基本信息</h2>
                <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
                  <div className={`${fieldCls} md:col-span-2`}>
                    <label htmlFor="achievement-title" className={labelCls}>
                      成果名称 *
                    </label>
                    <Input
                      id="achievement-title"
                      name="title"
                      required
                      value={form.title}
                      onChange={update("title")}
                      placeholder="如：高效钙钛矿太阳能电池低成本制备技术"
                    />
                  </div>
                  <div className={fieldCls}>
                    <label htmlFor="achievement-type" className={labelCls}>
                      成果类型 *
                    </label>
                    <select
                      id="achievement-type"
                      name="achievementType"
                      required
                      value={form.achievementType}
                      onChange={update("achievementType")}
                      className={selectCls}
                    >
                      <option value="">请选择</option>
                      {ACHIEVEMENT_TYPES.map((t) => (
                        <option key={t} value={t}>
                          {t}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className={fieldCls}>
                    <label htmlFor="achievement-domain" className={labelCls}>
                      技术领域 *
                    </label>
                    <select
                      id="achievement-domain"
                      name="domain"
                      required
                      value={form.domain}
                      onChange={update("domain")}
                      className={selectCls}
                    >
                      <option value="">请选择</option>
                      {DOMAINS.map((d) => (
                        <option key={d} value={d}>
                          {d}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className={`${fieldCls} md:col-span-2`}>
                    <label htmlFor="achievement-abstract" className={labelCls}>
                      成果摘要 *
                    </label>
                    <textarea
                      id="achievement-abstract"
                      name="abstract"
                      required
                      value={form.abstract}
                      onChange={update("abstract")}
                      placeholder="详细描述技术原理、创新点、核心指标、已有成果（专利/论文）等…"
                      className={`${textareaCls} min-h-[140px]`}
                    />
                  </div>
                  <div className={fieldCls}>
                    <label htmlFor="achievement-keywords" className={labelCls}>
                      关键词
                    </label>
                    <TagsInput
                      id="achievement-keywords"
                      name="keywords"
                      value={form.keywords.split(",").filter(Boolean)}
                      onChange={(v) => {
                        setForm((f) => ({ ...f, keywords: v.join(",") }));
                        setPublished(false);
                      }}
                    />
                  </div>
                  <div className={fieldCls}>
                    <label htmlFor="achievement-scenario" className={labelCls}>
                      应用场景
                    </label>
                    <Input
                      id="achievement-scenario"
                      name="applicationScenario"
                      value={form.applicationScenario}
                      onChange={update("applicationScenario")}
                      placeholder="如：分布式光伏、建筑一体化光伏"
                    />
                  </div>
                </div>
              </section>

              {/* 知识产权 */}
              <section id="achievement-ip" className="space-y-5">
                <h2 className={sectionTitle}>知识产权</h2>
                <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
                  <div className={fieldCls}>
                    <label htmlFor="achievement-ip-status" className={labelCls}>
                      知识产权状态 *
                    </label>
                    <select
                      id="achievement-ip-status"
                      required
                      name="ipStatus"
                      value={form.ipStatus}
                      onChange={update("ipStatus")}
                      className={selectCls}
                    >
                      <option value="">请选择实际知识产权状态</option>
                      {IP_STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </select>
                  </div>
                  {form.achievementType === "专利" && (
                    <div className={fieldCls}>
                      <label
                        htmlFor="achievement-patent-type"
                        className={labelCls}
                      >
                        专利类型
                      </label>
                      <select
                        id="achievement-patent-type"
                        name="patentType"
                        value={form.patentType}
                        onChange={update("patentType")}
                        className={selectCls}
                      >
                        <option value="">不适用</option>
                        {PATENT_TYPES.map((t) => (
                          <option key={t} value={t}>
                            {t}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}
                  {["已授权", "申请中"].includes(form.ipStatus) && (
                    <div className={`${fieldCls} md:col-span-2`}>
                      <label htmlFor="achievement-patents" className={labelCls}>
                        专利号（多个用逗号或换行分隔）
                      </label>
                      <textarea
                        id="achievement-patents"
                        name="patentNumbers"
                        value={form.patentNumbers}
                        onChange={update("patentNumbers")}
                        placeholder="如：CN202310001234.5, CN202310005678.9"
                        className={`${textareaCls} min-h-[72px]`}
                      />
                    </div>
                  )}
                  <div className={`${fieldCls} md:col-span-2`}>
                    <label htmlFor="achievement-link" className={labelCls}>
                      论文/成果链接
                    </label>
                    <Input
                      id="achievement-link"
                      name="publicationLink"
                      type="url"
                      value={form.publicationLink}
                      onChange={update("publicationLink")}
                      placeholder="https://doi.org/…"
                    />
                  </div>
                </div>
              </section>

              {/* 技术参数 */}
              <section id="achievement-technical" className="space-y-5">
                <h2 className={sectionTitle}>技术参数与转化条件</h2>
                <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
                  <div className={fieldCls}>
                    <label htmlFor="achievement-trl" className={labelCls}>
                      技术成熟度（TRL）
                    </label>
                    <select
                      id="achievement-trl"
                      name="trlLevel"
                      value={form.trlLevel}
                      onChange={update("trlLevel")}
                      className={selectCls}
                    >
                      <option value="">未填写</option>
                      {TRL_OPTIONS.map((o) => (
                        <option key={o.value} value={o.value}>
                          {o.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className={fieldCls}>
                    <label
                      htmlFor="achievement-cooperation"
                      className={labelCls}
                    >
                      期望合作模式 *
                    </label>
                    <select
                      id="achievement-cooperation"
                      name="cooperationMode"
                      required
                      value={form.cooperationMode}
                      onChange={update("cooperationMode")}
                      className={selectCls}
                    >
                      <option value="">请选择</option>
                      {COOPERATION_MODES.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className={`${fieldCls} md:col-span-2`}>
                    <label htmlFor="achievement-maturity" className={labelCls}>
                      成熟度补充说明
                    </label>
                    <Input
                      id="achievement-maturity"
                      name="maturityDesc"
                      value={form.maturityDesc}
                      onChange={update("maturityDesc")}
                      placeholder="如：已完成工程样机验证，中试线建设中"
                    />
                  </div>
                  <div className={fieldCls}>
                    <label htmlFor="achievement-budget" className={labelCls}>
                      预算区间
                    </label>
                    <select
                      id="achievement-budget"
                      name="budgetRange"
                      value={form.budgetRange}
                      onChange={update("budgetRange")}
                      className={selectCls}
                    >
                      <option value="">面议</option>
                      {BUDGET_RANGES.map((b) => (
                        <option key={b} value={b}>
                          {b}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className={fieldCls}>
                    <label htmlFor="achievement-abilities" className={labelCls}>
                      所需能力标签
                    </label>
                    <TagsInput
                      id="achievement-abilities"
                      name="requiredAbilities"
                      value={form.requiredAbilities.split(",").filter(Boolean)}
                      onChange={(v) => {
                        setForm((f) => ({
                          ...f,
                          requiredAbilities: v.join(","),
                        }));
                        setPublished(false);
                      }}
                    />
                    <p className="text-xs text-muted-foreground">
                      描述合作所需能力，供合作方判断
                    </p>
                  </div>
                </div>
              </section>

              {/* 联系方式 */}
              <section id="achievement-team-group" className="space-y-5">
                <h2 className={sectionTitle}>团队与联系方式</h2>
                <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
                  <div className={fieldCls}>
                    <label
                      htmlFor="achievement-institution"
                      className={labelCls}
                    >
                      所属机构 *
                    </label>
                    <Input
                      id="achievement-institution"
                      name="institutionName"
                      required
                      value={form.institutionName}
                      onChange={update("institutionName")}
                      placeholder="如：某大学材料学院"
                    />
                  </div>
                  <div className={fieldCls}>
                    <label htmlFor="achievement-team" className={labelCls}>
                      研究团队名称
                    </label>
                    <Input
                      id="achievement-team"
                      name="teamName"
                      value={form.teamName}
                      onChange={update("teamName")}
                      placeholder="如：新能源材料与器件研究团队"
                    />
                  </div>
                  <div className={fieldCls}>
                    <label htmlFor="achievement-contact" className={labelCls}>
                      联系人姓名 *
                    </label>
                    <Input
                      id="achievement-contact"
                      name="contactName"
                      required
                      autoComplete="name"
                      value={form.contactName}
                      onChange={update("contactName")}
                      placeholder="负责人姓名及职称"
                    />
                  </div>
                  <div className={fieldCls}>
                    <label htmlFor="achievement-email" className={labelCls}>
                      联系邮箱 *
                    </label>
                    <Input
                      id="achievement-email"
                      name="contactEmail"
                      required
                      autoComplete="email"
                      type="email"
                      value={form.contactEmail}
                      onChange={update("contactEmail")}
                      placeholder="name@university.edu.cn"
                    />
                  </div>
                  <div className={fieldCls}>
                    <label htmlFor="achievement-phone" className={labelCls}>
                      联系电话
                    </label>
                    <Input
                      id="achievement-phone"
                      name="contactPhone"
                      autoComplete="tel"
                      value={form.contactPhone}
                      onChange={update("contactPhone")}
                      placeholder="选填"
                    />
                  </div>
                </div>
              </section>
            </fieldset>
            {submitting && (
              <WorkspacePending>正在发布成果，请保留当前页面…</WorkspacePending>
            )}
            {/* Hint */}
            {hint && (
              <div
                role={hint.type === "error" ? "alert" : "status"}
                className={`mt-6 rounded-[12px] border p-3 text-sm ${
                  hint.type === "success"
                    ? "border-green-400/20 bg-green-500/10 text-emerald-700"
                    : "border-red-400/20 bg-red-500/10 text-red-700"
                }`}
              >
                {hint.msg}
              </div>
            )}

            {published && (
              <WorkspaceNotice tone="success">
                <Link
                  href="/transformation/achievements"
                  className="organization-text-link"
                >
                  查看已发布成果 →
                </Link>
              </WorkspaceNotice>
            )}
            {/* Actions */}
            <div className="organization-sticky-actions">
              <Button
                type="button"
                variant="outline"
                onClick={() => router.back()}
              >
                取消
              </Button>
              <Button type="submit" disabled={submitting || published}>
                {submitting ? "发布中…" : "发布成果"}
              </Button>
            </div>
          </form>
        </div>
      </LongFormFrame>
    </div>
  );
}
