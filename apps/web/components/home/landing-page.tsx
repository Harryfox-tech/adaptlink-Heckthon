"use client";
import { useRef, useState, useEffect, type ReactNode } from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import {
  motion,
  useScroll,
  useTransform,
  useReducedMotion,
  type MotionValue,
} from "framer-motion";
import {
  ArrowUpRight,
  ArrowDown,
  ArrowRight,
  RotateCcw,
  Pause,
  Play,
  Check,
  Plus,
  Minus,
  Sparkles,
  Link2,
  ScanLine,
  FileText,
  BriefcaseBusiness,
  GraduationCap,
  Building2,
} from "lucide-react";
import Magnet from "@/components/react-bits/Magnet/Magnet";
import { audiences } from "./home-data";
import type { ConnectionRole } from "./connection-model";
import "@fontsource/kanit/300.css";
import "@fontsource/kanit/400.css";
import "@fontsource/kanit/500.css";
import "@fontsource/kanit/600.css";
import "@fontsource/kanit/700.css";
import "@fontsource/kanit/800.css";
import "@fontsource/kanit/900.css";
import "./landing.css";
const Scene = dynamic(() => import("./connection-scene"), {
  ssr: false,
  loading: () => <div className="scene-loading">连接正在展开…</div>,
});
function FadeIn({
  children,
  delay = 0,
  className = "",
  off = false,
}: {
  children: ReactNode;
  delay?: number;
  className?: string;
  off?: boolean;
}) {
  return (
    <motion.div
      className={className}
      initial={false}
      whileInView={off ? {} : { y: [24, 0] }}
      viewport={{ once: true, amount: 0.1 }}
      transition={{ duration: 0.7, delay, ease: [0.25, 0.1, 0.25, 1] }}
    >
      {children}
    </motion.div>
  );
}
function Pill({
  href,
  children,
  off = false,
}: {
  href: string;
  children: ReactNode;
  off?: boolean;
}) {
  return (
    <Magnet disabled={off} padding={35} magnetStrength={7}>
      <Link className="al-pill" href={href}>
        {children}
        <ArrowUpRight size={20} />
      </Link>
    </Magnet>
  );
}
const gallery = [
  {
    name: "情境模拟",
    en: "SIMULATION",
    type: "simulation",
    label: "在真实行动前，练习一次。",
    icon: ScanLine,
  },
  {
    name: "能力证据",
    en: "YOUR POTENTIAL",
    type: "evidence",
    label: "让每一份成长，都有迹可循。",
    icon: Sparkles,
  },
  {
    name: "岗位投递",
    en: "NEXT OPPORTUNITY",
    type: "jobs",
    label: "把准备，连接到下一次机会。",
    icon: BriefcaseBusiness,
  },
  {
    name: "简历优化",
    en: "YOUR STORY",
    type: "resume",
    label: "做过的事，值得被说清楚。",
    icon: FileText,
  },
  {
    name: "链仔助手",
    en: "MEET LINKZI",
    type: "agent",
    label: "你说目标，链仔接着做。",
    icon: Link2,
  },
  {
    name: "校企连接",
    en: "BETTER TOGETHER",
    type: "connect",
    label: "培养与真实需求，在这里相遇。",
    icon: GraduationCap,
  },
];
function GalleryTile({ item }: { item: (typeof gallery)[number] }) {
  return (
    <div className={`gallery-tile gallery-${item.type}`}>
      <div className="tile-top">
        <span>{item.en}</span>
        <item.icon size={20} />
      </div>
      <div className="tile-art">
        {item.type === "simulation" ? (
          <>
            <div className="sound-wave">
              {Array.from({ length: 19 }, (_, i) => (
                <i
                  key={i}
                  style={{
                    height: Math.round(20 + Math.sin(i * 1.9) ** 2 * 80),
                  }}
                />
              ))}
            </div>
            <span className="art-label">你的判断，让故事继续。</span>
          </>
        ) : item.type === "evidence" ? (
          <svg viewBox="0 0 200 160">
            <g fill="none" stroke="currentColor" opacity=".22">
              {[1, 0.7, 0.4].map((s) => (
                <polygon
                  key={s}
                  points="100,8 175,55 150,142 50,142 25,55"
                  transform={`translate(${Math.round(100 * (1 - s))},${Math.round(80 * (1 - s))}) scale(${s})`}
                />
              ))}
            </g>
            <polygon
              points="100,20 165,58 131,129 59,119 53,60"
              fill="currentColor"
              fillOpacity=".2"
              stroke="currentColor"
              strokeWidth="2"
            />
          </svg>
        ) : item.type === "jobs" ? (
          <div className="mini-jobs">
            <span>
              <i />
              产品运营
              <ArrowUpRight size={16} />
            </span>
            <span>
              <i />
              产品设计
              <ArrowUpRight size={16} />
            </span>
            <span>
              <i />
              数据分析
              <ArrowUpRight size={16} />
            </span>
          </div>
        ) : item.type === "resume" ? (
          <div className="resume-paper">
            <b>
              你的经历，
              <br />
              你的独特之处。
            </b>
            <i />
            <i />
            <i />
            <span>EXPERIENCE → EVIDENCE</span>
          </div>
        ) : item.type === "agent" ? (
          <div className="mini-connection" aria-hidden="true">
            <Link2 />
          </div>
        ) : (
          <div className="connect-art">
            <span>学生</span>
            <i />
            <span>高校</span>
            <i />
            <span>企业</span>
          </div>
        )}
      </div>
      <div className="tile-bottom">
        <b>{item.name}</b>
        <span>{item.label}</span>
      </div>
    </div>
  );
}
function Gallery({ off }: { off: boolean }) {
  const ref = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start end", "end start"],
  });
  const right = useTransform(scrollYProgress, [0, 1], [-680, -80]),
    left = useTransform(scrollYProgress, [0, 1], [-80, -680]);
  return (
    <section ref={ref} className="al-gallery" aria-label="平台能力展示">
      <div className="gallery-caption">
        <span>从一个目标，打开更多可能。</span>
        <span>
          Explore the possibilities <ArrowDown size={14} />
        </span>
      </div>
      {[0, 1].map((row) => (
        <div className="gallery-mask" key={row}>
          <motion.div
            className="gallery-track"
            style={{ x: off ? -340 : row === 0 ? right : left }}
            aria-hidden="true"
          >
            {Array.from({ length: 3 }, (_, repeat) =>
              gallery
                .slice(row * 3, row * 3 + 3)
                .map((item) => (
                  <GalleryTile key={repeat + item.type} item={item} />
                )),
            )}
          </motion.div>
        </div>
      ))}
    </section>
  );
}
function Character({
  char,
  index,
  total,
  progress,
  off,
}: {
  char: string;
  index: number;
  total: number;
  progress: MotionValue<number>;
  off: boolean;
}) {
  const opacity = useTransform(
    progress,
    [index / total, Math.min((index + 5) / total, 1)],
    [0.2, 1],
  );
  return (
    <motion.span aria-hidden="true" style={{ opacity: off ? 1 : opacity }}>
      {char}
    </motion.span>
  );
}
function About({ off }: { off: boolean }) {
  const ref = useRef<HTMLParagraphElement>(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start .85", "end .3"],
  });
  const text =
    "潜力不该停留在简历里。AdaptLink 连接学生、企业与高校，让练习变成能力，让经历成为证据，让准备走向机会。还有链仔，陪你把一个目标，变成一步步真实的行动。";
  return (
    <section id="about" className="al-about">
      <div className="decor-link decor-one" aria-hidden="true" />
      <div className="decor-link decor-two" aria-hidden="true" />
      <span className="decor-orb orb-one" aria-hidden="true" />
      <span className="decor-orb orb-two" aria-hidden="true" />
      <FadeIn off={off}>
        <p className="section-kicker">A LITTLE ABOUT ADAPTLINK</p>
        <h2 className="metal-heading">连接，才有可能。</h2>
      </FadeIn>
      <p ref={ref} className="about-story" aria-label={text}>
        {Array.from(text).map((char, i) => (
          <Character
            key={i}
            char={char}
            index={i}
            total={text.length}
            progress={scrollYProgress}
            off={off}
          />
        ))}
      </p>
      <Pill href="#platform" off={off}>
        找到我的起点
      </Pill>
    </section>
  );
}
const services = [
  [
    "模拟与训练",
    "把第一次，留在练习里。",
    "进入贴近工作的情境，练习判断、表达和解决问题，再从反馈里找到改进方向。",
    "从学生端选择模拟器，独立完成作答。",
    "/login?role=student",
  ],
  [
    "简历与证据",
    "让你的能力，看得见。",
    "优化简历表达，补充项目经历与成果，让“我能做什么”有具体的依据。",
    "上传你自己的简历，整理真实经历与材料。",
    "/login?role=student",
  ],
  [
    "岗位与投递",
    "让准备，遇见机会。",
    "探索平台在招岗位，结合要求准备材料，跟进自己的申请。",
    "在学生端查看岗位，在企业端发布真实需求。",
    "/login?role=student",
  ],
  [
    "链仔 Agent",
    "目标说出来，行动接下去。",
    "理解意图、拆解步骤、推进平台操作；遇到需要你上传或作答时，停下来等你。",
    "先试试下方交互演示，再登录开始真实任务。",
    "#platform",
  ],
  [
    "高校与实践",
    "把培养，连到真实世界。",
    "发布实践项目，组织成长资源，让学生、学校和企业的需求相互连接。",
    "从高校端发布项目、查看授权范围内的成长信息。",
    "/login?role=school",
  ],
];
function Services({ off }: { off: boolean }) {
  const [open, setOpen] = useState<number | null>(0);
  return (
    <section id="capabilities" className="al-services">
      <div className="services-heading">
        <h2>
          为下一步，
          <br />
          多做一步。
        </h2>
        <p>
          从能力准备到机会连接。
          <br />
          每一个功能，都服务于你的下一步。
        </p>
      </div>
      <div className="service-list">
        {services.map(([name, title, desc, extra, href], i) => (
          <FadeIn off={off} key={name} delay={i * 0.04}>
            <article className="service-row">
              <button
                aria-expanded={open === i}
                aria-controls={`service-${i}`}
                onClick={() => setOpen(open === i ? null : i)}
              >
                <span className="service-number">0{i + 1}</span>
                <div>
                  <span className="service-name">{name}</span>
                  <h3>{title}</h3>
                  <p>{desc}</p>
                </div>
                <span className="service-toggle">
                  {open === i ? <Minus /> : <Plus />}
                </span>
              </button>
              <div
                id={`service-${i}`}
                hidden={open !== i}
                className="service-extra"
              >
                <p>{extra}</p>
                <Link href={href}>
                  去体验 <ArrowUpRight size={17} />
                </Link>
              </div>
            </article>
          </FadeIn>
        ))}
      </div>
    </section>
  );
}
function ProjectCard({
  index,
  progress,
  off,
}: {
  index: number;
  progress: MotionValue<number>;
  off: boolean;
}) {
  const role = audiences[index];
  const [step, setStep] = useState(0);
  const cardRef = useRef<HTMLElement>(null);
  const [fitsViewport, setFitsViewport] = useState(false);
  useEffect(() => {
    const card = cardRef.current;
    if (!card) return;
    const measure = () =>
      setFitsViewport(
        window.innerWidth > 760 &&
          card.offsetHeight + 100 + index * 22 < window.innerHeight,
      );
    const observer = new ResizeObserver(measure);
    observer.observe(card);
    window.addEventListener("resize", measure);
    measure();
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", measure);
    };
  }, [index]);
  const scale = useTransform(
    progress,
    [index * 0.24, 1],
    [1, 1 - (2 - index) * 0.035],
  );
  return (
    <div className="project-slot">
      <motion.article
        ref={cardRef}
        id={`role-${role.role}`}
        className={`project-card project-${role.role}`}
        style={{
          scale: off || !fitsViewport ? 1 : scale,
          position: off || !fitsViewport ? "relative" : "sticky",
          top: off || !fitsViewport ? 0 : 78 + index * 22,
        }}
      >
        <div className="project-heading">
          <span className="project-number">0{index + 1}</span>
          <div>
            <span>
              {role.english} / {role.label}端
            </span>
            <h3>
              {index === 0
                ? "从潜力，到下一站。"
                : index === 1
                  ? "让能力，与需求相遇。"
                  : "让成长，与机会同行。"}
            </h3>
          </div>
          <Link className="ghost-pill" href={`/login?role=${role.role}`}>
            进入{role.label}端 <ArrowUpRight size={18} />
          </Link>
        </div>
        <div className="project-grid">
          <div className="project-left">
            <div className="role-poster">
              <role.icon size={34} />
              <p>{role.headline}</p>
              <span>{role.description}</span>
              <div className="role-tags">
                {role.tags.map((t) => (
                  <b key={t}>{t}</b>
                ))}
              </div>
            </div>
            <div className="role-path">
              <span>你的下一步</span>
              {role.cards.map((card, i) => (
                <p key={card}>
                  <i>{i + 1}</i>
                  {card}
                  <ArrowUpRight size={14} />
                </p>
              ))}
            </div>
          </div>
          <div className="project-demo" aria-label={role.label + "任务演示"}>
            <div className="demo-top">
              <span>
                <Link2 size={17} />
                链仔的行动现场
              </span>
              <b>交互演示</b>
            </div>
            <div className="demo-question">{role.goal}</div>
            <div className="demo-steps">
              {role.steps.map((s, i) => (
                <button
                  key={s.title}
                  onClick={() => setStep(i)}
                  aria-label={`第${i + 1}步：${s.title}`}
                  aria-current={step === i ? "step" : undefined}
                  data-done={i < step}
                >
                  <span>{i < step ? <Check size={14} /> : i + 1}</span>
                  <b>{s.title}</b>
                </button>
              ))}
            </div>
            <div className="demo-body" aria-live="polite">
              <span className="demo-state">
                {step === 2
                  ? "需要你亲自参与"
                  : step === 3
                    ? "连接真实工作台"
                    : "一步步靠近目标"}
                <span>0{step + 1} / 04</span>
              </span>
              <h4>{role.steps[step].title}</h4>
              <p>{role.steps[step].text}</p>
              <div className="demo-detail">
                <Sparkles size={15} />
                {role.steps[step].detail}
              </div>
            </div>
            <div className="demo-actions">
              <button
                aria-label="重新开始演示"
                disabled={step === 0}
                onClick={() => setStep(0)}
              >
                <RotateCcw size={17} />
              </button>
              {step < 3 ? (
                <button onClick={() => setStep(step + 1)}>
                  {role.steps[step].action}
                  <ArrowRight size={17} />
                </button>
              ) : (
                <Link href={`/login?role=${role.role}`}>
                  {role.steps[step].action}
                  <ArrowUpRight size={17} />
                </Link>
              )}
            </div>
            <small>流程示意，不会上传文件、创建记录或提交申请。</small>
          </div>
        </div>
      </motion.article>
    </div>
  );
}
function Projects({ off }: { off: boolean }) {
  const ref = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start start", "end end"],
  });
  return (
    <section ref={ref} id="platform" className="al-projects">
      <div className="projects-title">
        <p className="section-kicker">THREE PERSPECTIVES. ONE CONNECTION.</p>
        <h2 className="metal-heading">你的主场。</h2>
        <p>选一个身份，亲手推进一次任务。</p>
        <nav aria-label="选择平台身份">
          {audiences.map((r, i) => (
            <a key={r.role} href={`#entry-${r.role}`}>
              <r.icon size={17} />
              {r.label}
              <ArrowDown size={14} />
            </a>
          ))}
        </nav>
      </div>
      <div className="project-stack">
        {audiences.map((r, i) => (
          <div className="project-anchor" key={r.role}>
            <span
              id={`entry-${r.role}`}
              className="project-scroll-anchor"
              aria-hidden="true"
            />
            <ProjectCard index={i} progress={scrollYProgress} off={off} />
          </div>
        ))}
      </div>
    </section>
  );
}
export default function LandingPage() {
  const systemReduced = useReducedMotion();
  const [mounted, setMounted] = useState(false);
  const [pause, setPause] = useState(false),
    [coarse, setCoarse] = useState(true),
    [turn, setTurn] = useState(-12),
    [expanded, setExpanded] = useState(false),
    [focus, setFocus] = useState<ConnectionRole | null>(null),
    [sceneAvailable, setSceneAvailable] = useState(false),
    [color, setColor] = useState("#8daeff");
  const off = !mounted || Boolean(systemReduced) || pause;
  useEffect(() => {
    setMounted(true);
    const mq = matchMedia("(pointer: coarse)");
    const sync = () => setCoarse(mq.matches);
    sync();
    mq.addEventListener("change", sync);
    return () => mq.removeEventListener("change", sync);
  }, []);
  const roles = {
    student: { label: "学生", detail: "把练习、证据与下一次机会连起来。" },
    enterprise: { label: "企业", detail: "让岗位需求，与可展示的能力相遇。" },
    school: { label: "高校", detail: "把课程、实践与真实需求连起来。" },
  };
  return (
    <div className="al-home" data-motion={off ? "off" : "on"}>
      <a className="al-skip" href="#about">
        跳到平台介绍
      </a>
      <main>
        <section className="al-hero relative flex flex-col">
          <nav className="al-nav" aria-label="主导航">
            <a href="#about">关于平台</a>
            <a href="#capabilities">平台能力</a>
            <a href="#platform">三端体验</a>
            <Link href="/login">
              登录平台 <ArrowUpRight size={16} />
            </Link>
          </nav>
          <div className="hero-wordmark">
            <motion.h1
              initial={false}
              animate={off ? {} : { y: [35, 0] }}
              transition={{ duration: 0.9 }}
              className="metal-heading"
            >
              ADAPTLINK
            </motion.h1>
          </div>
          <div className="hero-subtitle">
            <span>连接潜力，连接未来。</span>
            <span>YOUR NEXT CHAPTER, CONNECTED.</span>
          </div>
          <div className="hero-scene">
            <Scene paused={off} color={color} turn={turn} expanded={expanded}
              focus={focus} onSelect={setFocus} onAvailability={setSceneAvailable} />
          </div>
          <div className="hero-aside">
            <Link2 className="little-cross" size={36} aria-hidden="true" />
            <p>
              一个目标。
              <br />
              无限种可能。
            </p>
            <span>
              Three perspectives.
              <br />
              One connection.
            </span>
          </div>
          <div className="hero-tools">
            <div className="color-controls" role="group" aria-label="雕塑灯光颜色">
              {[
                ["#8daeff", "银蓝"],
                ["#a697ff", "紫色"],
                ["#ffbd7a", "暖橙"],
              ].map(([c, label]) => (
                <button
                  key={c}
                  aria-label={`切换${label}灯光`}
                  aria-pressed={color === c}
                  disabled={!sceneAvailable}
                  style={{ background: c }}
                  onClick={() => setColor(c)}
                />
              ))}
            </div>
            <button
              className="connection-button"
              disabled={!sceneAvailable}
              aria-pressed={expanded}
              onClick={() => setExpanded(!expanded)}
            >
              <Link2 size={17} />
              {expanded ? "连接起来" : "展开连接"}
            </button>
            <label className="turn-control">
              探索角度
              <input
                aria-label="旋转连接雕塑"
                disabled={!sceneAvailable}
                type="range"
                min="-180"
                max="180"
                value={turn}
                onChange={(e) => setTurn(Number(e.target.value))}
              />
            </label>
          </div>
          <div className="hero-bottom">
            <div>
              <p>
                你的能力，值得被看见。
                <br />
                让下一步，与真实机会相遇。
              </p>
              <span>学生 / 企业 / 高校</span>
            </div>
            <div className="hero-greeting">
              <div className="hero-role-controls" role="group" aria-label="探索三端连接">
                {(Object.keys(roles) as ConnectionRole[]).map(role => <button key={role}
                  aria-label={`探索${roles[role].label}端连接`} aria-pressed={focus === role}
                  onClick={() => setFocus(focus === role ? null : role)}>{roles[role].label}</button>)}
              </div>
              <p aria-live="polite">{focus ? roles[focus].detail : "学生、企业与高校，连接每一种可能。"}</p>
              <span>
                {sceneAvailable ? "拖动旋转 · 点击雕塑探索连接" : "静态展示 · 选择身份继续体验"}
              </span>
            </div>
            <Pill href={focus ? `/login?role=${focus}` : "#platform"} off={off || coarse}>
              {focus ? `进入${roles[focus].label}端` : "探索三端平台"}
            </Pill>
          </div>
          <button
            className="motion-control"
            onClick={() => setPause(!pause)}
            aria-pressed={off}
            aria-label={off ? "开启动效（遵循系统减弱动态设置）" : "暂停动效"}
          >
            {off ? <Play size={13} /> : <Pause size={13} />}
            <span>{off ? "静态模式" : "动态模式"}</span>
          </button>
        </section>
        <Gallery off={off} />
        <About off={off || coarse} />
        <Services off={off} />
        <Projects off={off} />
        <section className="al-outro">
          <p>下一种可能，从你开始。</p>
          <h2 className="metal-heading">LET’S LINK.</h2>
          <Pill href="/login" off={off || coarse}>
            登录 AdaptLink <ArrowRight size={16} />
          </Pill>
          <footer>
            <a href="#about">AdaptLink</a>
            <span>连接能力，连接未来。</span>
            <span>© {new Date().getFullYear()} AdaptLink</span>
          </footer>
        </section>
      </main>
    </div>
  );
}
