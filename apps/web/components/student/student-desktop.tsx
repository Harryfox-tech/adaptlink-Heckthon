"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type DragEvent, type MouseEvent, type ReactNode } from "react";
import { ArrowRight, Check, FolderClosed, Pin, Plus, Search, X } from "lucide-react";
import { getJobRecommendations, getOpenJobForApplication } from "@/lib/api/client";
import { useStudentSession } from "./student-session-provider";
import { studentAppGroups, studentApps, studentMaterialLinks, studentRecentAppKey } from "./desktop-apps";
import { StudentAppIcon, type StudentAppArt } from "./student-app-icon";
import { StudentDesktopWidgets } from "./student-desktop-widgets";
import styles from "./student-desktop.module.css";

const MATERIAL_TYPE = "application/x-adaptlink-material-folder";
const APP_TYPE = "application/x-adaptlink-app";
const DOCK_DISTANCE_LIMIT = 140;

export type DesktopApp = { href: string; title: string; art: StudentAppArt; keywords?: string };
export type DesktopGroup = { title: string; apps: readonly DesktopApp[] };
type DesktopProps = {
  role: "student" | "school" | "enterprise";
  accountId: string;
  groups: readonly DesktopGroup[];
  apps: readonly DesktopApp[];
  recentKey: string;
  widgets: (recent?: DesktopApp) => ReactNode;
};

const captions = {
  student: ["学生", "面试、能力、投递"],
  enterprise: ["企业", "职位、投递、统计"],
  school: ["高校", "课程、实践、成果"],
};

function readShortcuts(value: string | null, apps: readonly DesktopApp[]): string[] {
  try {
    const stored: unknown = JSON.parse(value ?? "[]");
    if (Array.isArray(stored)) {
      return [...new Set(stored.filter((href): href is string =>
        typeof href === "string" && apps.some((app) => app.href === href),
      ))];
    }
  } catch {
    // A damaged preference only resets the local shortcuts.
  }
  return [];
}

function dockScaleForDistance(distance: number): number {
  const ratio = Math.min(1, Math.abs(distance) / DOCK_DISTANCE_LIMIT);
  return 1 + 0.3 * Math.cos((ratio * Math.PI) / 2);
}

function DesktopDialog({ title, close, children }: { title: string; close: () => void; children: ReactNode }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const element = dialog.current;
    const trigger = document.activeElement as HTMLElement | null;
    element?.showModal();
    element?.querySelector<HTMLInputElement>("input[data-focus-on-open]")?.focus();
    return () => {
      element?.close();
      trigger?.focus({ preventScroll: true });
    };
  }, []);

  return (
    <dialog
      ref={dialog}
      className={styles.dialog}
      aria-label={title}
      onCancel={(event) => { event.preventDefault(); close(); }}
      onClick={(event) => { if (event.target === event.currentTarget) close(); }}
    >
      <div className={styles.dialogBody}>
        <div className={styles.dialogBar}>
          <h2>{title}</h2>
          <button className={styles.iconButton} type="button" aria-label="关闭窗口" onClick={close}><X size={16} /></button>
        </div>
        <div className={styles.dialogContent}>{children}</div>
      </div>
    </dialog>
  );
}

function AppSearch({ groups, role }: Pick<DesktopProps, "groups" | "role">) {
  const [label, examples] = captions[role];
  const [query, setQuery] = useState("");
  const matches = groups.flatMap((group) =>
    group.apps.filter((app) => (group.title + app.title + (app.keywords ?? "")).includes(query.trim())),
  );
  return (
    <>
      <label className={styles.searchField}>
        <Search size={18} aria-hidden="true" />
        <input type="search" data-focus-on-open aria-label={`搜索${label}应用`} placeholder={`搜索应用，例如${examples}`} value={query} onChange={(event) => setQuery(event.target.value)} />
      </label>
      <div className={styles.dialogList}>
        {matches.map((app) => (
          <Link key={app.href} href={app.href} prefetch={false}><StudentAppIcon art={app.art} /><span>{app.title}</span><ArrowRight size={15} aria-hidden="true" /></Link>
        ))}
        {!matches.length && <p role="status">没有找到应用。试试{examples}。</p>}
      </div>
    </>
  );
}

type Job = { jobId: string; title: string; company: string };

