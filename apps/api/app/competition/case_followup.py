"""Real-case follow-up: source sensitivity, explicit teaching proposals and metric gates."""
from __future__ import annotations

from .research import market_query
from app.analysis.forecast import calibrate, prediction


def followup(campus, reference, market, decision_year=2026):
    scopes = [("全部相关广告", {}), ("上市公司来源", {"source": "listed"}), ("毕业生招聘来源", {"source": "graduate"}),
              ("学历原文含本科", {"bachelor_only": True}),
              ("毕业生来源且本科且应届表述", {"source": "graduate", "bachelor_only": True, "experience": 1}),
              ("最近完整观察年", {"start_year": 2025, "end_year": 2025})]
    comparisons = []
    baseline_top = None
    for label, fields in scopes:
        value = market_query(market, {"start_year": 2023, "end_year": 2025, **fields})
        top = [s for s in value["skills"] if s["count"]][:12]
        names = {s["id"] for s in top}
        if baseline_top is None:
            baseline_top = names
        union = baseline_top | names
        comparisons.append({"label": label, "scope": value["scope"], "count": value["count"], "top_terms": top,
                            "top12_jaccard_to_all": len(names & baseline_top) / len(union) if union else None})
    proposals = []
    ordinary = [max(campus["plans"], key=lambda p:p["version"]), *campus.get("comparison_plans", [])]
    settings = [
        ("软件工程", "B210032121", [("需求追踪与测试策略",8), ("自动化测试与缺陷复现",8), ("持续集成与交付管线",8), ("验收、风险与复盘",8)],
         {"theory_hours":16,"experiment_hours":16,"practice_hours":0},
         "从32理论学时调整为16理论+16实验；同校计算机软件测试技术现有16+16结构可作讨论参照，不代表自动具备开课容量。"),
        ("软件工程", "B210031011", [("企业需求、验收标准与分工",8), ("实现、版本记录与数据基线",32), ("测试、交付与安全检查",24), ("证据整理、展示与答辩",16)], None,
         "在既有80实践学时内组织端到端项目；强化可复现作品、个人贡献与交付证据，不额外增加学分。"),
        ("计算机科学与技术", "B060032041", [("问题定义与对照基线",4), ("系统实现与实验记录",12), ("正确性、性能与复现",8), ("成果展示与同行提问",8)], None,
         "复用实践与展示(2)的32实践学时；不再增加重复的通用实践课程。"),
        ("计算机科学与技术", "B060032068", [("模型原理与适用边界",8), ("数据、检索与系统集成",8), ("固定测试集与误差分析",8), ("安全、成本与结果复现",8)],
         {"theory_hours":16,"experiment_hours":16,"practice_hours":0},
         "现有课程已经覆盖大语言模型主题；候选调整是增加系统实验与独立评测，不是再新增同名课程。")]
    for major, code, modules, change, reason in settings:
        plan = next((p for p in ordinary if p["major"] == major), None)
        if plan is None:
            continue
        course = next((c for c in plan["courses"] if c["course_id"] == code), None)
        if course is None:
            raise ValueError("课程调整候选没有在当前普通本科方案中找到")
        if sum(h for _, h in modules) != course["hours"]:
            raise ValueError("拟议内容学时没有与原课程总学时对齐")
        before = {k:course[k] for k in ("credits","hours","theory_hours","experiment_hours","practice_hours")}
        after = {**before, **(change or {})}
        if sum(after[k] for k in ("theory_hours","experiment_hours","practice_hours")) != after["hours"]:
            raise ValueError("拟议分项学时不守恒")
        proposals.append({"major":major,"course_id":code,"name":course["name"],"before":before,"after":after,
                          "source_id":course["source_id"],"page":course["page"],"reason":reason,
                          "proposed_modules":[{"name":name,"hours":hours,"hours_type":("practice" if before["practice_hours"] else "theory" if i<2 else "experiment")} for i,(name,hours) in enumerate(modules)],
                          "origin":"analysis_proposal_not_existing_syllabus","status":"requires_teaching_review",
                          "assessment":"固定任务与验收标准、个人贡献日志、测试/实验记录、可运行作品、独立答辩；实施后再评价能力达成。"})
    history = sorted((r["cohort"],r["value"]) for r in reference["rows"] if r["metric"]=="income_6m" and r["group"]=="软件工程")
    fit=calibrate(history,False);data_year=history[-1][0];rows=[]
    if decision_year<data_year:raise ValueError("决策年不能早于已使用的最新观测届别")
    for year in range(decision_year+1,decision_year+5):
        horizon=year-data_year
        for method in ("last_value","drift"):
            base=max(0,prediction(history,year,method))
            for label,growth in (("pessimistic",-.05),("baseline",0),("optimistic",.05)):
                rows.append({"year":year,"method":method,"scenario":label,"external_annual_shock":growth,
                             "income_6m":base*(1+growth)**horizon})
    from app.competition.case_comparison import compare_routes
    return {"demand_sensitivity":comparisons,
            "route_comparison":compare_routes(proposals),
            "demand_interpretation":"不同来源、学历/经验规则和年份下的描述性敏感性；Jaccard只比较高频词集合，不是分类准确率、全市场代表性或独立评测。",
            "course_content_proposals":proposals,
            "admissions_mechanism":{"rule":"先核对统计总体与时点；以连续同口径去向、需求结构与可用资源联合复核。总规模先保持，分流优先自愿与小规模试点。只有新信号、资源可行和评审均通过才讨论增减，不能把广告数直接换算招生人数。",
                "candidate_controls":[{"name":"年度调整幅度上限","values":[0,.05,.10],"origin":"proposal_sensitivity_not_school_policy"},
                                      {"name":"连续观察窗口","values":[2,3],"origin":"proposal_sensitivity_not_school_policy"}],
                "current_recommendation":"暂不据2021/2022两届专业去向或2026地区大类计划提出软件工程/计算机专业精确扩招人数。招生资料已收，参数化机制继续推进。",
                "base_year":decision_year,"reference_last_cohort":data_year,"program_years":4,"new_admission_entry_year":decision_year+1,"first_new_admission_graduation_year":decision_year+5,
                "cohort_note":f"决策基准为{decision_year}年，{decision_year+1}入学新生按四年本科通常{decision_year+5}毕业；未来四年的存量毕业结果不能归因于其新招生人数调整，已经入学届别不追溯改写。课程试点另按适用年级记录。"},
            "external_four_year_outlook":{"metric":"全国软件工程毕业半年后月收入","unit":"人民币元/月","rows":rows,"backtests":fit,"decision_year":decision_year,"data_last_cohort":data_year,
                "assumptions":[{"name":"相对基线的外部年度冲击","values":[-.05,0,.05],"origin":"assumption","source":"分析压力测试范围，非市场增长率估计"}],
                "interpretation":f"以{data_year}届最新观测为数据基准，从{decision_year}决策年推演随后四年；两种趋势基线×三个声明冲击情景。不是置信区间、北航起薪或改革收益。没有证据支持课程方案改变收入，因此不凭空为方案加薪。"},
            "metric_gates":[{"requested":"就业率","available":"北航两届专业去向分类与含升学去向落实率","status":"definition_confirmation","action":"向赛方确认就业率分母及升学如何计入；两种原始比例均已保存，不混写。"},
                            {"requested":"起薪","available":"赛方全国毕业半年后月收入及招聘月薪","status":"definition_confirmation","action":"向赛方确认可否采用半年月收入作替代指标；当前不把两种收入直接改名起薪。"},
                            {"requested":"技能匹配度","available":"岗位术语、正式课程—毕业要求关联、部分旧版大纲","status":"validation_in_progress","action":"按固定任务、独立评分与原文证据核验。课程关联/主题匹配与学生实测能力分别报告。"}],
            "training":{"new_model_trained":False,"approach":"成熟模型可处理文本与组织工具；统计、约束和回测由程序执行。专项训练须先证明误差瓶颈与独立收益。"}}
