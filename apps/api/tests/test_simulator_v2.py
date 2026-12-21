import json
import io
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pydantic import ValidationError
from app.schemas.simulator_v2 import SessionCreate, ActionRequest, Quote, Evaluation, Plan, CoachReply, EvaluationAudit
from app.services.simulator_v2_tools import calculate_metrics, check_plan_constraints, resolve_quotes
from app.services.simulator_v2_engine import initial_snapshot, advance, EvaluationError
from app.services.simulator_v2_repository import SessionRepository, StoreError
from app.api.routes.simulator_v2 import public_session
from app.services.simulator_v2_migrations import migrate
from app.services.simulator_v2_artifacts import extract_artifact
from app.services.simulator_v2_context import learning_context


class ToolAndEngineTests(unittest.TestCase):
    def setUp(self):
        self.request=SessionCreate(idempotency_key="new-session-test")
        self.snapshot=initial_snapshot(self.request)

    def test_metrics_handle_percentage_points_zero_and_invalid_values(self):
        result=calculate_metrics(100,1000,120,1000)
        self.assertEqual(result["relative_change_percent"],20)
        self.assertEqual(result["absolute_percentage_points"],2)
        self.assertIsNone(calculate_metrics(0,100,1,100)["relative_change_percent"])
        for values in [(1,0,1,10),(11,10,1,10),("NaN",10,1,10),(-1,10,1,10)]:
            with self.assertRaises(ValueError): calculate_metrics(*values)

    def test_missing_research_is_not_published_as_lowest_ability(self):
        snapshot=initial_snapshot(SessionCreate(idempotency_key="missing-research",scenario_id="academic-team-plan"))
        def evaluate(output_type,instructions,context,usage):
            if output_type is Evaluation:
                return Evaluation.model_validate({"observations":[{"criterion_id":"A-REASON","level":1,
                    "observation":"未说明样本局限","limits":"只讨论工时", "evidence":[{"source_id":context["latest_message_id"],"quote":"我安排周一做问卷"}]}]})
            if output_type is EvaluationAudit:
                self.assertEqual(context["items"][0]["level"],1)
                return EvaluationAudit.model_validate({"verdicts":[{"index":0,"supported":False,"reason":"缺少研究推理表现，未出现编造或不当推广的错误行为"}]})
            return Plan(next_action="summarize",criterion_id="A-REASON",reason_summary="缺少依据",reply="保留未观察项")
        with patch("app.services.simulator_v2_engine.structured_call",side_effect=evaluate):
            result,_=advance(snapshot,{"type":"submit_answer","text":"我安排周一做问卷"})
        self.assertTrue(result["observations"][0]["review_required"])
        criterion=next(c for c in result["report"]["criteria"] if c["criterion_id"]=="A-REASON")
        self.assertIsNone(criterion["independent_level"])

    def test_artifacts_have_locations_and_reject_bad_formats(self):
        csv=extract_artifact("data.csv","period,visits,conversions\nbase,1000,100\ncurrent,1000,120".encode())
        cell=next(s for s in csv["segments"] if s["text"]=="conversions=120")
        self.assertEqual(cell["locator"]["row"],3)
        self.assertEqual(cell["locator"]["column"],"conversions")
        with self.assertRaisesRegex(ValueError,"UTF-8"):
            extract_artifact("bad.txt",b"\xff\xff")
        with self.assertRaises(ValueError):extract_artifact("bad.pdf",b"fake pdf")
        with self.assertRaises(ValueError):extract_artifact("scan.png",b"png")

    def test_docx_and_code_are_read_without_executing_code(self):
        from docx import Document
        doc=Document()
        doc.add_paragraph("我负责设计问卷")
        buffer=io.BytesIO()
        doc.save(buffer)
        parsed=extract_artifact("notes.docx",buffer.getvalue())
        self.assertEqual(parsed["segments"][0]["locator"]["paragraph"],1)
        code=extract_artifact("../example.py",b"raise RuntimeError('do not execute')")
        self.assertEqual(code["filename"],"example.py")
        self.assertEqual(code["segments"][0]["locator"]["line"],1)

    def test_scanned_or_empty_pdf_does_not_claim_extraction(self):
        from pypdf import PdfWriter
        writer=PdfWriter()
        writer.add_blank_page(width=100,height=100)
        buffer=io.BytesIO()
        writer.write(buffer)
        with self.assertRaisesRegex(ValueError,"扫描件"):
            extract_artifact("scan.pdf",buffer.getvalue())

    def test_uploaded_quotes_reach_evaluator_and_keep_location(self):
        artifact=extract_artifact("proof.txt","我负责设计问卷".encode())
        self.snapshot["materials"].extend(artifact["segments"])
        def evaluate(output_type,instructions,context,usage):
            if output_type is Evaluation:
                self.assertIn(artifact["segments"][0],context["evidence_materials"])
                return Evaluation.model_validate({"claims":[{"statement":"贡献记录包含问卷设计","support_status":"partial","evidence":[{"source_id":artifact["segments"][0]["id"],"quote":"我负责设计问卷"}]}]})
            return self.fake_call(output_type,instructions,context,usage)
        with patch("app.services.simulator_v2_engine.structured_call",side_effect=evaluate):
            result,_=advance(self.snapshot,{"type":"submit_answer","text":"请检查文件中的贡献记录"})
        reference=result["claims"][0]["evidence_refs"][0]
        self.assertEqual(reference["filename"],"proof.txt")
        self.assertEqual(reference["source_location"]["line"],1)

    def test_plan_checks_capacity_and_dependency_cycles(self):
        tasks=[{"id":"a","hours":10},{"id":"b","hours":10,"depends_on":["a"]}]
        result=check_plan_constraints(tasks,18)
        self.assertEqual(result["shortfall_hours"],2)
        self.assertFalse(result["schedule_verified"])
        tasks[0]["depends_on"]=["b"]
        with self.assertRaises(ValueError): check_plan_constraints(tasks,20)

    def test_quotes_resolve_unicode_and_reject_invented_sources(self):
        refs=resolve_quotes([Quote(source_id="m",quote="算对")],{"m":"😀我算对了"})
        self.assertEqual(refs[0]["locator"],{"start":2,"end":4})
        with self.assertRaises(ValueError): resolve_quotes([Quote(source_id="other",quote="算对")],{"m":"算对"})
        with self.assertRaises(ValueError): resolve_quotes([Quote(source_id="m",quote="错")],{"m":"算对"})

    def test_client_cannot_supply_provenance_or_levels(self):
        with self.assertRaises(ValidationError):
            SessionCreate(idempotency_key="new-session",eligibility="independent_observation")
        with self.assertRaises(ValidationError):
            ActionRequest(expected_version=1,idempotency_key="new-action",task_id="t",action={"type":"submit_answer","text":"答","score":100})

    def fake_call(self, output_type,instructions,context,usage):
        if output_type is EvaluationAudit:
            return EvaluationAudit(verdicts=[{"index":i,"supported":True,"reason":"引用符合量规"} for i in range(len(context["items"]))])
        if output_type is CoachReply:
            return CoachReply(reply="先区分相对变化与百分点的分母。")
        if output_type is Evaluation:
            mid=context["latest_message_id"]
            return Evaluation.model_validate({"observations":[{"criterion_id":"J-METRIC","level":3,"observation":"区分口径","evidence":[{"source_id":mid,"quote":"2个百分点"}],"limits":"仅本次任务"}]})
        return Plan(next_action="request_evidence",criterion_id="J-EVIDENCE",reason_summary="还需明确个人贡献",reply="请指出你自己交付的部分。")

    def test_hints_keep_baseline_and_transfer_resets_only_new_task(self):
        with patch("app.services.simulator_v2_engine.structured_call",side_effect=self.fake_call):
            first,_=advance(self.snapshot,{"type":"submit_answer","text":"增加2个百分点"})
            trained,_=advance(first,{"type":"request_hint"})
            second,_=advance(trained,{"type":"submit_answer","text":"增加2个百分点"})
            self.assertEqual(second["observations"][0]["eligibility"],"independent_observation")
            self.assertEqual(second["observations"][1]["eligibility"],"assisted_observation")
            transfer,_=advance(second,{"type":"transfer_retest"})
            self.assertEqual(transfer["assistance"],"none")
            self.assertNotEqual(transfer["task_id"],first["task_id"])
            self.assertEqual(len(transfer["materials"]),2)
            self.assertEqual(len(transfer["observations"]),2)

    def test_unsupported_model_quote_fails_instead_of_publishing(self):
        def invalid(output_type,*args):
            return Evaluation.model_validate({"observations":[{"criterion_id":"J-METRIC","level":3,"observation":"算对","evidence":[{"source_id":"fabricated","quote":"20%"}]}]})
        with patch("app.services.simulator_v2_engine.structured_call",side_effect=invalid),self.assertRaises(ValueError):
            advance(self.snapshot,{"type":"submit_answer","text":"不知道"})
        self.assertEqual(self.snapshot["observations"],[])

    def test_old_answer_is_not_scored_again_when_latest_answer_has_new_evidence(self):
        self.snapshot["messages"].append({"id":"earlier-answer","speaker":"student","text":"增加2个百分点"})
        def evaluate(output_type,instructions,context,usage):
            if output_type is Evaluation:
                return Evaluation.model_validate({"observations":[
                    {"criterion_id":"J-METRIC","level":3,"observation":"重复旧回答","evidence":[{"source_id":"earlier-answer","quote":"2个百分点"}]},
                    {"criterion_id":"J-EVIDENCE","level":2,"observation":"说明了变更记录","evidence":[{"source_id":context["latest_message_id"],"quote":"表单变更日志"}]},
                ]})
            return Plan(next_action="summarize",criterion_id="J-EVIDENCE",reason_summary="整理本轮表现",reply="请保留材料")
        with patch("app.services.simulator_v2_engine.structured_call",side_effect=evaluate):
            result,_=advance(self.snapshot,{"type":"submit_answer","text":"我保留了表单变更日志"})
        self.assertEqual([item["criterion_id"] for item in result["observations"]],["J-EVIDENCE"])
        self.assertEqual(result["report"]["criteria"][0]["independent_level"],None)

    def test_diagnostic_reference_answers_are_not_exposed_in_snapshot(self):
        with patch("app.services.simulator_v2_engine.structured_call",side_effect=self.fake_call):
            result,_=advance(self.snapshot,{"type":"submit_answer","text":"增加2个百分点"})
        exposed=public_session(result)
        self.assertNotIn("J-METRIC", exposed["reason_summary"])
        self.assertNotIn("J-EVIDENCE", exposed["reason_summary"])
        self.assertEqual(exposed["checks"],[])
        self.assertEqual(exposed["observations"],[])
        self.assertNotIn("usage",exposed)
        finished,status=advance(result,{"type":"finish"})
        self.assertEqual(status,"inconclusive")
        self.assertEqual(finished["report"]["criteria"][1]["independent_level"],None)
        self.assertTrue(public_session(finished)["observations"])

    def test_model_failure_does_not_change_input_or_generate_mock(self):
        with patch("app.services.simulator_v2_engine.structured_call",side_effect=EvaluationError("timeout")),self.assertRaises(EvaluationError):
            advance(self.snapshot,{"type":"submit_answer","text":"尝试"})
        self.assertEqual(len(self.snapshot["messages"]),1)
        self.assertEqual(self.snapshot["observations"],[])

    def test_history_guides_planner_but_does_not_enter_current_evaluation(self):
        self.snapshot["prior_context"]={"report_id":"previous","observations":[{"level":3}]}
        seen=[]
        def inspect(output_type,instructions,context,usage):
            seen.append(output_type)
            if output_type is Evaluation:
                self.assertNotIn("prior_context_for_question_selection_only",context)
            if output_type is Plan:
                self.assertEqual(context["prior_context_for_question_selection_only"]["report_id"],"previous")
            return self.fake_call(output_type,instructions,context,usage)
        with patch("app.services.simulator_v2_engine.structured_call",side_effect=inspect):
            advance(self.snapshot,{"type":"submit_answer","text":"增加2个百分点"})
        self.assertEqual(seen,[Evaluation,EvaluationAudit,Plan])

    def test_coach_excludes_withdrawn_observations(self):
        self.snapshot["observations"]=[{"id":"withdrawn","review_required":True}]
        def inspect(output_type,instructions,context,usage):
            self.assertEqual(context["observations"],[])
            return CoachReply(reply="先明确你需要核对的指标口径。")
        with patch("app.services.simulator_v2_engine.structured_call",side_effect=inspect):
            advance(self.snapshot,{"type":"request_hint"})

    def test_conditional_reviewer_blocks_unsupported_top_level(self):
        def inspect(output_type,instructions,context,usage):
            if output_type is EvaluationAudit:
                return EvaluationAudit(verdicts=[{"index":0,"supported":False,"reason":"尚未解释比较条件，不满足全部最高等级锚点"}])
            return self.fake_call(output_type,instructions,context,usage)
        with patch("app.services.simulator_v2_engine.structured_call",side_effect=inspect):
            observed,_=advance(self.snapshot,{"type":"submit_answer","text":"增加2个百分点"})
        finished,_=advance(observed,{"type":"finish"})
        self.assertTrue(finished["observations"][0]["review_required"])
        self.assertTrue(finished["report"]["review_required"])
        self.assertIsNone(finished["report"]["criteria"][0]["independent_level"])

    def test_incomplete_conditional_review_cannot_publish(self):
        def inspect(output_type,instructions,context,usage):
            if output_type is EvaluationAudit:return EvaluationAudit(verdicts=[])
            return self.fake_call(output_type,instructions,context,usage)
        with patch("app.services.simulator_v2_engine.structured_call",side_effect=inspect),self.assertRaises(EvaluationError):
            advance(self.snapshot,{"type":"submit_answer","text":"增加2个百分点"})

    def test_learning_context_omits_withdrawn_reports_and_preserves_missing_evidence(self):
        finished,_=advance(self.snapshot,{"type":"finish"})
        finished.update(session_id="own-session",status="inconclusive")
        context=learning_context([finished])
        self.assertEqual(context["reports"][0]["observations"],[])
        self.assertIn("source=own-session",context["next_task"]["url"])
        self.assertTrue(all(c["independent_level"] is None for c in context["reports"][0]["criteria"]))
        finished["report"]["review_required"]=True
        self.assertEqual(learning_context([finished])["reports"],[])
        self.assertEqual(learning_context([])["ongoing"],[])

    def test_linked_job_practice_uses_new_reference_numbers(self):
        linked=initial_snapshot(SessionCreate(idempotency_key="linked-session",source_session_id="previous"))
        self.assertIn("metric_inputs",linked)
        expected=calculate_metrics(*linked["metric_inputs"])
        def inspect(output_type,instructions,context,usage):
            if output_type is Evaluation:
                self.assertEqual(context["reference_check"],expected)
                return Evaluation()
            return self.fake_call(output_type,instructions,context,usage)
        with patch("app.services.simulator_v2_engine.structured_call",side_effect=inspect):
            advance(linked,{"type":"submit_answer","text":"我先计算两期转化率"})

    def test_planner_constraint_changes_use_registered_task_and_matching_reference(self):
        initial=initial_snapshot(SessionCreate(idempotency_key="academic-plan",scenario_id="academic-team-plan",mode="training"))
        def choose_transfer(output_type,instructions,context,usage):
            if output_type is Evaluation:return Evaluation()
            return Plan(next_action="introduce_constraint",criterion_id="A-PLAN",reason_summary="检验迁移",reply="将人数改成999人。")
        with patch("app.services.simulator_v2_engine.structured_call",side_effect=choose_transfer):
            changed,_=advance(initial,{"type":"submit_answer","text":"总共20人时，现有18人时"})
        self.assertNotEqual(initial["task_id"],changed["task_id"])
        self.assertNotIn("999",changed["messages"][-1]["text"])
        self.assertTrue(changed["transfer"])
        self.assertEqual(changed["assistance"],"none")
        def verify_new_reference(output_type,instructions,context,usage):
            if output_type is Evaluation:
                self.assertEqual(context["reference_check"]["shortfall_hours"],1)
                return Evaluation()
            return Plan(next_action="summarize",criterion_id="A-PLAN",reason_summary="结束",reply="整理表现")
        with patch("app.services.simulator_v2_engine.structured_call",side_effect=verify_new_reference):
            advance(changed,{"type":"submit_answer","text":"新题11人时，容量10，缺1人时"})


