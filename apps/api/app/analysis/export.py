"""Portable evidence bundle: same numeric engine, frozen evidence, no database/key needed."""
from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import platform
import zipfile
from pathlib import Path

import numpy
import scipy

from .data import ENGINE_VERSION


REPLAY = '''import json,sys,hashlib
from pathlib import Path
root=Path(__file__).resolve().parent
load=lambda name: json.loads((root/name).read_text(encoding="utf-8"))
for name,expected in load("manifest.json")["files"].items():
 if hashlib.sha256((root/name).read_bytes()).hexdigest()!=expected:raise ValueError("File integrity mismatch: "+name)
from analysis.contracts import AnalysisConfig
from analysis.data import digest
from analysis.engine import run
from analysis.evidence import PROMPT_VERSION
config=load("configuration.json"); original=load("result.json")
cfg=AnalysisConfig.model_validate(config)
identity=digest({"taxonomy":[{"id":s.id,"label":s.label,"aliases":s.aliases,"description":s.description} for s in cfg.skills],
"directions":[{"id":d.id,"label":d.label,"job_families":d.job_families} for d in cfg.directions],
"mode":cfg.evidence_mode,"model":original["method"]["model_id"],"prompt":PROMPT_VERSION})
cache={digest({"record":r["record_id"],"identity":identity}):r for r in original["evidence"]}
result=run(load("snapshot.json"),config,cached=cache.get,model_id=original["method"]["model_id"])
(root/"replayed-result.json").write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
def compare(a,b,path=""):
 if isinstance(a,(int,float)) and not isinstance(a,bool) and isinstance(b,(int,float)):
  if abs(a-b)>1e-6*max(1,abs(a),abs(b)): raise ValueError("numeric mismatch: "+path)
 elif type(a)!=type(b): raise ValueError("type mismatch: "+path)
 elif isinstance(a,dict):
  if a.keys()!=b.keys(): raise ValueError("keys mismatch: "+path)
  for key in a: compare(a[key],b[key],path+"."+key)
 elif isinstance(a,list):
  if len(a)!=len(b):raise ValueError("length mismatch: "+path)
  for i,(x,y) in enumerate(zip(a,b)):compare(x,y,path+"["+str(i)+"]")
 elif a!=b:raise ValueError("value mismatch: "+path)
compare(original,result)
print("PASS: all exported results reproduced from frozen evidence; no model or database connection.")
'''


def report(snapshot: dict, config: dict, result: dict) -> str:
    scope=snapshot["scope"]; baseline=result["baseline"]
    lines=[f"# {scope.get('organization','')} · {scope.get('major','')} 专业调整分析", "", "本报告为真实输入的计算草稿，须结合独立评测与专家复核定稿。条件情景差异不构成已实现改革收益。", "",
        "## 1. 范围与数据", f"地区：{scope.get('region','')}；时段：{scope.get('period','')}；目标：{scope.get('objective','')}",
        f"方法版本：{ENGINE_VERSION}；证据模式：{config['evidence_mode']}；去重记录数：{len(result['duplicates'])}。",
        "", "## 2. 三维现状差距",f"技能教学支持缺口 {baseline['skill_gap']:.4f}；方向分布差距 {baseline['direction_gap']:.4f}。",
        f"预计毕业规模 {baseline['scale']['expected_graduates']:.2f} 人/年；已登记可获得需求 {baseline['scale']['accessible_openings']:.2f} 人/年。招聘条数不等于需求总量。",
        "", "## 3. 课程、方向与招生的联合方案"]
    for index,plan in enumerate(result["plans"]):
        lines.append(f"### {index+1}. {plan['label']} · {plan['status']}")
        if "choices" not in plan: lines.append(plan["message"]); continue
        lines.append(f"求解状态 {plan['solver_status']}；相对间隙 {plan.get('relative_gap')}；独立边界复核：{plan['audit']['feasible']}。")
        if plan.get("identical_to") is not None: lines.append(f"本次条件下与方案 {plan['identical_to']+1} 相同，不作独立多样性证据。")
        for change in plan["changes"]: lines.append(f"- {change['course_id']}：{change['before']['hours']:g}→{change['after']['hours']:g} 学时；{change['before']['credits']:g}→{change['after']['credits']:g} 学分。依据：{change['source']}。")
        for direction in config["directions"]: lines.append(f"- {direction['label']}：年度招生 {direction['current_intake']}→{plan['intake'][direction['id']]} 人；按年度更新需求与就业数据后，在登记幅度内重新优化。分流规则：课程方向归属、容量、先修与修读比例以 configuration.json 为准。")
    controller=result["admission_controller"]
    lines.append(controller["rule"]+f" 本次就业反馈系数：{controller['multiplier']:.4f}；最近观测就业率：{controller['observed_employment_rate']:.4f}。")
    lines += ["", "## 4. 四年效果与反事实情景", "保持现状和调整方案共享外部情景，按入学届别推进；起薪口径："+config["salary_unit"]+"。技能匹配为计划教学支持代理指标，不是学生能力测量。", "三情景取值范围是敏感性范围，不是统计置信区间。改革响应系数为登记假设，不是识别出的因果效应。"]
    selected=result.get("selected_plan")
    if selected is not None:
        forecast=result["plans"][selected]["forecast"]
        lines.append(f"新招生方案首次影响毕业规模的年份：{forecast['first_new_admissions_graduation_year']}。")
        for row in forecast["rows"]: lines.append(f"- {row['year']} / {row['scenario']} / {row['variant']}：就业率 {row['employment_rate']:.2%}，起薪 {row['starting_salary']:.2f}，教学支持匹配 {row['planned_skill_match']:.2%}。")
        lines.append("时间回测详见 result.json 的 forecast.backtests，仅用测试年前数据；有限一年期回测不能证明四年精度。")
    else: lines.append("没有可核验的可行方案，未生成效果推演。")
    lines += ["", "## 5. 风险与执行"]
    for r in result["risks"]: lines.append(f"- 触发：{r['trigger']}；影响：{r['impact']} 应对：{r['action']} 责任：{r['owner']}；依据：{r['evidence']}。")
    lines += ["", "## 6. 参数与依据"]
    def walk(value,path=""):
        if isinstance(value,dict):
            if {"value","origin","source"}<=value.keys():lines.append(f"- {path} = {value['value']}（{value['origin']}）；来源：{value['source']}")
            else:
                for key,item in value.items():walk(item,path+"."+key)
        elif isinstance(value,list):
            for i,item in enumerate(value):walk(item,path+f"[{i}]")
    walk(config)
    lines += ["", "## 7. 限制与复核", *["- "+w for w in result["warnings"]], "- 完整原文、行号、证据引用、参数、约束、脚本和结果均在此包中；定稿前补独立标注评测与真实业务复核。"]
    return "\n".join(lines)


