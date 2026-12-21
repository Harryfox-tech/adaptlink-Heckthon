"""Count-weighted self-supervised skill completion for sparse job records."""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np

from .research import market_selection

VERSION = "masked-skill-ridge-3"
PARAMETERS = {"keep": 0.75, "ridge": 0.01, "role_prior": 20, "pair_prior": 12, "minimum_mentions": 5,
              "blend_prior": 300, "guard_below": 500}
METHODS = ("frequency", "pair", "joint", "adaptive", "released")


def training_cells(market, scope):
    family = scope.get("family")
    # The chosen role conditions inference. Other roles train the shared weights.
    market_selection(market, scope)
    first, last, keep = market_selection(market, {**scope, "family": None})
    partial = set(market["partial_years"])
    cells = defaultdict(Counter)
    for row in market["facts"]:
        year, role, _, _, _, mask, _, _, count = row
        if year not in partial and keep(row):
            cells[year][role, mask] += count
    return dict(cells), family, (first, last)


def _batches(table, size, batch_size=1024):
    rows = sorted(table.items())
    shifts = np.arange(size, dtype=np.uint64)
    for start in range(0, len(rows), batch_size):
        batch = rows[start:start+batch_size]
        masks = np.array([mask for mask, _ in batch], dtype=np.uint64)
        counts = np.array([count for _, count in batch], dtype=np.float64)
        yield ((masks[:, None] >> shifts) & 1).astype(np.float64), counts


@dataclass(frozen=True)
class Model:
    coefficients: np.ndarray
    intercept: np.ndarray
    prior: np.ndarray
    pairs: np.ndarray
    support: np.ndarray
    blend_weight: float
    total: int

    def predict(self, visible):
        return self.intercept + visible @ self.coefficients

    def scores(self, visible, eligible, *, guard=False):
        valid = visible > 0
        pair = np.where(valid[:, :, None], self.pairs[None, :, :], 0).max(axis=1)
        pair[~valid.any(axis=1)] = self.prior
        joint = self.predict(visible)
        adaptive = self.blend_weight * joint + (1-self.blend_weight) * pair
        if guard or self.total < PARAMETERS["guard_below"]:
            # Sparse-sample guard: keep the three supported pairwise candidates,
            # but let the trained model determine the order within this set.
            top = np.argsort(-np.where(eligible, pair, -np.inf), axis=1, kind="stable")[:, :3]
            kept = np.zeros_like(pair, dtype=bool)
            np.put_along_axis(kept, top, True, axis=1)
            released = np.where(kept, 2 + np.arctan(adaptive)/np.pi, pair)
        else:
            released = joint
        return {"frequency": np.broadcast_to(self.prior, visible.shape), "pair": pair,
                "joint": joint, "adaptive": adaptive, "released": released}


def fit(by_year, size, role_aware=False):
    """Fit E[(Y - intercept - dropout(Y) B)^2] + ridge with diag(B)=0."""
    groups = defaultdict(Counter)
    multi = 0
    for table in by_year.values():
        for (role, mask), count in table.items():
            groups[role if role_aware else None][mask] += count
            if mask.bit_count() >= 2:
                multi += count
    if multi < 60:
        return {}

    grams = {}
    for role, table in groups.items():
        gram = np.zeros((size, size))
        for x, weights in _batches(table, size):
            gram += x.T @ (x * weights[:, None])
        grams[role] = gram, sum(table.values())

    n = sum(total for _, total in grams.values())
    pooled = sum(gram for gram, _ in grams.values())
    support = pooled.diagonal()
    pooled_prior = support / n
    keep = PARAMETERS["keep"]
    # Exact expectation over independent feature masking. Off-diagonal terms use
    # keep squared, diagonals use keep. Center each role before sharing weights.
    design = np.zeros_like(pooled)
    for gram, total in grams.values():
        counts = gram.diagonal()
        design += keep**2 * (gram - np.outer(counts, counts) / total)
    design += np.diag(keep * (1 - keep) * support + PARAMETERS["ridge"] * n)
    precision = np.linalg.solve(design, np.eye(size))
    coefficients = -precision / (np.diag(precision)[None, :] * keep)
    np.fill_diagonal(coefficients, 0)

    prior_n = PARAMETERS["role_prior"]
    pair_n = PARAMETERS["pair_prior"]
    return {
        role: Model(
            coefficients=coefficients,
            intercept=(gram.diagonal() + prior_n * pooled_prior) / (total + prior_n)
                      - keep * (gram.diagonal() / total) @ coefficients,
            prior=(gram.diagonal() + prior_n * pooled_prior) / (total + prior_n),
            pairs=(gram + pair_n * pooled_prior[None, :]) / (gram.diagonal()[:, None] + pair_n),
            support=support,
            blend_weight=total / (total + PARAMETERS["blend_prior"]),
            total=n,
        )
        for role, (gram, total) in grams.items()
    }


