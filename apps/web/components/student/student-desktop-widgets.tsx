"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ChevronRight, Pause, Play, RotateCcw } from "lucide-react";
import { getStudentDashboard } from "@/lib/api/client";
import type { StudentDashboardData } from "@/lib/types";
import type { DesktopApp } from "./student-desktop";
import { JobTarget } from "./job-target";
import { GrowthNotes } from "./growth-notes";
import { StudentAppIcon } from "./student-app-icon";
import styles from "./student-desktop.module.css";

const weekdayNames = ["一", "二", "三", "四", "五", "六", "日"];
const focusLength = 25 * 60 * 1000;
const fullTimer = { deadline: null, remaining: focusLength };
const weekdayFormat = new Intl.DateTimeFormat("zh-CN", { weekday: "long" });
const monthFormat = new Intl.DateTimeFormat("zh-CN", { month: "long" });
const RING_RADIUS = 20;
const RING_CIRCUMFERENCE = 2 * Math.PI * RING_RADIUS;

type FocusTimer = { deadline: number | null; remaining: number };

export function CalendarWidget() {
  const [today, setToday] = useState<Date>();

  useEffect(() => {
    const updateDate = () => setToday(new Date());
    updateDate();
    const interval = window.setInterval(updateDate, 30_000);
    return () => window.clearInterval(interval);
  }, []);

  const week = today ? weekdayNames.map((name, index) => {
    const day = new Date(today);
    day.setDate(today.getDate() - (today.getDay() + 6) % 7 + index);
    return { name, date: day.getDate(), current: day.getDate() === today.getDate() };
  }) : [];

  return (
    <section className={`${styles.widget} ${styles.calendarWidget}`} aria-label="本周日历">
      <div className={styles.widgetHeader}>
        <h2 className={styles.calendarWeekday}>{today ? weekdayFormat.format(today) : "日历"}</h2>
        {today && <span className={styles.calendarMonth}>{monthFormat.format(today)}</span>}
      </div>
      <div className={styles.calendarDate}>
        {today && (
          <time dateTime={`${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`}>
            <strong>{today.getDate()}</strong>
          </time>
        )}
      </div>
      <ol className={styles.week}>
        {week.map((day) => (
          <li key={day.name} aria-current={day.current ? "date" : undefined}>
            <span>{day.name}</span><strong>{day.date}</strong>
          </li>
        ))}
      </ol>
    </section>
  );
}

export function FocusWidget({ accountId, role }: { accountId: string; role: string }) {
  const storageKey = `adaptlink:${role}-desktop:focus:${accountId}`;
  const [timer, setTimer] = useState<FocusTimer>(fullTimer);
  const [now, setNow] = useState(0);

  useEffect(() => {
    setNow(Date.now());
    setTimer(fullTimer);
    try {
      const value = JSON.parse(sessionStorage.getItem(storageKey) ?? "null") as Partial<FocusTimer> | null;
      if (value && typeof value.remaining === "number" &&
        value.remaining >= 0 && value.remaining <= focusLength &&
        (value.deadline === null || typeof value.deadline === "number" && Number.isFinite(value.deadline))) {
        setTimer({ deadline: value.deadline, remaining: value.remaining });
      }
    } catch { /* The timer still works when browser storage is unavailable. */ }
  }, [storageKey]);

  useEffect(() => {
    if (timer.deadline === null) return;
    const deadline = timer.deadline;
    const tick = () => {
      const current = Date.now();
      setNow(current);
      if (current >= deadline) window.clearInterval(interval);
    };
    const interval = window.setInterval(tick, 250);
    tick();
    return () => window.clearInterval(interval);
  }, [timer.deadline]);

  const remaining = timer.deadline === null ? timer.remaining : Math.min(focusLength, Math.max(0, timer.deadline - now));
  const running = timer.deadline !== null && remaining > 0;
  const ratio = remaining / focusLength;
  const seconds = Math.ceil(remaining / 1000);
  const displayTime = `${Math.floor(seconds / 60).toString().padStart(2, "0")}:${(seconds % 60).toString().padStart(2, "0")}`;

  function update(next: FocusTimer) {
    setTimer(next);
    try { sessionStorage.setItem(storageKey, JSON.stringify(next)); }
    catch { /* Only persistence depends on browser storage. */ }
  }

  function toggle() {
    const current = Date.now();
    setNow(current);
    if (running && timer.deadline !== null) {
      update({ deadline: null, remaining: Math.max(0, timer.deadline - current) });
    } else {
      const duration = remaining || focusLength;
      update({ deadline: current + duration, remaining: duration });
    }
  }

  return (
    <section className={`${styles.widget} ${styles.focusWidget}`} aria-label="专注计时">
      <div className={styles.widgetHeader}>
        <h2 className={styles.focusLabel}>专注计时</h2>
        <svg className={styles.focusRing} viewBox="0 0 48 48" aria-hidden="true">
          <circle cx="24" cy="24" r={RING_RADIUS} className={styles.focusRingTrack} />
          <circle
            cx="24"
            cy="24"
            r={RING_RADIUS}
            className={styles.focusRingFill}
            strokeDasharray={RING_CIRCUMFERENCE}
            strokeDashoffset={RING_CIRCUMFERENCE * (1 - ratio)}
          />
        </svg>
      </div>
      <div className={styles.focusReadout}>
        <div className={styles.focusTime} role="timer" aria-label="专注剩余时间">{displayTime}</div>
      </div>
      <div className={styles.focusControls}>
        <button type="button" className={styles.focusToggle} data-running={running || undefined} onClick={toggle}>
          {running ? <Pause size={12} fill="currentColor" aria-hidden="true" /> : <Play size={12} fill="currentColor" aria-hidden="true" />}
          {running ? "暂停" : remaining === 0 ? "再来一次" : remaining < focusLength ? "继续" : "开始"}
        </button>
        {remaining < focusLength || running ? (
          <button type="button" className={styles.focusReset} onClick={() => update(fullTimer)} aria-label="重置专注计时" title="重置">
            <RotateCcw size={13} aria-hidden="true" />
          </button>
        ) : null}
      </div>
      {remaining === 0 && <span className="sr-only" role="status">本次专注时间结束</span>}
    </section>
  );
}

