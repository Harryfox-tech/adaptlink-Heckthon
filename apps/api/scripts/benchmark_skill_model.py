"""Evaluate the job skill completion model using time-ordered holdouts."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.competition import catalog, skill_model


def run(path: Path, start: int, end: int) -> dict:
    raw = path.read_bytes()
    pack = catalog.validate(json.loads(gzip.decompress(raw) if raw.startswith(b"\x1f\x8b") else raw))
    scope = {"start_year": start, "end_year": end}
    output = {}
    for profile, market in {"digital": pack["market"], **pack.get("market_profiles", {})}.items():
        cells, _, _ = skill_model.training_cells(market, scope)
        ids = [term["id"] for term in market["skills"]]
        fits = skill_model.fit(cells, len(ids), role_aware=True)
        output[profile] = {
            "training_id": skill_model.model_fingerprint(cells, ids),
            "training_counts": {year: sum(table.values()) for year, table in sorted(cells.items())},
            "skill_ids": ids,
            "roles": {role: {"name": market["families"][role], "intercept": fit.intercept.tolist(),
                             "prior": fit.prior.tolist(), "joint_weight": fit.blend_weight} for role, fit in fits.items()},
            "weights": next(iter(fits.values())).coefficients.tolist() if fits else None,
            "folds": skill_model.evaluate(cells, len(ids)),
        }
    return {"version": skill_model.VERSION, "parameters": skill_model.PARAMETERS, "scope": scope,
            "source_sha256": hashlib.sha256(raw).hexdigest(), "profiles": output}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("--start", type=int, required=True)
    parser.add_argument("--end", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    value = run(args.catalog, args.start, args.end)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf8")
