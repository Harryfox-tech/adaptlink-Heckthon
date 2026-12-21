"""Recompute analyst-proposed route comparisons; no estimated learning gains."""
from __future__ import annotations


def compare_routes(proposals: list[dict], *, origin="analyst_candidate_comparison", validation_version=2) -> dict:
    if validation_version not in (1,2,3):raise ValueError("未知的课程实施验证版本")
    fields = ("credits", "hours", "theory_hours", "experiment_hours", "practice_hours")
    rows, stress = [], []
    for major in sorted({p["major"] for p in proposals}):
        items = [p for p in proposals if p["major"] == major]
        if len({p["course_id"] for p in items}) != len(items):
            raise ValueError("同专业候选课程重复，不能比较")
        baseline = {k: sum(p["before"][k] for p in items) for k in fields}
        for code, label in (("status_quo", "保持现状"), ("process_pilot", "既有实践内试点"), ("balanced_practice", "实践试点与学时结构调整")):
            actions = [] if code == "status_quo" else [p for p in items if code == "balanced_practice" or p["before"]["experiment_hours"] + p["before"]["practice_hours"] > 0]
            selected = {p["course_id"] for p in actions}
            after = {k: sum(p["after" if code=="balanced_practice" and p["course_id"] in selected else "before"][k] for p in items) for k in fields}
            if after["credits"] != baseline["credits"] or after["hours"] != baseline["hours"] or abs(sum(after[k] for k in fields[2:]) - after["hours"]) > 1e-6:
                raise ValueError("路线比较的学分或学时不守恒")
            extra_lab = sum(max(0, p["after"]["experiment_hours"] - p["before"]["experiment_hours"]) for p in actions) if code=="balanced_practice" else 0
            row = {"major": major, "route": code, "label": label, "comparison_courses": [p["course_id"] for p in items],
                   "changed_courses": [p["course_id"] for p in actions], "baseline": baseline, "after": after,
                   "extra_experiment_hours_if_all_offered_once": extra_lab,
                   "credit_delta": after["credits"] - baseline["credits"], "total_hour_delta": after["hours"] - baseline["hours"],
                   "origin": origin, "learning_gain": None, "employment_gain": None}
            if validation_version==3:
                structural=any(any(p['before'][k]!=p['after'][k] for k in fields[2:]) for p in actions) if code=='balanced_practice' else False
                row['applicability']='not_applicable' if code=='process_pilot' and not actions else 'conditional' if code!='status_quo' else 'baseline'
                row['change_kind']='baseline' if code=='status_quo' else 'hour_structure' if structural else 'content_and_assessment'
                if code=='process_pilot' and not actions:row['label']='既有实践内试点（本组无承载课程）'
                elif code=='balanced_practice' and not structural:row['label']='内容与考核重组（保持学时结构）'
                row['notice']='本组没有原有实验或实践学时，不能直接在既有实践内实施；若增加实践需另作结构和资源设计。' if row['applicability']=='not_applicable' else '条件性设计，仍需确认任务、审批、师资与参与人数。' if code!='status_quo' else '列示课程基线，不代表每名学生实际修读量。'
            rows.append(row)
            for available in (0, 8, 16):
                stress.append({"major": major, "route": code, "additional_experiment_hours_available": available,
                               "additional_experiment_hours_required": extra_lab, "hour_budget_feasible": extra_lab <= available,
                               "assumption": "每门列示课程按一个教学班开出一次；仅检查新增实验课时预算，不含机位、师资、先修或学生实际选修人数。"})
    result={"rows": rows, "resource_stress": stress,
            "comparison_unit": "各专业同一组候选课程；不跨专业相加，不把可选课程供给量当学生实际修读量。",
            "resource_grid_origin": "0/8/16为声明的新增实验课时压力测试条件，不是学校已提供容量。",
            "decision": "资源未确认前优先讨论既有实践内小规模试点；新增实验结构方案仅在教学评审和资源确认后推进。",
            "interpretation": "定量比较的是可控制的课程结构与实验课时需求，可复算但不是学习、就业或起薪改善的实测或预测证据。维持现状、低资源试点和结构调整是分析者提出的路线。"}
    if validation_version==3:
        groups=[];decisions=[]
        for major in sorted({r['major'] for r in rows}):
            current=[r for r in rows if r['major']==major];signatures={}
            for r in current:signatures.setdefault(tuple(r['after'][k] for k in fields),[]).append(r['route'])
            groups.extend({'major':major,'routes':codes,'notice':'这些路线的列示学分与学时数值相同，不能据此判定教学效果或实施成本相同。'} for codes in signatures.values() if len(codes)>1)
            proposal=next(r for r in current if r['route']=='balanced_practice');pilot=next(r for r in current if r['route']=='process_pilot')
            if proposal['change_kind']=='content_and_assessment':
                decisions.append(major+'：候选仅调整内容与考核，保持原学时结构，不能宣称产生新增实践或实验供给。'+('本组无既有实践承载课程，该试点路线不适用。' if pilot['applicability']=='not_applicable' else '既有实践内试点仅涉及原有实践学时课程，完整候选涉及全部列示调整课程。')+'现状与内容方案的取舍需比较固定任务、考核与审批条件，不能按相同学时强行排名。')
            else:
                added=proposal['extra_experiment_hours_if_all_offered_once'];maximum=max(s['additional_experiment_hours_available'] for s in stress if s['major']==major)
                decisions.append(major+f'：结构候选需新增实验{added:g}课时，所测最高预算{maximum:g}课时。'+('所测预算不足，不直接实施完整候选。' if added>maximum else '新增实验课时预算检查满足，不代表实际资源或教学审批已通过。')+('本组无既有实践承载课程，不能用该路线替代。' if pilot['applicability']=='not_applicable' else '可另核对既有实践内小范围试点，不能把它与完整结构候选混为一谈。'))
        result.update(route_model_version=3,hour_equivalent_routes=groups,decision='\n'.join(decisions),interpretation='学分与学时相同的路线不制造结构差异；无原有实践承载时明确该路线不适用。这里计算的是课程供给与新增实验预算，不是学习、就业或起薪效果；内容/考核与审批成本仍需逐案比较。')
    if validation_version>=2:
        sensitivity=[]
        for row in rows:
            before,after=row["baseline"],row["after"]
            added=row["extra_experiment_hours_if_all_offered_once"]
            for scenario,completion in (("pessimistic",0),("baseline",.5),("optimistic",1)):
                missing=added*(1-completion)
                practical=after["experiment_hours"]+after["practice_hours"]-missing
                sensitivity.append({"major":row["major"],"route":row["route"],"scenario":scenario,
                    "new_experiment_delivery_fraction":completion,"additional_experiment_hours_required":added,
                    "scheduled_hours":after["hours"],"delivered_hours_if_no_recovery":after["hours"]-missing,
                    "undelivered_hours_if_no_recovery":missing,
                    "theory_hour_delta":after["theory_hours"]-before["theory_hours"],
                    "practical_hours_before":before["experiment_hours"]+before["practice_hours"],
                    "practical_hours_delivered":practical,
                    "practical_hour_delta":practical-before["experiment_hours"]-before["practice_hours"],
                    "practical_share_of_original_total":practical/before["hours"] if before["hours"] else None,
                    "learning_gain":None,"employment_gain":None,"starting_salary_gain":None})
        result["implementation_validation"]={"version":2,"rows":sensitivity,
            "unit":"同一组列示课程、每门一个教学班开出一次；不是学生实际修读总量或四年毕业生效果。",
            "assumptions":[{"name":"新增实验执行比例","values":[0,.5,1],"origin":"declared_stress_assumption_not_estimated_probability",
                "meaning":"悲观/基准/乐观仅是压力标签，0/50/100%不是经验估计、概率或预测区间；现有其他教学按原计划执行。"},
                {"name":"实施资源前提","meaning":"本表仅在新增实验课时预算满足时讨论；机位、师资、适用年级与排课须另行确认。未满足时不能实施结构调整。"},
                {"name":"未完成课时","meaning":"理论已按方案调减、新增实验未交付且尚未补课时，必须列示教学缺口，不能仍声称总教学量守恒。"}],
            "policy":"资源门未通过先保持原学时结构；已批准试点若新增实验未完成，记录缺口并安排补课或经教学审批恢复原理论组织。不能靠重新命名学时消除缺口。",
            "interpretation":"可量化的是拟议教学供给与实施不足风险。仅在实验按计划完成的条件下，理论转实验增加实践性教学机会；这不是学生能力、就业率或起薪提高的证据。三情景包含零交付和不利结果，不自动宣布方案优于现状。"}
    return result


