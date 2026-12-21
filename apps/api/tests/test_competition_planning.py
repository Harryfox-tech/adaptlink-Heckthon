import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import uuid
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlsplit

import psycopg

from app.competition import catalog, planning
from app.competition import planning_quality
from app.services import planning_service as service, research_service
from test_competition_research import fixture


def inputs():
    pack = fixture()
    original = pack["campus"]["plans"][0]["courses"][0]
    original["quote"] = "Python数据科学 2学分 32总学时 32理论学时 0实验学时 0实践学时"
    pack["campus"]["plans"][0]["courses"].append({**original, "course_id": "COURSE2", "name": "软件实践"})
    pack["case_analysis"] = {"secret_answer": "Do not use this analyst reference"}
    request = {"major": "软件工程", "version": 2024, "decision_year": 2026, "goal": "强化有依据的项目实践能力", "max_iterations": 2}
    return pack, request, planning.build_context(pack, {}, request)


def proposal(context):
    course_ids = [e["course_id"] for e in context["evidence"] if e["kind"] == "course"]
    return {"title": "软件工程培养改进候选方案", "summary": "根据输入中的课程原件和聚合需求，提出保留学分与总学时的课程内容调整候选，效果与容量仍待核验。",
            "findings": [{"dimension": d, "finding": "需要逐项核对课程支持、招聘范围与专业供给，不能据标题直接判断学生能力。", "evidence_ids": ["market"], "limitation": "样本和指标口径需要进一步核对"} for d in ("skills", "directions", "scale")],
            "courses": [{"course_id": c, "theory_hours": 16, "experiment_hours": 16, "practice_hours": 0,
                         "modules": [{"name": "原理训练", "hours": 16, "hours_type":"theory", "skill_ids": ["python"]},{"name":"独立实验任务","hours":16,"hours_type":"experiment","skill_ids":["python"]}],
                         "rationale": "保留原课总学时，使用课程内任务核对需求支撑。", "assessment": "固定任务与评分标准，记录个人贡献并进行独立核验。", "evidence_ids": ["course:" + c, "market"]} for c in course_ids],
            "directions": [{"name": "工程实践方向", "family_ids": [0], "course_ids": course_ids, "entry_rule": "共同基础考核后由学生自愿选择", "capacity_condition": "由教学方确认师资和机位后再确定人数", "transfer_rule": "在学期复核点依据补修结果申请转向"}],
            "admissions": {"feedback_metric": "employed_share", "feedback_evidence_id": "school_outcomes", "trigger_below_baseline_pp": 3, "metric_definition": "区分毕业去向、直接就业和升学，按同一分母连续观察。", "trigger": "同口径指标持续偏离后提交评审，不由广告数直接确定人数。", "observation_years": 2, "change_limit_percent": 5, "resource_gate": "有实际人数、师资与容量记录才讨论人数变化。", "rollback": "预警后复核指标与资源，暂停下一年度调整。"},
            "validation": [{"metric": name, "method": "采用预先固定的任务和一致评分标准比较，保留对照和无响应条件。", "baseline": "先取得参与者的同口径实施前基线。", "uncertainty": "参与人数未知，当前不提供置信区间或效果量。"} for name in ("任务交付完整性", "独立复现通过情况")],
            "risks": [{"name": "实施风险" + str(i), "course_ids": [course_ids[i % len(course_ids)]], "consequence": "实验增加可能造成资源冲突或学生适应困难", "warning": "连续两周任务完成异常则发起教学复核", "owner": "课程负责人", "response": "核查具体原因并调整试点规模与辅导安排"} for i in range(3)],
            "assumptions": ["具体容量和学生修读人数尚未确认，本方案须教学方复核。"],
            "source_support": [{"target":"course:"+c,"evidence_id":"course:"+c,"quote":"Python数据科学 2学分 32总学时", "interpretation":"design_proposal","statement":"原课学时存在，拟议模块内容仍须课程负责人复核。","limitation":"只证明原课列示与总学时，不证明拟议内容已教学。"} for c in course_ids]}


def quality_fixture(context,candidate,blocker=False):
    source=next(e for e in context["evidence"] if e["kind"]=="course")
    raw={"summary":"仅供测试的固定内容复核记录，不代表真实模型或专家质量评价。","checks":[{"criterion":key,"verdict":"needs_revision" if blocker and i==0 else "supported","severity":"blocker" if blocker and i==0 else "advisory","explanation":"本条为复核契约测试夹具，具体结论不能用于真实参赛。","evidence_ids":[source["id"]],"quote":source["quote"][:100],"suggestion":"保留来源边界并在真实原件上复核。","original_course_facts":[{k:source[k] for k in ("course_id","theory_hours","experiment_hours","practice_hours")}]} for i,key in enumerate(planning_quality.CRITERIA)]}
    for check in raw['checks']:
        check.update(basis='source_conflict' if blocker else 'design_gap',candidate_path='/summary',candidate_quote=candidate['summary'])
    return {"assessment":raw,"review":planning_quality.validate_assessment(context,raw,candidate=candidate,computed_analysis=planning.review(context,candidate))}


