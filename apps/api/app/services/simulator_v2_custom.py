"""Editable task contracts with fixed, inspectable capability rubrics."""
from copy import deepcopy

ABILITIES = {
    "C-REASON": {"label": "信息分析", "anchors": ["把假设当作事实或忽视已给矛盾", "区分事实和假设，提出基本分析", "比较解释、检验假设，说明结论的边界"]},
    "C-EVIDENCE": {"label": "证据核验", "anchors": ["在明确缺乏材料时仍把个人声明当已证实", "指出待补证据，区分自述和材料", "建立可追溯的支撑链，说明冲突、未知和补证办法"]},
    "C-PLAN": {"label": "行动规划", "anchors": ["方案明确违反已给期限、资源或依赖", "安排步骤和资源，发现主要限制", "说明顺序、资源、交付、失败判据和备选方案"]},
    "C-COMM": {"label": "表达说服", "anchors": ["用无依据的保证或明显误导代替解释", "向目标对象清楚表达观点和依据", "根据对象组织论证，回应异议，区分承诺和未知"]},
    "C-COLLAB": {"label": "协作协调", "anchors": ["明确忽视已知参与者限制或单方强加安排", "考虑分工、交接和共同目标", "说明分歧处理、责任边界、确认机制和卡点替代方案"]},
    "C-REFLECT": {"label": "学习复盘", "anchors": ["在已给反例面前仍直接断言经验普遍有效", "识别做法和结果，提出改进点", "对照依据定位原因，设计可检验改进并说明迁移限制"]},
}
FORMATS = {"case": "案例拆解", "dialogue": "角色对话", "plan": "行动方案"}
DIFFICULTIES = {"foundation": "基础：聚焦一个具体问题", "applied": "进阶：处理多项已给约束", "stretch": "挑战：比较方案并回应异议"}


def catalog():
    return {"abilities": [{"id": key, **deepcopy(value)} for key, value in ABILITIES.items()],
            "formats": FORMATS, "difficulties": DIFFICULTIES}


def custom_spec(request):
    config = request.custom_training
    material = "【用户定制任务；材料未经外部真实性认证】\n训练目标：" + request.goal.strip()
    if config.brief.strip(): material += "\n情境：" + config.brief.strip()
    if config.material.strip(): material += "\n用户提供的材料：\n" + config.material.strip()
    if config.constraints.strip(): material += "\n已给约束：" + config.constraints.strip()
    material += "\n缺失的数据与事实需要澄清，不能自行补成真实信息。"
    role = config.audience.strip() or {"case": "分析教练", "dialogue": "对话伙伴", "plan": "任务协作教练"}[config.format]
    task = {"case": "先提出你的判断，说明依据，以及还缺哪些信息。",
            "dialogue": "请把我当作你的沟通对象，先给出你准备怎样开场。",
            "plan": "先给出你的第一版行动方案，说明步骤、资源与交付。"}[config.format]
    challenge = {"foundation": "先聚焦一个问题，说明一个具体做法。", "applied": "请同时核对已给的约束和需要澄清的信息。", "stretch": "请比较两种可行做法，并指出什么新证据会改变你的选择。"}[config.difficulty]
    opening = f"这次围绕「{request.goal.strip()}」练习。{task}{challenge}"
    return {"title": config.title.strip() or "我的定制训练", "npc_role": role,
            "version": "custom-1", "criteria": {key: deepcopy(ABILITIES[key]) for key in config.focus},
            "public_material": material, "opening": opening}


def transfer_material(snapshot):
    original = snapshot.get("custom_training", {})
    constraint = "【新增的合成练习条件，不是现实事实】原有条件保持不变；现在需要在输出前增加一次由另一位参与者提出异议的核对。"
    if original.get("difficulty") == "stretch":
        constraint += "请比较两个可行方案，指出什么新证据会让你改变选择。"
    else:
        constraint += "请说明你会确认什么信息，以及原方案需要怎样调整。"
    return snapshot["materials"][0]["text"] + "\n" + constraint