def implementation_markdown(comparison):
    validation=comparison.get("implementation_validation")
    if not validation:return []
    lines=[validation["unit"],"",
        "情景假设：新增实验完成比例为0%/50%/100%，分别标为悲观/基准/乐观。它们是声明的压力条件，不是概率、经验估计或预测区间；所有情景的课程动作和其他教学条件一致。", "",
        "|专业|情景|相对现状理论变化|已交付实验及实践|相对现状实践变化|未补回教学缺口|", "|---|---|---:|---:|---:|---:|"]
    names={"pessimistic":"悲观 · 0%","baseline":"基准 · 50%","optimistic":"乐观 · 100%"}
    for r in validation["rows"]:
        if r["route"]=="balanced_practice":
            lines.append(f"|{r['major']}|{names[r['scenario']]}|{r['theory_hour_delta']:g}|{r['practical_hours_delivered']:g}|{r['practical_hour_delta']:g}|{r['undelivered_hours_if_no_recovery']:g}|")
    lines += ["", "单位均为课时；已交付量是条件计算值。对照为同组原课程、原学时结构；原有实验/实践不计作新增收益。实验和实践分别按原件记录，不因合列展示而改名。", "",
              "资源前提：新增实验课时预算须先通过前述0/8/16条件，且师资、机位、排课、先修与教学审批另行确认。若原候选没有增加实验学时，三情景自然相同，不制造教学量提升。", "",
              validation["policy"],"",validation["interpretation"],""]
    return lines
