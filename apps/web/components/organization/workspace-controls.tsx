"use client";
import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  Check,
  Circle,
  CircleAlert,
  CircleCheck,
  CircleDot,
  CircleX,
  Copy,
  X,
} from "lucide-react";

export function Status({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: "neutral" | "success" | "warning" | "error" | "info";
}) {
  const Icon = {
    neutral: Circle,
    success: CircleCheck,
    warning: CircleAlert,
    error: CircleX,
    info: CircleDot,
  }[tone];
  return (
    <span className="organization-status" data-tone={tone}>
      <Icon size={14} aria-hidden="true" />
      {children}
    </span>
  );
}
export function CopyId({ value }: { value: string }) {
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 2000);
    return () => clearTimeout(timer);
  }, [copied]);
  return (
    <span className="organization-id">
      <span title={value}>
        {value.length > 16 ? `${value.slice(0, 6)}…${value.slice(-4)}` : value}
      </span>
      <button
        type="button"
        aria-label={copied ? "已复制编号" : "复制编号"}
        onClick={() =>
          navigator.clipboard
            .writeText(value)
            .then(() => setCopied(true))
            .catch(() => setCopied(false))
        }
      >
        {copied ? <Check size={13} /> : <Copy size={13} />}
      </button>
    </span>
  );
}
export function SidePanel({
  open,
  title,
  onClose,
  children,
  busy = false,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: ReactNode;
  busy?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog || !open) return;
    const previous = document.activeElement as HTMLElement | null;
    dialog.showModal();
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      dialog.close();
      document.body.style.overflow = overflow;
      previous?.focus();
    };
  }, [open]);
  return (
    <dialog
      ref={ref}
      className="organization-side-panel"
      aria-label={title}
      onCancel={(event) => {
        event.preventDefault();
        if (!busy) closeRef.current();
      }}
      onClick={(event) => {
        if (
          event.target === ref.current &&
          !busy &&
          event.clientX < event.currentTarget.getBoundingClientRect().left
        )
          onClose();
      }}
    >
      <div className="organization-side-panel-head">
        <h2>{title}</h2>
        <button
          type="button"
          aria-label="关闭侧栏"
          onClick={onClose}
          disabled={busy}
        >
          <X size={18} />
        </button>
      </div>
      <div className="organization-side-panel-body">{children}</div>
    </dialog>
  );
}
export function TagsInput({
  id,
  value,
  onChange,
  name,
  placeholder = "输入后按 Enter 添加",
}: {
  id: string;
  value: string[];
  onChange: (value: string[]) => void;
  name?: string;
  placeholder?: string;
}) {
  const [draft, setDraft] = useState("");
  function commit() {
    const additions = draft
      .split(/[,，、\n]/)
      .map((v) => v.trim())
      .filter(Boolean);
    if (additions.length) onChange([...new Set([...value, ...additions])]);
    setDraft("");
  }
  return (
    <div className="organization-tags-input">
      {value.map((tag) => (
        <span key={tag}>
          {tag}
          <button
            type="button"
            aria-label={`移除 ${tag}`}
            onClick={() => onChange(value.filter((v) => v !== tag))}
          >
            <X size={12} />
          </button>
        </span>
      ))}
      <input
        id={id}
        value={draft}
        placeholder={placeholder}
        onChange={(event) => setDraft(event.target.value)}
        onBlur={commit}
        onKeyDown={(event) => {
          if (
            (event.key === "Enter" ||
              event.key === "," ||
              event.key === "，") &&
            !event.nativeEvent.isComposing
          ) {
            event.preventDefault();
            commit();
          }
        }}
      />
      {name && <input type="hidden" name={name} value={value.join(",")} />}
    </div>
  );
}
export function useDebounced<T>(value: T, delay = 300) {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return settled;
}
