"""Standalone exported-task integrity and arithmetic check; no model inference."""
import hashlib
import json
import re
import unicodedata
from pathlib import Path


def candidate_location(candidate,path):
    if not path.startswith('/'):return None
    value=candidate
    try:
        for part in path[1:].split('/'):
            key=part.replace('~1','/').replace('~0','~')
            if isinstance(value,list):
                if not key.isdigit():return None
                value=value[int(key)]
            elif isinstance(value,dict):value=value[key]
            else:return None
        return value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,allow_nan=False)
    except (KeyError,IndexError,TypeError,ValueError):return None


def verify(root):
    def encode(value):
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in manifest.items():
        path = root / name
        if path.resolve().parent != root.resolve():
            raise ValueError("Unexpected file path")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("File checksum differs: " + name)
    context = json.loads((root / "input.json").read_text(encoding="utf-8"))
    result = json.loads((root / "result.json").read_text(encoding="utf-8"))
    if hashlib.sha256(encode(context)).hexdigest() != result["context_digest"]:
        raise ValueError("Input digest differs")
    if context.get('continuation'):
        baseline=result['iterations'][0]
        original=(baseline.get('generation_attempts') or [{'candidate':baseline['candidate']}])[0]['candidate']
        if baseline.get('generation_origin')!='retained_parent' or hashlib.sha256(encode(original)).hexdigest()!=context['continuation']['baseline_candidate_digest']:raise ValueError('Retained parent baseline differs from saved input')
    selected = result["selected_iteration"]
    if result.get('improvement'):
        same_content=selected is not None and result.get('selection_policy_version',0)>=4 and hashlib.sha256(encode(result['iterations'][selected-1]['candidate'])).hexdigest()==context.get('continuation',{}).get('baseline_candidate_digest')
        expected_state='no_eligible_candidate' if selected is None else 'baseline_retained' if result['iterations'][selected-1].get('generation_origin')=='retained_parent' or same_content else 'revised_candidate_selected'
        if not context.get('continuation') or result['improvement']['status']!=expected_state:raise ValueError('Improvement claim differs from actual retained/new candidate selection')
    if result.get("selection_policy_version") in (2,3,4):
        eligible=[]
        for i,item in enumerate(result["iterations"]):
            critique=item.get("quality_review",{}).get("review",{})
            if item["review"]["valid"] and (not result["content_review_required"] or (critique.get("valid") and not critique.get("blocking_issue_count"))):
                eligible.append((sum(c["verdict"]=="needs_revision" for c in critique.get("checks",[])),-i,i))
        expected=min(eligible)[2]+1 if eligible else None
        if selected!=expected:raise ValueError("Selected iteration differs from unresolved-revision policy")
        critique=result["iterations"][selected-1].get("quality_review",{}).get("review") if selected else None
        expected_resolution={"status":"no_eligible_candidate","remaining_revision_count":None,"remaining":[],"uncertainties":[],"origin":"model_critic_not_expert"}
        if selected:
            expected_resolution={**expected_resolution,"status":"not_reviewed"}
            if critique and critique.get("valid"):
                remaining=[c for c in critique["checks"] if c["verdict"]=="needs_revision"]
                expected_resolution.update(status="revision_remaining" if remaining else "no_actionable_revision",remaining_revision_count=len(remaining),
                    remaining=[{k:c[k] for k in ("criterion","explanation","suggestion")} for c in remaining],
                    uncertainties=[{k:c[k] for k in ("criterion","explanation")} for c in critique["checks"] if c["verdict"]=="insufficient_evidence"]
                        +([{"criterion":"prior_review","explanation":"上一版建议存有争议，未计为已修复："+r['explanation']} for r in critique.get('carried_issues',[]) if r['verdict']=='disputed'] if result['selection_policy_version']>=3 else [])
                        +([{"criterion":r['criterion'],"explanation":r['explanation']} for r in critique.get('unchanged_resolution_claims',[])] if result['selection_policy_version']>=4 else []))
        if result["content_resolution"]!=expected_resolution:raise ValueError("Content-resolution summary differs from saved critique")
    if selected is None:
        print("VERIFIED integrity; no selected valid proposal")
        return
    entry = result["iterations"][selected - 1]
    courses = {e["course_id"]: e for e in context["evidence"] if e["kind"] == "course"}
    evidence={e["id"]:e for e in context["evidence"]}
    def normalize(text):return re.sub(r"\s+","",unicodedata.normalize("NFKC",text))
    links=entry["candidate"].get("source_support",[])
    for link in links:
        source=evidence.get(link["evidence_id"],{})
        if not normalize(link["quote"]) or normalize(link["quote"]) not in normalize(source.get("quote","")):
            raise ValueError("Source quote cannot be located")
    if entry.get("quality_review"):
        quality=entry["quality_review"];raw=quality["assessment"];check=quality["review"]
        criteria={"scope","factual_support","curriculum_design","alternatives","validation","admissions_risk"}
        if not check["valid"] or check["blocking_issue_count"] or len(raw["checks"])!=6 or {c["criterion"] for c in raw["checks"]}!=criteria:
            raise ValueError("Selected model critique is incomplete or has blocking issues")
        defaults={'original_course_facts':[],'basis':'none','candidate_path':'','candidate_quote':''}
        normalized_checks=[{**{k:v for k,v in defaults.items() if any(k in x for x in check['checks'])},**c} for c in raw['checks']]
        if check["checks"]!=normalized_checks or check["summary"]!=raw["summary"]:
            raise ValueError("Saved critique differs from its assessment")
        resolutions=raw.get('carried_issues',[])
        if resolutions!=check.get('carried_issues',[]):raise ValueError('Saved carried issues differ from model assessment')
        requests={r['id']:r for r in context.get('continuation',{}).get('revision_requests',[])}
        if len({r['issue_id'] for r in resolutions})!=len(resolutions) or {r['issue_id'] for r in resolutions}!=requests.keys():raise ValueError('Carried issues are missing, duplicated or from another task')
        criteria_checks={c['criterion']:c for c in raw['checks']}
        unchanged_claims=[]
        for resolution in resolutions:
            prior=requests[resolution['issue_id']];location=candidate_location(entry['candidate'],resolution['candidate_path'])
            if not location or normalize(resolution['candidate_quote']) not in normalize(location):raise ValueError('Carried issue candidate quote cannot be located')
            if resolution['verdict']=='addressed' and normalize(resolution['candidate_quote']) in normalize(prior['original_value']):
                if result.get('selection_policy_version',0)<4:raise ValueError('Unchanged proposal cannot count as an addressed prior issue')
                unchanged_claims.append({'issue_id':resolution['issue_id'],'criterion':prior['criterion'],'explanation':'模型认为当前安排已满足旧建议，但引用原句未变，未计为本轮新增修复；该判断仍待内容核对。'})
            if resolution['verdict'] in ('still_open','insufficient_evidence') and criteria_checks[prior['criterion']]['verdict']=='supported':raise ValueError('Open carried issue cannot be marked supported')
        if result.get('selection_policy_version',0)>=4 and check.get('unchanged_resolution_claims')!=unchanged_claims:raise ValueError('Unchanged resolution claims must remain visible and cannot count as new repairs')
        for c in raw["checks"]:
            if not set(c["evidence_ids"])<=evidence.keys():raise ValueError("Critique cites unknown evidence")
            if c["quote"] and not any(normalize(c["quote"]) in normalize(evidence[i].get("quote","")) for i in c["evidence_ids"]):raise ValueError("Critique quotation cannot be located")
            if c["severity"]=="blocker":raise ValueError("Selected critique still contains a blocker")
            if context.get('critic_grounding_required'):
                if c.get('basis')=='missing_data' and (c['verdict']!='insufficient_evidence' or c['severity']!='advisory'):raise ValueError('Missing observations must remain an evidence limit')
                if c['verdict']=='needs_revision':
                    if c.get('basis') not in ('source_conflict','design_gap','unsupported_claim','arithmetic_error'):raise ValueError('Unknown revision basis')
                    location=candidate_location(entry['candidate'],c.get('candidate_path',''))
                    if not location or len(c.get('candidate_quote',''))<8 or normalize(c['candidate_quote']) not in normalize(location):raise ValueError('Critique candidate quote cannot be located')
                    if c['basis'] in ('source_conflict','unsupported_claim') and not c['quote']:raise ValueError('Critique source conflict lacks original evidence')
                    if c['basis']=='arithmetic_error' and entry['review']['valid']:raise ValueError('Critique contradicts verified arithmetic')
            if "original_course_facts" in c:
                cited={evidence[i]["course_id"]:evidence[i] for i in c["evidence_ids"] if evidence[i]["kind"]=="course"}
                facts=c["original_course_facts"]
                if len({f["course_id"] for f in facts})!=len(facts) or {f["course_id"] for f in facts}!=cited.keys():raise ValueError("Critique course facts differ from citations")
                if any(f[k]!=cited[f["course_id"]][k] for f in facts for k in ("theory_hours","experiment_hours","practice_hours")):raise ValueError("Critique misstates original course hours")
    for record in result['iterations']:
        attempts=record.get('generation_attempts')
        if attempts and (len(attempts)>2 or attempts[-1]['candidate']!=record['candidate']):raise ValueError('Saved format-repair history differs from its candidate')
        parent=record.get('revision_parent_iteration')
        if parent is not None and not 1<=parent<record['iteration']:raise ValueError('Revision parent is not an earlier candidate')
    before = {k: 0.0 for k in ("hours", "theory_hours", "experiment_hours", "practice_hours", "credits")}
    after = dict(before)
    seen = set()
    for action in entry["candidate"]["courses"]:
        original = courses[action["course_id"]]
        if action["course_id"] in seen:
            raise ValueError("Duplicate course")
        seen.add(action["course_id"])
        components=('theory_hours','experiment_hours','practice_hours')
        partial=any(original[k] is None for k in components)
        if partial:
            if any(action[k]!=original[k] for k in components) or any(m.get('hours_type')!='unallocated' for m in action['modules']):raise ValueError('Missing components must remain unknown, without a fictitious module split')
            total=original['hours']
        else:total = sum(action[k] for k in components)
        if abs(total - original["hours"]) > 1e-6 or abs(sum(m["hours"] for m in action["modules"]) - total) > 1e-6:
            raise ValueError("Course/module hours differ")
        if not partial and any("hours_type" in m for m in action["modules"]):
            if any(abs(sum(m["hours"] for m in action["modules"] if m.get("hours_type")==kind)-action[kind+"_hours"])>1e-6 for kind in ("theory","experiment","practice")):
                raise ValueError("Module hours do not match each teaching component")
        conversion = 0 if partial else max(0, action["experiment_hours"] + action["practice_hours"] - original["experiment_hours"] - original["practice_hours"])
        if not partial and context["request"]["max_lab_conversion"]==0 and any(abs(action[k]-original[k])>1e-6 for k in components):
            raise ValueError("Fixed structure bound violated")
        if conversion > original["hours"] * context["request"]["max_lab_conversion"] + 1e-6:
            raise ValueError("Conversion bound violated")
        for key in before:
            current=action[key] if key in components else original[key]
            before[key]=None if before[key] is None or original[key] is None else before[key]+original[key]
            after[key]=None if after[key] is None or current is None else after[key]+current
    expected = entry["review"]["comparison"]
    incomplete=any(courses[a['course_id']].get('source_hour_scheme') in ('partial','theory_practice') for a in entry['candidate']['courses'])
    delta=None if incomplete else after['experiment_hours']+after['practice_hours']-before['experiment_hours']-before['practice_hours']
    if before != expected["baseline"] or after != expected["proposal"] or expected["credits_delta"] != after["credits"] - before["credits"] or expected["experiment_practice_delta"] != delta:
        raise ValueError("Saved arithmetic comparison differs")
    if entry["review"].get("route_comparison"):
        from route_math import compare_routes
        items=[{"major":context["plan"]["major"],"course_id":a["course_id"],"before":{k:courses[a["course_id"]][k] for k in before},"after":{k:a[k] if k in ("theory_hours","experiment_hours","practice_hours") else courses[a["course_id"]][k] for k in before}} for a in entry["candidate"]["courses"]]
        version=entry['review']['route_comparison'].get('route_model_version') or (2 if "implementation_validation" in entry["review"]["route_comparison"] else 1)
        if compare_routes(items,origin="platform_candidate_comparison",validation_version=version)!=entry["review"]["route_comparison"]:
            raise ValueError("Saved route/resource comparison differs")
    feedback = entry["review"].get("enrollment_feedback")
    if feedback is not None:
        rule = entry["candidate"]["admissions"]
        source = next(e for e in context["evidence"] if e["id"] == rule["feedback_evidence_id"])
        year = context["request"]["decision_year"]
        observations = sorted([{"cohort": r["cohort"], "value": r[rule["feedback_metric"]]} for r in source["records"] if type(r.get("cohort")) is int and r["cohort"] < year and type(r.get(rule["feedback_metric"])) in (int, float) and 0 <= r[rule["feedback_metric"]] <= 1], key=lambda r: r["cohort"])
        baseline = observations[0] if observations else None
        window = observations[-rule["observation_years"]:]
        required = list(range(year - rule["observation_years"], year))
        unique = len({r["cohort"] for r in observations}) == len(observations)
        ready = bool(unique and baseline and len(observations) >= rule["observation_years"] + 1 and [r["cohort"] for r in window] == required)
        threshold = baseline["value"] - rule["trigger_below_baseline_pp"] / 100 if baseline else None
        triggered = bool(ready and all(r["value"] < threshold for r in window))
        checks = {"baseline": baseline, "observations": observations, "threshold": threshold, "ready": ready, "triggered": triggered, "required_feedback_cohorts": required, "conditional_suggested_change_percent": -rule["change_limit_percent"] if triggered else 0, "actual_change_percent": 0, "first_new_intake_year": year + 1, "first_new_intake_graduation_year": year + 5}
        if any(feedback[k] != v for k, v in checks.items()):
            raise ValueError("Saved employment-feedback calculation differs")
    print("VERIFIED integrity, selected-course arithmetic and available employment-feedback checks; semantic quality and reform effects NOT verified")


if __name__ == "__main__":
    verify(Path(__file__).resolve().parent)
