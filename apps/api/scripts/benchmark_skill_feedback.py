"""Replay feedback learning with masked skill combinations from a competition catalog."""
import argparse
from collections import Counter
import gzip
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.competition import skill_feedback as learning, skill_model
from app.competition.catalog import validate


def benchmark(market):
    ids = [s["id"] for s in market["skills"]]
    cells, _, _ = skill_model.training_cells(market, {})
    years = sorted(cells)
    if len(years) < 3:
        return {"status": "insufficient_years"}
    early = {y: cells[y] for y in years[:-2]}
    models = skill_model.fit(early, len(ids))
    if not models:
        return {"status": "insufficient_base"}
    model = models[None]
    guarded = model.total < skill_model.PARAMETERS["guard_below"] or skill_model._validation_guard(
        skill_model.evaluate(early, len(ids)), "pooled")
    supported = model.support >= skill_model.PARAMETERS["minimum_mentions"]
    seen = set()

    def sample(year):
        reviews, counts = [], Counter()
        for mask in sorted({mask for _, mask in cells[year]}):
            if mask in seen or mask.bit_count() < 2:
                continue
            seen.add(mask)
            counts["distinct_combinations"] += 1
            key = learning.fingerprint([ids, mask])
            observed = np.array([bool(mask & (1 << i)) for i in range(len(ids))])
            positive = np.flatnonzero(observed)
            target = positive[int(key[8:16], 16) % len(positive)]
            visible = observed.copy()
            visible[target] = False
            eligible = ~visible & supported
            visible &= supported
            if not visible.any():
                continue
            score = model.scores(visible.astype(float)[None, :], eligible, guard=guarded)["released"][0]
            pool = sorted(np.flatnonzero(eligible), key=lambda i: (-score[i], i))[:3 if guarded else 6]
            negatives = [i for i in pool if not observed[i]]
            if target not in pool or not negatives:
                continue
            negative = negatives[int(key[16:24], 16) % len(negatives)]
            reviews.append(learning.Review(key, tuple(ids[i] for i in np.flatnonzero(visible)),
                tuple(ids[i] for i in pool), ids[target], ids[negative]))
        counts["comparable_pairs"] = len(reviews)
        return reviews, dict(counts)

    feedback, feedback_counts = sample(years[-2])
    fitted = learning.train(feedback)
    future, future_counts = sample(years[-1])
    def accuracy(use_feedback):
        if not future:
            return None
        right = 0
        for row in future:
            order = fitted.order(row.anchors, row.candidates) if use_feedback else row.candidates
            right += order.index(row.preferred) < order.index(row.other)
        return right / len(future)
    return {"base_years": years[:-2], "feedback_year": years[-2], "future_year": years[-1],
            "feedback": feedback_counts, "validation": fitted.metrics, "future": future_counts,
            "future_base_pair_accuracy": accuracy(False), "future_served_pair_accuracy": accuracy(True)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    args = parser.parse_args()
    raw = args.catalog.read_bytes()
    pack = validate(json.loads(gzip.decompress(raw) if raw.startswith(b"\x1f\x8b") else raw))
    print(json.dumps({p: benchmark(m) for p, m in {"digital": pack["market"],
          **pack.get("market_profiles", {})}.items()}, indent=2, allow_nan=False))