def _evaluate(holdout, models, fallback, size, family, role_aware, *, guard=False):
    grouped = defaultdict(Counter)
    for (role, mask), count in holdout.items():
        if mask.bit_count() >= 2 and (family is None or family == role):
            grouped[role if role_aware else None][mask] += count
    n = sum(sum(m.values()) for m in grouped.values())
    if n < 30 or not models:
        return None
    hits, reciprocal = Counter(), Counter()
    indices = np.arange(size)
    for role, table in grouped.items():
        model = models.get(role, fallback)
        supported = model.support >= PARAMETERS["minimum_mentions"]
        for x, counts in _batches(table, size, batch_size=128):
            rows, targets = np.nonzero(x)
            observed = x[rows]
            observed[np.arange(len(rows)), targets] = 0
            visible = observed * supported
            weights = counts[rows] / x.sum(axis=1)[rows]
            eligible = (observed == 0) & supported
            scores = model.scores(visible, eligible, guard=guard)
            for method, score in scores.items():
                target_score = score[np.arange(len(rows)), targets][:, None]
                outranks = (score > target_score) | ((score == target_score) & (indices < targets[:, None]))
                rank = 1 + (outranks & eligible).sum(axis=1)
                known = supported[targets] & visible.any(axis=1)
                hits[method] += float(weights @ (known & (rank <= 3)))
                reciprocal[method] += float(weights @ (known / rank))
    return {"n": n, "methods": {method: {"hits_at_3": hits[method] / n, "mrr": reciprocal[method] / n}
                                for method in METHODS}}


def _validation_guard(folds, mode):
    for fold in folds[-2:]:
        methods = fold["results"][mode]["methods"]
        if methods["joint"]["hits_at_3"] + 1e-10 < methods["pair"]["hits_at_3"]:
            return True
    return False


def evaluate(by_year, size, family=None):
    """Two expanding-window holdouts. Pooled and known-role results use the same rows."""
    folds = []
    years = sorted(by_year)
    for year in years[max(1, len(years)-2):]:
        earlier = {y: table for y, table in by_year.items() if y < year}
        pooled = fit(earlier, size)
        if not pooled:
            continue
        role_models = fit(earlier, size, role_aware=True)
        results = {}
        guards = {}
        for mode, models in (("pooled", pooled), ("role", role_models)):
            guards[mode] = _validation_guard(folds, mode)
            metrics = _evaluate(by_year[year], models, pooled[None], size, family, mode == "role", guard=guards[mode])
            if metrics:
                results[mode] = metrics
        if results:
            seen = {mask for table in earlier.values() for _, mask in table}
            unseen = {key: count for key, count in by_year[year].items() if key[1] not in seen}
            folds.append({"year": year, "train_years": sorted(earlier),
                          "eligible_skills": int(np.count_nonzero(pooled[None].support >= PARAMETERS["minimum_mentions"])),
                          "holdout_total": sum(count for (role, _), count in by_year[year].items() if family is None or role == family),
                          "results": results,
                          "kept_baseline_candidates": {mode: guard or pooled[None].total < PARAMETERS["guard_below"] for mode, guard in guards.items()},
                          "unseen_combinations": {
                              "pooled": _evaluate(unseen, pooled, pooled[None], size, family, False, guard=guards["pooled"]),
                              "role": _evaluate(unseen, role_models, pooled[None], size, family, True, guard=guards["role"]),
                          }})
    return folds


