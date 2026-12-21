import type { ReactNode } from "react";
import Link from "next/link";
import {
  CheckCircle2,
  CircleAlert,
  Info,
  LoaderCircle,
  Inbox,
  CirclePause,
  CircleX,
} from "lucide-react";
import type { OrganizationScene } from "./organization-illustration";

export function WorkspaceNotice({
  children,
  tone = "info",
}: {
  children: ReactNode;
  tone?: "info" | "success" | "error" | "warning";
}) {
  const Icon =
    tone === "success"
      ? CheckCircle2
      : tone === "error"
        ? CircleX
        : tone === "warning"
          ? CircleAlert
          : Info;
  return (
    <div
      className={`organization-notice organization-notice-${tone}`}
      role={tone === "error" ? "alert" : "status"}
    >
      <Icon size={18} aria-hidden="true" />
      <div>{children}</div>
    </div>
  );
}

export function WorkspacePending({
  children = "正在处理，请保留当前页面…",
}: {
  children?: ReactNode;
}) {
  return (
    <div className="organization-pending" role="status">
      <LoaderCircle size={18} aria-hidden="true" />
      <span>{children}</span>
    </div>
  );
}

export function WorkspaceEmpty({
  title,
  description,
  scene = "reports",
  href,
  action,
  children,
  unavailable = false,
}: {
  title: string;
  description: string;
  scene?: OrganizationScene;
  href?: string;
  action?: string;
  children?: ReactNode;
  unavailable?: boolean;
}) {
  const Icon = unavailable ? CirclePause : Inbox;
  return (
    <section className="organization-empty">
      <div className="organization-empty-art">
        <Icon aria-hidden="true" />
      </div>
      <div>
        <h2>{title}</h2>
        <p>{description}</p>
        {href && action && (
          <Link href={href} className="organization-secondary">
            {action}
          </Link>
        )}
        {children}
      </div>
    </section>
  );
}

export function WorkspaceField({
  id,
  label,
  hint,
  required,
  children,
}: {
  id: string;
  label: string;
  hint?: string;
  required?: boolean;
  children: ReactNode;
}) {
  return (
    <div className="organization-field">
      <label htmlFor={id}>
        {label}
        {required && <span aria-hidden="true"> *</span>}
      </label>
      {children}
      {hint && <p id={`${id}-hint`}>{hint}</p>}
    </div>
  );
}

export function WorkspaceLoading({ compact = false }: { compact?: boolean }) {
  return (
    <div
      className="organization-loading"
      role="status"
      aria-label="正在加载工作台"
    >
      {!compact && (
        <>
          <div className="organization-loading-header" />
          <div className="organization-loading-line" />
        </>
      )}
      <div className="organization-loading-panel" />
      <span className="sr-only">正在加载，请稍候</span>
    </div>
  );
}
