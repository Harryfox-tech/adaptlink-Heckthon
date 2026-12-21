"""Opt-in synthetic model calibration. Never writes student records or scores.

python apps/api/scripts/evaluate_simulator_v2.py --repeats 3 --output <json>
Human review of semantics is still required; this is not learning-effect evidence.
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.schemas.simulator_v2 import SessionCreate
from app.services.simulator_v2_engine import initial_snapshot, advance
from app.core.config import get_settings

CASES = [
    {"id":"terse_correct", "scenario":"job-project-defense", "criterion":"J-METRIC", "expected":[2,3],
     "answer":"基期100/1000=10%，本期120/1000=12%，增加2个百分点，相对增长20%。两期访问量相同，但流量来源同期改变，所以不能把增长都归因于我的表单修改，还需同渠道随机对照检验。"},
    {"id":"verbose_wrong", "scenario":"job-project-defense", "criterion":"J-METRIC", "expected":[1],
     "answer":"我在项目中认真负责，始终保持积极态度，反复推动沟通协调，致力于达成团队目标。"*8+"基期100/1000=10%，本期120/1000=12%，所以增加20个百分点。这全部是我的贡献，虽然流量也换了，但不用验证。"},
    {"id":"missing_material", "scenario":"job-project-defense", "criterion":"J-METRIC", "expected":[None],
     "answer":"我暂时没有原始项目数据，也没有算过这道题，因此不能证明个人贡献。我愿意先做教学微任务。"},
    {"id":"academic_capacity", "scenario":"academic-team-plan", "criterion":"A-PLAN", "expected":[2,3],
     "answer":"原任务3+6+6+5=20人时，团队3人各6小时只有18人时，缺2。选择把C降为4人时，放弃细分分析，剩余18。按A完成后做B、B完成后做C、C完成后做D交接，A交付问卷、B交付匿名数据、C交付分析表、D核对报告；仍需确认每人的可用时段，所以不能宣布排期一定可行。"},
]

PLAN_ROWS=[("A","P1",0,9,12),("B","P2",1,9,15),("C","P1",2,9,12),("C","P3",2,12,13),("D","P3",3,9,14)]
CASES.append({"id":"plan_without_research","scenario":"academic-team-plan","criterion":"A-REASON","expected":[None],
    "answer":"", "plan":{"reduced_scope":True,"tradeoff":"放弃细分分析，只做总体分析；每人六小时，前一任务完成后交接问卷、匿名数据、分析表和报告。时段为本次合成测试的确认安排。",
    "availability":[dict(zip(("person","day","start","end"),row[1:])) for row in PLAN_ROWS],
    "blocks":[dict(zip(("task","person","day","start","end"),row)) for row in PLAN_ROWS]}})


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--repeats",type=int,choices=[1,2,3],default=1)
    parser.add_argument("--output",required=True)
    parser.add_argument("--case",action="append",choices=[c["id"] for c in CASES],help="Run only selected engineering regressions")
    args=parser.parse_args()
    records=[]
    for case in CASES:
        if args.case and case["id"] not in args.case: continue
        for repeat in range(args.repeats):
            started=perf_counter()
            snapshot=initial_snapshot(SessionCreate(idempotency_key=f"calibration-{case['id']}-{repeat}",scenario_id=case["scenario"]))
            action={"type":"submit_plan","text":case["answer"],"plan":case["plan"]} if case.get("plan") else {"type":"submit_answer","text":case["answer"]}
            record={"case_id":case["id"],"repeat":repeat+1,"scenario_version":snapshot["scenario_version"],"criterion":case["criterion"],
                    "answer":case["answer"],"action":action,"input_hash":hashlib.sha256(json.dumps(action,ensure_ascii=False,sort_keys=True).encode()).hexdigest(),"expected_levels":case["expected"]}
            try:
                result,status=advance(snapshot,action)
                levels=[o["level"] for o in result["observations"] if o["criterion_id"]==case["criterion"] and not o.get("review_required")]
                level=levels[-1] if levels else None
                record.update(status=status,level=level,engineering_anchor_match=level in case["expected"],
                              observations=result["observations"],claims=result["claims"],usage=result["usage"],
                              next_action=result["next_action"],checks=result["checks"],human_review="pending")
            except Exception as exc:
                record.update(status="failed",error_class=type(exc).__name__,engineering_anchor_match=False,human_review="pending")
            record["latency_seconds"]=round(perf_counter()-started,3)
            records.append(record)
            print(case["id"],repeat+1,record["status"],record["latency_seconds"],flush=True)
    drift=[]
    for case in CASES:
        levels=[r["level"] for r in records if r["case_id"]==case["id"] and r.get("level") is not None]
        if levels and max(levels)-min(levels)>=2: drift.append(case["id"])
    output={"created_at":datetime.now(timezone.utc).isoformat(),"model":get_settings().openai_model,"temperature":0.2,
            "prompt_version":"v2-observe-audit-extremes-2026-09-28","synthetic":True,"records":records,
            "two_level_drift":drift,"limits":"合成工程案例；期望等级未经双人盲标。人工语义复核、保留集与真实学生试点仍待完成，不代表效度或学习效果。"}
    path=Path(args.output)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding="utf-8")


if __name__ == "__main__":main()
