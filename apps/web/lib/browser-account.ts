import type { AuthUser } from "@/lib/auth-client";

let lookup: Promise<AuthUser | null> | undefined;

export function readBrowserAccount(): Promise<AuthUser | null> {
  lookup ??= fetch("/api/auth/me", { cache: "no-store" })
    .then(async (response) => {
      if (!response.ok) throw new Error("获取用户失败");
      return ((await response.json()) as { user: AuthUser | null }).user;
    })
    .finally(() => { lookup = undefined; });
  return lookup;
}
