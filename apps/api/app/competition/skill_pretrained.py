"""Load frozen skill weights and validate an account's candidate against them."""
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

from . import skill_model as ridge
from .market_profiles import DIGITAL, PROFILES
from .research import FAMILIES, vocabulary
from .skill_feedback import fingerprint

FORMAT = "adaptlink-skill-weights-1"
WEIGHTS_PATH = Path(__file__).with_name("skill_weights.json")
ARRAYS = ("coefficients", "intercept", "prior", "pairs", "support")
MIN_HOLDOUT = 60
MIN_COMBINATIONS = 12
MIN_LIFT = .01


def standard_market(profile):
    if profile == "digital":
        return {"skills": vocabulary(), "families": FAMILIES}
    if profile not in PROFILES:
        raise ValueError("这个岗位专项暂无平台预训练参数，请导入对应招聘资料。")
    spec = PROFILES[profile]
    return {"skills": [{"id": key, "label": label, "pattern": pattern, "bit": 1 << i}
                       for i, (key, label, pattern) in enumerate(spec["skills"])],
            "families": spec["families"]}


def vocabulary_id(market):
    return fingerprint([[(s["id"], s["label"], s.get("pattern")) for s in market["skills"]],
                        market["families"]])


def encode(fitted, market, assessment):
    model = fitted.model
    return {"vocabulary": vocabulary_id(market), "training_id": fitted.training_id,
            "years": list(fitted.years), "guard": fitted.guard, "assessment": assessment,
            "weights": {name: getattr(model, name).tolist() for name in ARRAYS}
                       | {"blend_weight": model.blend_weight, "total": model.total}}


@dataclass(frozen=True)
class Selection:
    fitted: ridge.FittedSkillModel | None
    source: str
    adaptation: dict
    assessment: dict | None = None

    def metadata(self):
        return {"source": self.source, "local_adaptation": self.adaptation, "seed_assessment": self.assessment}


@lru_cache(maxsize=1)
def _weights():
    file = json.loads(WEIGHTS_PATH.read_text(encoding="utf-8"))
    if file["format"] != FORMAT or file["algorithm"] != ridge.VERSION or file["parameters"] != ridge.PARAMETERS:
        raise ValueError("平台参数和当前技能模型版本不匹配。")
    return file["profiles"]


@lru_cache(maxsize=3)
def seed(profile):
    words = standard_market(profile)
    data = _weights()[profile]
    if data["vocabulary"] != vocabulary_id(words):
        raise ValueError("平台参数和当前岗位专项词表不匹配。")
    size = len(words["skills"])
    arrays = {name: np.array(data["weights"][name], dtype=float) for name in ARRAYS}
    for name, value in arrays.items():
        if value.shape != ((size, size) if name in ("coefficients", "pairs") else (size,)) or not np.isfinite(value).all():
            raise ValueError("平台技能参数文件不完整。")
        value.setflags(write=False)
    model = ridge.Model(**arrays, blend_weight=data["weights"]["blend_weight"], total=data["weights"]["total"])
    years = tuple(data["years"])
    fitted = ridge.FittedSkillModel(model, data["training_id"], years, (min(years), max(years)), data["guard"])
    return Selection(fitted, "pretrained", {"status": "not_evaluated"}, data["assessment"])


def _blend(base, local):
    weight = local.total / (local.total + ridge.PARAMETERS["blend_prior"])
    names = ("coefficients", "intercept", "prior", "pairs", "blend_weight")
    blended = {name: (1 - weight) * getattr(base, name) + weight * getattr(local, name) for name in names}
    # Verify the blended model with the same eligibility and guard it will serve.
    # Treat overlapping support conservatively because the packs may share historical ads.
    return ridge.Model(**blended, support=np.maximum(base.support, local.support), total=max(base.total, local.total))


def choose(profile, market, scope):
    if (profile in (DIGITAL["id"], *PROFILES) and
            vocabulary_id(market) == vocabulary_id(standard_market(profile))):
        base = seed(profile)
        if scope.get("end_year", market["end_year"]) >= max(base.fitted.years):
            return adapt(base, market, scope)
    return Selection(ridge.fit_scope(market, scope), "local", {"status": "different_scope"})


def adapt(base, market, scope):
    cells, family, _ = ridge.training_cells(market, scope)
    if family is not None:
        cells = {year: {key: count for key, count in table.items() if key[0] == family}
                 for year, table in cells.items()}
        cells = {y: t for y, t in cells.items() if t}
    cutoff = max(base.fitted.years)
    later = [year for year in cells if year > cutoff]

    def fallback(status, **metrics):
        return Selection(base.fitted, base.source, {"status": status, **metrics}, base.assessment)

    if not later:
        return fallback("needs_later_year", after_year=cutoff)
    year = max(later)
    holdout = {key: count for key, count in cells[year].items() if key[1].bit_count() >= 2}
    if sum(holdout.values()) < MIN_HOLDOUT or len({key[1] for key in holdout}) < MIN_COMBINATIONS:
        return fallback("insufficient_holdout", holdout_year=year, n=sum(holdout.values()))
    earlier = {y: table for y, table in cells.items() if y < year}
    ids = [skill["id"] for skill in market["skills"]]
    local = ridge.fit(earlier, len(ids)).get(None)
    if local is None:
        return fallback("insufficient_training", holdout_year=year)
    candidate = _blend(base.fitted.model, local)
    guard = base.fitted.guard

    def evaluate(model):
        score = ridge._evaluate(holdout, {None: model}, model, len(ids), None, False, guard=guard)
        return score["methods"]["released"]

    original, adjusted = evaluate(base.fitted.model), evaluate(candidate)
    metrics = {"holdout_year": year, "n": sum(holdout.values()), "combinations": len({key[1] for key in holdout}),
               "train_years": sorted(earlier), "base_hits_at_3": original["hits_at_3"],
               "adapted_hits_at_3": adjusted["hits_at_3"], "base_mrr": original["mrr"], "adapted_mrr": adjusted["mrr"]}
    if adjusted["hits_at_3"] - original["hits_at_3"] < MIN_LIFT or adjusted["mrr"] < original["mrr"]:
        return fallback("baseline", **metrics)
    years = tuple(sorted(set(base.fitted.years) | earlier.keys()))
    identifier = fingerprint([FORMAT, base.fitted.training_id, ridge.model_fingerprint(earlier, ids), guard])
    fitted = ridge.FittedSkillModel(candidate, identifier, years, (min(years), max(years)), guard)
    return Selection(fitted, "adapted", {"status": "active", **metrics}, base.assessment)