function ProgressWidget({ studentId }: { studentId: string }) {
  const [dashboard, setDashboard] = useState<StudentDashboardData>();

  useEffect(() => {
    let current = true;
    void getStudentDashboard(studentId).then((data) => {
      if (current) setDashboard(data);
    });
    return () => { current = false; };
  }, [studentId]);

  const entries = [
    { title: "模拟训练次数", label: "模拟次数", href: "/student/simulators/history", tone: "blue" },
    { title: "剧情与面试均分", label: "模拟均分", href: "/student/profile", tone: "green" },
    { title: "投递次数", label: "岗位投递", href: "/student/applications", tone: "amber" },
  ] as const;
  const unavailable = dashboard?.metrics.every((metric) => metric.value === "—");

  return (
    <section className={`${styles.widget} ${styles.progressWidget}`} aria-label="学习概览">
      <div className={styles.progressHeading}>
        <h2 className={styles.widgetTitle}>学习概览</h2>
        <Link href="/student/overview" className={styles.progressLink} prefetch={false} aria-label="打开成长总览" title="打开成长总览">
          <ChevronRight size={15} aria-hidden="true" />
        </Link>
      </div>
      <dl className={styles.progressMetrics} aria-busy={!dashboard}>
        {entries.map(({ title, label, href, tone }) => {
          const metric = dashboard?.metrics.find((item) => item.title === title);
          return (
            <div key={title} title={metric?.hint} data-tone={tone}>
              <dt>
                <span className={styles.metricDot} aria-hidden="true" />
                <Link href={href} prefetch={false}>{label}</Link>
              </dt>
              <dd>{metric?.value ?? "—"}</dd>
            </div>
          );
        })}
      </dl>
      {unavailable && <p className={styles.widgetCaption} role="status">暂无已同步数据，开始训练后自动记录</p>}
    </section>
  );
}

export function StudentDesktopWidgets({ studentId, recent }: { studentId: string; recent?: DesktopApp }) {
  return (
    <aside className={styles.widgets} aria-label="学习小组件">
      <CalendarWidget />
      <FocusWidget role="student" accountId={studentId} />
      <ResumeWidget app={recent ?? {href:"/student/simulators/lab",art:"lab",title:"能力训练室"}} label={recent ? "继续上次" : "推荐练习"} />
      <JobTarget key={studentId} owner={studentId} />
      <ProgressWidget studentId={studentId} />
      <GrowthNotes key={studentId} owner={studentId} compact className={`${styles.widget} ${styles.progressWidget} ${styles.reminders}`} />
    </aside>
  );
}

export function ResumeWidget({app, label}: {app: DesktopApp; label: string}) {
  return (
      <Link className={`${styles.widget} ${styles.resumeWidget}`} href={app.href} prefetch={false}>
        <StudentAppIcon art={app.art} />
        <span className={styles.resumeMeta}>
          <span className={styles.widgetCaption}>{label}</span>
          <strong>{app.title}</strong>
        </span>
        <span className={styles.resumeChevron} aria-hidden="true">
          <ChevronRight size={15} />
        </span>
      </Link>
  );
}
