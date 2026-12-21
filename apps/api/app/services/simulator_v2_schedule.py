"""Checks a student's explicit work blocks, not a model-invented timetable."""
from decimal import Decimal


def describe_plan(plan):
    days=["周一","周二","周三","周四","周五"]
    lines=["我的计划：", "已选择缩小题目允许的范围。" if plan["reduced_scope"] else "保留原任务范围。", "取舍与交接说明："+plan["tradeoff"]]
    for item in plan["availability"]:
        lines.append(f"队友{item['person'][1:]}可用时间：{days[item['day']]} {item['start']:g}点至{item['end']:g}点。")
    for item in plan["blocks"]:
        lines.append(f"任务{item['task']}由队友{item['person'][1:]}安排在{days[item['day']]} {item['start']:g}点至{item['end']:g}点。")
    return "\n".join(lines)


def check_schedule(plan, transfer=False):
    required = dict(zip("ABC" if transfer else "ABCD", [2,5,4] if transfer else [3,6,6,5]))
    people = ["P1", "P2"] if transfer else ["P1", "P2", "P3"]
    capacity = 5 if transfer else 6
    if plan["reduced_scope"]:
        required["B" if transfer else "C"] -= 1 if transfer else 2
    issues = []
    windows = {person:[] for person in people}
    blocks = {person:[] for person in people}
    tasks = {task:[] for task in required}
    def interval(item):
        return Decimal(item["day"] * 24) + Decimal(str(item["start"])), Decimal(item["day"] * 24) + Decimal(str(item["end"]))
    for window in plan["availability"]:
        if window["person"] not in people:
            issues.append("当前任务没有这名队友：" + window["person"])
            continue
        windows[window["person"]].append(interval(window))
    for person in people:
        merged=[]
        for start,end in sorted(windows[person]):
            if merged and start <= merged[-1][1]: merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
            else: merged.append((start,end))
        windows[person]=merged
    for block in plan["blocks"]:
        person,task=block["person"],block["task"]
        if person not in people or task not in required:
            issues.append("工作安排使用了当前题目以外的队友或任务")
            continue
        start,end=interval(block)
        blocks[person].append((start,end,task))
        tasks[task].append((start,end))
        if not any(a <= start and end <= b for a,b in windows[person]):
            issues.append(f"{person} 的任务 {task} 不在已填写的可用时段内")
    assigned={}
    for person,items in blocks.items():
        assigned[person]=sum((end-start for start,end,_ in items),Decimal(0))
        if assigned[person] > capacity: issues.append(f"{person} 安排了 {assigned[person]} 小时，超过本题每人 {capacity} 小时上限")
        ordered=sorted(items)
        for previous,current in zip(ordered,ordered[1:]):
            if current[0] < previous[1]: issues.append(f"{person} 的任务时间重叠")
    previous=None
    for task,hours in required.items():
        duration=sum((end-start for start,end in tasks[task]),Decimal(0))
        if duration != hours: issues.append(f"任务 {task} 需要 {hours} 人时，已安排 {duration} 人时")
        if previous and tasks[previous] and tasks[task] and max(end for _,end in tasks[previous]) > min(start for start,_ in tasks[task]):
            issues.append(f"任务 {task} 在前置任务 {previous} 完成前开始")
        previous=task
    if not plan["availability"]: issues.append("尚未填写个人可用时段")
    if sum(required.values()) > len(people)*capacity: issues.append("任务总量超过本题团队容量，需要先明确取舍")
    return {"type":"student_schedule", "required_hours":sum(required.values()), "capacity_hours":len(people)*capacity,
            "assigned_hours":{person:float(hours) for person,hours in assigned.items()},
            "schedule_verified":not issues, "conflicts":list(dict.fromkeys(issues)),
            "limits":"仅核对学生填写的时段、工时上限、重叠和前置依赖；任务按可拆分人时计算，交接视为即时。时段真实性、工作效率和交付质量仍需确认。"}
