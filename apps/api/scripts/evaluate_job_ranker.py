"""Paired ranking replay. Reads only explicitly authorized, frozen, de-identified JSONL."""
import argparse
import json
import sys
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.schemas.recommendations import RecommendationItem
from app.services.job_ranker import VERSION, rank


class Job(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=r"^[a-f0-9]{32,64}$")
    title: str = Field(min_length=1, max_length=150)
    skills: list[str] = Field(max_length=100)
    coverage: float | None = Field(ge=0, le=100)
    label: Literal["follow", "less"] | None
    marked_at: AwareDatetime | None


class Snapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    learner: str = Field(pattern=r"^[a-f0-9]{32,64}$")
    cutoff: AwareDatetime
    jobs: list[Job] = Field(min_length=1, max_length=150)


def replay(snapshot):
    # All candidate metadata, coverage and tie order must be frozen before cutoff.
    # Only the first later explicit choice for an initially unmarked item is a test label.
    jobs, positive, negative = [], set(), set()
    for j in snapshot.jobs:
        if (j.label is None) != (j.marked_at is None):
            raise ValueError("choice and timestamp must occur together")
        known = j.marked_at and j.marked_at < snapshot.cutoff
        jobs.append(RecommendationItem(job_id=j.key, title=j.title, company="", skills=j.skills,
                    reasons=[], match_score=j.coverage, preference=j.label if known else None))
        if j.label and not known:
            (positive if j.label == "follow" else negative).add(j.key)
    if len({j.job_id for j in jobs}) != len(jobs):
        raise ValueError("duplicate job in a snapshot")
    if not positive or not negative or not any(j.preference for j in jobs):
        return None
    jobs.sort(key=lambda j: -(j.match_score if j.match_score is not None else -1))
    for i, job in enumerate(jobs):
        job.baseline_index = i

    def concordance(ordered):
        positions = {job.job_id: i for i, job in enumerate(ordered)}
        return float(np.mean([positions[p] < positions[n] for p in positive for n in negative]))

    def personal(skills):
        return rank([j.model_copy() for j in jobs], [], use_skill_model=skills)[0]

    return [concordance(jobs), concordance(personal(False)), concordance(personal(True))]


def evaluate(snapshots):
    seen, rows = set(), []
    for sample in snapshots:
        if sample.learner in seen:
            raise ValueError("one snapshot per learner")
        seen.add(sample.learner)
        scores = replay(sample)
        if scores is not None:
            rows.append(scores)
    result = {"version": VERSION, "eligible": len(rows), "excluded": len(seen)-len(rows)}
    if not rows:
        return dict(result, status="insufficient_data")
    values = np.array(rows)
    result["pairwise_concordance"] = dict(zip(("resume", "lexical_personal", "full_personal"),
                                               values.mean(axis=0).round(6).tolist()))
    if len(rows) < 30:
        return dict(result, status="descriptive_only")
    delta = values[:, 2:] - values[:, :2]
    rng = np.random.default_rng(30)
    draws = [delta[rng.integers(len(rows), size=len(rows))].mean(axis=0) for _ in range(2000)]
    intervals = np.quantile(draws, [.025, .975], axis=0).T
    result["paired_95pct_full_minus_baseline"] = dict(zip(("resume", "lexical_personal"),
                                                         intervals.round(6).tolist()))
    return dict(result, status="both_intervals_positive" if np.all(intervals[:, 0] > 0) else "inconclusive")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        with args.file.open(encoding="utf8") as source:
            print(json.dumps(evaluate(Snapshot.model_validate_json(s) for s in source if s.strip()), indent=2))
    except ValueError:
        raise SystemExit("Invalid snapshot. Check anonymization, timestamps and unique IDs.") from None
