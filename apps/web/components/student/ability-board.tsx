"use client";
import {useEffect,useMemo,useState} from "react";
import Link from "next/link";
import {ArrowUpRight,RefreshCw,ArrowRight} from "lucide-react";
import {AbilityTrendSeries,SimulationResult} from "@/lib/types";
import {LearningContext,trainingAbilities,trainingHref} from "@/lib/training-design";
import {GrowthPanel} from "./growth-panel";
import {AbilityCanvas} from "./ability-canvas";
import {InterviewSkillFollowup} from "./interview-skill-followup";
import styles from "./training-studio.module.css";
const relatedFocus:Record<string,string>={"J-METRIC":"C-REASON","J-EVIDENCE":"C-EVIDENCE","J-VERIFY":"C-PLAN","A-PLAN":"C-PLAN","A-REASON":"C-REASON","A-COLLAB":"C-COLLAB"};
export function AbilityBoard({legacy,series}: {legacy:SimulationResult|null;series:AbilityTrendSeries[]}) {
  const [context,setContext]=useState<LearningContext|null>(null),[loading,setLoading]=useState(true),[error,setError]=useState("");
  const [view,setView]=useState<"observations"|"legacy">("observations"),[record,setRecord]=useState(""),[focus,setFocus]=useState("");
  const [filter,setFilter]=useState("all"),[retry,setRetry]=useState(0);
  useEffect(()=>{let live=true;setLoading(true);setError("");setContext(null);async function load(){try{
    const cap=await fetch("/api/v1/simulator-v2/capabilities",{cache:"no-store"});if(!cap.ok)throw Error("训练服务暂时无法读取。");
    if(!(await cap.json()).enabled){if(live)setError("任务观察服务尚未启用；已有剧情评估仍可查看，也可以先设计训练草稿。");return;}
    const response=await fetch("/api/v1/simulator-v2/context",{cache:"no-store"});if(!response.ok)throw Error("训练记录暂时无法读取，请重试。");
    const data=await response.json();if(live){setContext(data);setRecord(current=>data.reports.some((r:{report_id:string})=>r.report_id===current)?current:data.reports[0]?.report_id??"");}
  }catch(e){if(live)setError(e instanceof Error?e.message:"读取未完成。");}finally{if(live)setLoading(false);}}void load();return()=>{live=false;};},[retry]);
  const report=context?.reports.find(item=>item.report_id===record)??context?.reports[0];
  const nodes=useMemo(()=>view==="legacy"?(legacy?.abilityScores.map(a=>({id:a.key,label:a.label,detail:`${a.score} / 100`}))??[]):[
    ...(report?.criteria.map(c=>({id:c.criterion_id,label:c.label,detail:c.independent_level===null?c.assisted_level===null?"未观察":"仅辅助观察":`本任务等级 ${c.independent_level}`}))??[]),
    ...trainingAbilities.filter(a=>!report?.criteria.some(c=>c.criterion_id===a.id)).map(a=>({id:a.id,label:a.label,detail:"尚无本任务观察"})),
  ].slice(0,6),[view,legacy,report]);
  const selected=nodes.some(n=>n.id===focus)?focus:nodes[0]?.id??"";
  const node=nodes.find(n=>n.id===selected);
  const criterion=report?.criteria.find(c=>c.criterion_id===selected);
  const observations=report?.observations.filter(o=>o.criterion_id===selected&&!o.review_required&&(filter==="all"||o.eligibility===(filter==="independent"?"independent_observation":"assisted_observation")))??[];
  const legacyAbility=legacy?.abilityScores.find(a=>a.key===selected);
  const trend=series.find(s=>s.abilityKey===selected)?.points??[];
  const safeUrl=(url:string)=>url.startsWith("/student/")?url:"/student/simulators/lab";
  const graphPoints=trend.map((point,index)=>`${20+(trend.length>1?index/(trend.length-1)*260:130)},${120-Math.max(0,Math.min(100,point.score))}`);
  return <>
    {context?.ongoing[0]&&<section className={styles.ongoing}><div><h2>还有一场练习在等你</h2><p>{context.ongoing[0].title} · 继续已有任务，不重复创建</p></div><Link className="student-primary" href={safeUrl(context.ongoing[0].url)}>接着练<ArrowRight size={16}/></Link></section>}
    <section className={styles.board} aria-labelledby="ability-board-title">
      <div className={styles.boardToolbar}><div><h2 id="ability-board-title">点开能力，找到下一步</h2><p>每个判断都有出处。点击地图，查看这次任务里的观察。</p></div><div className={styles.boardSwitch} aria-label="能力记录来源"><button type="button" aria-pressed={view==="observations"} onClick={()=>{setView("observations");setFocus("");}}>任务观察</button><button type="button" aria-pressed={view==="legacy"} onClick={()=>{setView("legacy");setFocus("");}}>剧情评估 · 100 分制</button></div></div>
      {loading&&<p className={styles.notice} role="status">正在读取你的训练依据…</p>}
      {error&&<div className={styles.notice} role="status"><p>{error}</p><button type="button" disabled={loading} onClick={()=>setRetry(value=>value+1)}><RefreshCw size={14}/>重新读取</button></div>}
      <div className={styles.boardGrid}><div className={styles.mapArea}>
        {nodes.length?<AbilityCanvas nodes={nodes} selected={[selected]} onSelect={setFocus} center={view==="legacy"?"剧情评估":"能力探索"}/>:<div className={styles.canvas}><div className={styles.canvasCenter}>还没有剧情评估记录</div></div>}
        <p className={styles.helper}>{view==="legacy"?"既有剧情评分只在此处展示，不与任务等级换算。":"显示当前选中任务的表现；不同任务的等级不能当作成长百分比。"}</p>
      </div><div className={styles.detailArea}>
        <h3>{node?.label??"从一次真实作答开始"}</h3>
        {view==="observations"?<>
          <p>{criterion?`观察来自「${report?.title}」，不是对你全部能力的定论。`:"这项能力尚无当前任务的观察。先设计练习，让你的具体表现成为依据。"}</p>
          <div className={styles.level}><strong>{criterion?.independent_level?`等级 ${criterion.independent_level}`:"待观察"}</strong><span>{criterion?.assisted_level?`辅助表现：等级 ${criterion.assisted_level}`:"独立与辅助记录分开保留"}</span></div>
          <Link className="student-primary" href={trainingHref(node?.label??"我的目标",relatedFocus[selected]??selected)}>定制这项训练<ArrowUpRight size={16}/></Link>
          <div className={styles.recordFilter} aria-label="观察来源筛选">{[{id:"all",label:"全部观察"},{id:"independent",label:"独立作答"},{id:"assisted",label:"得到过帮助"}].map(item=><button type="button" key={item.id} aria-pressed={filter===item.id} onClick={()=>setFilter(item.id)}>{item.label}</button>)}</div>
          <div className={styles.evidenceList}>{observations.length?observations.map(observation=><article key={observation.id} className={styles.evidenceItem}><h4>{observation.eligibility==="independent_observation"?"独立尝试":"辅助后的尝试"}</h4><p>{observation.observation}</p>{observation.evidence_refs?.slice(0,2).map((ref,index)=><blockquote key={index}>{ref.filename&&<strong>{ref.filename}：</strong>}“{ref.quote}”</blockquote>)}{observation.limits&&<p className={styles.helper}>{observation.limits}</p>}<Link href={safeUrl(report!.url)}>打开报告与原文<ArrowUpRight size={14}/></Link></article>):<p className={styles.helper}>{criterion?"此筛选下没有可展示的有效观察；未观察不代表低能力。":"你的第一次练习会从这里开始留下依据。"}</p>}</div>
        </>:<><p>{legacy?.summary??"完成一次剧情练习后，可在这里探索各项评分及已有趋势。"}</p><div className={styles.level}><strong>{legacyAbility?legacyAbility.score:"暂无"}</strong><span>{legacyAbility?"/ 100 · 原剧情评估":"暂无评估"}</span></div>
          {!!legacy?.abilityScores.length&&<div className={styles.legacyRows}>{legacy.abilityScores.map(a=><button type="button" key={a.key} aria-pressed={a.key===selected} onClick={()=>setFocus(a.key)}><span>{a.label}</span><strong>{a.score}</strong></button>)}</div>}
          {trend.length>0&&<div className={styles.trend} aria-label={`${node?.label}的已有评分趋势`}><svg viewBox="0 0 300 150" role="img" aria-label="趋势图；下方列出各次实际分数"><path d={graphPoints.map((p,index)=>(index?"L":"M")+p).join(" ")}/>{graphPoints.map((p,index)=>{const[x,y]=p.split(",");return <g key={index}><circle cx={x} cy={y} r={4}/><text x={x} y={Number(y)-10} textAnchor="middle">{trend[index].score}</text></g>;})}</svg><ul>{trend.map((p,index)=><li key={index}>{p.date}：{p.score}</li>)}</ul></div>}
          {!trend.length&&<p className={styles.helper}>暂无这项能力的趋势数据。</p>}
          <Link className="student-primary" href={trainingHref(node?.label??"我的目标")}>用新任务练一次<ArrowUpRight size={16}/></Link>
          {legacy&&<details className={styles.evidenceItem}><summary>查看整体剧情评估与建议</summary><p>原剧情综合评分：{legacy.overallScore} / 100</p><p>{legacy.summary}</p><ul>{legacy.recommendations.map((item,index)=><li key={index}>{item}</li>)}</ul></details>}
        </>}
      </div></div>
      {view==="observations"&&context?.growth&&<GrowthPanel tracks={context.growth.tracks}/>}
      {view==="observations"&&<div className={styles.reportTimeline}><h3>沿着任务，回看你的尝试</h3>{context?.reports.length?<><ol aria-label="训练报告时间线">{context.reports.map(item=><li key={item.report_id}><button type="button" aria-pressed={item.report_id===report?.report_id} onClick={()=>{setRecord(item.report_id);setFocus("");}}><strong>{item.title}</strong><span>{new Date(item.created_at).toLocaleDateString("zh-CN")}</span></button></li>)}</ol>{report&&<p className={styles.helper}>{report.limits}</p>}</>:<p className={styles.helper}>完成并结束训练后，有效观察会显示在这里。不会用演示分数填充你的能力图。</p>}<Link className={styles.textButton} href="/student/simulators/history">查看全部练习记录<ArrowRight size={14}/></Link></div>}
    </section>
    <InterviewSkillFollowup/>
  </>;
}