function ApplicationComposer({ studentId }: { studentId: string }) {
  const [result, setResult] = useState<Awaited<ReturnType<typeof getJobRecommendations>>>();
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<Job>();
  const [reuseResume, setReuseResume] = useState(true);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    let mounted = true;
    void getJobRecommendations(studentId).then((value) => { if (mounted) setResult(value); });
    return () => { mounted = false; };
  }, [studentId]);
  const matchText = query.trim().toLowerCase();
  const matches = result?.items.filter((job) => [job.title, job.company, job.jobId].some((field) => field.toLowerCase().includes(matchText))) ?? [];
  const destination = selected ? "/student/applications?" + new URLSearchParams({
    jobId: selected.jobId, from: "desktop", resume: reuseResume ? "latest" : "skip",
  }).toString() : undefined;

  async function checkJob() {
    setChecking(true);
    setError("");
    try {
      const job = await getOpenJobForApplication(studentId, query.trim());
      setSelected({ jobId: job.job_id, title: job.title, company: job.company });
    } catch {
      setError("未能核验这个岗位。请检查岗位 ID，或从在招岗位列表选择。");
    } finally {
      setChecking(false);
    }
  }

  return (
    <>
      <p className={styles.composeNote}><FolderClosed size={18} aria-hidden="true" /> 材料夹已带入。选一个岗位，再核对实际随投递提交的材料。</p>
      <label className={styles.jobLabel}>
        <span>投递给哪个岗位？</span>
        <input
          value={query}
          data-focus-on-open
          maxLength={120}
          disabled={checking}
          onChange={(event) => { setQuery(event.target.value); setSelected(undefined); setError(""); }}
          placeholder="搜索岗位、公司，或填写岗位 ID"
        />
      </label>
      {(!selected || matches.length > 0) && (
        <div className={styles.dialogList} aria-label="在招岗位">
          {!result && <p role="status">正在读取在招岗位…</p>}
          {result && matches.slice(0, 6).map((job) => (
            <button type="button" key={job.jobId} aria-pressed={selected?.jobId === job.jobId} onClick={() => { setSelected(job); setError(""); }}>
              <span><strong>{job.title}</strong><small>{job.company} · {job.jobId}</small></span>
            </button>
          ))}
          {result && !matches.length && <p role="status">{result.status === "unavailable" ? "在招岗位暂时无法读取。" : query.trim() ? "推荐列表里没有匹配项。" : "目前没有可选的在招岗位。"}</p>}
        </div>
      )}
      {query.trim() && !matches.length && !selected && (
        <button type="button" className={styles.secondary} onClick={() => void checkJob()} disabled={checking}>{checking ? "正在核验…" : "按岗位 ID 核验"}</button>
      )}
      {error && <p role="alert" className={styles.error}>{error}</p>}
      <label className={styles.resumeOption}>
        <input type="checkbox" checked={reuseResume} onChange={(event) => setReuseResume(event.target.checked)} />
        <span>带入最近保存的简历<small>训练报告可在投递页选择，名片按你的可见性设置提供。</small></span>
      </label>
      <div className={styles.dialogActions}>
        {selected && <p role="status"><strong>{selected.title}</strong><br />{selected.company}</p>}
        {destination ? (
          <Link className={styles.primary} href={destination} prefetch={false}>核对投递材料 <ArrowRight size={15} aria-hidden="true" /></Link>
        ) : (
          <button type="button" className={styles.primary} disabled>核对投递材料 <ArrowRight size={15} aria-hidden="true" /></button>
        )}
      </div>
    </>
  );
}

export function StudentDesktop() {
  const { studentId } = useStudentSession();
  return <WorkspaceDesktop role="student" accountId={studentId} apps={studentApps} groups={studentAppGroups}
    recentKey={studentRecentAppKey(studentId)}
    widgets={recent => <StudentDesktopWidgets studentId={studentId} recent={recent} />} />;
}

