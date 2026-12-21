"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  WorkspaceEmpty,
  WorkspaceNotice,
  WorkspacePending,
  WorkspaceLoading,
} from "@/components/organization/workspace-feedback";

export type SharedReport = {
  id: string;
  report_id: string;
  recipient_kind: string;
  recipient_id: string;
  recipient_name: string;
  status: string;
  expires_at: string;
  summary: null | {
    student_name?: string;
    title: string;
    version: number;
    limits: string;
    next_steps: string[];
    criteria: {
      label: string;
      independent_level: number | null;
      assisted_level: number | null;
    }[];
  };
};

class ShareApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export async function shareApi<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch("/api/v1/simulator-v2" + path, {
    method: body ? "POST" : "GET",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
    cache: "no-store",
  });
  const data = await response.json();
  if (!response.ok)
    throw new ShareApiError(
      response.status,
      typeof data.detail === "string"
        ? data.detail
        : "无法读取分享，请稍后重试",
    );
  return data;
}

const statusLabels: Record<string, string> = {
  preview: "待确认，尚未分享",
  active: "已授权",
  revoked: "已撤销",
  expired: "已到期",
  stale: "原报告已更新或待复核，分享已失效",
};

export function SharedReportSummary({ share }: { share: SharedReport }) {
  return (
    <div className="space-y-3">
      <p>
        {share.recipient_kind === "school" ? "指定高校账号" : "企业"}：
        {share.recipient_name}
      </p>
      <p>
        {statusLabels[share.status] ?? share.status} · 有效期至{" "}
        {new Date(share.expires_at).toLocaleDateString("zh-CN")}
      </p>
      {share.summary && (
        <>
          <p>来自：{share.summary.student_name ?? "学生"}</p>
          <h3>
            {share.summary.title} · 第 {share.summary.version} 版
          </h3>
          <ul className="space-y-2">
            {share.summary.criteria.map((c) => (
              <li key={c.label}>
                {c.label}：独立表现{" "}
                {c.independent_level == null
                  ? "未观察到"
                  : `等级 ${c.independent_level}`}
                ；辅助表现{" "}
                {c.assisted_level == null
                  ? "未观察到"
                  : `等级 ${c.assisted_level}`}
              </li>
            ))}
          </ul>
          <p>{share.summary.limits}</p>
          <ul>
            {share.summary.next_steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

export function ReportSharing({
  sessionId,
  version,
  disabled,
}: {
  sessionId: string;
  version: number;
  disabled: boolean;
}) {
  const [kind, setKind] = useState("enterprise");
  const [identifier, setIdentifier] = useState("");
  const [days, setDays] = useState(30);
  const [preview, setPreview] = useState<SharedReport | null>(null);
  const [items, setItems] = useState<SharedReport[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  useEffect(() => {
    let live = true;
    setPreview(null);
    setConfirmed(false);
    shareApi<{ items: SharedReport[] }>(`/sessions/${sessionId}/shares`)
      .then((r) => {
        if (live) setItems(r.items);
      })
      .catch((e) => {
        if (live) setError(e.message);
      });
    return () => {
      live = false;
    };
  }, [sessionId, version]);
  async function act(action: "preview" | "confirm" | "revoke", id?: string) {
    setBusy(true);
    setError("");
    try {
      if (action === "preview") {
        setPreview(
          await shareApi<SharedReport>(`/sessions/${sessionId}/share-preview`, {
            expected_version: version,
            recipient_kind: kind,
            recipient_identifier: identifier,
            valid_days: days,
          }),
        );
        setConfirmed(false);
      } else {
        await shareApi(
          `/shares/${id}/${action}`,
          action === "confirm" ? { confirmed: true } : {},
        );
        setPreview(null);
        setConfirmed(false);
      }
      setItems(
        (
          await shareApi<{ items: SharedReport[] }>(
            `/sessions/${sessionId}/shares`,
          )
        ).items,
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "操作失败");
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="mt-5 space-y-4">
      <summary>分享报告摘要与管理授权</summary>
      <p>
        仅分享下面预览的学生显示名、等级、适用边界与训练建议。原始对话、文件、引用原文和个人经历声明不包含在内。
      </p>
      <div className="grid gap-3 sm:grid-cols-2">
        <label>
          接收方类型
          <select
            className="block w-full"
            disabled={busy}
            value={kind}
            onChange={(e) => {
              setKind(e.target.value);
              setPreview(null);
            }}
          >
            <option value="enterprise">企业</option>
            <option value="school">指定高校账号</option>
          </select>
        </label>
        <label>
          {kind === "school" ? "高校账号邮箱" : "企业编号"}
          <input
            className="block w-full"
            disabled={busy}
            value={identifier}
            onChange={(e) => {
              setIdentifier(e.target.value);
              setPreview(null);
            }}
          />
        </label>
        <label>
          有效期
          <select
            className="block w-full"
            disabled={busy}
            value={days}
            onChange={(e) => {
              setDays(Number(e.target.value));
              setPreview(null);
            }}
          >
            <option value={7}>7 天</option>
            <option value={30}>30 天</option>
            <option value={90}>90 天</option>
          </select>
        </label>
      </div>
      {kind === "school" && (
        <p>
          授权仅对这个已注册账号有效，不代表学校身份已核验，也不会分享给全校。
        </p>
      )}
      <button
        className="student-secondary"
        disabled={disabled || busy || !identifier.trim()}
        onClick={() => void act("preview")}
      >
        核对接收方并预览
      </button>
      {preview && (
        <section
          aria-label="待确认的分享预览"
          className="space-y-3 border-t pt-4"
        >
          <SharedReportSummary share={preview} />
          <label className="flex min-h-11 items-center gap-2">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(e) => setConfirmed(e.target.checked)}
            />
            我已核对接收方、字段与有效期
          </label>
          <button
            className="student-primary"
            disabled={disabled || busy || !confirmed}
            onClick={() => void act("confirm", preview.id)}
          >
            确认分享此摘要
          </button>
        </section>
      )}
      {error && <p role="alert">{error}</p>}
      {items
        .filter((item) => item.status !== "preview")
        .map((item) => (
          <article key={item.id} className="border-t py-3 space-y-2">
            <SharedReportSummary share={item} />
            {item.status !== "revoked" && (
              <button
                className="student-secondary"
                disabled={busy}
                onClick={() => void act("revoke", item.id)}
              >
                撤销此授权
              </button>
            )}
          </article>
        ))}
      <p>撤销后接收方不能再通过平台读取；已自行保存的副本无法由平台收回。</p>
    </details>
  );
}

export function ReceivedReports({
  shareId,
  workspace = false,
}: {
  shareId?: string;
  workspace?: boolean;
}) {
  const [selected, setSelected] = useState(shareId ?? "");
  const [errorStatus, setErrorStatus] = useState(0);
  const [items, setItems] = useState<SharedReport[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const requestRef = useRef(0);
  const refresh = useCallback(async () => {
    const requestId = ++requestRef.current;
    setLoading(true);
    setError("");
    setErrorStatus(0);
    setItems([]);
    try {
      const next = shareId
        ? [await shareApi<SharedReport>(`/received-shares/${shareId}`)]
        : (await shareApi<{ items: SharedReport[] }>("/received-shares")).items;
      if (requestRef.current === requestId) setItems(next);
    } catch (e) {
      if (requestRef.current === requestId) {
        setErrorStatus(e instanceof ShareApiError ? e.status : 0);
        setError("报告读取失败。请刷新重试，并确认报告仍授权给当前账号。");
      }
    } finally {
      if (requestRef.current === requestId) setLoading(false);
    }
  }, [shareId]);
  useEffect(() => {
    void refresh();
    const requestId = requestRef.current;
    return () => {
      requestRef.current = requestId + 1;
    };
  }, [refresh]);
  if (workspace) {
    const current = items.find((i) => i.id === selected) ?? items[0];
    return (
      <div className="space-y-4">
        <div className="flex justify-end">
          <Button
            variant="outline"
            onClick={() => void refresh()}
            disabled={loading}
          >
            刷新授权状态
          </Button>
        </div>
        {loading ? (
          <WorkspaceLoading compact />
        ) : error ? (
          errorStatus === 503 ? (
            <WorkspaceNotice>
              训练摘要服务尚未开放或暂不可用。请稍后刷新。
            </WorkspaceNotice>
          ) : errorStatus === 401 || errorStatus === 403 ? (
            <WorkspaceNotice>
              当前账号无法访问这些授权报告，请核对登录身份。
              <a href="/login" className="organization-text-link">
                重新登录
              </a>
            </WorkspaceNotice>
          ) : (
            <WorkspaceNotice tone="error">
              {error}
              <button
                className="organization-text-link"
                onClick={() => void refresh()}
              >
                重试
              </button>
            </WorkspaceNotice>
          )
        ) : !items.length ? (
          <WorkspaceEmpty
            title="还没有可访问的授权摘要"
            description="学生主动分享给当前账号的有效报告将在这里展示。"
          />
        ) : (
          <div className="grid gap-6 lg:grid-cols-[240px_minmax(0,1fr)]">
            <nav
              aria-label="授权摘要列表"
              className="border-r border-border pr-4"
            >
              {items.map((i) => (
                <button
                  key={i.id}
                  className="block w-full text-left py-3 border-b border-border"
                  aria-current={current?.id === i.id ? "true" : undefined}
                  onClick={() => setSelected(i.id)}
                >
                  <strong className="block text-sm">
                    {i.summary?.student_name || "学生授权摘要"}
                  </strong>
                  <span className="text-xs text-muted-foreground">
                    {i.summary?.title || "摘要不可读取"} ·{" "}
                    {statusLabels[i.status] || i.status}
                  </span>
                </button>
              ))}
            </nav>
            {current && (
              <article className="organization-report !border-t-0 !pt-0">
                <h2>{current.summary?.title || "授权摘要"}</h2>
                <p className="text-xs text-muted-foreground mt-2">
                  {statusLabels[current.status] || current.status} · 有效期至{" "}
                  {new Date(current.expires_at).toLocaleDateString("zh-CN")}
                  {current.summary && ` · 第 ${current.summary.version} 版`}
                </p>
                {current.status === "active" && current.summary ? (
                  <>
                    <dl className="organization-report-criteria mt-5">
                      {current.summary.criteria.map((c) => (
                        <div key={c.label}>
                          <dt>{c.label}</dt>
                          <dd>
                            独立表现：
                            {c.independent_level == null
                              ? "未观察到"
                              : `等级 ${c.independent_level}`}
                          </dd>
                          <dd>
                            辅助表现：
                            {c.assisted_level == null
                              ? "未观察到"
                              : `等级 ${c.assisted_level}`}
                          </dd>
                        </div>
                      ))}
                    </dl>
                    <h3 className="mt-5">适用边界</h3>
                    <p className="text-sm text-muted-foreground mt-2">
                      {current.summary.limits}
                    </p>
                    {!!current.summary.next_steps.length && (
                      <>
                        <h3 className="mt-5">后续练习建议</h3>
                        <ul className="list-disc pl-5 mt-2 text-sm text-muted-foreground space-y-2">
                          {current.summary.next_steps.map((v) => (
                            <li key={v}>{v}</li>
                          ))}
                        </ul>
                      </>
                    )}
                  </>
                ) : (
                  <WorkspaceNotice>
                    该授权已失效或当前无法读取，原摘要内容不再展示。
                  </WorkspaceNotice>
                )}
              </article>
            )}
          </div>
        )}
      </div>
    );
  }
  return (
    <section className="space-y-5">
      <h2 className="text-xl font-semibold">学生授权的训练摘要</h2>
      <p>
        只显示学生明确授权给当前企业或账号的版本，不用于自动录取、拒绝或成绩判定。
      </p>
      <button
        onClick={() => void refresh()}
        disabled={loading}
        className="rounded-lg border px-4 py-2"
      >
        刷新授权状态
      </button>
      {loading && <p role="status">正在核对授权…</p>}
      {error && <p role="alert">{error}</p>}
      {!loading && !error && !items.length && <p>目前没有可访问的授权报告。</p>}
      {items.map((item) => (
        <article key={item.id} className="border-t py-5">
          <SharedReportSummary share={item} />
        </article>
      ))}
    </section>
  );
}
