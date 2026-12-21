"""Auditable demand subsets, not complete labor markets or trained taxonomies."""

PROFILES = {
    "materials": {
        "id": "materials", "label": "材料研发、工艺与检测岗位专项",
        "majors": ["材料科学与工程"],
        "title_pattern": r"材料(?:研发|研究|工程|开发|测试|检测)|材料科学|复合材料|高分子|金属材料|无机非金属|材料工艺|热处理|表面处理|冶金|腐蚀|失效分析|涂层|焊接工艺|电池材料",
        "generic_pattern": r"工艺工程师|研发工程师|检测工程师|实验工程师",
        "body_pattern": r"材料科学|高分子|复合材料|金属材料|材料工程|冶金|热处理|材料性能",
        "exclude_title_pattern": r"销售|采购|营销|商务|招聘|人力资源",
        "families": ["材料研发", "工艺与制造", "表征与质量", "其他材料技术"],
        "family_patterns": [(0, r"研发|研究|开发"), (1, r"工艺|制造|热处理|焊接|表面处理"), (2, r"检测|测试|质量|表征|失效")],
        "skills": [
            ("materials", "材料科学", r"材料科学|材料工程|材料学"),
            ("polymer", "高分子", r"高分子|聚合物"), ("composites", "复合材料", r"复合材料"),
            ("metals", "金属材料", r"金属材料|合金|冶金"), ("ceramics", "陶瓷与无机材料", r"陶瓷|无机非金属"),
            ("heat_treatment", "热处理", r"热处理"), ("mechanical_properties", "力学性能", r"力学性能|拉伸|疲劳|断裂"),
            ("characterization", "材料表征", r"材料表征|显微|\bsem\b|\btem\b|\bxrd\b"),
            ("process", "工艺设计", r"工艺设计|工艺开发|工艺优化"), ("corrosion", "腐蚀与防护", r"腐蚀|防腐|表面处理"),
            ("simulation", "仿真与计算", r"仿真|有限元|\babaqus\b|\bansys\b|分子动力学"),
            ("experiment_design", "实验设计", r"实验设计|试验设计|\bdoe\b"),
            ("quality", "质量与标准", r"质量控制|质量管理|质量体系|检测标准|\biso\b"),
            ("data_analysis", "数据分析", r"数据分析|统计分析"), ("python", "Python", r"\bpython\b"),
            ("communication", "沟通", r"沟通"), ("teamwork", "团队协作", r"团队协作|团队合作"),
            ("english", "英语", r"英语|英文"), ("documentation", "技术文档", r"技术文档|实验报告|试验报告"),
        ],
    },
    "physical": {
        "id": "physical", "label": "光电、半导体与物理测试岗位专项",
        "majors": ["应用物理学"],
        "title_pattern": r"光学|光电|激光|半导体|物理|量子|光谱|光通信|微纳|传感器|薄膜|磁性|器件|芯片工艺",
        "generic_pattern": r"测试工程师|研发工程师|实验工程师|工艺工程师",
        "body_pattern": r"物理学|光学|光电|半导体物理|凝聚态|微电子|量子|固体物理",
        "exclude_title_pattern": r"销售|采购|营销|商务|招聘|人力资源|教师|助教|课程顾问",
        "families": ["光学与光电", "半导体与器件", "物理测试与实验", "其他物理技术"],
        "family_patterns": [(0, r"光学|光电|激光|光谱|光通信"), (1, r"半导体|器件|芯片|微纳|薄膜"), (2, r"测试|实验|检测|测量")],
        "skills": [
            ("optics", "光学", r"光学|光电"), ("laser", "激光", r"激光"),
            ("semiconductor", "半导体", r"半导体"), ("device", "器件与工艺", r"器件|芯片工艺|微纳加工|薄膜"),
            ("solid_state", "固体与凝聚态", r"固体物理|凝聚态"), ("quantum", "量子物理", r"量子"),
            ("electromagnetism", "电磁学", r"电磁|射频|微波"), ("electronics", "电子电路", r"模拟电路|数字电路|电子电路|电路设计"),
            ("instrument", "仪器与测量", r"仪器|测量|光谱|示波器"),
            ("simulation", "仿真与计算", r"仿真|\bcomsol\b|\bzemax\b|\bcode ?v\b|\blumerical\b"),
            ("matlab", "MATLAB", r"\bmatlab\b"), ("python", "Python", r"\bpython\b"),
            ("data_analysis", "数据分析", r"数据分析|数据处理|统计分析"),
            ("experiment_design", "实验设计", r"实验设计|试验设计|\bdoe\b"),
            ("communication", "沟通", r"沟通"), ("teamwork", "团队协作", r"团队协作|团队合作"),
            ("english", "英语", r"英语|英文"), ("documentation", "技术文档", r"技术文档|实验报告|试验报告"),
        ],
    },
}

DIGITAL = {"id": "digital", "label": "软件与数字技术岗位专项", "majors": ["软件工程", "计算机科学与技术", "数学与应用数学"]}


def select_market(pack: dict, profile_id: str | None = None) -> dict:
    if profile_id in (None, "digital"):
        return pack["market"]
    market = pack.get("market_profiles", {}).get(profile_id)
    if market is None:
        raise ValueError("资料包没有该专业所需的岗位专项，不能套用其他专业需求")
    return market


def plan_profiles(plan: dict) -> list[str]:
    # Backward compatibility only for the two majors actually covered by old packs.
    return plan.get("market_profile_ids", ["digital"] if plan["major"] in DIGITAL["majors"] else [])
