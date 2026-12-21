"""One-year forecasts and within-market skill associations from weighted posting cells."""
from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations
import re

from .market_profiles import PROFILES


def demand_movement(market, result):
    """Compare the latest two complete years in a fixed posting selection."""
    complete = [year for year in result["years"] if not year["partial"]][-2:]
    minimum = 30
    summary = {
        "status": "insufficient_data", "years": complete,
        "minimum_per_year": minimum, "skills": [],
        "notice": "同一筛选范围内的去重招聘信息术语提及比例。百分点变化用于安排复核，不能衡量招聘人数或直接推导招生规模。",
    }
    if len(complete) != 2 or complete[1]["year"] != complete[0]["year"] + 1:
        return summary
    if min(year["count"] for year in complete) < minimum:
        return summary

    earlier, later = complete
    masks = result["_year_masks"]
    changes = []
    for index, skill in enumerate(market["skills"]):
        before, after = [
            sum(count for bits, count in masks[year["year"]].items() if bits & (1 << index))
            for year in complete
        ]
        delta = (after * earlier["count"] - before * later["count"]) / (earlier["count"] * later["count"])
        if delta:
            changes.append({"id": skill["id"], "label": skill["label"], "before": before,
                            "after": after, "delta_pp": 100 * delta})
    changes.sort(key=lambda item: (-abs(item["delta_pp"]), item["id"]))
    return {**summary, "status": "available", "skills": changes[:8]}


def _forecast(years, partial, end, skills):
    # Require consecutive observed years at the cutoff; do not bridge missing cohorts.
    end_complete = end - 1 if end in partial else end
    history = []
    for year in range(end_complete, min(years, default=end_complete) - 1, -1):
        if year in partial or years.get(year, {}).get("total", 0) < 30:
            break
        history.append(year)
    history.reverse()
    result = {"years": history, "folds": [], "predictions": [], "target_year": None, "method": None}
    if len(history) < 3:
        return result

    def predict(train, method):
        first, last = years[train[-2]], years[train[-1]]
        if method == "last":
            return [last["skills"][s] / last["total"] for s in skills]
        if method == "pooled":
            return [(first["skills"][s] + last["skills"][s]) / (first["total"] + last["total"]) for s in skills]
        # Fit each term's annual share on year; equal year weights and ridge penalty
        # 2 * slope^2 in the summed squared-error objective, intercept unpenalized.
        window = train[-4:]
        center = sum(window) / len(window)
        denominator = 2 + sum((y-center)**2 for y in window)
        predicted = []
        for s in skills:
            rates = [years[y]["skills"][s] / years[y]["total"] for y in window]
            slope = sum((y-center)*rate for y, rate in zip(window, rates)) / denominator
            fitted = sum(rates)/len(rates) + (window[-1]+1-center)*slope
            predicted.append(min(1.0, max(0.0, fitted)))
        return predicted

    losses = {"last": 0.0, "pooled": 0.0, "ridge": 0.0}
    for index in range(2, len(history)):
        train, test = history[:index], history[index]
        chosen = min(losses, key=losses.get)  # ties use the last-year baseline
        actual = [years[test]["skills"][s] / years[test]["total"] for s in skills]
        errors = {}
        for method in losses:
            predicted = predict(train, method)
            errors[method] = sum(abs(x-y) for x, y in zip(actual, predicted)) / len(skills)
            losses[method] += errors[method]
        result["folds"].append({"year": test, "train_through": train[-1], "n": years[test]["total"],
                                "chosen": chosen, "mae": errors[chosen], "baseline_mae": errors["last"],
                                "pooled_mae": errors["pooled"], "ridge_mae": errors["ridge"]})
    chosen = min(losses, key=losses.get)
    result.update(target_year=end_complete+1, method=chosen, predictions=[
        {"id": s, "share": v} for s, v in zip(skills, predict(history, chosen))])
    return result


