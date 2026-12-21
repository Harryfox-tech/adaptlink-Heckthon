"use client";
import {useEffect,useRef,useState} from "react";
import {ArrowRight,BriefcaseBusiness,GraduationCap,SlidersHorizontal,Undo2,Save,Check,FileText} from "lucide-react";
import {useStudentSession} from "./student-session-provider";
import {AbilityCanvas} from "./ability-canvas";
import {CustomTrainingSpec,FocusId,defaultTraining,trainingAbilities} from "@/lib/training-design";
import styles from "./training-studio.module.css";
const presets=[
  {name:"讲清项目贡献",goal:"向面试官解释我在项目中的个人贡献，并回应证据方面的追问",focus:["C-EVIDENCE","C-COMM"],format:"dialogue",brief:"准备一次项目经历面试，区分个人贡献与团队成果。"},
  {name:"拆解岗位任务",goal:"根据目标岗位的要求，拆解我的学习重点和行动方案",focus:["C-REASON","C-PLAN"],format:"plan",brief:"准备申请一个岗位，需要比较岗位要求与已有经历。"},
  {name:"推进小组课题",goal:"和队友协商可执行的分工与交付计划",focus:["C-PLAN","C-COLLAB"],format:"plan",brief:"多人共同完成课程项目，需要安排交接和检查。"},
  {name:"复盘一次尝试",goal:"用具体依据复盘一次学习或项目尝试，提出可检验的改进",focus:["C-REASON","C-REFLECT"],format:"case",brief:"回顾一项已完成的学习或实践任务，区分结果和原因。"},
] as const;