export function WorkspaceDesktop({ role, accountId, groups, apps, recentKey, widgets }: DesktopProps) {
  const router = useRouter();
  const shortcutKey = `adaptlink:${role}-desktop:shortcuts:${accountId}`;
  const [panel, setPanel] = useState<"search" | "materials" | "compose" | "shortcuts" | null>(null);
  const [recent, setRecent] = useState<DesktopApp>();
  const [pinned, setPinned] = useState<string[]>([]);
  const [notice, setNotice] = useState("");
  const [dragging, setDragging] = useState<"app" | "materials" | null>(null);
  const [overInbox, setOverInbox] = useState(false);
  const [overDock, setOverDock] = useState(false);
  const [dockMouseX, setDockMouseX] = useState<number | null>(null);
  const dockRefs = useRef<Record<string, HTMLAnchorElement | null>>({});

  useEffect(() => {
    if (role === "student" && window.location.hash === "#resume") {
      router.replace("/student/overview#resume");
      return;
    }
    try {
      const last = sessionStorage.getItem(recentKey);
      setRecent(apps.find((app) => app.href === last));
    } catch { /* The desktop remains available in private browsing. */ }
    function shortcuts(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPanel((current) => current ?? "search");
      }
    }
    window.addEventListener("keydown", shortcuts);
    return () => window.removeEventListener("keydown", shortcuts);
  }, [router, role, recentKey, apps]);

  useEffect(() => {
    try { setPinned(readShortcuts(localStorage.getItem(shortcutKey), apps)); }
    catch { /* Shortcuts still work in this tab if local storage is disabled. */ }
    function sync(event: StorageEvent) {
      if (event.key === shortcutKey) setPinned(readShortcuts(event.newValue, apps));
    }
    window.addEventListener("storage", sync);
    return () => window.removeEventListener("storage", sync);
  }, [shortcutKey, apps]);

  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => setNotice(""), 4200);
    return () => window.clearTimeout(timer);
  }, [notice]);

  function changeShortcut(app: DesktopApp, shouldPin: boolean) {
    const change = (current: string[]) => shouldPin
      ? current.includes(app.href) ? current : [...current, app.href]
      : current.filter((href) => href !== app.href);
    let next = change(pinned);
    try {
      next = change(readShortcuts(localStorage.getItem(shortcutKey), apps));
      localStorage.setItem(shortcutKey, JSON.stringify(next));
      setNotice(shouldPin ? `已固定 ${app.title}` : `已移除 ${app.title} 的快捷入口`);
    } catch {
      setNotice("浏览器暂时无法保存快捷入口，本次仍可使用。");
    }
    setPinned(next);
  }

  function clearDrag() {
    setDragging(null);
    setOverInbox(false);
    setOverDock(false);
  }

  function acceptDrop(event: DragEvent<HTMLElement>, type: "app" | "materials") {
    if (dragging !== type || !event.dataTransfer.types.includes(type === "app" ? APP_TYPE : MATERIAL_TYPE)) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "copy";
    if (type === "app") setOverDock(true);
    else setOverInbox(true);
  }

  function dropApp(event: DragEvent<HTMLElement>) {
    if (dragging !== "app") return;
    const app = apps.find((item) => item.href === event.dataTransfer.getData(APP_TYPE));
    if (!app) return;
    event.preventDefault();
    clearDrag();
    changeShortcut(app, true);
  }

  function dropMaterials(event: DragEvent<HTMLAnchorElement>) {
    if (dragging !== "materials" || event.dataTransfer.getData(MATERIAL_TYPE) !== "materials") return;
    event.preventDefault();
    clearDrag();
    setPanel("compose");
  }

  function leave(event: DragEvent<HTMLElement>, setHovered: (value: boolean) => void) {
    if (!(event.relatedTarget instanceof Node && event.currentTarget.contains(event.relatedTarget))) setHovered(false);
  }

  function handleDockMove(event: MouseEvent<HTMLElement>) {
    if (dragging || pinned.length === 0) return;
    setDockMouseX(event.clientX);
  }

  return (
    <div className={styles.desktop}>
      <div className={styles.desktopSidebar}>
        <div className={styles.desktopName}>
          <h1>{captions[role][0]}工作区</h1>
          <button className={styles.search} type="button" onClick={() => setPanel("search")} title="快捷键 Ctrl / ⌘ K">
            <Search size={14} aria-hidden="true" />
            <span>聚焦搜索</span>
            <kbd className={styles.searchKey}>⌘K</kbd>
          </button>
        </div>
        {widgets(recent)}
      </div>
      <nav className={styles.apps} aria-label="桌面应用">
        {groups.map((group) => (
          <section className={styles.appGroup} key={group.title} aria-label={group.title}>
            <h2>{group.title}</h2>
            <div className={styles.appItems}>
              {group.apps.map((app) => (
                <Link
                  className={styles.appItem}
                  key={app.href}
                  href={app.href}
                  prefetch={false}
                  draggable
                  data-hover={app.href === "/student/applications" && overInbox || undefined}
                  onDragStart={(event) => {
                    event.dataTransfer.clearData();
                    event.dataTransfer.setData(APP_TYPE, app.href);
                    event.dataTransfer.effectAllowed = "copy";
                    setNotice("");
                    setDragging("app");
                  }}
                  onDragEnd={clearDrag}
                  onDragEnter={app.href === "/student/applications" ? (event) => acceptDrop(event, "materials") : undefined}
                  onDragOver={app.href === "/student/applications" ? (event) => acceptDrop(event, "materials") : undefined}
                  onDragLeave={app.href === "/student/applications" ? (event) => leave(event, setOverInbox) : undefined}
                  onDrop={app.href === "/student/applications" ? dropMaterials : undefined}
                >
                  <StudentAppIcon art={app.art} />
                  <span>{app.href === "/student/applications" ? "投递箱" : app.title}</span>
                </Link>
              ))}
              {role === "student" && group.title === "找机会" && (
                <button
                  className={styles.appItem}
                  type="button"
                  draggable
                  onClick={() => setPanel("materials")}
                  onDragStart={(event) => {
                    event.dataTransfer.setData(MATERIAL_TYPE, "materials");
                    event.dataTransfer.effectAllowed = "copy";
                    setNotice("");
                    setDragging("materials");
                  }}
                  onDragEnd={clearDrag}
                >
                  <StudentAppIcon art="materials" />
                  <span>我的材料夹</span>
                </button>
              )}
            </div>
          </section>
        ))}
      </nav>
      <nav
        className={styles.dock}
        aria-label="自选快捷入口"
        data-drop-active={overDock || undefined}
        onMouseMove={handleDockMove}
        onMouseLeave={() => setDockMouseX(null)}
        onDragEnter={(event) => acceptDrop(event, "app")}
        onDragOver={(event) => acceptDrop(event, "app")}
        onDragLeave={(event) => leave(event, setOverDock)}
        onDrop={dropApp}
      >
        {pinned.length > 0 && (
          <div className={styles.pinnedItems}>
            {pinned.map((href) => {
              const app = apps.find((item) => item.href === href);
              if (!app) return null;
              let scale = 1;
              if (dockMouseX !== null) {
                const el = dockRefs.current[href];
                if (el) {
                  const rect = el.getBoundingClientRect();
                  scale = dockScaleForDistance(dockMouseX - (rect.left + rect.width / 2));
                }
              }
              return (
                <Link
                  href={app.href}
                  key={href}
                  ref={(node) => { dockRefs.current[href] = node; }}
                  className={styles.pinnedItem}
                  title={app.title}
                  prefetch={false}
                  style={{ ["--dock-scale" as string]: scale.toFixed(3) }}
                >
                  <span className={styles.dockTooltip} aria-hidden="true">{app.title}</span>
                  <StudentAppIcon art={app.art} />
                  {recent?.href === app.href && <span className={styles.dockActiveDot} aria-hidden="true" />}
                  <span className="sr-only">{app.title}</span>
                </Link>
              );
            })}
          </div>
        )}
        <button
          className={styles.addShortcut}
          type="button"
          onClick={() => setPanel("shortcuts")}
          aria-label={pinned.length ? "管理快捷入口" : "添加快捷入口"}
          title={pinned.length ? "管理快捷入口" : undefined}
        >
          <Plus size={17} aria-hidden="true" />{!pinned.length && "添加快捷入口"}
        </button>
      </nav>
      <div className={styles.dragHint} role="status">
        {dragging === "materials" ? (overInbox ? "松手后选择岗位" : "把材料夹拖到投递箱") : dragging === "app" ? "放到下方即可固定为快捷入口" : notice}
      </div>
      {panel === "shortcuts" && (
        <DesktopDialog title="快捷入口" close={() => setPanel(null)}>
          <p className={styles.shortcutNote}>点选要固定的应用，再点一次可移除。快捷入口保存在此浏览器。</p>
          <div className={styles.dialogList}>{apps.map((app) => {
            const selected = pinned.includes(app.href);
            return (
              <button key={app.href} type="button" aria-pressed={selected} onClick={() => changeShortcut(app, !selected)}>
                <StudentAppIcon art={app.art} />
                <span>{app.title}</span>
                {selected ? <Check className={styles.pinStatus} size={16} aria-hidden="true" /> : <Pin className={styles.pinStatus} size={16} aria-hidden="true" />}
              </button>
            );
          })}</div>
        </DesktopDialog>
      )}
      {panel === "search" && <DesktopDialog title="聚焦搜索" close={() => setPanel(null)}><AppSearch groups={groups} role={role} /></DesktopDialog>}
      {panel === "materials" && (
        <DesktopDialog title="我的材料夹" close={() => setPanel(null)}>
          <div className={styles.dialogList}>{studentMaterialLinks.map((item) => (
            <Link key={item.href} href={item.href} prefetch={false}><StudentAppIcon art={item.art} /><span>{item.title}</span><ArrowRight size={15} aria-hidden="true" /></Link>
          ))}</div>
          <div className={styles.dialogActions}><button className={styles.primary} type="button" onClick={() => setPanel("compose")}>带材料去投递 <ArrowRight size={15} aria-hidden="true" /></button></div>
        </DesktopDialog>
      )}
      {panel === "compose" && <DesktopDialog title="新建投递" close={() => setPanel(null)}><ApplicationComposer studentId={accountId} /></DesktopDialog>}
    </div>
  );
}
