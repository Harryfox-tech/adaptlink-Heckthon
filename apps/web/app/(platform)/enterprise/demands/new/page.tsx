"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  LongFormFrame,
  TRL_LABELS,
} from "@/components/organization/long-form-frame";
import { TagsInput } from "@/components/organization/workspace-controls";
import { OrganizationPageHeader } from "@/components/organization/organization-page-header";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  WorkspaceNotice,
  WorkspacePending,
} from "@/components/organization/workspace-feedback";

const domains = [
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
const control =
  "h-11 w-full rounded-xl border border-border bg-slate-950/65 px-4 text-sm text-foreground hover:border-border focus-visible:border-cyan-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300/40";

function splitValues(value: string) {
  return value
    .split(/[,，\n]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

export default function NewEnterpriseDemandPage() {
  const router = useRouter();
  const [abilities, setAbilities] = React.useState<string[]>([]);
  const [contactName, setContactName] = React.useState("");
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    fetch("/api/auth/me")
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (data?.user) {
          setContactName(data.user.display_name ?? "");
        }
      })
      .catch(() => {});
  }, []);

  async function publish(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;
    setError(null);
    setSubmitting(true);
    const form = new FormData(event.currentTarget);
    const get = (name: string) => String(form.get(name) ?? "").trim();
    const payload = {
      title: get("title"),
      description: get("description"),
      domain: get("domain"),
      cooperationMode: get("cooperationMode"),
      budgetRange: get("budgetRange") || null,
      urgencyLevel: get("urgencyLevel"),
      technicalRequirements: get("technicalRequirements") || null,
      requiredAbilities: splitValues(get("requiredAbilities")),
      targetTrl: get("targetTrl") ? Number(get("targetTrl")) : null,
      enterpriseName: get("enterpriseName"),
      enterpriseScale: get("enterpriseScale") || null,
      industrySector: get("industrySector") || null,
      verificationTasks: splitValues(get("verificationTasks")),
      achievementAttribution: get("achievementAttribution") || null,
      contactName: get("contactName"),
      contactEmail: get("contactEmail"),
      contactPhone: get("contactPhone") || null,
    };
    try {
      const res = await fetch("/api/v1/demands", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => null);
      if (!res.ok || !data?.demand_id) {
        throw new Error(
          typeof data?.detail === "string"
            ? data.detail
            : "发布失败，请稍后重试。如问题持续，请联系平台管理员。",
        );
      }
      router.push(`/transformation/demands/${data.demand_id}`);
    } catch (cause) {
      setError(
        cause instanceof Error ? cause.message : "发布失败，请稍后重试。",
      );
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-5">
      <OrganizationPageHeader
        title="发布技术需求"
        description="说明要解决的问题、合作方式和验证标准。发布后，需求会出现在公开需求广场。"
      />
      <LongFormFrame
        role="enterprise"
        kind="technical-demand"
        groups={[
          { id: "demand-basics", label: "需求概况" },
          { id: "demand-technical", label: "技术与验证" },
          { id: "demand-contact", label: "发布方与联系信息" },
        ]}
        onRestore={(v) => {
          setContactName(v.contactName ?? "");
          setAbilities(splitValues(v.requiredAbilities ?? ""));
        }}
      >
        <form
          aria-busy={submitting}
          onSubmit={(event) => void publish(event)}
          className="organization-section space-y-8"
        >
          <fieldset disabled={submitting} className="min-w-0 space-y-8">
            <section
              id="demand-basics"
              className="space-y-4"
              aria-labelledby="demand-basics-title"
            >
              <div>
                <h2
                  id="demand-basics-title"
                  className="text-lg font-semibold text-foreground"
                >
                  需求概况
                </h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  让合作方快速判断项目是否适合参与。
                </p>
              </div>
              <div>
                <label
                  htmlFor="demand-title"
                  className="mb-2 block text-sm font-medium text-foreground"
                >
                  需求名称 *
                </label>
                <Input
                  id="demand-title"
                  name="title"
                  required
                  minLength={2}
                  maxLength={160}
                  placeholder="如：工业视觉系统精度验证"
                />
              </div>
              <div>
                <label
                  htmlFor="demand-description"
                  className="mb-2 block text-sm font-medium text-foreground"
                >
                  问题与目标 *
                </label>
                <Textarea
                  id="demand-description"
                  name="description"
                  required
                  minLength={10}
                  rows={5}
                  placeholder="说明应用场景、现有问题，以及希望达到的结果"
                />
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="demand-domain"
                    className="mb-2 block text-sm font-medium text-foreground"
                  >
                    技术领域 *
                  </label>
                  <select
                    id="demand-domain"
                    name="domain"
                    required
                    defaultValue=""
                    className={control}
                  >
                    <option value="" disabled>
                      选择领域
                    </option>
                    {domains.map((domain) => (
                      <option key={domain} value={domain}>
                        {domain}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label
                    htmlFor="demand-mode"
                    className="mb-2 block text-sm font-medium text-foreground"
                  >
                    合作方式 *
                  </label>
                  <select
                    id="demand-mode"
                    name="cooperationMode"
                    required
                    defaultValue=""
                    className={control}
                  >
                    <option value="" disabled>
                      选择方式
                    </option>
                    {["联合开发", "技术入股", "技术转让", "许可生产"].map(
                      (mode) => (
                        <option key={mode} value={mode}>
                          {mode}
                        </option>
                      ),
                    )}
                  </select>
                </div>
                <div>
                  <label
                    htmlFor="demand-budget"
                    className="mb-2 block text-sm font-medium text-foreground"
                  >
                    预算区间
                  </label>
                  <select
                    id="demand-budget"
                    name="budgetRange"
                    defaultValue=""
                    className={control}
                  >
                    <option value="">待商议</option>
                    {["10万以下", "10-50万", "50-200万", "200万+"].map(
                      (budget) => (
                        <option key={budget} value={budget}>
                          {budget}
                        </option>
                      ),
                    )}
                  </select>
                </div>
                <div>
                  <label
                    htmlFor="demand-urgency"
                    className="mb-2 block text-sm font-medium text-foreground"
                  >
                    期望启动时间
                  </label>
                  <select
                    id="demand-urgency"
                    name="urgencyLevel"
                    defaultValue="中期"
                    className={control}
                  >
                    <option>短期</option>
                    <option>中期</option>
                    <option>长期</option>
                  </select>
                </div>
              </div>
            </section>

            <section
              className="space-y-4 border-t border-border pt-7"
              id="demand-technical"
              aria-labelledby="demand-technical-title"
            >
              <div>
                <h2
                  id="demand-technical-title"
                  className="text-lg font-semibold text-foreground"
                >
                  技术与验证
                </h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  具体标准有助于团队准备可执行的合作方案。
                </p>
              </div>
              <div>
                <label
                  htmlFor="demand-requirements"
                  className="mb-2 block text-sm font-medium text-foreground"
                >
                  技术要求
                </label>
                <Textarea
                  id="demand-requirements"
                  name="technicalRequirements"
                  rows={4}
                  placeholder="填写性能指标、部署条件或技术约束"
                />
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="demand-abilities"
                    className="mb-2 block text-sm font-medium text-foreground"
                  >
                    所需能力
                  </label>
                  <TagsInput
                    id="demand-abilities"
                    name="requiredAbilities"
                    value={abilities}
                    onChange={setAbilities}
                  />
                </div>
                <div>
                  <label
                    htmlFor="demand-trl"
                    className="mb-2 block text-sm font-medium text-foreground"
                  >
                    期望成熟度（TRL）
                  </label>
                  <select id="demand-trl" name="targetTrl" defaultValue="">
                    <option value="">未填写</option>
                    {TRL_LABELS.map((label, i) => (
                      <option key={i} value={i + 1}>
                        TRL {i + 1} · {label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div>
                <label
                  htmlFor="demand-tasks"
                  className="mb-2 block text-sm font-medium text-foreground"
                >
                  验证任务
                </label>
                <Textarea
                  id="demand-tasks"
                  name="verificationTasks"
                  rows={3}
                  placeholder="每行填写一项待验证任务"
                />
              </div>
              <div>
                <label
                  htmlFor="demand-attribution"
                  className="mb-2 block text-sm font-medium text-foreground"
                >
                  成果归属说明
                </label>
                <Input
                  id="demand-attribution"
                  name="achievementAttribution"
                  placeholder="如已确定，请说明知识产权或成果使用安排"
                />
              </div>
            </section>

            <section
              className="space-y-4 border-t border-border pt-7"
              id="demand-contact"
              aria-labelledby="demand-contact-title"
            >
              <div>
                <h2
                  id="demand-contact-title"
                  className="text-lg font-semibold text-foreground"
                >
                  发布方与联系信息
                </h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  以下信息会随需求公开展示。
                </p>
              </div>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="demand-company"
                    className="mb-2 block text-sm font-medium text-foreground"
                  >
                    企业名称 *
                  </label>
                  <Input
                    id="demand-company"
                    name="enterpriseName"
                    required
                    placeholder="填写对外展示的企业名称"
                  />
                </div>
                <div>
                  <label
                    htmlFor="demand-scale"
                    className="mb-2 block text-sm font-medium text-foreground"
                  >
                    企业规模
                  </label>
                  <Input
                    id="demand-scale"
                    name="enterpriseScale"
                    placeholder="选填"
                  />
                </div>
                <div>
                  <label
                    htmlFor="demand-industry"
                    className="mb-2 block text-sm font-medium text-foreground"
                  >
                    所属行业
                  </label>
                  <Input
                    id="demand-industry"
                    name="industrySector"
                    placeholder="选填"
                  />
                </div>
                <div>
                  <label
                    htmlFor="demand-contact-name"
                    className="mb-2 block text-sm font-medium text-foreground"
                  >
                    联系人 *
                  </label>
                  <Input
                    id="demand-contact-name"
                    name="contactName"
                    required
                    value={contactName}
                    onChange={(event) => setContactName(event.target.value)}
                  />
                </div>
                <div>
                  <label
                    htmlFor="demand-contact-email"
                    className="mb-2 block text-sm font-medium text-foreground"
                  >
                    联系邮箱 *
                  </label>
                  <Input
                    id="demand-contact-email"
                    name="contactEmail"
                    type="email"
                    autoComplete="email"
                    required
                    placeholder="填写对外公开的合作邮箱"
                  />
                </div>
                <div>
                  <label
                    htmlFor="demand-contact-phone"
                    className="mb-2 block text-sm font-medium text-foreground"
                  >
                    联系电话
                  </label>
                  <Input
                    id="demand-contact-phone"
                    name="contactPhone"
                    type="tel"
                    placeholder="选填"
                  />
                </div>
              </div>
            </section>
          </fieldset>
          {submitting && (
            <WorkspacePending>正在发布需求，请保留当前页面…</WorkspacePending>
          )}
          {error && <WorkspaceNotice tone="error">{error}</WorkspaceNotice>}
          <div className="organization-sticky-actions">
            <Link
              href="/transformation/demands"
              className="inline-flex min-h-11 items-center px-4 text-sm text-muted-foreground hover:text-foreground"
            >
              取消
            </Link>
            <Button type="submit" disabled={submitting}>
              {submitting ? "发布中…" : "发布需求"}
            </Button>
          </div>
        </form>
      </LongFormFrame>
    </div>
  );
}
