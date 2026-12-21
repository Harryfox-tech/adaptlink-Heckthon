"use client";

import {useEffect,useState} from "react";
import Link from "next/link";
import {BookOpenCheck, Plus} from "lucide-react";
import styles from "./growth.module.css";

type Note={id:string;body:string;agent_visible:boolean;follow_up:string|null;done:boolean;revision:number};
const endpoint="/api/v1/students/me/growth-notes";

export function GrowthNotes({owner,compact=false,className="student-section"}:{owner:string;compact?:boolean;className?:string}){
  const [items,setItems]=useState<Note[]>([]);
  const [draft,edit]=useState<Note|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [loaded,setLoaded]=useState(false);
  const [attempt,retry]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    setError("");setLoaded(false);
    void fetch(endpoint,{signal:controller.signal,cache:"no-store",headers:{"X-AdaptLink-Account":owner}})
      .then(async response=>{
        if(!response.ok)throw Error();
        const data=await response.json();
        if(!controller.signal.aborted){setItems(data.items);setLoaded(true);}
      }).catch(()=>{if(!controller.signal.aborted)setError("暂时无法读取成长记录。");});
    return ()=>controller.abort();
  },[attempt,owner]);
  async function commit(note:Note,remove=false){
    if(busy|| (remove&&!window.confirm("永久删除这条私人记录？"))) return;
    setBusy(true);setError("");
    const {id,body,follow_up,agent_visible,done,revision}=note;
    const fields={body,follow_up,agent_visible,done,revision};
    try{
      const response=await fetch(endpoint+"/"+id+(remove?"?revision="+note.revision:""),{
        method:remove?"DELETE":"PUT",headers:{"Content-Type":"application/json","X-AdaptLink-Account":owner},
        body:remove?undefined:JSON.stringify(fields),
      });
      if(!response.ok)throw Error(response.status===409?"记录或账号已变更，请刷新页面。":"保存失败，请重试。");
      edit(null);retry(v=>v+1);
    }catch(e){setError(e instanceof Error?e.message:"保存失败，请重试。");}
    finally{setBusy(false);}
  }
  const today=new Date().toLocaleDateString("sv-SE");
  const visible=compact?items.filter(n=>!n.done&&n.follow_up&&n.follow_up<=today).slice(0,3):items;
  if(compact&&!visible.length)return null;
  return <section id="growth-notes" className={className}>
    <div className={styles.row}>
      <h2 className="flex items-center gap-2 text-lg font-semibold"><BookOpenCheck size={19}/>{compact?"今天该回看的事":"成长记忆"}</h2>
      {compact?<Link href="/student/profile#growth-notes" className="student-text-link">管理记录</Link>:
        <button className="student-secondary" disabled={!!draft||!loaded} onClick={()=>edit({id:crypto.randomUUID(),body:"",follow_up:null,done:false,agent_visible:false,revision:0})}><Plus size={15}/>记一笔</button>}
    </div>
    {!compact&&<p className={styles.muted}>记下项目反馈或下次想做的事。到期后会在学生首页提醒你。记录默认私密，不参与评分或公共训练。</p>}
    {error&&<p role="alert">{error} <button onClick={()=>retry(v=>v+1)}>重新读取</button></p>}
    {draft&&<form className={styles.editor} onSubmit={e=>{e.preventDefault();void commit(draft);}}>
      <label>经历与下一步<textarea rows={3} required maxLength={600} value={draft.body} onChange={e=>edit({...draft,body:e.target.value})}/></label>
      <label>回看日期（可选） <input type="date" value={draft.follow_up??""} onChange={e=>edit({...draft,follow_up:e.target.value||null})}/></label>
      <label><input type="checkbox" checked={draft.agent_visible} onChange={e=>edit({...draft,agent_visible:e.target.checked})}/>允许链仔在规划时将这条待办交给对话模型参考。取消授权不会删除已有对话。</label>
      <div className={styles.actions}><button type="submit" className="student-primary" disabled={busy||!draft.body.trim()}>保存记录</button><button type="button" disabled={busy} onClick={()=>edit(null)}>取消</button></div>
    </form>}
    {visible.map(note=><article key={note.id} className={styles.note}>
      <small>{note.done?"已完成":note.follow_up?note.follow_up+" 回看":"待跟进"} · {note.agent_visible&&!note.done?"链仔可参考":"仅自己可见"}</small>
      <p>{note.body}</p>
      <div className={styles.actions}>
        <button disabled={busy||!!draft} onClick={()=>commit({...note,done:!note.done})}>{note.done?"重新跟进":"标记完成"}</button>
        {!compact&&<><button disabled={!!draft||busy} onClick={()=>edit(note)}>编辑</button>
          <button disabled={!!draft||busy} onClick={()=>commit(note,true)}>删除</button></>}
      </div>
    </article>)}
  </section>;
}