@unittest.skipUnless(os.getenv("SIMULATOR_V2_TEST_DB")=="1","opt-in isolated PostgreSQL schema")
class PostgresSessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import psycopg
        from app.core.db import get_psycopg_conninfo
        from isolated_database import require_isolated_conninfo
        cls.conninfo=require_isolated_conninfo(get_psycopg_conninfo())
        cls.schema="sim_v2_test_"+uuid4().hex
        with psycopg.connect(cls.conninfo,connect_timeout=5) as conn:
            conn.execute(psycopg.sql.SQL("CREATE SCHEMA {}").format(psycopg.sql.Identifier(cls.schema)))
            conn.execute(psycopg.sql.SQL("SET LOCAL search_path TO {}").format(psycopg.sql.Identifier(cls.schema)))
            migrate(conn)
            migrate(conn)  # Additive migrations are repeatable.
        cls.repo=SessionRepository(cls.conninfo,cls.schema)

    @classmethod
    def tearDownClass(cls):
        import psycopg
        cls.repo.close()
        assert cls.schema.startswith("sim_v2_test_") and len(cls.schema)==44
        with psycopg.connect(cls.conninfo,connect_timeout=5) as conn:
            conn.execute(psycopg.sql.SQL("DROP SCHEMA {} CASCADE").format(psycopg.sql.Identifier(cls.schema)))

    def setUp(self):
        self.request=SessionCreate(idempotency_key=uuid4().hex)
        self.session=self.repo.create("owner",self.request,initial_snapshot(self.request))

    def action(self,key=None):
        return ActionRequest(expected_version=self.session["state_version"],idempotency_key=key or uuid4().hex,
                             task_id=self.session["task_id"],action={"type":"submit_answer","text":"增加2个百分点"})

    def test_owner_idempotency_versions_and_replay(self):
        sid=self.session["session_id"]
        duplicate=self.repo.create("owner",self.request,{})
        self.assertEqual(duplicate["session_id"],sid)
        with self.assertRaises(StoreError) as failure:self.repo.get(sid,"other")
        self.assertEqual(failure.exception.status,404)
        request=self.action()
        run,fresh=self.repo.accept(sid,"owner",request)
        self.assertTrue(fresh)
        self.assertEqual(self.repo.accept(sid,"owner",request),(run,False))
        with self.assertRaises(StoreError):self.repo.accept(sid,"owner",self.action())
        work=self.repo.begin(sid,run)
        self.assertIsNotNone(work)
        self.assertIsNone(self.repo.begin(sid,run))
        self.assertTrue(self.repo.complete(sid,run,work[0],"awaiting_student"))
        self.assertFalse(self.repo.complete(sid,run,{},"completed"))
        records=self.repo.events(sid,"owner")
        self.assertEqual([r["event_type"] for r in records],["task_ready","accepted","activity","task_ready"])
        self.assertEqual(len(self.repo.events(sid,"owner",records[-2]["sequence"])),1)

    def test_cancel_rejects_late_output(self):
        sid=self.session["session_id"]
        run,_=self.repo.accept(sid,"owner",self.action())
        work=self.repo.begin(sid,run)
        current=self.repo.get(sid,"owner")
        self.repo.cancel(sid,"owner",current["state_version"])
        self.assertFalse(self.repo.complete(sid,run,work[0],"completed"))
        self.assertEqual(self.repo.get(sid,"owner")["status"],"cancelled")

    def test_failure_preserves_input_and_allows_explicit_new_attempt(self):
        sid=self.session["session_id"]
        request=self.action()
        run,_=self.repo.accept(sid,"owner",request)
        self.repo.fail(sid,run)
        self.assertEqual(self.repo.accept(sid,"owner",request),(run,False))
        current=self.repo.get(sid,"owner")
        self.assertEqual(current["status"],"failed_retryable")
        self.assertEqual(current["saved_submission"],request.action.model_dump())
        self.assertEqual(current["observations"],[])
        self.assertEqual(self.repo.events(sid,"owner")[1]["data"]["action"]["text"],"增加2个百分点")

    def test_same_key_different_content_is_rejected(self):
        sid=self.session["session_id"]
        request=self.action()
        self.repo.accept(sid,"owner",request)
        request.action.text="篡改"
        with self.assertRaises(StoreError) as error:self.repo.accept(sid,"owner",request)
        self.assertEqual(error.exception.status,409)

    def test_artifact_dedup_ownership_and_revocation_invalidate_report(self):
        sid=self.session["session_id"]
        artifact=extract_artifact("proof.txt","本人设计问卷".encode())
        with self.assertRaises(StoreError):self.repo.attach_artifact(sid,"other",1,artifact,b"proof")
        attached=self.repo.attach_artifact(sid,"owner",1,artifact,b"proof")
        duplicate=self.repo.attach_artifact(sid,"owner",1,artifact,b"proof")
        self.assertEqual(duplicate["state_version"],attached["state_version"])
        self.assertEqual(len(duplicate["artifacts"]),1)
        self.session=attached
        run,_=self.repo.accept(sid,"owner",self.action())
        snapshot,_=self.repo.begin(sid,run)
        snapshot["observations"]=[{"id":"o1","criterion_id":"J-EVIDENCE","task_id":snapshot["task_id"],"level":3,"eligibility":"independent_observation","observation":"贡献有材料","evidence_refs":[{"source_id":artifact["segments"][0]["id"],"quote":"本人设计问卷"}]}]
        from app.services.simulator_v2_engine import report
        status=report(snapshot,"测试结束")
        original=snapshot["report"]["id"]
        self.repo.complete(sid,run,snapshot,status)
        current=self.repo.get(sid,"owner")
        revoked=self.repo.revoke_artifact(sid,"owner",artifact["id"],current["state_version"])
        self.assertTrue(revoked["report"]["review_required"])
        self.assertEqual(revoked["report"]["supersedes_id"],original)
        self.assertTrue(all(c["independent_level"] is None for c in revoked["report"]["criteria"]))
        self.assertNotIn(artifact["segments"][0],revoked["materials"])
        self.assertEqual(revoked["observations"][0]["evidence_refs"][0]["quote"],"[材料已撤回]")
        self.assertTrue(self.repo.ready())

    def test_linked_context_is_live_private_and_rejects_withdrawal_during_run(self):
        sid=self.session["session_id"]
        artifact=extract_artifact("proof.txt","本人设计问卷".encode())
        self.session=self.repo.attach_artifact(sid,"owner",1,artifact,b"proof")
        run,_=self.repo.accept(sid,"owner",self.action())
        snapshot,_=self.repo.begin(sid,run)
        from app.services.simulator_v2_engine import report
        status=report(snapshot,"测试结束")
        self.repo.complete(sid,run,snapshot,status)
        source=self.repo.get(sid,"owner")
        request=SessionCreate(idempotency_key=uuid4().hex,source_session_id=sid)
        linked=initial_snapshot(request)
        # Old persisted copies must be treated as references, never trusted.
        linked["prior_context"]={**learning_context([source])["reports"][0],"stale_secret":"copied private text"}
        self.session=self.repo.create("owner",request,linked)
        child=self.session["session_id"]
        self.assertNotIn("prior_context",self.session)
        self.assertNotIn("copied private text",json.dumps(self.repo.list_sessions("owner")))
        run,_=self.repo.accept(child,"owner",self.action())
        work,_=self.repo.begin(child,run)
        self.assertEqual(work["prior_context"]["report_id"],source["report"]["id"])
        self.repo.revoke_artifact(sid,"owner",artifact["id"],source["state_version"])
        with self.assertRaisesRegex(StoreError,"接续依据已更新"):
            self.repo.complete(child,run,work,"awaiting_student")
        self.repo.fail(child,run)
        self.session=self.repo.get(child,"owner")
        retry,_=self.repo.accept(child,"owner",self.action())
        refreshed,_=self.repo.begin(child,retry)
        self.assertIsNone(refreshed["prior_context"])
        self.assertTrue(self.repo.complete(child,retry,refreshed,"awaiting_student"))
        self.assertNotIn("prior_context",self.repo.get(child,"owner"))
        foreign=initial_snapshot(request)
        foreign["prior_context_ref"]={"session_id":sid}
        self.session=self.repo.create("other",request,foreign)
        run,_=self.repo.accept(self.session["session_id"],"other",self.action())
        hidden,_=self.repo.begin(self.session["session_id"],run)
        self.assertIsNone(hidden["prior_context"])
        self.assertIsNone(hidden["_prior_context_revision"])

    def test_share_preview_confirm_scope_expiry_revocation_and_source_change(self):
        from app.services.simulator_v2_shares import ShareRepository
        from app.services.simulator_v2_engine import report
        grants=ShareRepository(self.repo)
        sid=self.session["session_id"]
        artifact=extract_artifact("share-proof.txt",b"synthetic evidence")
        self.session=self.repo.attach_artifact(sid,"owner",1,artifact,b"synthetic evidence")
        run,_=self.repo.accept(sid,"owner",self.action())
        work,_=self.repo.begin(sid,run)
        status=report(work,"结束")
        self.repo.complete(sid,run,work,status)
        self.session=self.repo.get(sid,"owner")
        target={"kind":"enterprise","id":"company-x","name":"Company X"}
        preview=grants.preview(sid,"owner",self.session["state_version"],target,30)
        self.assertEqual(preview["status"],"preview")
        self.assertEqual(grants.received("enterprise","company-x","employee"),[])
        active=grants.change(preview["id"],"owner","confirm")
        self.assertEqual(active["status"],"active")
        self.assertEqual(grants.change(preview["id"],"owner","confirm"),active)
        self.assertNotIn("observations",active["summary"])
        self.assertNotIn("claims",active["summary"])
        self.assertEqual(grants.received("enterprise","company-y","other"),[])
        self.assertEqual(grants.received("school","company-x","other"),[])
        with self.assertRaises(StoreError):grants.change(preview["id"],"other","revoke")
        with self.assertRaises(StoreError):grants.validate_application(preview["id"],"owner","company-y")
        self.assertEqual(grants.validate_application(preview["id"],"owner","company-x"),preview["id"])
        # Submit an actual package into this same isolated schema; the package
        # stores only the grant reference and never duplicates its private data.
        import psycopg
        from app.services import application_service
        from app.schemas.students import ApplicationSubmitRequest
        from app.core.config import get_settings
        from app.api.routes.enterprise import enterprise_application_package
        # Pooler endpoints may reject startup options; set the isolated schema
        # on each test connection before application code commits its DDL.
        real_connect = psycopg.connect
        def isolated_connect(*args, **kwargs):
            conn = real_connect(self.conninfo, **kwargs)
            conn.execute(psycopg.sql.SQL("SET search_path TO {}").format(psycopg.sql.Identifier(self.schema)))
            conn.commit()
            return conn
        with self.repo.connection() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS app_enterprise_companies(company_id TEXT PRIMARY KEY,name TEXT NOT NULL)")
            conn.execute("CREATE TABLE IF NOT EXISTS app_enterprise_jobs(job_id TEXT PRIMARY KEY,company_id TEXT NOT NULL,title TEXT NOT NULL,location TEXT NOT NULL,required_skills JSONB NOT NULL,description TEXT,status TEXT DEFAULT 'open',created_by TEXT,created_at TIMESTAMPTZ DEFAULT NOW(),updated_at TIMESTAMPTZ DEFAULT NOW())")
            conn.execute("INSERT INTO app_enterprise_companies VALUES ('company-x','Company X') ON CONFLICT DO NOTHING")
            conn.execute("INSERT INTO app_enterprise_jobs(job_id,company_id,title,location,required_skills) VALUES ('qa-job','company-x','QA role','QA','[]') ON CONFLICT DO NOTHING")
        payload=ApplicationSubmitRequest.model_validate({"training_share_id":preview["id"],"job_id":"qa-job","job_title":"QA role","company":"untrusted name",
            "resume_name":"qa.txt","resume_text":"synthetic resume","target_job":"QA role",
            "target_profile":{key:"QA" for key in ("target_role","business_focus","personal_edge","challenge_boundary","success_signal")},
            "resume_analysis":{"analysis_id":"qa","student_id":"owner","resume_name":"qa.txt","target_job":"QA role","extracted":{"candidate_name":"QA","education":[],"skills":[],"projects":[],"internship_experience":[]},"analysis":{"fit_score":0,"fit_summary":"QA","highlights":[],"risks":[],"suggestions":[]},"created_at":"2026-09-28"},
            "assessment_result":{"assessment_id":"qa","overall_score":100,"summary":"client claim","dimensions":[],"recommendations":[],"created_at":"2026-09-28"}})
        with patch.object(application_service,"_conninfo",return_value=self.conninfo),patch.object(application_service.psycopg,"connect",side_effect=isolated_connect),patch("app.services.simulator_v2_shares.shares",grants),patch.object(get_settings(),"simulator_v2_enabled",True):
            submitted=application_service.submit_application("owner",payload)
            package=enterprise_application_package(submitted.application.id,("employee","company-x")).package
            self.assertEqual(package.training_share_id,preview["id"])
            self.assertEqual(package.company,"Company X")
            self.assertIsNone(package.assessment_result.overall_score)
            self.assertEqual(package.simulation_digest,[])
        application_service.APPLICATION_PACKAGE_STORE.pop("owner",None)
        self.assertEqual(grants.received("enterprise","company-x","employee",preview["id"])[0]["summary"],active["summary"])
        school=grants.preview(sid,"owner",self.session["state_version"],{"kind":"school","id":"teacher-a","name":"Teacher A"},7)
        grants.change(school["id"],"owner","confirm")
        self.assertEqual(grants.received("school","teacher-b","teacher-b"),[])
        with self.repo.connection() as conn:
            conn.execute("UPDATE sim_v2_shares SET expires_at=NOW()-INTERVAL '1 second' WHERE id=%s",(school["id"],))
        self.assertEqual(grants.received("school","teacher-a","teacher-a")[0]["status"],"expired")
        self.repo.revoke_artifact(sid,"owner",artifact["id"],self.session["state_version"])
        stale=grants.received("enterprise","company-x","employee",preview["id"])[0]
        self.assertEqual(stale["status"],"stale")
        self.assertIsNone(stale["summary"])
        self.assertEqual(stale["report_id"],active["report_id"])
        grants.change(preview["id"],"owner","revoke")
        with self.assertRaises(StoreError):grants.received("enterprise","company-x","employee",preview["id"])
        self.assertIn("share_read",[e["event_type"] for e in self.repo.events(sid,"owner")])


if __name__=="__main__":
    unittest.main()