class PlanningTest(unittest.TestCase):
    def test_market_quote_options_are_literal_and_late_program_rules_are_retrieved(self):
        pack,request,_=inputs();plan=pack['campus']['plans'][0];plan['source_id']='a'*24
        pack['corpus'] += [dict(id='late-plan-rules',source_id='a'*24,filename='陌生培养方案.pdf',page=12,kind='case_curriculum',sha256='a'*64,method='source_text',text='专业方向和限修课程说明：该组限修至少6学分，分流以共同基础考核和学生意愿为条件。'),
                          dict(id='another-track',source_id='b'*24,filename='另一培养类别.pdf',page=12,kind='case_curriculum',sha256='b'*64,method='source_text',text='软件工程 Python 限修培养方向分流课程模块学分要求'*20)]
        context=planning.build_context(pack,{},request)
        self.assertIn('passage:late-plan-rules',{e['id'] for e in context['evidence']})
        self.assertNotIn('passage:another-track',{e['id'] for e in context['evidence']})
        exact=next(e for e in context['evidence'] if e['id']=='passage:late-plan-rules')
        self.assertEqual(exact['source_id'],'a'*24);self.assertIn('限修至少6学分',exact['quote'])
        market=next(e for e in context['evidence'] if e['id']=='market')
        self.assertTrue(all(option in market['quote'] for option in market['quote_options']))

    def test_prior_issue_cannot_disappear_by_regrading_unchanged_text(self):
        _,_,context=inputs();candidate=proposal(context)
        original=candidate['validation'][0]['method']
        context['continuation']={'revision_requests':[{'id':'prior-validation','criterion':'validation','original_value':original}]}
        raw=quality_fixture(context,candidate)['assessment']
        raw['carried_issues']=[{'issue_id':'prior-validation','verdict':'addressed','explanation':'本条为结构契约测试，不能把未变化的原文当成已改动。','candidate_path':'/validation/0/method','candidate_quote':original}]
        result=planning_quality.validate_assessment(context,raw,candidate=candidate)
        self.assertTrue(result['valid'])
        self.assertEqual(result['carried_issues'][0]['candidate_quote'],original)
        self.assertEqual(result['unchanged_resolution_claims'][0]['issue_id'],'prior-validation')
        unchanged=planning.content_resolution({'quality_review':{'review':result}})
        self.assertIn('未计为本轮新增修复',unchanged['uncertainties'][0]['explanation'])
        raw['carried_issues'][0].update(verdict='disputed',explanation='旧建议误把已有安排视为不存在，原文未变，不计为新修复。')
        disputed=planning_quality.validate_assessment(context,raw,candidate=candidate)
        self.assertTrue(disputed['valid'])
        resolution=planning.content_resolution({'quality_review':{'review':disputed}})
        self.assertEqual(resolution['remaining_revision_count'],0)
        self.assertIn('未计为已修复',resolution['uncertainties'][0]['explanation'])
        raw['carried_issues'][0]['verdict']='still_open'
        self.assertFalse(planning_quality.validate_assessment(context,raw,candidate=candidate)['valid'])
        raw['checks'][4]['verdict']='needs_revision'
        self.assertTrue(planning_quality.validate_assessment(context,raw,candidate=candidate)['valid'])
        added='新增材料隔离、匿名双评及无可比基线时仅作描述分析的规则。'
        candidate['validation'][0]['method']+=added
        raw['carried_issues'][0].update(verdict='addressed',candidate_quote=added)
        raw['checks'][4]['verdict']='supported'
        self.assertTrue(planning_quality.validate_assessment(context,raw,candidate=candidate)['valid'])
        raw['carried_issues']=[]
        self.assertFalse(planning_quality.validate_assessment(context,raw,candidate=candidate)['valid'])

    def test_known_component_in_partial_source_is_repaired_by_model_not_backfilled(self):
        pack,request,_=inputs();request.update(max_iterations=1,max_lab_conversion=0)
        for course in pack['campus']['plans'][0]['courses']:
            course.update(theory_hours=None,experiment_hours=16,practice_hours=None,source_hour_scheme='partial')
        context=planning.build_context(pack,{},request);good=proposal(context)
        for action in good['courses']:
            action.update(theory_hours=None,experiment_hours=16,practice_hours=None)
            for module in action['modules']:module['hours_type']='unallocated'
        bad=copy.deepcopy(good)
        for action in bad['courses']:action['experiment_hours']=None
        self.assertTrue(planning.review(context,bad)['source_contract_errors'])
        responses=iter([bad,good]);result=planning.run(context,lambda *_:copy.deepcopy(next(responses)))
        self.assertEqual(result['selected_iteration'],1)
        self.assertIsNone(result['iterations'][0]['generation_attempts'][0]['candidate']['courses'][0]['experiment_hours'])
        self.assertEqual(result['iterations'][0]['candidate']['courses'][0]['experiment_hours'],16)

    def test_task_schema_enumerates_real_identifiers_and_candidate_locations(self):
        _,_,context=inputs();candidate=proposal(context)
        schema=planning_quality.task_schema(context,planning.Proposal.model_json_schema())
        self.assertEqual(set(schema['$defs']['TaskCourseId']['enum']),{e['course_id'] for e in context['evidence'] if e['kind']=='course'})
        self.assertEqual(set(schema['$defs']['TaskEvidenceId']['enum']),{e['id'] for e in context['evidence']})
        self.assertNotIn('FAKE',schema['$defs']['TaskCourseId']['enum'])
        critic=planning_quality.task_schema(context,planning_quality.QualityAssessment.model_json_schema(),candidate)
        locations=critic['$defs']['QualityCheck']['properties']['candidate_path']['enum']
        self.assertIn('/summary',locations);self.assertIn('/courses/0/rationale',locations)
        self.assertNotIn('/source_support/0/quote',locations)

    def test_invalid_critic_is_not_used_as_candidate_revision_advice(self):
        _,_,context=inputs();context['request']['max_iterations']=3
        good=proposal(context);bad=copy.deepcopy(good);bad['courses'][0]['evidence_ids'].append('unknown-source')
        values=iter([good,bad,good]);calls=[];audits=[]
        def generate(_system,user):calls.append(json.loads(user));return copy.deepcopy(next(values))
        def audit(ctx,candidate):
            value=quality_fixture(ctx,candidate);audits.append(1)
            if len(audits)==1:
                value['assessment']['checks'][0]['evidence_ids']=['critic-invented-source']
                value['review']=planning_quality.validate_assessment(ctx,value['assessment'],candidate=candidate,computed_analysis=planning.review(ctx,candidate))
            return value
        result=planning.run(context,generate,audit=audit)
        self.assertIsNone(calls[2]['previous']['content_feedback'])
        self.assertTrue(calls[2]['previous']['critic_contract_errors'])
        self.assertNotIn('unknown-source',calls[2]['previous']['candidate']['courses'][0]['evidence_ids'])
        self.assertEqual(result['iterations'][2]['revision_parent_iteration'],1)
        self.assertEqual(result['selected_iteration'],3)

    def test_revision_uses_best_saved_candidate_after_a_worse_branch(self):
        _,_,context=inputs();context['request']['max_iterations']=3
        candidates=[];payloads=[]
        for i in range(3):
            value=proposal(context);value['title']='可区分的候选方案版本'+str(i+1);candidates.append(value)
        def generate(_system,user):payloads.append(json.loads(user));return copy.deepcopy(candidates[len(payloads)-1])
        def audit(ctx,candidate):
            result=quality_fixture(ctx,candidate);count={'可区分的候选方案版本1':1,'可区分的候选方案版本2':2,'可区分的候选方案版本3':0}[candidate['title']]
            for check in result['assessment']['checks'][:count]:check['verdict']='needs_revision'
            result['review']=planning_quality.validate_assessment(ctx,result['assessment'],candidate=candidate,computed_analysis=planning.review(ctx,candidate));return result
        result=planning.run(context,generate,audit=audit)
        self.assertEqual(payloads[2]['previous']['candidate']['title'],candidates[0]['title'])
        self.assertEqual(result['iterations'][2]['revision_parent_iteration'],1)
        self.assertEqual(result['selected_iteration'],3)

    def test_generator_format_repair_preserves_both_responses_in_one_round(self):
        _,_,context=inputs();context['request']['max_iterations']=1
        good=proposal(context);bad=copy.deepcopy(good);bad['risks'][0]['course_ids']=['COURSE2']*9
        original=copy.deepcopy(bad);calls=[];updates=[]
        def generate(_system,user):calls.append(json.loads(user));return copy.deepcopy(bad if len(calls)==1 else good)
        result=planning.run(context,generate,replace_round=lambda e:updates.append(copy.deepcopy(e)),audit=quality_fixture)
        self.assertEqual(len(result['iterations']),1)
        self.assertEqual(result['selected_iteration'],1)
        self.assertIn('contract_repair',calls[1]);self.assertEqual(bad,original)
        record=result['iterations'][0]
        self.assertEqual(len(record['generation_attempts']),2)
        self.assertEqual(len(record['generation_attempts'][0]['candidate']['risks'][0]['course_ids']),9)
        self.assertTrue(record['generation_attempts'][0]['format_errors'])
        self.assertTrue(record['format_repair_completed'])
        self.assertEqual(updates[0]['generation_attempts'][0]['candidate'],bad)

    def test_critic_revision_must_locate_candidate_and_separate_missing_data(self):
        _,_,context=inputs();candidate=proposal(context)
        raw=quality_fixture(context,candidate)['assessment'];check=raw['checks'][0];check['verdict']='needs_revision'
        self.assertTrue(planning_quality.validate_assessment(context,raw,candidate=candidate)['valid'])
        check['candidate_quote']='这不是候选中的原句且不应被程序接受'
        self.assertFalse(planning_quality.validate_assessment(context,raw,candidate=candidate)['valid'])
        check['candidate_quote']=candidate['summary'];check['basis']='missing_data'
        self.assertFalse(planning_quality.validate_assessment(context,raw,candidate=candidate)['valid'])
        check['verdict']='insufficient_evidence'
        self.assertTrue(planning_quality.validate_assessment(context,raw,candidate=candidate)['valid'])

    def test_critic_cannot_contradict_verified_course_arithmetic(self):
        _,_,context=inputs();candidate=proposal(context)
        raw=quality_fixture(context,candidate)['assessment'];raw['checks'][0].update(verdict='needs_revision',basis='arithmetic_error')
        result=planning_quality.validate_assessment(context,raw,candidate=candidate,computed_analysis=planning.review(context,candidate))
        self.assertFalse(result['valid']);self.assertTrue(any('数值检查' in s for s in result['errors']))

    def test_route_labels_and_decision_follow_actual_practice_availability(self):
        _,_,context=inputs();context['request']['max_lab_conversion']=0
        candidate=proposal(context)
        for action in candidate['courses']:
            action.update(theory_hours=32,experiment_hours=0,practice_hours=0)
            for module in action['modules']:module['hours_type']='theory'
        result=planning.review(context,candidate);self.assertTrue(result['valid'])
        routes=result['route_comparison'];self.assertEqual(routes['route_model_version'],3)
        pilot=next(r for r in routes['rows'] if r['route']=='process_pilot')
        proposal_route=next(r for r in routes['rows'] if r['route']=='balanced_practice')
        self.assertEqual(pilot['applicability'],'not_applicable')
        self.assertEqual(proposal_route['change_kind'],'content_and_assessment')
        self.assertIn('保持学时结构',proposal_route['label'])
        self.assertEqual(len(routes['hour_equivalent_routes'][0]['routes']),3)
        self.assertIn('不适用',routes['decision']);self.assertIn('不能宣称',routes['decision'])

    def test_partial_plan_omitted_conversion_defaults_to_safe_content_only(self):
        pack,request,_=inputs();pack['campus']['plans'][0]['structural_adjustments_allowed']=False
        self.assertNotIn('max_lab_conversion',request)
        self.assertEqual(planning.build_context(pack,{},request)['request']['max_lab_conversion'],0)
        with self.assertRaises(ValueError):planning.build_context(pack,{},dict(request,max_lab_conversion=.5))

    def test_partial_source_keeps_nulls_and_supports_content_analysis_without_fake_deltas(self):
        pack,request,_=inputs()
        for course in pack['campus']['plans'][0]['courses']:
            course.update(theory_hours=None,experiment_hours=None,practice_hours=None,source_hour_scheme='partial')
        pack['campus']['plans'][0]['structural_adjustments_allowed']=False
        request['max_lab_conversion']=0
        catalog.validate(pack)
        context=planning.build_context(pack,{},request);candidate=proposal(context)
        for action in candidate['courses']:
            action.update(theory_hours=None,experiment_hours=None,practice_hours=None)
            for module in action['modules']:module['hours_type']='unallocated'
        check=planning.review(context,candidate)
        self.assertTrue(check['valid'],check['errors'])
        self.assertIsNone(check['comparison']['baseline']['theory_hours'])
        self.assertIsNone(check['comparison']['experiment_practice_delta'])
        self.assertIsNone(check['route_comparison'])
        critique=quality_fixture(context,candidate)
        self.assertTrue(critique['review']['valid'])
        candidate['courses'][0]['theory_hours']=32
        self.assertFalse(planning.review(context,candidate)['valid'])

    def test_best_revision_is_retained_and_advisory_revisions_drive_extra_round(self):
        _,_,context=inputs();context["request"]["max_iterations"]=3;context["require_content_review"]=True
        calls=[]
        def audit(ctx,value):
            result=quality_fixture(ctx,value);calls.append(1)
            for check in result["assessment"]["checks"][:1 if len(calls)==1 else 2]:check["verdict"]="needs_revision"
            result["review"]=planning_quality.validate_assessment(ctx,result["assessment"],candidate=value,computed_analysis=planning.review(ctx,value));return result
        result=planning.run(context,lambda *_:proposal(context),audit=audit)
        self.assertEqual(len(result["iterations"]),3)
        self.assertEqual(result["selected_iteration"],1)
        self.assertEqual(result["content_resolution"]["remaining_revision_count"],1)
        self.assertEqual(result["content_resolution"]["status"],"revision_remaining")
        self.assertFalse(result["readiness"]["benchmark_quality_accepted"])

    def test_no_revision_stops_at_two_and_preserves_evidence_limits(self):
        _,_,context=inputs();context["request"]["max_iterations"]=3
        def audit(ctx,value):
            result=quality_fixture(ctx,value);result["assessment"]["checks"][4]["verdict"]="insufficient_evidence"
            result["review"]=planning_quality.validate_assessment(ctx,result["assessment"],candidate=value,computed_analysis=planning.review(ctx,value));return result
        result=planning.run(context,lambda *_:proposal(context),audit=audit)
        self.assertEqual(len(result["iterations"]),2)
        self.assertEqual(result["content_resolution"]["remaining_revision_count"],0)
        self.assertEqual(len(result["content_resolution"]["uncertainties"]),1)
        self.assertEqual(result["selected_iteration"],2)

    def test_unchanged_course_can_support_alternative_without_becoming_action(self):
        _,_,context=inputs();value=proposal(context)
        original=copy.deepcopy(next(e for e in context["evidence"] if e["kind"]=="course"))
        original.update(id="course:UNCHANGED",course_id="UNCHANGED")
        context["evidence"].append(original)
        value["source_support"].append({**value["source_support"][0],"target":"course:UNCHANGED","evidence_id":"course:UNCHANGED"})
        checked=planning.review(context,value)
        self.assertTrue(checked["valid"],checked["errors"])
        self.assertEqual(checked["comparison"]["baseline"]["hours"],64)
        self.assertNotIn("UNCHANGED",checked["route_comparison"]["rows"][0]["comparison_courses"])
        value["source_support"][-1]["target"]="course:FAKE"
        self.assertFalse(planning.review(context,value)["valid"])

    def test_content_review_repairs_contract_once_without_altering_candidate(self):
        _,_,context=inputs();candidate=proposal(context);snapshot=copy.deepcopy(candidate)
        good=quality_fixture(context,candidate)["assessment"];bad=copy.deepcopy(good)
        bad["checks"][0]["quote"]="这段文字不在任何输入原文中"
        calls=[]
        def generate(system,user):
            calls.append(json.loads(user));return bad if len(calls)==1 else good
        result=planning_quality.assess(context,candidate,generate)
        self.assertTrue(result["review"]["valid"])
        self.assertEqual(len(result["attempts"]),2)
        self.assertFalse(result["attempts"][0]["review"]["valid"])
        self.assertIn("contract_repair",calls[1]);self.assertEqual(candidate,snapshot)
        guide=calls[1]['contract_repair']['citation_guides'][0]
        self.assertEqual(guide['original_course_facts_for_current_citations'],good['checks'][0]['original_course_facts'])
        self.assertNotEqual(guide['literal_source_options'][0]['quote'],bad['checks'][0]['quote'])
        result=planning_quality.assess(context,candidate,lambda *_:bad)
        self.assertEqual(len(result["attempts"]),2);self.assertFalse(result["review"]["valid"])
        result=planning_quality.assess(context,candidate,lambda *_:good)
        self.assertEqual(len(result["attempts"]),1)

    def test_malformed_critic_citation_container_can_be_repaired_without_crashing(self):
        _,_,context=inputs();candidate=proposal(context);good=quality_fixture(context,candidate)['assessment']
        for malformed in ({'checks':None},{'checks':[{'evidence_ids':None}]}):
            replies=iter([malformed,good])
            result=planning_quality.assess(context,candidate,lambda *_:next(replies))
            self.assertTrue(result['review']['valid']);self.assertEqual(len(result['attempts']),2)
            self.assertEqual(result['attempts'][0]['assessment'],malformed)

    def test_continued_review_uses_current_text_without_replaying_superseded_defect(self):
        _,_,context=inputs();candidate=proposal(context);calls=[]
        context['continuation']={'revision_requests':[{'id':'prior-issue','criterion':'validation','basis':'design_gap','tracking':'open','candidate_path':'/summary','original_value':'旧候选尚未加入任何验证安排','explanation':'旧批评：仍未加入任何验证安排','suggestion':'检查当前方案是否补入验证安排。'}]}
        snapshot=copy.deepcopy(context)
        def generate(system,user):
            calls.append(json.loads(user));raw=quality_fixture(context,candidate)['assessment']
            raw['carried_issues']=[{'issue_id':'prior-issue','verdict':'addressed','explanation':'当前候选已提供改写内容，本夹具仅检查复核上下文隔离。','candidate_path':'/summary','candidate_quote':candidate['summary']}]
            return raw
        self.assertTrue(planning_quality.assess(context,candidate,generate)['review']['valid'])
        view=calls[0]['continuation']['revision_requests'][0]
        self.assertEqual(view['current_value'],candidate['summary'])
        self.assertFalse(view['unchanged_at_original_path'])
        self.assertNotIn('original_value',view);self.assertNotIn('explanation',view)
        self.assertEqual(calls[0]['candidate'],candidate);self.assertEqual(context,snapshot)

    def test_model_content_feedback_drives_revision_and_is_not_expert_acceptance(self):
        _,_,context=inputs();context["require_content_review"]=True;calls=[];audits=[]
        def generate(system,user):calls.append(json.loads(user));return proposal(context)
        def audit(ctx,candidate):audits.append(1);return quality_fixture(ctx,candidate,blocker=len(audits)==1)
        result=planning.run(context,generate,audit=audit)
        self.assertEqual(result["selected_iteration"],2)
        self.assertEqual(calls[1]["previous"]["content_feedback"]["blocking_issue_count"],1)
        self.assertFalse(result["readiness"]["independent_content_review_completed"])
        self.assertTrue(result["model_content_review_completed"])
        invalid=quality_fixture(context,proposal(context));invalid["assessment"]["checks"][0]["evidence_ids"]=["fake"]
        self.assertFalse(planning_quality.validate_assessment(context,invalid["assessment"])["valid"])
        invalid=quality_fixture(context,proposal(context));invalid["assessment"]["checks"][0]["original_course_facts"][0]["theory_hours"]=7
        self.assertFalse(planning_quality.validate_assessment(context,invalid["assessment"])["valid"])

    def test_critique_interruption_resumes_saved_candidate_without_regenerating_it(self):
        _,_,context=inputs();context["require_content_review"]=True;saved=[];updated=[]
        with self.assertRaises(RuntimeError):
            planning.run(context,lambda *_:proposal(context),audit=lambda *_:(_ for _ in ()).throw(RuntimeError("interrupted")),save_round=lambda e:saved.append(copy.deepcopy(e)))
        self.assertEqual(len(saved),1);self.assertNotIn("quality_review",saved[0]);generated=[]
        result=planning.run(context,lambda *_:generated.append(1) or proposal(context),audit=quality_fixture,initial_rounds=saved,replace_round=lambda e:updated.append(copy.deepcopy(e)))
        self.assertEqual(len(generated),1);self.assertEqual(len(updated),2);self.assertEqual(result["status"],"review_required")
        corrupted=copy.deepcopy(result["iterations"]);corrupted[0]["quality_review"]["review"]["blocking_issue_count"]=4
        with self.assertRaises(ValueError):planning.run(context,lambda *_:proposal(context),audit=quality_fixture,initial_rounds=corrupted)
    def test_provider_truncation_and_private_errors_fail_with_safe_messages(self):
        from app.services import agent_llm_service
        settings=SimpleNamespace(openai_model="test-model",research_planning_timeout_seconds=10)
        client=SimpleNamespace();calls=[]
        client.with_options=lambda **_:client
        def truncated(**kwargs):
            calls.append(kwargs);return SimpleNamespace(choices=[SimpleNamespace(finish_reason="length",message=SimpleNamespace(content='{"partial":'))])
        client.chat=SimpleNamespace(completions=SimpleNamespace(create=truncated))
        with patch.object(service,"get_settings",return_value=settings),patch.object(agent_llm_service,"_get_client",return_value=(client,None)):
            with self.assertRaisesRegex(service.ModelGenerationFailure,"长度上限"):service.generate("system","user")
            self.assertEqual(calls[0]['max_tokens'],8192)
            def broken(**_):raise RuntimeError("private-provider-url-and-key")
            client.chat.completions.create=broken
            with self.assertRaises(service.ModelGenerationFailure) as caught:service.generate("system","user")
            self.assertNotIn("private-provider",str(caught.exception))

    def test_user_selected_policy_is_frozen_from_the_exact_catalog_excerpt(self):
        pack, request, previous = inputs()
        passage = pack["corpus"][0]
        passage["offset"] = 240
        passage["text"] = "甲" * 220 + "软件人才需求" + "乙" * 1700
        hit = catalog.search(pack, "软件人才需求", kind="provided_policy")[0]
        selected = {"passage_id": hit["id"], "offset": hit["offset"]}
        context = planning.build_context(pack, {}, {**request, "include_demand_movement": True, "policy_evidence": [selected]})
        rows = [e for e in context["evidence"] if e.get("user_selected")]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["quote"], hit["excerpt"])
        self.assertEqual(rows[0]["sha256"], passage["sha256"])
        self.assertEqual(rows[0]["offset"], 280)
        self.assertEqual(sum(e["id"] == rows[0]["id"] for e in context["evidence"]), 1)
        self.assertIn("demand_movement", [e["id"] for e in context["evidence"]])
        self.assertNotIn("include_demand_movement", previous["request"])
        self.assertNotIn("policy_evidence", previous["request"])
        for selections in ([{**selected, "passage_id": "outside"}], [{**selected, "offset": 0}], [selected, selected]):
            with self.assertRaises(ValueError):
                planning.build_context(pack, {}, {**request, "policy_evidence": selections})
        passage["kind"] = "industry_interpretation"
        with self.assertRaises(ValueError):
            planning.build_context(pack, {}, {**request, "policy_evidence": [selected]})

    def test_context_does_not_read_analyst_answers_and_respects_program(self):
        pack, request, context = inputs()
        self.assertNotIn("secret_answer", json.dumps(context))
        pack["case_analysis"] = {"different_answer": "Entirely different"}
        self.assertEqual(context, planning.build_context(pack, {}, request))
        with self.assertRaises(ValueError):
            planning.build_context(pack, {}, {**request, "major": "不存在的专业"})
        with self.assertRaises(ValueError):
            planning.build_context(pack, {}, {**request, "decision_year": 2023})

    def test_verifier_catches_fabricated_courses_sources_and_hours(self):
        _, _, context = inputs()
        value = proposal(context)
        check = planning.review(context, value)
        self.assertTrue(check["valid"])
        self.assertEqual(check["comparison"]["credits_delta"], 0)
        self.assertEqual(check["comparison"]["experiment_practice_delta"], 32)
        for mutate in (lambda p: p["courses"][0].update(course_id="fake"),
                       lambda p: p["courses"][0].update(theory_hours=20),
                       lambda p: p["courses"][0]["evidence_ids"].append("fake-source"),
                       lambda p: p["courses"][0]["modules"][0].update(hours=33),
                       lambda p: p["courses"][0]["modules"][0].update(hours_type="practice"),
                       lambda p: p["courses"][0]["modules"][0]["skill_ids"].append("fake-skill"),
                       lambda p: p["directions"][0].update(family_ids=[99]),
                       lambda p: p["risks"][0].update(course_ids=["fake"]),
                       lambda p: p["source_support"][0].update(quote="这段文本没有出现在原始证据中"),
                       lambda p: p["findings"][0].update(dimension="scale")):
            invalid = copy.deepcopy(value)
            mutate(invalid)
            self.assertFalse(planning.review(context, invalid)["valid"])

    def test_stricter_user_constraint_changes_arithmetic_outcome(self):
        _, _, context = inputs()
        value = proposal(context)
        context["request"]["max_lab_conversion"] = 0.25
        self.assertFalse(planning.review(context, value)["valid"])

    def test_zero_conversion_keeps_each_component_not_only_total_practice(self):
        _, _, context=inputs();context["request"]["max_lab_conversion"]=0
        value=proposal(context)
        for e in context["evidence"]:
            if e["kind"]=="course":e.update(theory_hours=16,experiment_hours=16,practice_hours=0)
        for c in value["courses"]:c.update(theory_hours=32,experiment_hours=0,practice_hours=0)
        check=planning.review(context,value)
        self.assertFalse(check["valid"])
        self.assertTrue(any("各分项学时" in e for e in check["errors"]))

    def test_direction_capacity_risk_may_include_an_unchanged_real_course(self):
        pack, request, _ = inputs()
        original = pack["campus"]["plans"][0]["courses"][0]
        pack["campus"]["plans"][0]["courses"].append({**original, "course_id": "COURSE3"})
        context = planning.build_context(pack, {}, request)
        value = proposal(context)
        value["courses"] = value["courses"][:2]
        value["source_support"] = value["source_support"][:2]
        value["risks"][0]["course_ids"] = ["COURSE3"]
        self.assertTrue(planning.review(context, value)["valid"])

    def test_employment_feedback_respects_years_zero_response_and_scale_boundaries(self):
        pack, request, _ = inputs()
        pack["campus"]["school_outcomes"] = [{"major": "软件工程", "cohort": y, "employed_share": v} for y, v in [(2023, .8), (2024, .7), (2025, .65)]]
        context = planning.build_context(pack, {}, request)
        value = proposal(context)
        actual = planning.review(context, value)["enrollment_feedback"]
        self.assertTrue(actual["ready"])
        self.assertTrue(actual["triggered"])
        self.assertEqual(actual["conditional_suggested_change_percent"], -5)
        self.assertEqual(actual["actual_change_percent"], 0)
        self.assertEqual(actual["first_new_intake_graduation_year"], 2031)
        source = next(e for e in context["evidence"] if e["id"] == "school_outcomes")
        source["records"][-1]["cohort"] = 2022
        actual = planning.review(context, value)["enrollment_feedback"]
        self.assertFalse(actual["ready"])
        self.assertEqual(actual["conditional_suggested_change_percent"], 0)
        value["admissions"]["feedback_metric"] = "direction_application_ratio"
        self.assertFalse(planning.review(context, value)["valid"])

    def test_real_feedback_repair_and_checkpoint_resume(self):
        _, _, context = inputs()
        good = proposal(context)
        bad = copy.deepcopy(good)
        bad["courses"][0]["theory_hours"] = 50
        calls, saved = [], []
        def generate(system, user):
            calls.append(json.loads(user))
            return bad if len(calls) == 1 else good
        result = planning.run(context, generate, save_round=saved.append, model_id="test-fixture")
        self.assertEqual(result["selected_iteration"], 2)
        self.assertTrue(calls[1]["previous"]["feedback"]["errors"])
        self.assertEqual(len(saved), 2)
        resumed = planning.run(context, lambda *_: good, model_id="test-fixture", initial_rounds=[saved[0]])
        self.assertEqual(resumed, result)
        saved[0]["review"]["errors"] = []
        with self.assertRaises(ValueError):
            planning.run(context, generate, initial_rounds=[saved[0]])

    def test_no_fallback_and_does_not_select_invalid_later_revision(self):
        _, _, context = inputs()
        good = proposal(context)
        sequence = iter([good, {}, {}])
        result = planning.run(context, lambda *_: next(sequence))
        self.assertEqual(result["selected_iteration"], 1)
        self.assertIn("不是", result["selection_rule"])
        with self.assertRaises(ValueError):
            planning.run(context, lambda *_: None)
        result = planning.run(context, lambda *_: {})
        self.assertEqual(result["status"], "needs_revision")
        self.assertIn("没有通过", planning.report(context, result))