export function TrainingStudio({goal,setGoal,config,setConfig,mode,setMode,onStart,busy,enabled,customSupported,sourceTitle,jobPractice}: {jobPractice?:boolean;goal:string;setGoal:(s:string)=>void;config:CustomTrainingSpec;setConfig:(s:CustomTrainingSpec)=>void;mode:string;setMode:(s:string)=>void;onStart:()=>void;busy:boolean;enabled:boolean;customSupported:boolean;sourceTitle?:string}) {
  const {studentId}=useStudentSession();
  const draftKey=`adaptlink.training-draft.v2:${studentId}`;
  const [intent,setIntent]=useState(jobPractice ? "job" : "free"), [notice,setNotice]=useState(""),[stored,setStored]=useState(false);
  const previous=useRef<{goal:string;config:CustomTrainingSpec}|null>(null);
  useEffect(()=>{try{setStored(!!localStorage.getItem(draftKey));}catch{setStored(false);}},[draftKey]);
  function update(patch:Partial<CustomTrainingSpec>){previous.current=null;setConfig({...config,...patch});setNotice("");}
  function toggle(id:string){
    if(config.focus.includes(id as FocusId)) {if(config.focus.length===1){setNotice("至少保留一个能力点。");return;}update({focus:config.focus.filter(value=>value!==id)});}
    else if(config.focus.length===3)setNotice("一次聚焦最多三个能力点；点击已选能力可以取消。");
    else update({focus:[...config.focus,id as FocusId]});
  }
  function apply(index:number){previous.current={goal,config};const preset=presets[index];setGoal(preset.goal);setConfig({...config,title:preset.name,brief:preset.brief,focus:[...preset.focus],format:preset.format});setNotice("已应用起点；你可以继续修改，也可以撤销。");}
  function save(){try{localStorage.setItem(draftKey,JSON.stringify({goal,config,mode}));setStored(true);setNotice("草稿保存在当前浏览器，尚未创建训练。共享设备上请清除草稿。");}catch{setNotice("浏览器无法保存草稿，填写内容仍保留在页面。");}}
  function restore(){try{const draft=JSON.parse(localStorage.getItem(draftKey)??"{}");if(typeof draft.goal!=="string"||!draft.config||!Array.isArray(draft.config.focus))throw Error();const focus=[...new Set<FocusId>(draft.config.focus.filter((id:string)=>trainingAbilities.some(a=>a.id===id)))].slice(0,3);const value={...defaultTraining,focus:focus.length?focus:[...defaultTraining.focus]};for(const [key,max] of Object.entries({title:80,brief:3000,material:8000,constraints:1000,audience:80})){const field=key as "title"|"brief"|"material"|"constraints"|"audience";if(typeof draft.config[field]==="string")value[field]=draft.config[field].slice(0,max);}if(["case","dialogue","plan"].includes(draft.config.format))value.format=draft.config.format;if(["foundation","applied","stretch"].includes(draft.config.difficulty))value.difficulty=draft.config.difficulty;if([4,6,8].includes(draft.config.action_limit))value.action_limit=draft.config.action_limit;setGoal(draft.goal.slice(0,1000));setConfig(value);setMode(["training","diagnosis","evidence_defense"].includes(draft.mode)?draft.mode:"training");setNotice("已恢复本机草稿，可以继续编辑。");}catch{setNotice("草稿无法读取，请重新填写。");}}
  const opening={case:"先提出你的判断，说明依据，以及还缺哪些信息。",dialogue:"请把我当作你的沟通对象，先给出你准备怎样开场。",plan:"先给出你的第一版行动方案，说明步骤、资源与交付。"}[config.format]+{foundation:"先聚焦一个问题，说明一个具体做法。",applied:"请同时核对已给的约束和需要澄清的信息。",stretch:"请比较两种可行做法，并指出什么新证据会改变你的选择。"}[config.difficulty];
  return <section className={styles.studio} aria-labelledby="studio-title">
    <div className={styles.studioIntro}><div><h2 id="studio-title">把目标，变成一场练习</h2><p>选择重点、放入你的情境，再决定怎样练。右侧任务画布会随配置变化。</p></div><span><SlidersHorizontal size={18}/>由你设计</span></div>
    <fieldset disabled={busy} className={styles.studioGrid} aria-label="定制训练配置">
      <div className={styles.editor}>
        <div className={styles.intent} aria-label="训练起点">{[{id:"free",label:"自由目标",icon:SlidersHorizontal},{id:"job",label:"岗位准备",icon:BriefcaseBusiness},{id:"course",label:"课程项目",icon:GraduationCap}].map(item=><button type="button" key={item.id} aria-pressed={intent===item.id} onClick={()=>setIntent(item.id)}><item.icon size={17}/>{item.label}</button>)}</div>
        <label className={styles.field}>这次想解决什么？<textarea required maxLength={1000} rows={2} value={goal} onChange={e=>{previous.current=null;setNotice("");setGoal(e.target.value);}} placeholder={intent==="job"?"例如：我要申请产品运营岗位，练习解释指标和个人贡献":intent==="course"?"例如：课程项目总是延期，我想练习和队友协调计划":"写下你真正想完成的事情，越具体越容易练习"}/></label>
        <div className={styles.presets}><span>也可以从这里开始</span>{presets.map((preset,index)=><button type="button" key={preset.name} onClick={()=>apply(index)}>{preset.name}<ArrowRight size={13}/></button>)}</div>
        <fieldset className={styles.focusChoices}><legend>本次重点 <small>选择 1–3 项，或点击任务画布</small></legend>{trainingAbilities.map(item=><button key={item.id} type="button" aria-pressed={config.focus.includes(item.id)} onClick={()=>toggle(item.id)}>{config.focus.includes(item.id)&&<Check size={14}/>} {item.label}</button>)}</fieldset>
        <details className={styles.context} open={intent!=="free"||undefined}><summary><FileText size={16}/>加入{intent==="job"?"岗位要求":intent==="course"?"课程任务":"我的情境与材料"}</summary>
          <label className={styles.field}>任务情境<textarea rows={2} maxLength={3000} value={config.brief} onChange={e=>update({brief:e.target.value})} placeholder="描述你的岗位、课程或正在推进的项目"/></label>
          <label className={styles.field}>{intent==="job"?"岗位职责 / 任职要求":intent==="course"?"课程要求 / 已有材料":"我的材料（选填）"}<textarea rows={3} maxLength={8000} value={config.material} onChange={e=>update({material:e.target.value})} placeholder="粘贴岗位描述、任务要求或自己的原文。开始后也可上传文件。"/></label>
          <div className={styles.twoColumns}><label className={styles.field}>对话对象<input value={config.audience} maxLength={80} onChange={e=>update({audience:e.target.value})} placeholder="例如：面试官、导师、队友"/></label><label className={styles.field}>训练名称<input value={config.title} maxLength={80} onChange={e=>update({title:e.target.value})}/></label></div>
          <label className={styles.field}>需要遵守的约束<textarea rows={2} value={config.constraints} maxLength={1000} onChange={e=>update({constraints:e.target.value})} placeholder="期限、资源、工作量、不能改变的条件"/></label>
        </details>
        <div className={styles.twoColumns}><label className={styles.field}>怎样练<select value={config.format} onChange={e=>update({format:e.target.value as CustomTrainingSpec["format"]})}><option value="case">案例拆解</option><option value="dialogue">角色对话</option><option value="plan">行动方案</option></select></label><label className={styles.field}>练习强度<select value={config.difficulty} onChange={e=>update({difficulty:e.target.value as CustomTrainingSpec["difficulty"]})}><option value="foundation">基础 · 聚焦问题</option><option value="applied">进阶 · 处理约束</option><option value="stretch">挑战 · 比较与回应</option></select></label></div>
        <div className={styles.twoColumns}><label className={styles.field}>反馈方式<select value={mode} onChange={e=>setMode(e.target.value)}><option value="training">边练边学</option><option value="diagnosis">独立诊断 · 结束后看反馈</option><option value="evidence_defense">核对声明与证据</option></select></label><label className={styles.field}>本次行动上限<select value={config.action_limit} onChange={e=>update({action_limit:Number(e.target.value) as 4|6|8})}><option value={4}>轻量 · 最多 4 个行动</option><option value={6}>标准 · 最多 6 个行动</option><option value={8}>深入 · 最多 8 个行动</option></select></label></div>
        <p className={styles.helper}>澄清、提示与复测也计入行动；任务充分时可提前结束。强度影响追问要求，不改变评分标准。</p>
        {notice&&<p className={styles.notice} role="status">{notice}{previous.current&&<button type="button" onClick={()=>{setGoal(previous.current!.goal);setConfig(previous.current!.config);previous.current=null;setNotice("已撤销起点应用。");}}><Undo2 size={14}/>撤销</button>}</p>}
        <div className={styles.startRow}><button type="button" className="student-primary" disabled={busy||!enabled||!customSupported||!goal.trim()} onClick={onStart}>{busy?"正在保存训练…":"开始我的训练"}<ArrowRight size={17}/></button><button type="button" className={styles.textButton} onClick={save}><Save size={15}/>保存草稿</button>{stored&&<><button type="button" className={styles.textButton} onClick={restore}>恢复草稿</button><button type="button" className={styles.textButton} onClick={()=>{try{localStorage.removeItem(draftKey);}catch{}setStored(false);setNotice("本机草稿已清除。");}}>清除草稿</button></>}</div>
        {!customSupported&&<p className={styles.helper} role="status">当前训练服务尚未支持定制任务；配置可保存为草稿。</p>}
      </div>
      <aside className={styles.preview} aria-label="训练任务预览"><AbilityCanvas nodes={trainingAbilities.map(item=>({id:item.id,label:item.label,detail:config.focus.includes(item.id)?"本次重点":"点击加入"}))} selected={config.focus} onSelect={toggle} center="我的训练"/>
        <div className={styles.previewText}><h3>{config.title.trim()||"我的定制训练"}</h3><p className={styles.previewGoal}>{goal.trim()||"你的目标会出现在这里"}</p><p>对话对象：{config.audience.trim()||({case:"分析教练",dialogue:"对话伙伴",plan:"任务协作教练"}[config.format])}</p><div className={styles.previewOpening}><span>第一步 · 任务预览</span><p>{opening}</p></div>{sourceTitle&&<p className={styles.helper}>接续依据：{sourceTitle}。本次记录独立保存。</p>}<p className={styles.helper}>配置会保存为本次任务契约。真实判断来自你的作答；预览不会产生能力分数。</p></div>
      </aside>
    </fieldset>
  </section>;
}
