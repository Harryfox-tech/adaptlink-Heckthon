"use client";

import { useEffect, useRef, useState } from "react";
import { FileUp } from "lucide-react";
import { growthExamples, type GrowthTopic } from "@/lib/practice-setup";

type Material = {
  title: string;
  observations: { label: string; file: string; location: string; quote: string }[];
  interaction: { speaker: string; acts: string[] }[];
  suggested_situation: string;
  skipped: string[];
  ocr: boolean;
};

export function PracticeMaterialImport({
  mode, onModeChange, onUse, disabled,
}: {
  mode: GrowthTopic;
  onModeChange: (mode: GrowthTopic) => void;
  onUse: (situation: string) => void;
  disabled: boolean;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<Material | null>(null);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [applied, setApplied] = useState(false);
  const request = useRef<AbortController | null>(null);
  useEffect(() => {
    request.current?.abort();
    setBusy(false);
    setResult(null);
    setDraft("");
    setError("");
    setApplied(false);
  }, [mode]);
  useEffect(() => () => request.current?.abort(), []);

  async function read() {
    if (!file || busy || disabled) return;
    if (file.size > 10 * 1024 * 1024) {
      setError("文件超过 10 MB，请精简后再选。");
      return;
    }
    const controller = new AbortController();
    request.current = controller;
    setBusy(true);
    setError("");
    setResult(null);
    setApplied(false);
    try {
      const data = new FormData();
      data.set("file", file);
      data.set("mode", mode);
      const response = await fetch("/api/v1/simulations/practice-material", {
        method: "POST", body: data, signal: controller.signal,
      });
      const material = await response.json();
      if (!response.ok) throw new Error(typeof material.detail === "string" ? material.detail : "材料读取未完成，请重试。");
      if (!controller.signal.aborted) {
        setResult(material);
        setDraft(material.suggested_situation);
      }
    } catch (e) {
      if (!controller.signal.aborted) setError(e instanceof Error ? e.message : "材料读取未完成。");
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }

  return <details className="student-practice-import">
    <summary><FileUp size={17} aria-hidden /> 导入自己的练习材料</summary>
    <div className="student-practice-import-body">
      <p>导入任务文档、进度记录或聊天截图，预览后可编辑情境。支持 PDF、Markdown、TXT、PNG、ZIP，单次最多 10 MB。</p>
      <label>练习方向<select value={mode} disabled={disabled || busy} onChange={e => onModeChange(e.target.value as GrowthTopic)}>
        {growthExamples.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}
      </select></label>
      <label>选择文件<input type="file" accept=".pdf,.md,.txt,.png,.zip" disabled={disabled || busy} onChange={e => {
        setFile(e.target.files?.[0] ?? null);
        setResult(null);
        setDraft("");
        setError("");
        setApplied(false);
      }} /></label>
      <button type="button" className="student-secondary" disabled={!file || disabled || busy} onClick={() => void read()}>
        {busy ? "正在读取材料…" : "解析并预览"}
      </button>
      {error && <p role="alert" className="student-error">{error}</p>}
      {result && <>
        <h3>{result.title}的材料线索</h3>
        <ul className="student-practice-evidence">
          {result.observations.map((item, index) => <li key={index}><strong>{item.label}</strong><p>{item.quote}</p><small>{item.file} · {item.location}</small></li>)}
        </ul>
        {!!result.interaction?.length && <p>记录中的交流方式：{result.interaction.map(row => `${row.speaker}（${row.acts.join("、")}）`).join("，")}</p>}
        {result.ocr && <p role="status">截图文字来自自动识别，请核对人名、数字和表达。</p>}
        {!!result.skipped.length && <p role="status">以下附件未读取，可换成文本或清晰截图后重试：{result.skipped.join("、")}</p>}
        <label>核对并调整情境<textarea maxLength={1600} rows={5} value={draft} disabled={disabled} onChange={e => {
          setDraft(e.target.value);
          setApplied(false);
        }} /></label>
        <p>如果材料含姓名或联系方式，可以先删掉。开始练习时会使用你确认带入的情境。</p>
        <button className="student-secondary" type="button" disabled={disabled || !draft.trim()} onClick={() => {
          onUse(draft.trim());
          setApplied(true);
        }}>把情境带入练习</button>
        {applied && <p role="status">情境已填入下方，可继续编辑或开始练习。</p>}
      </>}
    </div>
  </details>;
}