DSN = os.getenv("DECISION_TEST_DSN", "")
SAFE = bool(DSN and urlsplit(DSN).hostname in ("localhost", "127.0.0.1") and urlsplit(DSN).username == "adaptation_test")


@unittest.skipUnless(SAFE, "requires isolated localhost database")
class PlanningStorageTest(unittest.TestCase):
    def setUp(self):
        self.owner = "planning-test-" + uuid.uuid4().hex
        self.patches = [patch.object(s, "connect", side_effect=lambda: psycopg.connect(DSN)) for s in (service, research_service)]
        self.patches += [patch.object(service, "get_settings", return_value=SimpleNamespace(ai_provider="openai", openai_api_key="test-fixture-not-real", openai_model="test-fixture"))]
        self.patches += [patch.object(service,"audit_candidate",side_effect=quality_fixture)]
        for p in self.patches:
            p.start()
        pack, self.request, self.context = inputs()
        self.digest = research_service.upload(self.owner, "school", catalog.encode(pack))["catalog"]["digest"]

    def tearDown(self):
        with service.connect() as conn:
            conn.execute("DELETE FROM app_research_planning_runs WHERE owner_id=%s", (self.owner,))
            conn.execute("DELETE FROM app_research_catalogs WHERE owner_id=%s", (self.owner,))
        for p in reversed(self.patches):
            p.stop()

    def test_format_repair_timeout_preserves_original_then_resumes_same_round(self):
        self.request['max_iterations']=1
        first,_=service.start(self.owner,'school',self.digest,{},self.request,'format-repair-001')
        good=proposal(self.context);bad=copy.deepcopy(good);bad['risks'][0]['course_ids']=['COURSE2']*9
        with patch.object(service,'generate',side_effect=[bad,service.ModelGenerationFailure('格式修复请求超时，保留原件和首个候选')]):service.execute(self.owner,'school',first['id'])
        failed=service.get(self.owner,'school',first['id'])
        self.assertEqual(failed['status'],'failed');self.assertEqual(failed['phase'],'format_repair')
        self.assertEqual(len(failed['iterations']),1)
        self.assertEqual(failed['iterations'][0]['generation_attempts'][0]['candidate'],bad)
        self.assertFalse(failed['iterations'][0].get('format_repair_completed',False))
        service.resume(self.owner,'school',first['id'])
        with patch.object(service,'generate',return_value=good) as model:service.execute(self.owner,'school',first['id'])
        self.assertEqual(model.call_count,1)
        restored=service.get(self.owner,'school',first['id'])
        self.assertEqual(restored['status'],'review_required');self.assertEqual(len(restored['iterations']),1)
        self.assertEqual(len(restored['iterations'][0]['generation_attempts']),2)

    def test_continuation_retains_selected_parent_without_overwriting_it_and_replays(self):
        parent,_=service.start(self.owner,'school',self.digest,{},self.request,'parent-for-continuation')
        with patch.object(service,'generate',return_value=proposal(self.context)):service.execute(self.owner,'school',parent['id'])
        before=service.get(self.owner,'school',parent['id'])
        child,created=service.continue_run(self.owner,'school',parent['id'],'针对原方案继续完善具体任务与验证边界',2,'continuation-child')
        again,duplicated=service.continue_run(self.owner,'school',parent['id'],'针对原方案继续完善具体任务与验证边界',2,'continuation-child')
        self.assertTrue(created);self.assertFalse(duplicated);self.assertEqual(child['id'],again['id'])
        self.assertNotEqual(parent['id'],child['id']);self.assertEqual(child['catalog_digest'],before['catalog_digest'])
        self.assertEqual(child['continuation']['parent_selected_iteration'],before['result']['selected_iteration'])
        self.assertEqual(child['iterations'][0]['generation_origin'],'retained_parent')
        for owner,role in [('another-owner','school'),(self.owner,'enterprise')]:
            with self.assertRaises(ValueError):service.continue_run(owner,role,parent['id'],None,1,'unauthorized-child')
        with patch.object(service,'generate',return_value=proposal(self.context)) as model:service.execute(self.owner,'school',child['id'])
        self.assertEqual(model.call_count,1)
        done=service.get(self.owner,'school',child['id']);self.assertEqual(done['status'],'review_required')
        self.assertEqual(service.get(self.owner,'school',parent['id']),before)
        with tempfile.TemporaryDirectory() as folder:
            with zipfile.ZipFile(io.BytesIO(service.export(self.owner,'school',child['id']))) as z:z.extractall(folder)
            check=subprocess.run([sys.executable,'-S',str(Path(folder)/'verify.py')],capture_output=True,text=True,encoding='utf-8')
            self.assertEqual(check.returncode,0,check.stdout+check.stderr)

    def test_unchanged_claim_remains_visible_is_not_improvement_and_survives_continuation(self):
        def initial_audit(ctx,candidate):
            raw=quality_fixture(ctx,candidate)['assessment']
            raw['checks'][4].update(verdict='needs_revision',basis='design_gap',candidate_path='/validation/0/method',candidate_quote=candidate['validation'][0]['method'])
            return {'assessment':raw,'review':planning_quality.validate_assessment(ctx,raw,candidate=candidate)}
        self.request['max_iterations']=1
        parent,_=service.start(self.owner,'school',self.digest,{},self.request,'unchanged-prior')
        with patch.object(service,'generate',return_value=proposal(self.context)),patch.object(service,'audit_candidate',side_effect=initial_audit):service.execute(self.owner,'school',parent['id'])
        child,_=service.continue_run(self.owner,'school',parent['id'],None,1,'unchanged-child')
        def unchanged_audit(ctx,candidate):
            raw=quality_fixture(ctx,candidate)['assessment']
            raw['carried_issues']=[{'issue_id':i['id'],'verdict':'addressed','explanation':'本测试保留未变化原句，程序须标明未新增修复，而非继承为已修改。','candidate_path':'/validation/0/method','candidate_quote':candidate['validation'][0]['method']} for i in ctx['continuation']['revision_requests']]
            return {'assessment':raw,'review':planning_quality.validate_assessment(ctx,raw,candidate=candidate)}
        with patch.object(service,'generate',return_value=proposal(self.context)),patch.object(service,'audit_candidate',side_effect=unchanged_audit):service.execute(self.owner,'school',child['id'])
        done=service.get(self.owner,'school',child['id'])
        self.assertEqual(done['result']['improvement']['status'],'baseline_retained')
        self.assertTrue(done['result']['content_resolution']['uncertainties'])
        with tempfile.TemporaryDirectory() as folder:
            with zipfile.ZipFile(io.BytesIO(service.export(self.owner,'school',child['id']))) as z:z.extractall(folder)
            check=subprocess.run([sys.executable,'-S',str(Path(folder)/'verify.py')],capture_output=True,text=True,encoding='utf-8')
            self.assertEqual(check.returncode,0,check.stdout+check.stderr)
            self.assertIn('引用原句未变，未计新增修复',(Path(folder)/'report.md').read_text(encoding='utf-8'))
        grandchild,_=service.continue_run(self.owner,'school',child['id'],None,1,'unchanged-grandchild')
        self.assertEqual(grandchild['continuation']['revision_requests'][0]['tracking'],'unverified_prior_claim')

    def test_same_user_request_can_start_new_policy_version_without_reusing_old_result(self):
        parent,_=service.start(self.owner,'school',self.digest,{},self.request,'versioned-request-key')
        with patch.object(service,'generate',return_value=proposal(self.context)):service.execute(self.owner,'school',parent['id'])
        with service.connect() as conn:
            old=conn.execute('SELECT context FROM app_research_planning_runs WHERE id=%s',(parent['id'],)).fetchone()[0]
            old['reviewer_version']='test-only-prior-policy'
            conn.execute('UPDATE app_research_planning_runs SET context=%s,input_digest=%s WHERE id=%s',(service.Jsonb(old),catalog.fingerprint(old),parent['id']))
        latest,created=service.start(self.owner,'school',self.digest,{},self.request,'versioned-request-key')
        same,again=service.start(self.owner,'school',self.digest,{},self.request,'versioned-request-key')
        self.assertTrue(created);self.assertFalse(again);self.assertNotEqual(latest['id'],parent['id']);self.assertEqual(latest['id'],same['id'])
        with self.assertRaises(Exception):service.start(self.owner,'school',self.digest,{},dict(self.request,goal='同编号不可悄悄改为完全不同的目标'),'versioned-request-key')

    def test_critic_failure_can_continue_from_explicitly_unreviewed_hard_valid_baseline(self):
        parent,_=service.start(self.owner,'school',self.digest,{},self.request,'critic-failed-parent')
        def invalid_audit(ctx,candidate):
            value=quality_fixture(ctx,candidate);value['assessment']['checks'][0]['evidence_ids']=['unknown-critic-evidence']
            value['review']=planning_quality.validate_assessment(ctx,value['assessment'],candidate=candidate,computed_analysis=planning.review(ctx,candidate));return value
        with patch.object(service,'generate',return_value=proposal(self.context)),patch.object(service,'audit_candidate',side_effect=invalid_audit):service.execute(self.owner,'school',parent['id'])
        original=service.get(self.owner,'school',parent['id']);self.assertEqual(original['status'],'needs_revision')
        self.assertIsNone(original['result']['selected_iteration'])
        child,_=service.continue_run(self.owner,'school',parent['id'],None,1,'critic-recovery-child')
        self.assertIsNone(child['continuation']['parent_selected_iteration'])
        self.assertIn('未完成内容复核',child['continuation']['notice'])
        self.assertNotIn('quality_review',child['iterations'][0])
        with patch.object(service,'generate',return_value=proposal(self.context)):service.execute(self.owner,'school',child['id'])
        self.assertEqual(service.get(self.owner,'school',child['id'])['status'],'review_required')
        self.assertEqual(service.get(self.owner,'school',parent['id'])['status'],'needs_revision')


    def test_job_isolation_idempotence_persisted_rounds_and_export_replay(self):
        first, created = service.start(self.owner, "school", self.digest, {}, self.request, "request-001")
        same, again = service.start(self.owner, "school", self.digest, {}, self.request, "request-001")
        self.assertTrue(created)
        self.assertFalse(again)
        self.assertEqual(first["id"], same["id"])
        for owner, role in (("other", "school"), (self.owner, "enterprise")):
            with self.assertRaises(ValueError):
                service.get(owner, role, first["id"])
            with self.assertRaises(ValueError):
                service.export(owner, role, first["id"])
        with patch.object(service, "generate", return_value=proposal(self.context)):
            service.execute(self.owner, "school", first["id"])
        actual = service.get(self.owner, "school", first["id"])
        self.assertEqual(actual["status"], "review_required")
        self.assertEqual(len(actual["iterations"]), 2)
        self.assertEqual(len(service.list_runs(self.owner, "school")["items"]), 1)
        data = service.export(self.owner, "school", first["id"])
        with tempfile.TemporaryDirectory() as folder:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                z.extractall(folder)
            check = subprocess.run([sys.executable, "-S", "verify.py"], cwd=folder, capture_output=True, text=True)
            self.assertEqual(check.returncode, 0, check.stderr)
            self.assertIn("NOT verified", check.stdout)
            target = Path(folder) / "result.json"
            target.write_text("{}", encoding="utf-8")
            check = subprocess.run([sys.executable, "-S", "verify.py"], cwd=folder, capture_output=True, text=True)
            self.assertNotEqual(check.returncode, 0)

    def test_failure_retains_checkpoint_resume_skips_completed_round(self):
        first, _ = service.start(self.owner, "school", self.digest, {}, self.request, "request-002")
        with patch.object(service, "generate", side_effect=[proposal(self.context), RuntimeError("private-provider-error")]):
            service.execute(self.owner, "school", first["id"])
        failed = service.get(self.owner, "school", first["id"])
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(len(failed["iterations"]), 1)
        self.assertNotIn("private-provider-error", failed["error"])
        service.resume(self.owner, "school", first["id"])
        with patch.object(service, "generate", return_value=proposal(self.context)) as model:
            service.execute(self.owner, "school", first["id"])
            self.assertEqual(model.call_count, 1)
        self.assertEqual(service.get(self.owner, "school", first["id"])["status"], "review_required")

    def test_failed_content_review_resumes_the_persisted_candidate_first(self):
        first,_=service.start(self.owner,"school",self.digest,{},self.request,"request-003")
        with patch.object(service,"generate",return_value=proposal(self.context)),patch.object(service,"audit_candidate",side_effect=RuntimeError("private-critic-error")):
            service.execute(self.owner,"school",first["id"])
        failed=service.get(self.owner,"school",first["id"])
        self.assertEqual(failed["status"],"failed");self.assertEqual(failed["phase"],"semantic_review")
        self.assertEqual(len(failed["iterations"]),1);self.assertNotIn("quality_review",failed["iterations"][0])
        self.assertNotIn("private-critic-error",failed["error"])
        service.resume(self.owner,"school",first["id"])
        with patch.object(service,"generate",return_value=proposal(self.context)) as model:
            service.execute(self.owner,"school",first["id"])
        self.assertEqual(model.call_count,1)
        restored=service.get(self.owner,"school",first["id"])
        self.assertTrue(restored["iterations"][0]["quality_review"]["review"]["valid"])
        self.assertEqual(restored["status"],"review_required")
