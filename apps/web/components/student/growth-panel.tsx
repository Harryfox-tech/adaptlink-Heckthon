"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowUpRight, ChartNoAxesCombined } from "lucide-react";
import type { TrainingEvidence } from "@/lib/types";
import { difficultyName, type GrowthTrack } from "@/lib/growth";
import styles from "./growth.module.css";

export function GrowthPanel({tracks}:{tracks:GrowthTrack[]}) {
  const [index,select] = useState(0);
  const track = tracks[index] ?? tracks[0];
  if (!track) return null;
  const estimate = track.estimate;
  return <div className={styles.panel}>
    <div className={styles.row}><h3><ChartNoAxesCombined size={18}/> 独立表现追踪</h3>
      <Link className="student-text-link" href="/student/career-card">选择名片证据 <ArrowUpRight size={15}/></Link>
    </div>
    <div className={styles.tabs}>
      {tracks.map((item,i) => <button key={i} type="button" aria-pressed={i===index} onClick={()=>select(i)}>
        {item.label} · {difficultyName(item.difficulty)}{tracks.some(t=>t!==item && t.skill===item.skill && t.difficulty===item.difficulty) ? " · "+item.version : ""}
      </button>)}
    </div>
    <p>{track.independent} 个不同任务独立完成 · {track.assisted} 次辅助记录 · {track.repeated} 次同题复习</p>
    {estimate && <ol className={styles.history} aria-label="最近八次不同任务的独立观察">
      {estimate.timeline.map(item=><li key={item.key}>
        <Link href={item.url} title="打开这次训练报告">
          <b>等级 {item.level}</b><span style={{height:item.level*16}}/>{item.date.slice(5)}
        </Link>
      </li>)}
    </ol>}
    {estimate && track.independent>=3 ?
      <p>同类任务的估计表现 <strong>{estimate.mean.toFixed(2)} / 3</strong> · 90% 可信区间 {estimate.interval.join(" – ")}</p>
      : <p>再完成 {3-track.independent} 个不同任务的独立练习后，可查看模型估计和范围。</p>}
    <details><summary>这些结果怎么读？</summary>
      <p>只比较同一量规、版本和难度。取最近 200 份结束记录，每场每项取最后一次有效独立观察，同一材料不重复计入。可点击柱形回看报告。</p>
      <p>模型根据过去的预测表现调整近期和长期记录的权重。区间描述同类任务平均等级的估计范围，不能用于判断录用机会。模型仍在验证中。</p>
      {estimate?.replay && <p>按时间先预测、后更新，共 {estimate.replay.n} 次。等级预测误差 {estimate.replay.rps.toFixed(3)}，历史频率基线 {estimate.replay.baseline_rps.toFixed(3)}。误差越低越好，少量记录不足以证明效果。</p>}
    </details>
  </div>;
}

export function EvidencePicker({selected,onChange}:{selected:TrainingEvidence[];onChange:(items:TrainingEvidence[])=>void}) {
  const [tracks,setTracks]=useState<GrowthTrack[]>([]);
  const [failed,fail]=useState(false);
  useEffect(()=>{
    const controller=new AbortController();
    void fetch("/api/v1/simulator-v2/context",{signal:controller.signal,cache:"no-store"})
      .then(async response=>{
        if(!response.ok) throw Error();
        setTracks((await response.json()).growth?.tracks ?? []);
      }).catch(()=>{if(!controller.signal.aborted) fail(true);});
    return ()=>controller.abort();
  },[]);
  const choices=tracks.flatMap(t=>t.estimate?.timeline.map(({key,date,level})=>({key,date,level,label:t.label,difficulty:t.difficulty})) ?? []);
  const options=[...new Map([...selected,...choices].map(v=>[v.key,v])).values()];
  return <details className="full" open={!!selected.length}>
    <summary>独立训练证据 · 已选 {selected.length} / 3</summary>
    <p className={styles.muted}>保存后按名片权限展示所选任务的能力、难度、日期和等级。不会附带答案、私人笔记或模型预测。复核变更及超出追踪范围的记录会自动隐藏。</p>
    {failed ? <p>暂时无法读取训练记录。</p> : !options.length && <p>获得独立训练记录后可以在这里选择。</p>}
    {options.map(item=>{
      const checked=selected.some(v=>v.key===item.key);
      return <label key={item.key} className="career-card-toggle">
        <input type="checkbox" checked={checked} disabled={!checked&&selected.length>=3}
          onChange={()=>onChange(checked?selected.filter(v=>v.key!==item.key):[...selected,item])}/>
        <span>{item.label} · {difficultyName(item.difficulty)} · 等级 {item.level} · {item.date}</span>
      </label>;
    })}
  </details>;
}