def model_fingerprint(by_year, skills):
    raw = [VERSION, PARAMETERS, skills, [[year, role, mask, count]
           for year, table in sorted(by_year.items()) for (role, mask), count in sorted(table.items())]]
    return hashlib.sha256(json.dumps(raw, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


@dataclass(frozen=True)
class FittedSkillModel:
    model: Model
    training_id: str
    years: tuple
    window: tuple
    guard: bool
    mode: str = "pooled"
    folds: tuple = ()


def fit_scope(market, scope):
    by_year, family, window = training_cells(market, scope)
    ids = [s["id"] for s in market["skills"]]
    pooled = fit(by_year, len(ids))
    if not pooled:
        return None
    context = fit(by_year, len(ids), role_aware=True) if family is not None else {}
    mode = "role" if family in context else "pooled"
    folds = evaluate(by_year, len(ids), family)
    return FittedSkillModel(context.get(family, pooled[None]), model_fingerprint(by_year, ids),
                            tuple(sorted(by_year)), window, _validation_guard(folds, mode), mode, tuple(folds))


def predict(market, scope, mentions, *, feedback=None, review_pool=False):
    if not any(m["status"] != "非硬性要求" for m in mentions):
        market_selection(market, scope)
        return {"status": "no_anchor", "suggestions": []}
    return predict_fitted(market, fit_scope(market, scope), mentions, feedback=feedback, review_pool=review_pool)


def review_order(market, fitted, active, taken):
    ids = [s["id"] for s in market["skills"]]
    supported = fitted.model.support >= PARAMETERS["minimum_mentions"]
    visible = np.array([s in active for s in ids]) & supported
    if not visible.any():
        return (), ()
    eligible = [i for i, s in enumerate(ids) if supported[i] and s not in taken]
    mask = np.isin(np.arange(len(ids)), eligible)
    scores = fitted.model.scores(visible[None, :].astype(float), mask, guard=fitted.guard)["released"][0]
    limit = 3 if fitted.guard or fitted.model.total < PARAMETERS["guard_below"] else 6
    return tuple(s for i, s in enumerate(ids) if visible[i]), tuple(
        ids[i] for i in sorted(eligible, key=lambda i: (-scores[i], i))[:limit])


def predict_fitted(market, fitted, mentions, *, feedback=None, review_pool=False):
    ids = [item["id"] for item in market["skills"]]
    taken = {m["id"] for m in mentions}
    active = {m["id"] for m in mentions if m["status"] != "非硬性要求"}
    visible = np.array([skill in active for skill in ids], dtype=np.float64)
    if not visible.any():
        return {"status": "no_anchor", "suggestions": []}
    if fitted is None:
        return {"status": "insufficient_data", "suggestions": []}
    model, guard = fitted.model, fitted.guard
    visible[model.support < PARAMETERS["minimum_mentions"]] = 0
    if not visible.any():
        return {"status": "no_supported_anchor", "suggestions": []}
    anchors = np.flatnonzero(visible)
    eligible = [j for j in range(len(ids)) if ids[j] not in taken and
                model.support[j] >= PARAMETERS["minimum_mentions"]]
    eligible_mask = np.isin(np.arange(len(ids)), eligible)
    score = model.scores(visible[None, :], eligible_mask, guard=guard)["released"][0]
    removed = np.repeat(visible[None, :], len(anchors), axis=0)
    removed[np.arange(len(anchors)), anchors] = 0
    ablations = model.scores(removed, eligible_mask, guard=guard)["released"]
    guarded = guard or model.total < PARAMETERS["guard_below"]
    pool_size = 3 if guarded else 6
    base = sorted(eligible, key=lambda i: (-score[i], i))
    anchor_ids = [ids[i] for i in anchors]

    def ranked(order, context):
        if feedback is None or feedback.metrics["status"] != "active":
            return order
        pool = [ids[i] for i in order[:pool_size]]
        learned = feedback.order(context, pool)
        return [ids.index(skill) for skill in learned] + order[pool_size:]

    order = ranked(base, anchor_ids)
    removed_orders = []
    for anchor, without in zip(anchors, ablations):
        base_without = sorted(eligible, key=lambda k: (-without[k], k))
        removed_orders.append(ranked(base_without, [ids[a] for a in anchors if a != anchor]))
    active_feedback = feedback is not None and feedback.metrics["status"] == "active"
    suggestions = []
    for rank, j in enumerate(order[:3], 1):
        reasons = []
        for i, without, removed_order in zip(anchors, ablations, removed_orders):
            rank_without = removed_order.index(j) + 1
            value = rank_without - rank if active_feedback else float(score[j] - without[j])
            reasons.append({"id": ids[i], "contribution": value, "rank_without": rank_without})
        reasons.sort(key=lambda row: -abs(row["contribution"]))
        final_score = float(score[j])
        if active_feedback:
            final_score = feedback.score(anchor_ids, ids[j], base.index(j))
        suggestions.append({"id": ids[j], "score": final_score, "support": int(model.support[j]), "anchors": reasons[:3]})
    return {**({"review_candidates": [ids[i] for i in base[:pool_size]]} if review_pool else {}),
            **({"feedback_learning": feedback.metrics} if feedback is not None else {}),
            "status": "trained", "version": VERSION, "training_id": fitted.training_id,
            "years": list(fitted.years), "train_scope": list(fitted.window),
            "n": model.total,
            "mode": fitted.mode, "anchors": [ids[i] for i in anchors],
            "joint_weight": model.blend_weight,
            "rank_policy": "guarded" if guard or model.total < PARAMETERS["guard_below"] else "joint",
            "contribution_unit": "rank_positions" if active_feedback else "base_score",
            "suggestions": suggestions,
            "folds": list(fitted.folds)}


def planning_evidence(market, scope, focus, curriculum_rows, *, feedback=None, model_selection=None):
    """Give the planner bounded statistical hypotheses and course evidence to verify."""
    labels = {s["id"]: s["label"] for s in market["skills"]}
    if not set(focus) <= labels.keys() or len(focus) != len(set(focus)):
        raise ValueError("用于方案设计的技能必须来自当前专项词表且不可重复")
    mentions = [{"id": s, "status": "待判读"} for s in focus]
    result = (predict(market, scope, mentions, feedback=feedback) if model_selection is None else
              predict_fitted(market, model_selection.fitted, mentions, feedback=feedback))
    if result["status"] != "trained":
        return None
    diagnosis = {r["id"]: r for r in curriculum_rows}
    anchors = "、".join(labels[s] for s in result["anchors"])
    source = {"pretrained": "平台预训练参数", "adapted": "通过本账号留出验证的适配参数",
              "local": "本账号当前范围训练参数"}.get(model_selection.source if model_selection else "local")
    quotes = [f"联合模型以{anchors}为输入，使用{source}，训练指纹{result['training_id']}。"]
    if model_selection and model_selection.adaptation.get("status") == "active":
        m = model_selection.adaptation
        quotes.append(f"本账号{m['holdout_year']}年留出{m['n']}条多技能招聘记录，基础参数前三命中率"
                      f"{m['base_hits_at_3']:.1%}，适配参数{m['adapted_hits_at_3']:.1%}。")
    if feedback is not None and feedback.metrics["status"] == "active":
        m = feedback.metrics
        quotes.append(f"候选顺序使用人工反馈排序模型{m['model_id']}。在{m['validation_n']}份独立留出的岗位上，"
                      f"成对排序一致率由{m['baseline_accuracy']:.1%}变为{m['candidate_accuracy']:.1%}。")
    for suggestion in result["suggestions"]:
        skill = suggestion["id"]
        row = diagnosis.get(skill)
        note = row["action"] if row else "当前培养诊断缺少对应记录"
        quotes.append(f"{labels[skill]}是联合模型提示核实的技能候选。培养侧下一步：{note}。")
    if result["folds"]:
        fold = result["folds"][-1]
        m = fold["results"][result["mode"]]
        quotes.append(f"{fold['year']}年留出{m['n']}条招聘信息，遮住术语后基础模型前三命中{m['methods']['released']['hits_at_3']:.2%}，单项共现{m['methods']['pair']['hits_at_3']:.2%}。")
    tag = hashlib.sha256(json.dumps([sorted(focus), quotes], ensure_ascii=False).encode()).hexdigest()[:16]
    return {"id": "joint_skills:" + tag, "kind": "derived_analysis", "quote": "\n".join(quotes), "quote_options": quotes,
            "notice": "模型候选可用于安排需求与培养证据核验。课程结构调整还需岗位原句和独立课程证据。"}