def market_signals(cells, vocabulary, partial, end):
    """cells maps (year, family, skill bit mask) to the number of matching postings."""
    ids = [s["id"] for s in vocabulary]
    cohorts = defaultdict(lambda: {"total": 0, "skills": Counter()})
    strata = defaultdict(lambda: {"total": 0, "skills": Counter()})
    masks = Counter()
    for (year, family, mask), n in cells.items():
        masks[mask] += n
        for group in (cohorts[year], strata[year, family]):
            group["total"] += n
            for i, skill in enumerate(ids):
                if mask & (1 << i):
                    group["skills"][skill] += n
    pairs = Counter()
    for mask, n in masks.items():
        for pair in combinations((s for i, s in enumerate(ids) if mask & (1 << i)), 2):
            pairs[pair] += n
    kept = []
    for (a, b), count in pairs.items():
        if count < 10:
            continue
        expected = sum(g["skills"][a] * g["skills"][b] / g["total"] for g in strata.values())
        if expected >= 5 and count > expected + 1e-9:
            kept.append({"a": a, "b": b, "count": count, "expected": expected, "lift": count / expected})
    kept.sort(key=lambda p: (-(p["count"]-p["expected"]), p["a"], p["b"]))
    return {"forecast": _forecast(cohorts, set(partial), end, ids), "pairs": kept[:10]}


def patterns(market):
    from .research import SKILLS
    profile = market.get("profile", {}).get("id", "digital")
    trusted = {s: p for s, _, p in PROFILES.get(profile, {}).get("skills", SKILLS if profile == "digital" else [])}
    return {s["id"]: re.compile(trusted.get(s["id"], re.escape(s["label"])), re.I | re.ASCII)
            for s in market["skills"] if s["label"].strip()}


def job_mentions(market, description):
    hits = []
    clauses = [s.strip() for s in re.split(r"[。；;，,！？!?\n]", description) if s.strip()]
    for skill, pattern in patterns(market).items():
        if skill == "javascript" and pattern.pattern == r"\bjavascript\b|\bjs\b":
            # The JS abbreviation can stand alone. Node.js is its own lexical anchor.
            pattern = re.compile(r"\bjavascript\b|(?<!\.)\bjs\b", re.I | re.ASCII)
        contexts = []
        for clause in clauses:
            match = pattern.search(clause)
            if not match:
                continue
            cues = []
            if re.search("不要求|无需|不强制|不必|不作要求", clause):
                cues.append("非硬性要求")
            if re.search("优先|加分|更佳", clause):
                cues.append("偏好")
            if re.search("必须|必备|硬性要求", clause):
                cues.append("必备")
            excerpt = clause[max(0, match.start()-24):match.end()+30]
            contexts.append((match.group(), excerpt, cues[0] if len(cues) == 1 else "待判读"))
        if contexts:
            statuses = {c[2] for c in contexts}
            hits.append({"id": skill, "term": contexts[0][0], "excerpt": contexts[0][1],
                         "status": contexts[0][2] if len(statuses) == 1 else "待判读"})
    return hits


def review_portfolio(mask_counts, candidates, budget=3):
    """Pick up to three evidence audits to cover the most distinct posting records."""
    pending = mask_counts.copy()
    chosen = []
    initial = {sid: sum(n for mask, n in pending.items() if mask & bit) for sid, bit in candidates}
    top = sorted(candidates, key=lambda item: (-initial[item[0]], item[0]))[:budget]
    baseline_mask = sum(bit for sid, bit in top if initial[sid])
    for _ in range(budget):
        if not candidates or not pending:
            break
        counts = {sid: sum(n for mask, n in pending.items() if mask & bit) for sid, bit in candidates}
        sid, bit = min(candidates, key=lambda item: (-counts[item[0]], item[0]))
        if not counts[sid]:
            break
        chosen.append({"id": sid, "additional": counts[sid]})
        pending = {mask: n for mask, n in pending.items() if not mask & bit}
    return {"budget": budget, "chosen": chosen, "covered": sum(c["additional"] for c in chosen),
            "baseline": [sid for sid, _ in top if initial[sid]],
            "baseline_covered": sum(n for mask, n in mask_counts.items() if mask & baseline_mask)}


