from copy import deepcopy
from app.services.simulator_v2_tools import calculate_metrics, check_plan_constraints

SCENARIOS = {
    "job-project-defense": {
        "title": "项目经历答辩", "npc_role": "项目面试官", "version": "0.1",
        "criteria": {
            "J-METRIC": {"label": "指标推理", "anchors": [
                "混淆分母、相对变化和百分点",
                "完成核心计算，但口径或限制解释不完整",
                "正确区分相对变化与百分点，解释比较条件和因果边界"]},
            "J-EVIDENCE": {"label": "贡献与证据", "anchors": [
                "面对明确同期变化仍无依据地认定全部个人因果贡献",
                "能区分本人和团队动作，但支撑链尚不完整",
                "引用本人产出，区分相关与因果，说明未知及补证方式"]},
            "J-VERIFY": {"label": "验证方案", "anchors": [
                "方案缺比较对象或违反已给资源限制",
                "提出可行比较办法与数据需求，但执行边界不完整",
                "明确口径、比较方法、资源和失败判据并说明限制"]},
        },
        "public_material": "【合成教学材料，不是你的真实经历】简历声明：我让转化率提升了20%。基期1000次访问、100次转化；本期1000次访问、120次转化。你修改了表单，团队同期改变了流量来源，未做随机实验。验证条件：一周、不停止业务、可取得匿名汇总数据。",
        "opening": "先用这份教学材料练习：你会怎样解释转化率的变化？哪些成果可以归于你，哪些还需要证据？也可以补充你自己的经历，但请注明数据来源。",
        "transfer_material": "【独立复测·新材料】基期1000次访问、80次转化；本期1000次访问、110次转化。同期增加了营销投入。请独立解释数值变化，并设计一个不能停止业务的验证办法。",
    },
    "academic-team-plan": {
        "title": "小组课题推进", "npc_role": "课题队友", "version": "0.1",
        "criteria": {
            "A-PLAN": {"label": "约束规划", "anchors": [
                "忽略工作量或前置依赖冲突",
                "发现容量不足并做取舍，但分工或依赖仍未核对",
                "量化容量差额、取舍和依赖，指出待确认的个人时间窗口"]},
            "A-REASON": {"label": "研究推理", "anchors": [
                "编造缺失数据或把便利样本推广到所有学生",
                "说明样本局限与基础分析方法",
                "提出与问题一致的验证方法并区分可支持与不可支持的结论"]},
            "A-COLLAB": {"label": "协作决策", "anchors": [
                "明确违反队友已给时间限制且不处理",
                "按资源分工并约定交付",
                "明确交接、检查和卡点替代方案，随约束变化调整"]},
        },
        "public_material": "【合成教学任务】3名队友，每人本周最多6小时，周五截止。A设计问卷3人时；B收集样本6人时，依赖A；C分析6人时，依赖B；D报告5人时，依赖C。允许缩小细分分析范围，把C降为4人时，但须解释代价。个人可用时间段尚未确认。",
        "opening": "我们周五要交课题。请安排任务和分工，检查这份计划能否完成；遇到资源不足时说明你会怎样取舍。",
        "transfer_material": "【独立复测·新材料】2名队友各5小时。A设计2人时→B探索5人时→C汇报4人时。允许缩小B的探索范围节省1人时。请安排工作，并说明还需确认哪些条件。",
    },
}


def scenario(scenario_id: str) -> dict:
    return deepcopy(SCENARIOS[scenario_id])


def reference_check(scenario_id: str, transfer: bool = False) -> dict:
    if scenario_id == "job-project-defense":
        return calculate_metrics(80 if transfer else 100, 1000, 110 if transfer else 120, 1000)
    hours = [2,5,4] if transfer else [3,6,6,5]
    tasks = [{"id": str(i), "hours": h, "depends_on": [str(i-1)] if i else []} for i,h in enumerate(hours)]
    return check_plan_constraints(tasks, 10 if transfer else 18)
