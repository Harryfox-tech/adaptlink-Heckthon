"""Local CLI; source data and derived outputs stay outside the Git repository."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.competition.prepare import audit_document_text, business_summary, export_jobs, inventory, link_ocr_evidence, prepare_documents, profile_jobs, unpack_member, write_json


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="赛事原始包盘点、招聘流式核验/筛选与文档来源整理；不调用模型或写产品数据库")
    commands = parser.add_subparsers(dest="command", required=True)
    audit = commands.add_parser("inventory")
    audit.add_argument("root", type=Path)
    audit.add_argument("output", type=Path)
    unpack = commands.add_parser("unpack")
    unpack.add_argument("archive", type=Path)
    unpack.add_argument("member")
    unpack.add_argument("output", type=Path)
    profile = commands.add_parser("profile-jobs")
    profile.add_argument("csv", type=Path)
    profile.add_argument("--dataset", required=True)
    profile.add_argument("--output", type=Path, required=True)
    export = commands.add_parser("export-jobs")
    export.add_argument("--source", action="append", required=True, metavar="DATASET=CSV")
    export.add_argument("--years", nargs="+", required=True)
    export.add_argument("--cities", nargs="+", required=True, help="精确城市值，先查看全量 profile 中的取值")
    export.add_argument("--title-regex")
    export.add_argument("--output", type=Path, required=True)
    business = commands.add_parser("business-summary")
    business.add_argument("archive", type=Path)
    business.add_argument("output", type=Path)
    docs = commands.add_parser("documents")
    docs.add_argument("paths", type=Path, nargs="+")
    docs.add_argument("--output", type=Path, required=True)
    quality = commands.add_parser("audit-text")
    quality.add_argument("output", type=Path)
    linked = commands.add_parser("link-ocr")
    linked.add_argument("text_output", type=Path)
    linked.add_argument("ocr_roots", type=Path, nargs="+")
    args = parser.parse_args()
    progress = lambda *v: print("progress", *v, flush=True, file=sys.stderr)
    if args.command == "inventory":
        value = inventory(args.root)
        write_json(args.output, value)
        result = {"files": len(value["files"]), "archives": len(value["archives"]), "output": str(args.output)}
    elif args.command == "unpack":
        result = unpack_member(args.archive, args.member, args.output)
    elif args.command == "profile-jobs":
        result = profile_jobs(args.csv, args.dataset, args.output, progress)
        result = {"records": result["records"], "years": result["years"], "issues": result["issues"], "output": str(args.output)}
    elif args.command == "export-jobs":
        sources = []
        for source in args.source:
            dataset, separator, path = source.partition("=")
            if not separator or not dataset or not path:
                parser.error("--source 格式必须为 DATASET=CSV")
            sources.append((dataset, Path(path)))
        result = export_jobs(sources, args.output, years=set(args.years), cities=set(args.cities), title_pattern=args.title_regex, progress=progress)
    elif args.command == "business-summary":
        result = business_summary(args.archive, args.output)
        result = {"rows": result["aggregate_rows"], "sum_subjects": result["sum_subjects"], "output": str(args.output)}
    elif args.command == "audit-text":
        result = audit_document_text(args.output)
    elif args.command == "link-ocr":
        result = link_ocr_evidence(args.text_output, args.ocr_roots)
    else:
        paths = []
        for path in args.paths:
            paths.extend(sorted(p for p in path.rglob("*") if p.suffix.lower() in {".pdf", ".docx", ".doc"}) if path.is_dir() else [path])
        result = prepare_documents(paths, args.output, progress)
        result = {"documents": len(result["documents"]), "failures": len(result["failures"]), "output": str(args.output)}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
