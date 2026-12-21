"use client";

import Link from "next/link";
import Image from "next/image";
import * as React from "react";
import { ChevronDown, LogOut, UserRound } from "lucide-react";
import { platformNavMap, platformRoleName } from "@/lib/platform-nav";
import { PlatformRole } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { readBrowserAccount } from "@/lib/browser-account";

type Account = { role: PlatformRole; email: string; display_name: string };

export function AppHeader({
  role,
  title,
  pathname,
  tone = "dark",
  initialAccount,
  showNavigation = true,
  desktopChrome = false,
}: {
  role: PlatformRole;
  title: string;
  pathname: string;
  tone?: "light" | "dark";
  initialAccount?: Account;
  showNavigation?: boolean;
  desktopChrome?: boolean;
}) {
  const [me, setMe] = React.useState<Account | null | undefined>(initialAccount);
  const [editing, setEditing] = React.useState(false);
  const [draftName, setDraftName] = React.useState(initialAccount?.display_name ?? "");
  const [saving, setSaving] = React.useState(false);
  const [saveError, setSaveError] = React.useState<string | null>(null);
  const [loggingOut, setLoggingOut] = React.useState(false);

  React.useEffect(() => {
    if (initialAccount) return;
    let cancelled = false;
    readBrowserAccount()
      .then((user) => {
        if (!cancelled) {
          setMe(user);
          setDraftName(user?.display_name ?? "");
        }
      })
      .catch(() => {
        if (!cancelled) setMe(null);
      });
    return () => {
      cancelled = true;
    };
  }, [initialAccount]);

  async function saveProfile(event: React.FormEvent) {
    event.preventDefault();
    setSaveError(null);
    setSaving(true);
    try {
      const res = await fetch("/api/auth/profile", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ displayName: draftName.trim() }),
      });
      const data = (await res.json()) as { user?: Account; error?: string };
      if (!res.ok || !data.user)
        throw new Error(data.error ?? "名称未保存，请重试");
      setMe(data.user);
      setEditing(false);
    } catch (error) {
      setSaveError(
        error instanceof Error ? error.message : "名称未保存，请重试",
      );
    } finally {
      setSaving(false);
    }
  }

  async function logout() {
    if (loggingOut) return;
    setLoggingOut(true);
    try {
      await fetch("/api/auth/logout", { method: "POST" });
    } finally {
      window.location.assign(`/login?role=${role}`);
    }
  }

  return (
    <header
      data-tone={tone}
      data-desktop-chrome={desktopChrome || undefined}
      className={`workspace-header fixed inset-x-0 top-0 z-30 border-b border-white/10 bg-[#0c1724]/95 backdrop-blur-md ${tone === "light" ? "organization-app-header" : ""}`}
    >
      <div className="mx-auto flex h-16 max-w-[1480px] items-center justify-between gap-4 px-4 sm:px-6 xl:px-8">
        <div className="flex min-w-0 items-center gap-4">
          <Link
            href="/"
            className="flex shrink-0 items-center gap-2.5 rounded-md text-white focus-visible:outline-offset-4"
            aria-label="AdaptLink 首页"
          >
            {desktopChrome ? (
              <Image src="/adaptlink-home-assets/brand.svg" width={24} height={24} alt="" className="desktop-brand-image" />
            ) : (
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-cyan-300 font-display text-lg font-bold text-slate-950">A</span>
            )}
            <span className="font-display text-base font-semibold tracking-tight">
              AdaptLink
            </span>
          </Link>
          {!desktopChrome && (<>
          <span
            className="hidden h-5 w-px bg-white/15 sm:block"
            aria-hidden="true"
          />
          <div className="min-w-0 truncate text-sm text-white/60">
            <span className="hidden sm:inline">
              {platformRoleName[role]}{" "}
              <span className="mx-2 text-white/25">/</span>{" "}
            </span>
            <span className="font-medium text-white/90">{title}</span>
          </div>
          </>)}
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <Link
            href="/login"
            className="hidden rounded-lg px-3 py-2 text-sm text-white/65 hover:bg-white/5 hover:text-white sm:inline-flex"
          >
            切换身份
          </Link>
          {me === undefined ? (
            <span className="text-xs text-white/50">加载账号中…</span>
          ) : me ? (
            <details className="account-menu relative">
              <summary className="flex cursor-pointer list-none items-center gap-2 rounded-lg border border-white/15 px-2.5 py-1.5 text-sm text-white/85 hover:border-white/30 hover:bg-white/5 [&::-webkit-details-marker]:hidden">
                <UserRound
                  className="h-4 w-4 text-cyan-200"
                  aria-hidden="true"
                />
                <span className="account-name max-w-[100px] truncate sm:max-w-[160px]">
                  {me.display_name}
                </span>
                <span
                  className="organization-account-avatar hidden"
                  aria-hidden="true"
                >
                  {me.display_name.slice(0, 1)}
                </span>
                <ChevronDown
                  className="h-3.5 w-3.5 text-white/50"
                  aria-hidden="true"
                />
              </summary>
              <div className="absolute right-0 top-[calc(100%+8px)] z-40 w-[min(290px,calc(100vw-24px))] rounded-xl border border-white/15 bg-[#152438] p-4 shadow-[0_16px_42px_rgba(0,0,0,0.35)]">
                <p className="truncate text-sm font-semibold text-white">
                  {me.display_name}
                </p>
                <p className="mt-0.5 truncate text-xs text-white/60">
                  {me.email}
                </p>
                <div className="my-3 h-px bg-white/10" />
                {editing ? (
                  <form onSubmit={saveProfile} className="space-y-2">
                    <label
                      htmlFor="account-name"
                      className="text-xs font-medium text-white/75"
                    >
                      显示名称
                    </label>
                    <Input
                      id="account-name"
                      value={draftName}
                      onChange={(event) => setDraftName(event.target.value)}
                      maxLength={60}
                    />
                    {saveError ? (
                      <p role="alert" className="text-xs text-rose-200">
                        {saveError}
                      </p>
                    ) : null}
                    <div className="flex gap-2 pt-1">
                      <Button
                        type="submit"
                        size="sm"
                        disabled={saving || !draftName.trim()}
                      >
                        {saving ? "保存中…" : "保存名称"}
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="ghost"
                        onClick={() => {
                          setEditing(false);
                          setDraftName(me.display_name);
                          setSaveError(null);
                        }}
                      >
                        取消
                      </Button>
                    </div>
                  </form>
                ) : (
                  <button
                    type="button"
                    onClick={() => setEditing(true)}
                    className="block w-full rounded-lg px-2 py-2 text-left text-sm text-white/75 hover:bg-white/5 hover:text-white"
                  >
                    编辑显示名称
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => void logout()}
                  disabled={loggingOut}
                  className="mt-1 flex w-full items-center gap-2 rounded-lg px-2 py-2 text-left text-sm text-white/75 hover:bg-white/5 hover:text-white disabled:opacity-50"
                >
                  <LogOut className="h-4 w-4" aria-hidden="true" />
                  {loggingOut ? "退出中…" : "退出登录"}
                </button>
              </div>
            </details>
          ) : (
            <Link
              href={`/login?role=${role}`}
              className="text-sm font-medium text-cyan-200"
            >
              登录
            </Link>
          )}
          {desktopChrome && <DesktopClock />}
        </div>
      </div>
      {showNavigation && tone !== "light" && (
        <nav
          aria-label={`${platformRoleName[role]}导航`}
          className="mobile-nav-scroll flex h-14 items-center gap-1.5 overflow-x-auto border-t border-white/10 px-4 lg:hidden sm:px-6"
        >
          {platformNavMap[role].map((item) => {
            const active =
              pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "shrink-0 rounded-lg px-3 py-2 text-sm font-medium",
                  active
                    ? "bg-cyan-300 text-slate-950"
                    : "text-white/65 hover:bg-white/5 hover:text-white",
                )}
              >
                {item.shortLabel ?? item.label}
              </Link>
            );
          })}
        </nav>
      )}
    </header>
  );
}

function DesktopClock() {
  const [clock, setClock] = React.useState<Date>();
  React.useEffect(() => {
    const tick = () => setClock(new Date());
    tick();
    const timer = window.setInterval(tick, 15_000);
    return () => window.clearInterval(timer);
  }, []);
  return <time className="desktop-clock" dateTime={clock?.toISOString()}>
    {clock?.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" })}
    {" "}
    {clock?.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit" })}
  </time>;
}
