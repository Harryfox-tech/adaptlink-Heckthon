"""Independent three-class support evaluation; test groups may not overlap training groups."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path


def evaluate(rows):
    required={"pair_id","group_id","split","actual","predicted"}
    if not rows or any(not required<=r.keys() for r in rows):raise ValueError("缺少 pair_id/group_id/split/actual/predicted")
    seen=set(); groups={"train":set(),"test":set()}; matrix=Counter()
    for row in rows:
        if not row["pair_id"] or row["pair_id"] in seen:raise ValueError("样本编号为空或重复")
        seen.add(row["pair_id"])
        if row["split"] not in groups or not row["group_id"]:raise ValueError("必须明确 train/test 与来源组")
        groups[row["split"]].add(row["group_id"])
        actual,predicted=float(row["actual"]),float(row["predicted"])
        if actual not in (0,.5,1) or predicted not in (0,.5,1):raise ValueError("标签只能是 0 / 0.5 / 1")
        if row["split"]=="test":matrix[actual,predicted]+=1
    if groups["train"] & groups["test"]:raise ValueError("训练与测试存在同源组交叉，评测停止")
    if not groups["test"]:raise ValueError("没有独立测试样本")
    classes=[]
    for label in (0,.5,1):
        tp=matrix[label,label]; fp=sum(n for (a,p),n in matrix.items() if p==label and a!=label);fn=sum(n for (a,p),n in matrix.items() if a==label and p!=label)
        precision=tp/(tp+fp) if tp+fp else 0;recall=tp/(tp+fn) if tp+fn else 0
        classes.append({"label":label,"support":tp+fn,"precision":precision,"recall":recall,"f1":2*precision*recall/(precision+recall) if precision+recall else 0})
    return {"test_count":sum(matrix.values()),"macro_f1":sum(c["f1"] for c in classes)/3,"classes":classes,
        "confusion":[{"actual":a,"predicted":p,"count":matrix[a,p]} for a in (0,.5,1) for p in (0,.5,1)],"notice":"未出现类别按 F1=0 计入；保持测试集冻结，词表与提示词调优不得查看测试标签。"}


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("csv");parser.add_argument("--output",required=True);args=parser.parse_args()
    with Path(args.csv).open(encoding="utf-8-sig",newline="") as file:result=evaluate(list(csv.DictReader(file)))
    Path(args.output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print("evaluation written",args.output)