def curriculum_decisions(pack, plan, market, result):
    """Link only to this plan's course codes, never borrow another school's syllabi."""
    signals = result["signals"]
    forecast = {p["id"]: p["share"] for p in signals["forecast"]["predictions"]}
    codes = {c["course_id"] for c in plan["courses"]}
    syllabus_codes = defaultdict(set)
    for item in pack["campus"].get("syllabi", []):
        syllabus_codes[item["source_id"]].update(codes.intersection(item.get("codes", [])))
    pages = [p for p in pack["corpus"] if p["kind"] == "case_syllabus" and syllabus_codes.get(p["source_id"])]
    campus = pack["campus"]
    matrix = plan.get("association_matrix") or (campus.get("association_matrix") if plan["major"] == campus["primary_major"] else None) or {}
    matrix_rows = [r for r in matrix.get("rows", []) if plan.get("source_id") and r.get("source_id") == plan["source_id"]]
    rules = patterns(market)
    rows = []
    for skill in result["skills"]:
        sid = skill["id"]
        if not skill["count"] or sid not in rules:
            continue
        pattern = rules[sid]
        titles = [c for c in plan["courses"] if pattern.search(c["name"])]
        outcomes = {o["id"]: o["label"] for o in matrix.get("outcomes", []) if o.get("label") and
                    (pattern.search(o["label"]) or (sid == "teamwork" and "团队" in o["label"]))}
        links = [r for r in matrix_rows if outcomes.keys() & set(r["outcome_ids"])]
        official = [{"course": r["name"], "outcomes": [outcomes[o] for o in r["outcome_ids"] if o in outcomes],
                     "source_id": r["source_id"], "page": r["page"]} for r in links[:2]]
        sources = []
        for page in pages:
            found = pattern.search(page["text"])
            if found:
                sources.append({"source_id": page["source_id"], "page": page["page"],
                                "course_ids": sorted(syllabus_codes[page["source_id"]]),
                                "quote": page["text"][max(0, found.start()-20):found.end()+32]})
                if len(sources) == 2:
                    break
        rows.append({"id": sid, "label": skill["label"], "observed": skill["share"],
                     "predicted": forecast.get(sid), "title_count": len(titles),
                     "title_example": {k: titles[0][k] for k in ("name","course_id","source_id","page")} if titles else None,
                     "mapped_rows": len(links), "official": official,
                     "syllabus": sources, "action": "核对同版大纲与考核任务" if sources else
                     "按毕业要求关联表抽查课程考核" if links else
                     "索取课程大纲并核对考核" if titles else "请专业负责人核查课程承接位置"})
    rows.sort(key=lambda r: (-(r["predicted"] if r["predicted"] is not None else r["observed"]), r["id"]))
    unresolved = {r["id"] for r in rows if not r["syllabus"] and not r["mapped_rows"]}
    candidates = [(s["id"], s["bit"]) for s in market["skills"] if s["id"] in unresolved]
    by_year = result["_year_masks"]
    all_masks = Counter()
    for counts in by_year.values():
        all_masks.update(counts)
    portfolio = review_portfolio(all_masks, candidates)
    bits = dict(candidates)
    portfolio["folds"] = []
    for fold in signals["forecast"]["folds"]:
        year = fold["year"]
        selected = review_portfolio(by_year[year-2] + by_year[year-1], candidates)
        mask = sum(bits[c["id"]] for c in selected["chosen"])
        top_mask = sum(bits[sid] for sid in selected["baseline"])
        held_out = by_year[year]
        portfolio["folds"].append({"year": year, "train_through": year-1, "n": sum(held_out.values()),
                                   "chosen": [c["id"] for c in selected["chosen"]], "baseline": selected["baseline"],
                                   "covered": sum(n for k, n in held_out.items() if k & mask),
                                   "baseline_covered": sum(n for k, n in held_out.items() if k & top_mask)})
    return {**signals, "review_portfolio": portfolio, "plan": {k: plan.get(k) for k in ("major", "version", "program_type", "source_id")},
            "course_priorities": rows}


