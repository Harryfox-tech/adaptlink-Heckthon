"""Human-readable working proposal; observed facts, authored proposals and gates stay separate."""
from __future__ import annotations
from .research import market_query
from .case_comparison import implementation_markdown


def report(pack):
    c=pack["campus"];m=pack["market"];case=pack.get("case_analysis",{});f=case.get("followup_analysis",{})
    demand=market_query(m,{"start_year":2023,"end_year":2025})
    lines=["# 北航软件工程与计算机科学与技术：专业培养调整方案工作稿", "", "版本："+pack.get("built_at","2026-11-12")[:10]+"。状态：真实资料分析与方案工作稿，非学校已批准方案，非最终赛事提交。", "",
           "## 1. 研究对象与技术路线", "",
           "以北京航空航天大学普通本科软件工程为主案例，计算机科学与技术为对照，观察北京相关招聘、赛方政策及全国就业报告。软件工程采用2023/2024级方案；计算机采用新补的2024级完整扫描方案。双培资料不代替普通本科。", "",
           "链仔组织资料查询和平台操作；证据、统计、优化与回测各自可追溯。当前没有训练或微调新模型。扫描资料使用成熟OCR模型做本地推理；本轮真实分析包括规则统计、正式关联表提取、课程内容方案和简单趋势基线，不把这些包装成深度模型训练。", "",
           "## 2. 数据与质量", "",
           f"两类招聘源原始记录合计 {sum(s['raw_records'] for s in m['sources']):,} 条。在北京、{m['start_year']}—{m['end_year']}窗口内有 {m['counts']['city_window_raw']:,} 条；规则筛出 {m['counts']['eligible_before_dedup']:,} 条，精确去重后 {m['counts']['unique_ads']:,} 条，删除完全重复 {m['counts']['exact_duplicates']:,} 条。广告数不等于职位空缺或全市场需求。",
           f"2026年资料只到 {m['date_range'][1]}；主研究采用2023—2025年。原文索引共 {len(pack['corpus']):,} 个片段，保留原件指纹、页码、OCR标记和来源范围。", "",
           "| 专业 | 适用年级 | 有代码课程记录 | 原件声明最低毕业学分 |", "|---|---:|---:|---:|"]
    for p in c["plans"]+[p for p in c.get("comparison_plans",[]) if p["major"]=="计算机科学与技术"]:
        lines.append(f"| {p['major']} | {p['version']} | {len(p['courses'])} | {p['minimum_credits']:g} |")
    lines += ["", "课程记录包含限修/任修可选项，不将所有学分相加当作学生毕业要求。计算机扫描件的异常数字已对照原图修订并保存原OCR值；其余数字做分项学时守恒检查，不声称所有单元格经过独立人工认证。", ""]
    for p in c.get("comparison_plans",[]):
        for issue in p.get("source_conflicts",[]):lines.append(f"- {p['major']}原件物理第{issue['page']}页：{issue['observation']}")
    lines += ["", "## 3. 三维现状诊断", "", "### 3.1 技能结构与证据支撑", "",
              "招聘术语频率说明广告强调什么；课程—毕业要求表说明学校设计了哪些支撑关系。两者不是学生实际能力测量，不能把课名未出现某个工具直接解释为学生不会。", "",
              "| 查询口径 | 去重广告数 | 前12高频术语与全样本的集合重合指标 |", "|---|---:|---:|"]
    for row in f.get("demand_sensitivity",[]):
        j=row["top12_jaccard_to_all"]
        lines.append(f"| {row['label']} | {row['count']:,} | {j:.3f} |")
    lines += ["", f.get("demand_interpretation",""), "", "2023—2025年主口径的前12项术语如下。分母为同范围去重广告，一条广告可以包含多个术语，因此比例不可相加。", "",
              "|需求术语|提及广告数|同口径占比|", "|---|---:|---:|"]
    for s in demand["skills"][:12]:lines.append(f"|{s['label']}|{s['count']:,}|{s['share']:.2%}|")
    lines += ["", "这给出课程内容复核的优先线索。它不直接产生课程缺失率：未取得完整当年课程内容与学生独立作答前，不能把标题差异定量包装为能力缺口。", "", "正式关联表整理如下。两院表格列示范围不同，关联行数不能当作培养质量排名。", "",
              "| 毕业要求 | 软件工程关联行 | 计算机关联行 |", "|---|---:|---:|"]
    a=c.get("association_matrix",{});b=next((p["association_matrix"] for p in c.get("comparison_plans",[]) if p.get("association_matrix")),{})
    bm={o["id"]:o for o in b.get("outcomes",[])}
    for o in a.get("outcomes",[]):lines.append(f"| {o['label']} | {o['mapped_rows']} | {bm[o['id']]['mapped_rows'] if o['id'] in bm else '未整理'} |")
    lines += ["", "软件工程原件物理第6—7页32行、79项勾选；计算机物理第6页16行、54项勾选。合并课程/类别行和名称差异保留，不强行匹配课程代码。", "",
              "### 3.2 培养方向", "",
              "软件工程正式方案已设智能工业软件与大数据分析、基础软件与新型平台软件、智能软件工程等方向。计算机正式方案以基础理论、系统能力、软件能力、数据科学四大核心模块组织专业必修，并鼓励个性化选修。两者不能机械当作同一种方向统计。",
              "因此调整重点是已有方向的课程衔接、项目验收和可核验成果，而非重复开设已有人工智能/大模型课程。计算机已经列有机器学习、云计算、大语言模型等课程。", "",
              "|规则岗位族|去重广告数|同口径占比|", "|---|---:|---:|"]
    for family in demand["families"]:lines.append(f"|{family['label']}|{family['count']:,}|{family['count']/demand['count']:.2%}|")
    lines += ["", "岗位族是本次规则分类；学校方向和岗位族不存在一一对应，不能按广告比例强制分流。可先讨论下列同学分选修组合，再由学生自愿选择；保留基础必修。", "",
              "|候选选修路径|限修组合|任修组合|组合学分|", "|---|---|---|---:|"]
    for path in case.get("pathways",[]):
        names=["、".join(x["name"] for x in group["courses"]) for group in path["groups"]]
        lines.append(f"|{path['label']}|{names[0]}|{names[1]}|{path['elective_credits']}|")
    lines += ["", "每组限修6学分与任修6学分；三条是替代路线，不相加为每人36学分。开课、先修、容量和适用年级待确认。", "", "### 3.3 规模与去向", "",
              "| 届别 | 专业 | 毕业人数 | 含升学去向落实 | 直接就业人数占毕业总数 |", "|---|---|---:|---:|---:|"]
    for r in c["school_outcomes"]:
        if r["major"] in ("软件工程","计算机科学与技术"):lines.append(f"| {r['cohort']} | {r['major']} | {r['graduates']} | {r['destination_rate']:.2%} | {r['employed_share']:.2%} |")
    lines += ["", "上述两届数据截止对应年份12月31日，不与其他年度全校数据拼接。升学比例较高，直接就业占比不能独立解释为就业表现差。现有全校规模、毕业生生源和北京大类计划不是两专业全国实际招生；不据此生成精确扩招人数。", "",
              "## 4. 课程体系与学时调整候选", "", "以下模块是本次提出的课程内容设计，不是声称已经在原大纲中存在。保留课程总学时和学分，并将理论/实验变化公开列出。是否开设、适用年级和资源安排须由教学方评审。", ""]
    for p in f.get("course_content_proposals",[]):
        before,after=p["before"],p["after"]
        lines += [f"### {p['major']} · {p['name']}（{p['course_id']}）", "",
                  f"原件依据：source_id `{p['source_id']}`，物理第{p['page']}页。原课程{before['credits']:g}学分、{before['hours']:g}总学时。",
                  f"分项学时（理论/实验/实践）：{before['theory_hours']:g}/{before['experiment_hours']:g}/{before['practice_hours']:g} → {after['theory_hours']:g}/{after['experiment_hours']:g}/{after['practice_hours']:g}。",
                  p["reason"], "", "| 拟议模块 | 教学形式 | 学时 |", "|---|---|---:|"]
        lines += [f"| {x['name']} | { {'theory':'理论','experiment':'实验','practice':'实践'}.get(x.get('hours_type'),'待分类')} | {x['hours']} |" for x in p["proposed_modules"]]
        lines += ["", "考核建议："+p["assessment"], ""]
    comparison=f.get("route_comparison")
    if comparison:
        lines += ["### 4.1 三条路线的同口径比较", "", comparison["comparison_unit"], "",
                  "|专业|路线|总学时|学分|理论/实验/实践|新增实验课时需求|", "|---|---|---:|---:|---|---:|"]
        for row in comparison["rows"]:
            a=row["after"]
            lines.append(f"|{row['major']}|{row['label']}|{a['hours']}|{a['credits']}|{a['theory_hours']}/{a['experiment_hours']}/{a['practice_hours']}|{row['extra_experiment_hours_if_all_offered_once']}|")
        lines += ["", "### 4.2 实验课时预算压力测试", "", comparison["resource_grid_origin"], "",
                  "|专业|路线|新增预算0课时|新增预算8课时|新增预算16课时|", "|---|---|---|---|---|"]
        for row in comparison["rows"]:
            checks=[r for r in comparison["resource_stress"] if r["major"]==row["major"] and r["route"]==row["route"]]
            states=["课时预算满足" if r["hour_budget_feasible"] else "课时预算不足" for r in checks]
            lines.append("|"+"|".join([row["major"],row["label"],*states])+"|")
        lines += ["", "单位假设：每门列示课程按一个教学班开出一次；选修参与人数未知。仅检验新增实验课时，不等于已通过师资、机位、先修和排课约束。", "", comparison["decision"], "", comparison["interpretation"], ""]
    lines += ["## 5. 方向分流与招生动态调整机制", "", f.get("admissions_mechanism",{}).get("rule",""), "",
              "学生先按兴趣、基础诊断与项目体验选择方向，允许复核转向；保留共同理论基础。三个既有选修组合仅是可讨论的路径，不设为学校既定分流比例。课程资源不足时优先缩小试点，不先承诺扩大培养规模。", ""]
    mechanism=f.get("admissions_mechanism",{})
    for control in mechanism.get("candidate_controls",[]):lines.append(f"- {control['name']}压力测试候选：{control['values']}，为分析方案参数，不是校方制度或已估计系数。")
    lines += ["", mechanism.get("current_recommendation",""), "", mechanism.get("cohort_note",""), "",
              "## 6. 效果验证：与调整动作对应的情景推演", "", "### 6.1 核心验证：教学供给与实施风险", "",
              "官网原题要求至少采用前后对比、反事实对比、情景推演中的一种；就业率、起薪、技能匹配度是指标示例，并非要求三项一律给出预测。本稿选择同课程、同总学时的三情景推演，先验证调整动作的可实施供给与不利边界，避免用无关的全国收入趋势证明课改有效。", ""]
    if comparison:lines += implementation_markdown(comparison)
    lines += ["### 6.2 补充参照：四年外部收入情景", ""]
    outlook=f.get("external_four_year_outlook",{})
    lines += [outlook.get("interpretation",""), "", "| 年份 | 上年值基线范围（元/月） | 漂移基线范围（元/月） |", "|---|---:|---:|"]
    for year in sorted({r["year"] for r in outlook.get("rows",[])}):
        cells=[]
        for method in ("last_value","drift"):
            values=[r["income_6m"] for r in outlook["rows"] if r["year"]==year and r["method"]==method]
            cells.append(f"{min(values):.0f}—{max(values):.0f}")
        lines.append(f"| {year} | {' | '.join(cells)} |")
    lines += ["", "以上区间来自相对基线的年度-5%/0/+5%压力情景，不是置信区间；同两折上比较基线的回测并非独立检验。", "",
              "### 6.3 就业指标的口径与后续扩展", "", "| 扩展指标 | 现有真实资料 | 后续处理 |", "|---|---|---|"]
    for g in f.get("metric_gates",[]):lines.append(f"| {g['requested']} | {g['available']} | {g['action']} |")
    lines += ["", "不为制造方案优势而给就业率或薪资加一个任意提升系数。保持现状与调整方案共享外部情景；只有明确了教学支持指标、届别和响应假设，才计算条件差异，并同时检验零响应情景。", "",
              "实施评估建议使用相同任务、相同评分标准与预先固定测试集；记录实施前后及可比较班级/专业。先报告能力证据与项目交付，再追踪毕业去向。缺少随机或可识别对照时，不把差异解释为因果收益。", "",
              "## 7. 风险与应对", ""]
    for r in case.get("risks",[]):lines.append(f"- **{r['name']}**：{r['response']}")
    lines += ["- **原表口径冲突与OCR误差**：保留原件、识别值、修订值和页码；有冲突的学分作区间复核，不擅改源文件。", "",
              "## 8. 可复核材料与完成边界", "",
              "本报告是工作稿，研究包包含真实统计、两专业课程、关联表、声明参数、原文定位和同版复算脚本。标准库复算重放资料包查询；完整原始CSV/PDF仍在赛事数据目录。",
              "当前已形成数据支持的课程供给/实施情景与可复算方案工作稿；独立课程—技能实测、教学与就业因果效果、人工签核及最终提交仍未完成。就业率/起薪扩展先确认口径，不以三项示例指标未齐阻塞本稿情景验证。PPT和视频按当前要求暂缓。当前没有训练新模型，也没有把工程测试数当作模型精度。", ""]
    if pack.get("supplement"):
        lines += ["## 9. 多专业输入扩展与适用边界", "", "以下扩展用于检验平台对新专业及培养类别的处理能力，不将本报告的软件/计算机结论推广为其他专业的结论。", "", "|新增专业|年级与类别|编码课程记录|对应需求专项|", "|---|---|---:|---|"]
        for p in c.get("comparison_plans",[]):
            if p["major"]=="计算机科学与技术":continue
            labels={"digital":"数字岗位（数学的专项路线）","materials":"材料研发/工艺/检测","physical":"光电/半导体/物理测试"}
            lines.append(f"|{p['major']}|{p['version']}级·{p['program_type']}|{len(p['courses'])}|{'、'.join(labels[k] for k in p.get('market_profile_ids',[]))}|")
        lines += ["", "数学方案原表重复列示的同代码同数值课程只保留一次，并保存重复位置；不合并普通班、强基班和实验班。英语、法学现有介绍、历史资料与去向摘录可检索，但缺指定年级的现行完整课程表时，不编造精确课程调整。", "", "材料专项在北京2021—2026年有567条去重广告，光电/半导体/物理测试专项有1215条。规则、来源和逐项去重计数均保存在研究包。专项可能重叠，不可相加推算整体市场；数学的数字岗位专项不代表数学专业全部就业或学术培养目标。", ""]
    return "\n".join(lines)
