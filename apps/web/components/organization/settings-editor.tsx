"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Plus, RotateCcw, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  WorkspaceField,
  WorkspaceNotice,
  WorkspacePending,
} from "./workspace-feedback";

type RoleRow = { role: string; perms: string; scope: string };
type RuleRow = { item: string; rule: string };
export type OrganizationSettings = {
  role_rows: RoleRow[];
  governance_rows: RuleRow[];
};

export function SettingsEditor({
  initialData,
  role,
  onSave,
}: {
  initialData: OrganizationSettings;
  role: "enterprise" | "school";
  onSave: (input: {
    roleRows: RoleRow[];
    governanceRows: RuleRow[];
  }) => Promise<{ saved: boolean }>;
}) {
  const [roles, setRoles] = useState(initialData.role_rows);
  const [rules, setRules] = useState(initialData.governance_rows);
  const [baseline, setBaseline] = useState({
    roles: initialData.role_rows,
    rules: initialData.governance_rows,
  });
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!message || failed) return;
    const timer = setTimeout(() => setMessage(""), 2000);
    return () => clearTimeout(timer);
  }, [message, failed]);
  const dirty =
    JSON.stringify(roles) !== JSON.stringify(baseline.roles) ||
    JSON.stringify(rules) !== JSON.stringify(baseline.rules);
  async function save(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    setMessage("");
    setFailed(false);
    setBusy(true);
    try {
      const payload = {
        roleRows: roles.map((row) => ({
          role: row.role.trim(),
          perms: row.perms.trim(),
          scope: row.scope.trim(),
        })),
        governanceRows: rules.map((row) => ({
          item: row.item.trim(),
          rule: row.rule.trim(),
        })),
      };
      const result = await onSave(payload);
      if (result.saved) {
        setRoles(payload.roleRows);
        setRules(payload.governanceRows);
        setBaseline({ roles: payload.roleRows, rules: payload.governanceRows });
      }
      setFailed(!result.saved);
      setMessage(
        result.saved
          ? "设置已保存。"
          : "设置未保存，请稍后重试。填写内容已保留。",
      );
    } catch {
      setFailed(true);
      setMessage("保存失败，请检查网络后重试。填写内容已保留。");
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={(event) => void save(event)} className="space-y-6">
      <WorkspaceNotice>
        这里保存{role === "school" ? "当前高校账号" : "当前企业"}
        的管理方案。成员邀请和实际权限分配尚未开放。
      </WorkspaceNotice>
      <fieldset disabled={busy} className="organization-section min-w-0">
        <div className="organization-section-head">
          <h2>角色与工作范围</h2>
          <Button
            type="button"
            variant="outline"
            onClick={() =>
              setRoles([...roles, { role: "", perms: "", scope: "" }])
            }
          >
            <Plus size={14} />
            添加角色
          </Button>
        </div>
        {roles.length > 0 ? (
          <>
            <div className="organization-settings-head">
              <span>角色名称 *</span>
              <span>工作内容 *</span>
              <span>适用范围 *</span>
              <span />
            </div>
            {roles.map((row, index) => (
              <details className="organization-settings-item" key={index}>
                <summary>
                  {row.role || `新角色 ${index + 1}`}
                  <span>编辑</span>
                </summary>
                <div className="organization-settings-row">
                  {(
                    [
                      ["role", "角色名称"],
                      ["perms", "工作内容"],
                      ["scope", "适用范围"],
                    ] as const
                  ).map(([key, label]) => (
                    <div key={key}>
                      <label
                        className="organization-settings-mobile-label"
                        htmlFor={`${role}-role-${index}-${key}`}
                      >
                        {label} *
                      </label>
                      <Input
                        id={`${role}-role-${index}-${key}`}
                        aria-label={`${label} ${index + 1}`}
                        required
                        maxLength={500}
                        value={row[key]}
                        onChange={(e) => {
                          setRoles(
                            roles.map((v, i) =>
                              i === index ? { ...v, [key]: e.target.value } : v,
                            ),
                          );
                          setMessage("");
                        }}
                      />
                    </div>
                  ))}
                  <button
                    type="button"
                    className="organization-remove !mt-0"
                    aria-label={`移除角色 ${row.role || index + 1}`}
                    onClick={() =>
                      setRoles(roles.filter((_, i) => i !== index))
                    }
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              </details>
            ))}
          </>
        ) : (
          <p className="text-sm text-muted-foreground py-4">还没有角色配置。</p>
        )}
      </fieldset>
      <fieldset disabled={busy} className="organization-section min-w-0">
        <div className="organization-section-head">
          <h2>数据与管理规则</h2>
          <Button
            type="button"
            variant="outline"
            onClick={() => setRules([...rules, { item: "", rule: "" }])}
          >
            <Plus size={14} />
            添加规则
          </Button>
        </div>
        {rules.length > 0 ? (
          <>
            <div className="organization-settings-head organization-settings-rules">
              <span>管理项 *</span>
              <span>具体规则 *</span>
              <span />
            </div>
            {rules.map((row, index) => (
              <details className="organization-settings-item" key={index}>
                <summary>
                  {row.item || `新规则 ${index + 1}`}
                  <span>编辑</span>
                </summary>
                <div className="organization-settings-row organization-settings-rules">
                  {(
                    [
                      ["item", "管理项"],
                      ["rule", "具体规则"],
                    ] as const
                  ).map(([key, label]) => (
                    <div key={key}>
                      <label
                        className="organization-settings-mobile-label"
                        htmlFor={`${role}-rule-${index}-${key}`}
                      >
                        {label} *
                      </label>
                      <Input
                        id={`${role}-rule-${index}-${key}`}
                        aria-label={`${label} ${index + 1}`}
                        required
                        maxLength={1000}
                        value={row[key]}
                        onChange={(e) => {
                          setRules(
                            rules.map((v, i) =>
                              i === index ? { ...v, [key]: e.target.value } : v,
                            ),
                          );
                          setMessage("");
                        }}
                      />
                    </div>
                  ))}
                  <button
                    type="button"
                    className="organization-remove !mt-0"
                    aria-label={`移除规则 ${row.item || index + 1}`}
                    onClick={() =>
                      setRules(rules.filter((_, i) => i !== index))
                    }
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              </details>
            ))}
          </>
        ) : (
          <p className="text-sm text-muted-foreground py-4">还没有管理规则。</p>
        )}
      </fieldset>
      {(dirty || busy) && (
        <div className="organization-sticky-actions">
          <span className="text-xs text-muted-foreground mr-auto">
            有未保存更改
          </span>
          <Button
            type="button"
            variant="outline"
            disabled={busy}
            onClick={() => {
              setRoles(baseline.roles);
              setRules(baseline.rules);
              setMessage("");
            }}
          >
            撤销修改
          </Button>
          <Button type="submit" disabled={busy}>
            {busy ? "保存中…" : "保存设置"}
          </Button>
        </div>
      )}
      {message && (
        <p
          role={failed ? "alert" : "status"}
          className={
            failed ? "text-sm text-red-700" : "text-xs text-muted-foreground"
          }
        >
          {message}
        </p>
      )}
    </form>
  );
}
