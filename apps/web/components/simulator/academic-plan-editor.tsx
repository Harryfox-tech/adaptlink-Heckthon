"use client";
import { useState } from "react";

type Window = { person: string; day: number; start: number; end: number };
type Block = Window & { task: string };
export type AcademicPlan = { reduced_scope: boolean; tradeoff: string; availability: Window[]; blocks: Block[] };
const weekdays = ['周一', '周二', '周三', '周四', '周五'];

export function AcademicPlanEditor({ transfer, busy, onSubmit, initial }: { transfer: boolean; busy: boolean; onSubmit: (plan: AcademicPlan) => void; initial?: AcademicPlan }) {
  const [plan, setPlan] = useState<AcademicPlan>(initial ?? { reduced_scope: false, tradeoff: '', availability: [], blocks: [] });
  const people = transfer ? ['P1', 'P2'] : ['P1', 'P2', 'P3'];
  const tasks = transfer ? ['A', 'B', 'C'] : ['A', 'B', 'C', 'D'];
  const invalid = [...plan.availability, ...plan.blocks].some(item => item.end <= item.start);
  function row(item: Window | Block, index: number, kind: 'availability' | 'blocks') {
    function change(value: Partial<Block>) { setPlan(previous => ({ ...previous, [kind]: previous[kind].map((old, i) => i === index ? { ...old, ...value } : old) })); }
    return <fieldset key={index} disabled={busy} className="grid gap-2 border-t py-3 sm:grid-cols-3">
      <legend>{kind === 'availability' ? '可用时段' : '工作安排'} {index + 1}</legend>
      <label>队友<select className="block w-full" value={item.person} onChange={e => change({ person: e.target.value })}>{people.map((id, i) => <option key={id} value={id}>队友 {i + 1}</option>)}</select></label>
      {'task' in item && <label>任务<select className="block w-full" value={item.task} onChange={e => change({ task: e.target.value })}>{tasks.map(id => <option key={id}>{id}</option>)}</select></label>}
      <label>日期<select className="block w-full" value={item.day} onChange={e => change({ day: Number(e.target.value) })}>{weekdays.map((day, i) => <option key={day} value={i}>{day}</option>)}</select></label>
      <label>开始时刻<input className="block w-full" type="number" min={0} max={23.5} step={0.5} value={item.start} onChange={e => change({ start: Number(e.target.value) })} /></label>
      <label>结束时刻<input className="block w-full" type="number" min={0.5} max={24} step={0.5} value={item.end} onChange={e => change({ end: Number(e.target.value) })} /></label>
      <button type="button" className="student-secondary" onClick={() => setPlan(previous => ({ ...previous, [kind]: previous[kind].filter((_, i) => i !== index) }))}>移除这行</button>
    </fieldset>;
  }
  return <details className="mt-4 space-y-3"><summary>用计划表安排工时与交接</summary>
    <p>按题目中的 A → B → C{transfer ? '' : ' → D'} 安排。任务可拆给多人，每人的工时会分别累计；后一任务须等前一任务全部完成。</p>
    <label className="flex min-h-11 items-center gap-2"><input type="checkbox" disabled={busy} checked={plan.reduced_scope} onChange={e => setPlan({ ...plan, reduced_scope: e.target.checked })} />{transfer ? '缩小 B 的探索范围，节省 1 人时' : '缩小 C 的细分分析范围，节省 2 人时'}</label>
    <label>取舍与交接说明<textarea className="block w-full" rows={3} maxLength={1000} disabled={busy} value={plan.tradeoff} onChange={e => setPlan({ ...plan, tradeoff: e.target.value })} /></label>
    <h3>个人可用时段</h3><p>填写每位队友确认可用的时间；缺少时段时，系统不能判定排期可行。</p>
    {plan.availability.map((item, index) => row(item, index, 'availability'))}
    <button className="student-secondary" disabled={busy || plan.availability.length >= 30} onClick={() => setPlan({ ...plan, availability: [...plan.availability, { person: 'P1', day: 0, start: 9, end: 12 }] })}>添加可用时段</button>
    <h3>任务安排</h3>{plan.blocks.map((item, index) => row(item, index, 'blocks'))}
    <button className="student-secondary" disabled={busy || plan.blocks.length >= 40} onClick={() => setPlan({ ...plan, blocks: [...plan.blocks, { task: 'A', person: 'P1', day: 0, start: 9, end: 12 }] })}>添加工作安排</button>
    {invalid && <p role="alert">结束时间须晚于开始时间。</p>}
    <button className="student-primary" disabled={busy || invalid || !plan.blocks.length || (plan.reduced_scope && !plan.tradeoff.trim())} onClick={() => onSubmit(plan)}>提交计划并核对</button>
    <p>按每个小时的工作量核对，暂按即时交接计算；真实效率、休息与交付质量仍需确认。</p>
  </details>;
}
