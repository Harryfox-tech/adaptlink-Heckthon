"""Evaluate an explicitly authorized, de-identified JSONL export, never a live database."""
import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.growth_model import VERSION, infer, rps


class Observation(BaseModel):
    # Input contract: one finalized, independent, unrevised observation per session/track.
    model_config = ConfigDict(extra="forbid")
    learner: str = Field(pattern=r"^[a-f0-9]{32,64}$")
    track: str = Field(pattern=r"^[a-f0-9]{32,64}$")
    task: str = Field(pattern=r"^[a-f0-9]{32,64}$")
    at: AwareDatetime
    level: int = Field(strict=True, ge=1, le=3)


def evaluate(observations, cutoff: datetime):
    if cutoff.tzinfo is None:
        raise ValueError("cutoff must include timezone")
    groups = defaultdict(list)
    for obs in observations:
        groups[obs.learner, obs.track].append(obs)
    errors = defaultdict(list)
    for (owner, _), group in sorted(groups.items()):
        seen, prior = set(), []
        for item in sorted(group, key=lambda r: (r.at, r.task)):
            if item.task in seen:
                continue
            seen.add(item.task)
            if item.at < cutoff:
                prior.append(dict(level=item.level, at=item.at, id=item.task, report="", url=""))
                continue
            if len(prior) >= 3:
                # Exactly one unseen target per track. Never refit on holdout labels.
                forecast = np.array(infer(prior, item.at)["forecast"])
                forecast /= forecast.sum()
                histogram = np.bincount([e["level"] for e in prior], minlength=4)[1:] + 1
                last = np.eye(3)[prior[-1]["level"] - 1]
                errors[owner].append([rps(p, item.level) for p in
                                      (forecast, histogram / histogram.sum(), last)])
            break
    result = {"model": VERSION, "cutoff": cutoff.isoformat(), "eligible_students": len(errors),
              "eligible_tracks": sum(map(len, errors.values()))}
    if not errors:
        return dict(result, status="insufficient_data")
    # Equal weight per student. Preserve correlation between a student's skill tracks.
    scores = np.array([np.mean(group, axis=0) for group in errors.values()])
    result["rps"] = dict(zip(("model", "frequency", "last"), scores.mean(axis=0).round(6).tolist()))
    if len(scores) < 30:
        return dict(result, status="descriptive_only")
    rng = np.random.default_rng(30)
    diff = scores[:, 1:] - scores[:, :1]
    draws = [diff[rng.integers(len(scores), size=len(scores))].mean(axis=0) for _ in range(2000)]
    intervals = np.quantile(draws, [.025, .975], axis=0).T
    result["paired_95pct_baseline_minus_model"] = dict(zip(("frequency", "last"), intervals.round(6).tolist()))
    return dict(result, status="both_intervals_positive" if np.all(intervals[:, 0] > 0) else "inconclusive")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--cutoff", type=datetime.fromisoformat, required=True)
    args = parser.parse_args()
    try:
        with args.path.open(encoding="utf-8") as source:
            data = (Observation.model_validate_json(line) for line in source if line.strip())
            print(json.dumps(evaluate(data, args.cutoff), indent=2))
    except ValueError:
        raise SystemExit("Check the timezone-aware cutoff and de-identified observation schema.") from None
