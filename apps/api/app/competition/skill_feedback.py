"""Pairwise supervised reranking of the existing skill model's supported candidates."""
from __future__ import annotations

import hashlib
import json
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize
from scipy.sparse import csr_matrix
from scipy.special import expit
from scipy.stats import binomtest

VERSION = "skill-pairwise-logistic-1"
MIN_TRAIN, MIN_VALIDATION, MIN_CONTRIBUTORS = 24, 12, 3
BASE_STEP = 0.45
RIDGE = 2.0


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, separators=(",", ":"),
                                     sort_keys=True).encode()).hexdigest()


def document_key(text):
    return fingerprint("".join(unicodedata.normalize("NFKC", text).casefold().split()))


def holdout(document):
    # Assign a whole job description permanently, regardless of account or revised label.
    return int(document[:8], 16) % 5 == 0


@dataclass(frozen=True)
class Review:
    document: str
    anchors: tuple
    candidates: tuple  # frozen base order before applying any feedback
    preferred: str
    other: str


def _features(anchors, target):
    yield (target, ""), 1.0
    for anchor in anchors:
        yield (target, anchor), 1 / np.sqrt(len(anchors))


@dataclass
class Reranker:
    weights: dict
    metrics: dict

    def order(self, anchors, candidates):
        if self.metrics["status"] != "active":
            return list(candidates)
        return _order(self.weights, anchors, candidates)

    def score(self, anchors, target, base_index):
        return _score(self.weights, anchors, target, base_index)


def _score(weights, anchors, target, base_index):
    return float(sum(weights.get(key, 0) * value for key, value in _features(anchors, target)) - BASE_STEP * base_index)


def _order(weights, anchors, candidates):
    return [target for i, target in sorted(enumerate(candidates),
            key=lambda item: -_score(weights, anchors, item[1], item[0]))]


def snapshot(model):
    return {"metrics": model.metrics, "weights": [[target, anchor, w]
            for (target, anchor), w in sorted(model.weights.items())]}


def restore(value):
    return Reranker({(target, anchor): weight for target, anchor, weight in value["weights"]}, value["metrics"])


def comparison(challenger, incumbent, rows):
    def correct(model, row):
        order = model.order(row.anchors, row.candidates)
        return order.index(row.preferred) < order.index(row.other)

    counts = Counter((correct(incumbent, row), correct(challenger, row)) for row in rows)
    return counts[False, True], counts[True, False]


def promotion_test(wins, losses, n):
    p = float(binomtest(wins, wins + losses, .5, alternative="greater").pvalue) if wins + losses else 1.
    return (wins - losses) / n >= .03 and p <= .05, p


def _fit(rows):
    # log(1 + exp(-(base margin + w * (preferred features - other features))))
    index, columns, values, offsets, margins = {}, [], [], [0], []
    for row in rows:
        for skill, sign in ((row.preferred, 1), (row.other, -1)):
            for key, value in _features(row.anchors, skill):
                columns.append(index.setdefault(key, len(index)))
                values.append(sign * value)
        offsets.append(len(values))
        margins.append(BASE_STEP * (row.candidates.index(row.other) - row.candidates.index(row.preferred)))
    x = csr_matrix((values, columns, offsets), shape=(len(rows), len(index)))

    def objective(weights):
        margin = x @ weights + margins
        loss = np.logaddexp(0, -margin).sum() + RIDGE * (weights @ weights) / 2
        return loss, RIDGE * weights - x.T @ expit(-margin)

    fit = minimize(objective, np.zeros(len(index)), jac=True, method="L-BFGS-B")
    if not fit.success or not np.isfinite(fit.x).all():
        return None
    return {key: float(fit.x[i]) for key, i in index.items()}


def train(reviews):
    # Each job gets one vote. Disagreements between accounts do not become truth.
    groups = defaultdict(set)
    for row in reviews:
        groups[row.document].add(row)
    unique = [next(iter(group)) for _, group in sorted(groups.items()) if len(group) == 1]
    training = [r for r in unique if not holdout(r.document)]
    validation = [r for r in unique if holdout(r.document)]
    metrics = {"status": "collecting", "version": VERSION, "train_n": len(training),
               "validation_n": len(validation), "minimum_train": MIN_TRAIN, "minimum_validation": MIN_VALIDATION}
    baseline = Reranker({}, metrics)
    if len(training) < MIN_TRAIN or len(validation) < MIN_VALIDATION:
        return baseline
    weights = _fit(training)
    if weights is None:
        metrics["status"] = "baseline"
        return baseline
    changes = Counter()
    for row in validation:
        ranked = _order(weights, row.anchors, row.candidates)
        before = row.candidates.index(row.preferred) < row.candidates.index(row.other)
        after = ranked.index(row.preferred) < ranked.index(row.other)
        changes[before, after] += 1
    wins, losses = changes[False, True], changes[True, False]
    active, paired_p = promotion_test(wins, losses, len(validation))
    base = (changes[True, True] + losses) / len(validation)
    candidate = (changes[True, True] + wins) / len(validation)
    metrics.update(status="active" if active else "baseline", baseline_accuracy=base,
                   candidate_accuracy=candidate, wins=wins, losses=losses, paired_p=paired_p)
    if active:
        metrics["model_id"] = fingerprint([VERSION, BASE_STEP, sorted(weights.items())])[:16]
    return Reranker(weights if active else {}, metrics)
