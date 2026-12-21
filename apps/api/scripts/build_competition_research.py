from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.competition.research import build_market


def main():
    if hasattr(sys.stdout,"reconfigure"):sys.stdout.reconfigure(encoding="utf-8")
    parser=argparse.ArgumentParser(description="从赛方招聘原件构建可复核研究统计，不要求学校就业数据")
    parser.add_argument("work",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--city",default="北京")
    parser.add_argument("--start-year",type=int,default=2021)
    parser.add_argument("--end-year",type=int,default=2026)
    args=parser.parse_args()
    result=build_market(args.work,args.output,city=args.city,start_year=args.start_year,end_year=args.end_year,progress=lambda *v:print(*v,flush=True))
    print(result["counts"],flush=True)


if __name__=="__main__":main()