def decision_evidence(decision, market):
    labels = {s["id"]: s["label"] for s in market["skills"]}
    forecast = decision["forecast"]
    quotes = [f"本次范围内共有{market['count']}条去重招聘信息。"]
    for pair in decision["pairs"][:3]:
        quotes.append(f"{labels[pair['a']]}与{labels[pair['b']]}共同出现于{pair['count']}条，按年份和岗位组分层独立时预期{pair['expected']:.1f}条，观察/预期为{pair['lift']:.2f}。")
    if forecast["folds"]:
        for fold in forecast["folds"]:
            quotes.append(f"{fold['year']}年留出检验：逐年选模的平均绝对误差为{100*fold['mae']:.2f}个百分点，沿用上年为{100*fold['baseline_mae']:.2f}个百分点。")
    else:
        quotes.append("当前范围缺少连续三个各至少30条记录的完整年份，暂停下一年提及率预测。")
    for row in decision["course_priorities"][:5]:
        prefix = (f"{forecast['target_year']}年预测提及率{row['predicted']:.1%}，" if row["predicted"] is not None else "")
        source = row["syllabus"][0] if row["syllabus"] else None
        detail = ("同码大纲线索见" + "、".join(source["course_ids"]) + f"（大纲原件{source['source_id']}第{source['page']}页，仍需核对版本及考核）") if source else "尚待补核同码大纲"
        official = f"该方案原件有{row['mapped_rows']}行映射至相关毕业要求，" if row['mapped_rows'] else ""
        quotes.append(f"{row['label']}：{prefix}所选方案有{row['title_count']}门课程标题命中，{official}{detail}。")
    portfolio = decision["review_portfolio"]
    if portfolio["chosen"]:
        names = "、".join(labels[x["id"]] for x in portfolio["chosen"])
        quotes.append(f"至多复核三项大纲证据时，按新增触达排序选择{names}，涉及{portfolio['covered']}条去重招聘信息；按单项频次选择涉及{portfolio['baseline_covered']}条。")
    if portfolio["folds"]:
        fold = portfolio["folds"][-1]
        quotes.append(f"固定本版培养方案的证据状态，用前两年招聘信息选核查项，在{fold['year']}年留出的{fold['n']}条记录中触达{fold['covered']}条，单项频次基线触达{fold['baseline_covered']}条。")
    return {"id": "skill_decision", "kind": "derived_analysis", "quote_options": quotes, "quote": "\n".join(quotes),
            "notice": "预测对象是同范围招聘信息中的术语提及率。技能共现是条件关联。复核顺序按当前样本计算，课程实施效果须另行观测。"}


def decision_markdown(market):
    decision = market["decision"]
    evidence = decision_evidence(decision, market)
    plan, scope = decision["plan"], market["scope"]
    lines = [f"# {plan['major']} · 岗位技能与培养诊断", "",
             f"{plan['version']}级 · {plan['program_type']} · {market['market_profile']['label']} · {scope['start_year']}—{scope['end_year']}年",
             "", "## 定量依据", "", *["- " + q for q in evidence["quote_options"]], "", evidence["notice"],
             "", "## 培养方案逐项核查", ""]
    for row in decision["course_priorities"]:
        lines.extend([f"### {row['label']}", "", f"本期提及率 {row['observed']:.2%}。{row['action']}。"])
        for link in row["official"]:
            lines.append(f"- 校方关联表 · {link['course']} → {'、'.join(link['outcomes'])} · 原件 {link['source_id']} 第 {link['page']} 页。")
        if row["title_example"]:
            c = row["title_example"]
            lines.append(f"- 标题命中 {row['title_count']} 门，例如 {c['name']}（{c['course_id']}），原件 {c['source_id']} 第 {c['page']} 页。")
        for link in row["syllabus"]:
            lines.append(f"- 同码大纲 · {link['quote']} · 原件 {link['source_id']} 第 {link['page']} 页。")
        lines.append("")
    return "\n".join(lines)
