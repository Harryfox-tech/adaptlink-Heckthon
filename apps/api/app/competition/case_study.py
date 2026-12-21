"""Offline, explicitly proposed elective pathways anchored to the supplied BUAA plan."""
from __future__ import annotations

from collections import Counter

from app.analysis.forecast import calibrate


def buaa_case(campus, reference, market=None):
    latest=next(p for p in campus["plans"] if p["version"]==2024 and p["program_type"]=="普通本科")
    courses={c["course_id"]:c for c in latest["courses"]}
    candidates=[("industrial","工业软件与数据",[104,107,108],[119,120,121]),
                ("intelligent","智能软件与安全",[110,111,112],[119,120,121]),
                ("delivery","系统工程与质量交付",[101,103,113],[116,119,121])]
    paths=[]
    for code,label,restricted,free in candidates:
        groups=[]
        for group,numbers in (("限修",restricted),("任修",free)):
            items=[courses[f"B210032{n:03}"] for n in numbers]
            credits=sum(c["credits"] for c in items)
            if credits!=6 or any(c["page"] not in (14,15) for c in items):raise ValueError("候选课程不符合原表选修分组，停止生成方案")
            groups.append({"label":group,"credits":credits,"courses":items})
        paths.append({"id":code,"label":label,"status":"proposed_not_school_approved","groups":groups,"elective_credits":12,
                      "constraint_checks":{"restricted_minimum_6":True,"free_minimum_6":True,"no_required_course_removed":True,"minimum_graduation_credits_unchanged":latest["minimum_credits"]},
                      "limitation":"仅组合原方案中现有选修课程；12 学分是两个选修组的组合，不是全部一般专业课或毕业学分。开课、先修、容量及分流比例待学校评审。"})
    history=sorted((r["cohort"],r["value"]) for r in reference["rows"] if r["metric"]=="income_6m" and r["group"]=="软件工程")
    fit=calibrate(history,False)
    result={"case_title":"北航普通本科软件工程 × 北京软件岗位","status":"evidence_research_and_draft","pathways":paths,
            "curriculum_comparison":{"from":2023,"to":2024,"minimum_credits_before":campus["plans"][0]["minimum_credits"],"minimum_credits_after":latest["minimum_credits"],
                                     "change_counts":dict(Counter(c["type"] for c in campus["course_changes"])),"note":"同名异码列为可能改码；新增/移出候选项仍需逐行复核，不能把代码迁移说成新增课程。"},
            "income_backtest":{"metric":"全国软件工程本科毕业半年后月收入","unit":"人民币元/月","population":"全国专业调查，不是北航起薪","fit":fit,
                               "interpretation":"四届数据仅形成两个一年期滚动回测；在同两折上选模型的结果偏乐观，不是独立测试，更不能证明四年预测或改革效果。"},
            "implementation":[{"year":1,"action":"确认课程对齐、教学证据与开课约束；小规模选修组合试点，记录基线。"},
                              {"year":2,"action":"在既定学分框架内实施选修组合；审核项目作业、过程数据和企业反馈。"},
                              {"year":3,"action":"复核方向分流与招生参数；用新增年度数据滚动评测、更新情景。"},
                              {"year":4,"action":"跟踪同口径届别去向与岗位匹配；区分旧生/新生影响，比较现状和方案情景。"}],
            "risks":[{"name":"先修与开课容量","response":"课程负责人确认先修和排课；人数上限按实际资源设置，当前不假定容量。"},
                     {"name":"需求样本偏差","response":"分来源、年份与经验口径报告；广告数不直接换算职位空缺或招生人数。"},
                     {"name":"学生适应与方向分流","response":"保留基础必修与方向选择；以诊断、项目考核和转向机制支持学生。"},
                     {"name":"效果归因不足","response":"预先约定指标、同口径基线与对照；外部趋势参照不替代真实改革跟踪。"}],
            "comparison_programs":[{"major":p["major"],"version":p["version"],"coded_rows":len(p["courses"]),"minimum_credits":p["minimum_credits"],"source_conflicts":p.get("source_conflicts",[])} for p in campus.get("comparison_plans",[]) if p["major"]=="计算机科学与技术" and p["program_type"]=="普通本科"],
            "remaining":["计算机普通本科完整方案已接收；保留扫描提取与原件学分口径差异，继续做两个专业的课程和培养方向对照。" if campus.get("comparison_plans") else "普通本科计算机科学与技术完整方案未提供；暂不使用双培替代。",
                         "现有招生摘录主要是全校、毕业生生源或地区大类计划；专业实际招生未确定前只输出参数化机制，不生成精确人数。",
                         "课程—技能证据需人工审核；标题检索不能作为语义准确率或教学覆盖评分。",
                         "四年就业/薪资/匹配情景需要确认基线、约束与响应参数；不能从两届学校去向或广告条数自动标定。",
                         "按最终分析整合方案报告、可复核数据脚本、五分钟内视频与答辩 PPT；本研究简报不是最终交付。"]}
    if market is not None:
        from .case_followup import followup
        result["followup_analysis"]=followup(campus,reference,market)
    return result


def compiler_fingerprint():
    """Identify the trusted code used to compile a case, without accepting uploaded code."""
    import ast
    import hashlib
    from pathlib import Path
    root=Path(__file__).parent
    pieces=[(root/name).read_bytes() for name in ("case_study.py","case_followup.py","case_report.py","case_comparison.py")]
    tree=ast.parse((root.parent/"analysis"/"forecast.py").read_text(encoding="utf-8"))
    pieces.extend(ast.unparse(n).encode() for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in {"prediction","calibrate"})
    return hashlib.sha256(b"\n\0\n".join(pieces)).hexdigest()