def csv_bytes(rows):
    out=io.StringIO(newline=""); columns=list(dict.fromkeys(key for row in rows for key in row))
    if columns:
        writer=csv.DictWriter(out,fieldnames=columns);writer.writeheader()
        # Neutralize spreadsheet formula interpretation while preserving JSON originals.
        for row in rows: writer.writerow({k:("'"+v if isinstance(v,str) and v.startswith(("=","+","-","@","\t","\r")) else json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v) for k,v in row.items()})
    return ("\ufeff"+out.getvalue()).encode("utf-8")


def bundle(snapshot,config,result):
    files={}
    for name,value in (("snapshot",snapshot),("configuration",config),("result",result)):
        files[name+".json"]=json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False).encode("utf-8")
    files["report.md"]=report(snapshot,config,result).encode("utf-8")
    files["report.html"]=("<!doctype html><html lang='zh-CN'><meta charset='utf-8'><title>专业调整分析报告</title><style>body{max-width:960px;margin:40px auto;font:16px/1.7 system-ui}pre{white-space:pre-wrap;font:inherit}@media print{body{margin:0}@page{size:A4;margin:20mm}}</style><body><p>浏览器打印 → 另存为 PDF。此文件为可复核分析草稿。</p><pre>"+html.escape(files["report.md"].decode())+"</pre></body></html>").encode("utf-8")
    files["tables/skill-gaps.csv"]=csv_bytes(result["baseline"]["skills"])
    files["tables/direction-gaps.csv"]=csv_bytes(result["baseline"]["directions"])
    files["tables/risk-register.csv"]=csv_bytes(result["risks"])
    for i,plan in enumerate(result["plans"]):
        files[f"tables/plan-{i+1}-changes.csv"]=csv_bytes(plan.get("changes",[]))
        files[f"tables/plan-{i+1}-scenarios.csv"]=csv_bytes(plan.get("forecast",{}).get("rows",[]))
    files["run.py"]=REPLAY.encode("utf-8")
    for path in Path(__file__).parent.glob("*.py"):
        if path.name!="export.py": files["analysis/"+path.name]=path.read_bytes()
    files["requirements.txt"]=f"pydantic==2.9.2\nnumpy=={numpy.__version__}\nscipy=={scipy.__version__}\n".encode()
    files["README.md"]="""# 复算与交付
安装 Python 3.12，在本目录执行 `python -m pip install -r requirements.txt`，然后 `python run.py`。
复算使用冻结且经过引用校验的证据，不连接模型或数据库；不承诺重新调用模型逐字一致。
同版本数值在容差内复核；MILP 多重最优解或限时求解可能产生不同可行方案，请核对目标、界限与审计，不能直接认定错误。
report.md / report.html 为报告草稿，HTML 可打印 PDF；tables 是 Excel 可打开的 UTF-8 CSV，result.json 保存原值。
snapshot/configuration/evidence 均来自本次任务快照；后续数据改变需要新建任务，不能把本包当成最新结果。
演示视频和答辩 PPT 在真实数据、评测与人工确认后定稿。
""".encode("utf-8")
    manifest={"engine_version":ENGINE_VERSION,"python":platform.python_version(),"numpy":numpy.__version__,"scipy":scipy.__version__,"files":{name:hashlib.sha256(data).hexdigest() for name,data in files.items()}}
    files["manifest.json"]=json.dumps(manifest,ensure_ascii=False,indent=2).encode()
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as archive:
        for name,data in files.items():archive.writestr(name,data)
    return out.getvalue()
