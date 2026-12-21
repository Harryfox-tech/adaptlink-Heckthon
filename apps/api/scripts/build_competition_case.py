"""Compile supplied source material into an importable, account-scoped research pack."""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.competition.campus import build_campus
from app.competition.reference import build_reference, build_source_corpus
from app.competition.case_study import buaa_case, compiler_fingerprint
from app.competition.catalog import FORMAT, brief, encode, metadata, validate
from app.competition.prepare import write_json
from app.competition.case_report import report


def main():
    if hasattr(sys.stdout,"reconfigure"):sys.stdout.reconfigure(encoding="utf-8")
    parser=argparse.ArgumentParser()
    parser.add_argument("work",type=Path);parser.add_argument("campus",type=Path);parser.add_argument("output",type=Path)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    market=json.loads((args.output/"market.json").read_text(encoding="utf-8"))
    campus=build_campus(args.campus,args.output,progress=lambda *v:None)
    reference=build_reference(args.work,args.output)
    corpus=build_source_corpus(args.work,campus)
    pack={"format":FORMAT,"case_compiler_fingerprint":compiler_fingerprint(),"built_at":datetime.now(timezone.utc).isoformat(),"market":market,"campus":{k:v for k,v in campus.items() if k!="passages"},
          "reference":reference,"corpus":corpus,"case_analysis":buaa_case(campus,reference,market)}
    validate(pack)
    data=encode(pack)
    (args.output/"adaptlink-research.json.gz").write_bytes(gzip.compress(data,mtime=0))
    write_json(args.output/"catalog-metadata.json",metadata(pack))
    result=brief(pack,{"start_year":2023,"end_year":2025})
    write_json(args.output/"research-brief.json",result)
    (args.output/"专业培养调整方案工作稿.md").write_text(report(pack),encoding="utf-8")
    print(json.dumps({"pack_bytes":len(data),"summary":metadata(pack),"query_count":result["market"]["count"]},ensure_ascii=False),flush=True)


if __name__=="__main__":main()
