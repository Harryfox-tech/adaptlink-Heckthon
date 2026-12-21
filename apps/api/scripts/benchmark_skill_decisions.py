"""Replay the same market queries used by the organization workbench on a catalog."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.competition import catalog
from app.competition.market_profiles import plan_profiles


def benchmark(source, start, end):
    raw = source.read_bytes()
    pack = catalog.validate(json.loads(gzip.decompress(raw) if raw.startswith(b"\x1f\x8b") else raw))
    rows = []
    for plan in pack["campus"]["plans"] + pack["campus"].get("comparison_plans", []):
        for profile in plan_profiles(plan):
            scope = {"start_year": start, "end_year": end, "market_profile": profile,
                     "curriculum_source_id": plan["source_id"]}
            result = catalog.query(pack, scope)
            rows.append({"scope": scope, "recruitment_records": result["count"], "decision": result["decision"]})
    return {"input_sha256": hashlib.sha256(raw).hexdigest(), "catalog_digest": catalog.fingerprint(pack), "runs": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("--start", type=int, required=True)
    parser.add_argument("--end", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = benchmark(args.catalog, args.start, args.end)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf8")
