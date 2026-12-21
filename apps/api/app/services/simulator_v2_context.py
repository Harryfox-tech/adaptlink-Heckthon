"""Derived, source-linked learning context; no fabricated history or scores."""
from urllib.parse import urlencode


def learning_context(sessions: list[dict]) -> dict:
    reports=[]
    ongoing=[]
    for session in sessions:
        sid=session["session_id"]
        url="/student/simulators/lab?"+urlencode({"session":sid})
        if session["status"] in {"awaiting_student","processing","failed_retryable"}:
            ongoing.append({"session_id":sid,"title":session["title"],"url":url,"status":session["status"]})
        report=session.get("report")
        if not report or report.get("review_required") or session["status"] not in {"completed", "inconclusive"}:
            continue
        valid=[o for o in session["observations"] if not o.get("review_required") and o.get("eligibility") in {"independent_observation","assisted_observation"}]
        reports.append({"session_id":sid,"report_id":report["id"],"title":session["title"],"scenario_id":session["scenario_id"],
                        "url":url,"criteria":report["criteria"],"observations":valid[-9:],"next_steps":report["next_steps"],
                        "limits":report["limits"],"created_at":report["created_at"],
                        "custom_training":session.get("custom_training"),"goal":session.get("goal", "")})
        if len(reports)>=6:break
    if ongoing:
        next_task={"title":"接着上次的任务练","reason":"你还有一项未结束的训练，先继续已有上下文。","url":ongoing[0]["url"]}
    elif reports:
        latest=reports[0]
        gap=next((c for c in latest["criteria"] if c["independent_level"] is None),None)
        weakest=min(latest["criteria"],key=lambda c:c["independent_level"] or 0)
        goal=("独立练习"+gap["label"]) if gap else ("继续练习"+weakest["label"] if weakest["independent_level"]<3 else "换一个任务验证迁移表现")
        next_task={"title":goal,"reason":("上次这项表现得到过帮助或尚未观察，需要一次独立尝试。" if gap else "上次表现已有依据，用不同任务再观察一次。"),
                   "source_url":latest["url"],"url":"/student/simulators/lab?"+urlencode({"scenario":latest["scenario_id"],"mode":"diagnosis","goal":goal,"source":latest["session_id"]})}
    else:
        next_task={"title":"建立第一份有依据的训练记录","reason":"先完成一次具体任务，再根据你的表现选择下一步。","url":"/student/simulators/lab"}
    return {"reports":reports,"ongoing":ongoing[:5],"next_task":next_task,
            "limits":"仅汇总当前学生的有效v2观察；旧版、Mock和AI代答不进入此摘要。不同任务的等级不直接换算成增长百分比。"}
