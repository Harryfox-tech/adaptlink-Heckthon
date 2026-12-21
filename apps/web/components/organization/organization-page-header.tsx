"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import type { DashboardMetric } from "@/lib/types";
import type { OrganizationScene } from "./organization-illustration";

export function WorkspaceMetrics({
  metrics,
  links = {},
}: {
  metrics: DashboardMetric[];
  links?: Record<string, string>;
}) {
  if (!metrics.length) return null;
  return (
    <dl className="organization-metrics">
      {metrics.map((metric) => (
        <div key={metric.title}>
          <dt>
            {links[metric.title] ? (
              <Link href={links[metric.title]}>{metric.title}</Link>
            ) : (
              metric.title
            )}
          </dt>
          <dd>
            {links[metric.title] ? (
              <Link href={links[metric.title]}>{metric.value}</Link>
            ) : (
              metric.value
            )}
          </dd>
          <p>
            {metric.delta && <span>{metric.delta} </span>}
            {metric.hint}
          </p>
        </div>
      ))}
    </dl>
  );
}

export function OrganizationPageHeader({
  title,
  description,
  tags,
  metrics = [],
  headingLevel = 1,
  scene,
  children,
  backHref,
  backLabel = "返回列表",
}: {
  title: string;
  description: string;
  tags?: string[];
  metrics?: DashboardMetric[];
  headingLevel?: 1 | 2;
  scene?: OrganizationScene;
  children?: ReactNode;
  backHref?: string;
  backLabel?: string;
}) {
  const Heading = headingLevel === 2 ? "h2" : "h1";
  return (
    <>
      {backHref && (
        <Link href={backHref} className="organization-back">
          <ArrowLeft size={16} aria-hidden="true" />
          {backLabel}
        </Link>
      )}
      <header className="organization-page-header">
        <div>
          <Heading>{title}</Heading>
          <p>{description}</p>
          {!!tags?.length && (
            <div className="organization-header-tags">
              {tags.map((tag) => (
                <span key={tag}>{tag}</span>
              ))}
            </div>
          )}
        </div>
        {children && (
          <div className="organization-header-actions">{children}</div>
        )}
      </header>
      <WorkspaceMetrics metrics={metrics} />
    </>
  );
}
