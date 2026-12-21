"use client";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { WorkspaceNotice } from "./workspace-feedback";
export function LongFormFrame({
  children,
  groups,
  kind,
  role,
  onRestore,
}: {
  children: ReactNode;
  groups: { id: string; label: string }[];
  kind: string;
  role: "enterprise" | "school";
  onRestore?: (values: Record<string, string>) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [key, setKey] = useState("");
  const [draft, setDraft] = useState<Record<string, string> | null>(null);
  const [missing, setMissing] = useState(0);
  const [complete, setComplete] = useState<string[]>([]);
  const [saved, setSaved] = useState("");
  const timer = useRef<ReturnType<typeof setTimeout>>();
  useEffect(() => {
    let active = true;
    fetch("/api/auth/me", { cache: "no-store" })
      .then((r) => r.json())
      .then((v) => {
        if (!active || v.user?.role !== role) return;
        const next = `adaptlink:form:${kind}:${role}:${v.user.id}`;
        setKey(next);
        try {
          const raw = JSON.parse(localStorage.getItem(next) || "null");
          if (
            raw &&
            typeof raw === "object" &&
            Object.values(raw).every((v) => typeof v === "string")
          )
            setDraft(raw);
        } catch {
          setSaved("本机草稿不可用");
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [kind, role]);
  useEffect(() => () => clearTimeout(timer.current), []);
  function inspect() {
    const root = ref.current;
    if (!root) return;
    const fields = [
      ...root.querySelectorAll<
        HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement
      >("[required]"),
    ];
    setMissing(fields.filter((f) => !f.disabled && !f.value.trim()).length);
    setComplete(
      groups
        .filter((g) => {
          const fs = [
            ...root.querySelectorAll<
              HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement
            >(`#${g.id} [required]`),
          ];
          return fs.every((f) => f.value.trim());
        })
        .map((g) => g.id),
    );
  }
  useEffect(() => {
    inspect(); /* The form owns its values; inspect after the initial browser render. */
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  function persist() {
    const form = ref.current?.querySelector("form");
    if (!key || !form) return;
    const values = Object.fromEntries(
      [...new FormData(form).entries()].filter(
        (e): e is [string, string] => typeof e[1] === "string",
      ),
    );
    try {
      localStorage.setItem(key, JSON.stringify(values));
      setSaved(
        `草稿暂存于本机 · ${new Date().toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" })}`,
      );
    } catch {
      setSaved("草稿暂存失败，请保留页面");
    }
  }
  function restore() {
    if (!draft) return;
    const form = ref.current?.querySelector("form");
    if (!form) return;
    for (const [name, value] of Object.entries(draft)) {
      const field = form.elements.namedItem(name);
      if (
        field instanceof HTMLInputElement ||
        field instanceof HTMLTextAreaElement ||
        field instanceof HTMLSelectElement
      ) {
        const proto =
          field instanceof HTMLTextAreaElement
            ? HTMLTextAreaElement.prototype
            : field instanceof HTMLSelectElement
              ? HTMLSelectElement.prototype
              : HTMLInputElement.prototype;
        Object.getOwnPropertyDescriptor(proto, "value")?.set?.call(
          field,
          value,
        );
        field.dispatchEvent(new Event("input", { bubbles: true }));
        field.dispatchEvent(new Event("change", { bubbles: true }));
      }
    }
    onRestore?.(draft);
    setDraft(null);
    setSaved("已恢复本机草稿，尚未发布");
    setTimeout(inspect, 0);
  }
  return (
    <div
      className="organization-form-layout"
      ref={ref}
      onInput={() => {
        inspect();
        clearTimeout(timer.current);
        timer.current = setTimeout(persist, 500);
      }}
      onChange={() => {
        inspect();
        clearTimeout(timer.current);
        timer.current = setTimeout(persist, 500);
      }}
    >
      <nav className="organization-form-outline" aria-label="表单分组">
        {groups.map((g, i) => (
          <a key={g.id} href={`#${g.id}`}>
            <span
              className={
                complete.includes(g.id)
                  ? "text-green-700"
                  : "text-muted-foreground"
              }
            >
              {complete.includes(g.id) ? "已完成" : "待填写"}
            </span>{" "}
            · {g.label}
          </a>
        ))}
        <p>尚有 {missing} 项必填信息</p>
        <button
          type="button"
          className="organization-text-link ml-3"
          onClick={persist}
        >
          暂存草稿
        </button>
      </nav>
      <div className="min-w-0">
        <div className="organization-form-progress">
          <div
            style={{ width: `${(complete.length / groups.length) * 100}%` }}
          />
          <p>
            已完成 {complete.length}/{groups.length} 组 · 剩余 {missing} 项必填
          </p>
        </div>
        {draft && (
          <div className="mb-4">
            <WorkspaceNotice>
              发现本账号的本机草稿。
              <button
                type="button"
                className="organization-text-link"
                onClick={restore}
              >
                恢复草稿
              </button>
              <button
                type="button"
                className="organization-text-link"
                onClick={() => {
                  if (key) localStorage.removeItem(key);
                  setDraft(null);
                }}
              >
                丢弃草稿
              </button>
            </WorkspaceNotice>
          </div>
        )}
        {children}
        <p role="status" className="text-xs text-muted-foreground mt-3">
          {saved}
        </p>
      </div>
    </div>
  );
}
export const TRL_LABELS = [
  "基础原理观测",
  "技术概念形成",
  "概念验证实验",
  "实验室验证",
  "相关环境验证",
  "相关环境演示",
  "运行环境演示",
  "系统完整验证",
  "实际系统验证",
];
