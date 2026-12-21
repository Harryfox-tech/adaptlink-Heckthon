"""Build a deployment artifact containing skill parameters and aggregate metrics only."""
import argparse
import gzip
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.competition import catalog, skill_model as ridge, skill_pretrained as release


def train(pack):
    profiles = {}
    for profile, market in {"digital": pack["market"], **pack.get("market_profiles", {})}.items():
        standard = release.standard_market(profile)
        if release.vocabulary_id(standard) != release.vocabulary_id(market):
            raise ValueError(f"Unsupported deployment vocabulary in {profile}")
        cells, _, _ = ridge.training_cells(market, {})
        validation_year = max(cells)
        years = tuple(sorted(y for y in cells if y < validation_year))
        earlier = {y: cells[y] for y in years}
        ids = [s["id"] for s in market["skills"]]
        model = ridge.fit(earlier, len(ids))[None]
        guard = ridge._validation_guard(ridge.evaluate(earlier, len(ids)), "pooled")
        stats = ridge._evaluate(cells[validation_year], {None: model}, model, len(ids), None, False, guard=guard)
        if not stats:
            raise ValueError(f"Insufficient later evaluation data in {profile}")
        metrics = stats["methods"]
        assessment = {"year": validation_year, "n": stats["n"],
                      "hits_at_3": metrics["released"]["hits_at_3"], "mrr": metrics["released"]["mrr"],
                      "pair_hits_at_3": metrics["pair"]["hits_at_3"], "frequency_hits_at_3": metrics["frequency"]["hits_at_3"]}
        fitted = ridge.FittedSkillModel(model, ridge.model_fingerprint(earlier, ids), years, (min(years), max(years)), guard)
        profiles[profile] = release.encode(fitted, standard, assessment)
    return {"format": release.FORMAT, "algorithm": ridge.VERSION, "parameters": ridge.PARAMETERS, "profiles": profiles}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("--output", type=Path, default=release.WEIGHTS_PATH)
    args = parser.parse_args()
    raw = args.catalog.read_bytes()
    if raw.startswith(b"\x1f\x8b"):
        raw = gzip.decompress(raw)
    fitted = train(catalog.validate(json.loads(raw)))
    args.output.write_text(json.dumps(fitted, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({key: {"years": row["years"], "n_train": row["weights"]["total"], **row["assessment"]}
                      for key, row in fitted["profiles"].items()}, indent=2))
