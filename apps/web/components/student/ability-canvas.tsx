"use client";
import {useRef} from "react";
import gsap from "gsap";
import {useGSAP} from "@gsap/react";
import {PixelLinkMascot} from "@/components/agent/pixel-link-mascot";
import styles from "./training-studio.module.css";
gsap.registerPlugin(useGSAP);
export type AbilityNode = {id: string; label: string; detail?: string};
const points = [[25,18],[75,18],[86,50],[75,82],[25,82],[14,50]];
export function AbilityCanvas({nodes,selected,onSelect,label="能力探索图",center="我的目标"}: {nodes: AbilityNode[]; selected: string[]; onSelect: (id:string)=>void; label?:string;center?:string}) {
  const root=useRef<HTMLDivElement>(null);
  const signature=selected.join("|");
  useGSAP(()=>{
    const media=gsap.matchMedia();
    media.add("(prefers-reduced-motion: no-preference)",()=>{
      gsap.fromTo('[data-selected="true"] path',{strokeDashoffset:1},{strokeDashoffset:0,duration:.45,ease:"expo.out"});
    });
    return ()=>media.revert();
  },{scope:root,dependencies:[signature],revertOnUpdate:true});
  return <div ref={root} className={styles.canvas} aria-label={label}>
    <svg viewBox="0 0 100 100" preserveAspectRatio="none" className={styles.connections} aria-hidden="true">
      {nodes.slice(0,6).map((node,index)=><g key={node.id} data-selected={selected.includes(node.id)}><path d={`M50 50 Q${points[index][0]} 50 ${points[index][0]} ${points[index][1]}`} pathLength={1} /></g>)}
      <circle cx="50" cy="50" r="20" />
    </svg>
    <div className={styles.canvasCenter}><PixelLinkMascot size={66} mood="listening"/><span>{center}</span></div>
    {nodes.slice(0,6).map((node,index)=><button key={node.id} type="button" className={styles.canvasNode} style={{left:points[index][0]+"%",top:points[index][1]+"%"}} aria-pressed={selected.includes(node.id)} onClick={()=>onSelect(node.id)}><span className={styles.nodeDot} aria-hidden="true"/><strong>{node.label}</strong>{node.detail && <small>{node.detail}</small>}</button>)}
  </div>;
}
