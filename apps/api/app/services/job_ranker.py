"""Private recommendation from explicit choices. No text generation or shared student state."""
import logging
import re
import unicodedata
from collections import Counter
from functools import lru_cache

import numpy as np

from app.competition.skill_model import PARAMETERS
from app.competition.skill_pretrained import seed, standard_market
from app.services.simulator_v2_custom import ABILITIES
from app.schemas.recommendations import TrainingLink

VERSION = "job-kernel-v1"
NOISE = .75
logger = logging.getLogger(__name__)


def normalize(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


@lru_cache(maxsize=1)
def vocabulary():
    return [(s["label"], re.compile(s["pattern"], re.ASCII | re.I))
            for s in standard_market("digital")["skills"]]


def representation(jobs, *, use_skill_model=True):
    """Words handle unseen occupations. Learned skill completions affect similarity only."""
    features = []
    for job in jobs:
        title = normalize(job.title)
        explicit = {normalize(s) for s in job.skills if normalize(s)}
        terms = {"skill:" + s: 1.0 for s in explicit}
        for gram in set(title[i:i+2] for i in range(len(title))):
            terms["title:" + gram] = .45
        features.append(terms)
    frequencies = Counter(t for row in features for t in row)
    indices = {term: i for i, term in enumerate(sorted(frequencies))}
    # Build the lexical Gram matrix without an unbounded n_jobs × vocabulary allocation.
    vectors = []
    for row in features:
        v = {indices[t]: w * (1 + np.log((1 + len(jobs)) / (1 + frequencies[t]))) for t, w in row.items()}
        norm = sum(x*x for x in v.values())**.5 or 1
        vectors.append({t: x / norm for t, x in v.items()})
    lexical = np.eye(len(jobs))
    for i, a in enumerate(vectors):
        for j, b in enumerate(vectors[:i]):
            lexical[i, j] = lexical[j, i] = sum(w*b.get(t, 0.) for t, w in a.items())

    if not use_skill_model:
        return lexical, False
    try:
        fitted = seed("digital").fitted
    except (ValueError, KeyError, OSError):
        logger.warning("Skill weights unavailable. Using lexical kernel only.", exc_info=True)
        return lexical, False
    model = fitted.model
    words = vocabulary()
    texts = [" ; ".join(job.skills) for job in jobs]
    visible = np.array([[bool(pattern.search(text)) for _, pattern in words] for text in texts], dtype=float)
    supported = model.support >= PARAMETERS["minimum_mentions"]
    visible[:, ~supported] = 0
    # Infer associations over a blank context. Never label a predicted term as required.
    related = np.zeros_like(visible)
    for i, row in enumerate(visible):
        if not row.any():
            continue
        eligible = supported & (row == 0)
        estimates = model.scores(np.stack([row, np.zeros_like(row)]), eligible, guard=fitted.guard)
        lift = estimates["adaptive"][0] - estimates["adaptive"][1]
        order = np.argsort(-estimates["released"][0], kind="stable")
        keep = [k for k in order if eligible[k] and lift[k] > 0][:3]
        related[i, keep] = np.minimum(lift[keep], 1.)
    expanded = visible + .5 * related
    expanded /= np.maximum(np.linalg.norm(expanded, axis=1, keepdims=True), 1e-10)
    # Missing profile coverage must not reduce the confidence of lexical-only items.
    weight = .35 * visible.any(axis=1)
    base = np.sqrt(1 - weight)
    return lexical * np.outer(base, base) + (expanded @ expanded.T) * np.sqrt(np.outer(weight, weight)), bool(weight.any())


def posterior(kernel, labels):
    """Gaussian prior on latent preferences. Exact dual update, including LOO diagnostics."""
    n = len(kernel)
    idx = np.flatnonzero(labels)
    if not len(idx):
        return np.zeros(n), np.ones(n), "cold"
    train = kernel[np.ix_(idx, idx)] + NOISE * np.eye(len(idx))
    precision = np.linalg.solve(train, np.eye(len(idx)))
    alpha = precision @ labels[idx]
    cross = kernel[:, idx]
    variance = np.clip(np.diag(kernel) - np.sum((cross @ precision)*cross, axis=1), 0, 1)
    mode = "learning"
    if min(np.sum(labels > 0), np.sum(labels < 0)) >= 3:
        # Closed-form leave-one-out on this account's active labels. Not a future accuracy claim.
        loo_errors = alpha / np.diag(precision)
        if np.mean(loo_errors**2) >= 1:
            return np.zeros(n), np.ones(n), "guarded"
        mode = "personal"
    return np.clip(cross @ alpha, -1, 1), variance, mode


def evidence_for(job, tracks):
    # Match only explicit rubric labels. Never infer a technical skill from a general exercise.
    required = {normalize(s) for s in job.skills}
    matches = [t for t in tracks if t["scenario"] == "custom-challenge"
               and t["skill"] in ABILITIES and normalize(t["label"]) in required
               and t["estimate"] and t["independent"] >= 3]
    if not matches:
        return 0.
    track = max(matches, key=lambda t: (t["estimate"]["timeline"][-1]["date"], t["independent"]))
    estimate = track["estimate"]
    job.evidence = TrainingLink(label=track["label"], count=track["independent"],
                                url=estimate["timeline"][-1]["url"], difficulty=track["difficulty"])
    # Small, positive-only tie-break. Don't penalize students without training.
    return max(0, estimate["interval"][0] - 1.5) / 1.5


def rank(jobs, tracks, *, use_skill_model=True):
    for job in jobs:
        job.preference_effect = None
        job.exploration = False
        job.evidence = None
    labels = np.array([{"follow": 1., "less": -1.}.get(job.preference, 0.) for job in jobs])
    scores = np.array([(j.match_score or 0)/100 + .08 * evidence_for(j, tracks) for j in jobs])
    if not labels.any():
        return [jobs[i] for i in sorted(range(len(jobs)), key=lambda i: (-scores[i], jobs[i].baseline_index))], "cold", False
    kernel, learned = representation(jobs, use_skill_model=use_skill_model)
    mean, variance, mode = posterior(kernel, labels)
    delta = .32 * mean * np.sqrt(1 - variance)
    scores += delta
    for i, job in enumerate(jobs):
        if abs(delta[i]) >= .015 and not labels[i]:
            job.preference_effect = "up" if delta[i] > 0 else "down"
    # A saved job is always reachable. Reserve one place in six for a different direction.
    remaining = list(np.flatnonzero(labels == 0))
    result = [j for j in jobs if j.preference == "follow"]
    selected = []
    while remaining:
        explore = len(selected) % 6 == 5 and mode != "guarded" and len(remaining) > 1
        def utility(i):
            bonus = .15*variance[i] - .25*max(kernel[i, selected]) if explore else 0.
            return scores[i] + bonus, -jobs[i].baseline_index
        pick = max(remaining, key=utility)
        if explore and scores[pick] < max(scores[remaining]):
            jobs[pick].exploration = True
        selected.append(pick)
        remaining.remove(pick)
        result.append(jobs[pick])
    result.extend(j for j in jobs if j.preference == "less")
    return result, mode, learned
