import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pydantic import ValidationError

from app.schemas.career_card import CareerCard
from app.services import agent_state_service, career_card_service, interview_service as interview


class InterviewTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(agent_state_service, "_MEMORY_STORE", {}))
        self.enterContext(patch.object(agent_state_service, "get_psycopg_conninfo", return_value=None))
        self.enterContext(patch.object(interview, "get_psycopg_conninfo", return_value=None))
        self.save = self.enterContext(patch.object(interview.simulation_persistence_service, "save_simulation"))

    def test_next_question_must_use_previous_answer_and_four_rounds_feed_the_review(self):
        answer_text = ["我按来源建立了四组标签。", "我把展厅的门线作为客流边界。", "高峰时先留出一个小组缓冲。", "我会告知志愿者每次变动的理由。"]
        prompts = []

        def model(_system, prompt, **_kwargs):
            step, contents = prompt.split("面试数据：\n", 1)
            payload = json.loads(contents)
            prompts.append(payload)
            if "生成当前一题" in step:
                number = payload["round"]
                anchor = payload["previous_answers"][-1]["answer"] if number > 1 else "策展助理"
                return {"title": f"面试问题 {number}", "question": f"请说明第 {number} 题中的具体判断依据？", "anchor": anchor}, None
            return {"summary": "整场反馈", "findings": [
                {"dimension": key, "level": n, "round": n, "quote": answer_text[n - 1], "feedback": "证据反馈", "next_step": "练习一个例子"}
                for n, (key, _, _) in enumerate(interview.RUBRIC, 1)
            ]}, None

        with patch.object(interview, "llm_generate_json", side_effect=model):
            result = interview.start_interview("student-a", interview.InterviewStart(target_job="策展助理"))
            session_id = result["episodeId"]
            for round_number, answer in enumerate(answer_text, 1):
                reply = interview.InterviewReply(round=round_number, text=answer)
                result = interview.answer_interview(session_id, "student-a", reply)
                self.assertEqual(result["turns"] == [], round_number < 4)
            repeated = interview.answer_interview(session_id, "student-a", reply)

        self.assertEqual(repeated, result)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(prompts), 5)
        self.assertEqual([row["answer"] for row in prompts[-1]["transcript"]], answer_text)
        self.assertEqual(result["turns"][0]["aggregate"]["overallScore"], 62.5)
        self.assertEqual(self.save.call_count, 2)
        self.assertTrue(all(call.kwargs["idempotent"] for call in self.save.call_args_list))
        with self.assertRaises(interview.InterviewError) as missing:
            interview.get_interview(session_id, "student-b")
        self.assertEqual(missing.exception.status, 404)

    def test_unavailable_or_unanchored_questions_leave_previous_round_available(self):
        first = {"title": "岗位理解", "question": "作为编辑，你如何交代选题依据？", "anchor": "编辑"}
        with patch.object(interview, "llm_generate_json", return_value=(first, None)):
            start = interview.start_interview("student-a", interview.InterviewStart(target_job="编辑"))
        session_id = start["episodeId"]
        reply = interview.InterviewReply(round=1, text="我先核对原始资料来源。")
        for invalid in [(None, "model unavailable"), (first, None)]:
            with patch.object(interview, "llm_generate_json", return_value=invalid):
                with self.assertRaises(interview.InterviewError) as error:
                    interview.answer_interview(session_id, "student-a", reply)
                self.assertEqual(error.exception.status, 503)
                self.assertEqual(interview.get_interview(session_id, "student-a"), start)
        self.save.assert_not_called()


class CareerCardTest(unittest.TestCase):
    def test_draft_prefill_does_not_share_and_uses_confirmable_skills(self):
        draft = SimpleNamespace(resume_text="使用 SQL 编写查询", analysis=SimpleNamespace(
            target_job="数据实习", extracted=SimpleNamespace(skills=["SQL", "Python"]),
        ))
        with (patch.object(career_card_service, "_stored_card", return_value=None),
              patch.object(career_card_service, "get_resume_draft", return_value=draft)):
            card = career_card_service.get_own_card("student")
        self.assertEqual(card.skills, ["SQL"])
        self.assertFalse(card.share_with_application_companies)

    def test_private_card_and_unsafe_project_link(self):
        with patch.object(career_card_service, "_stored_card", return_value=CareerCard(target_role="数据实习")):
            self.assertIsNone(career_card_service.get_shared_card("student"))
        with self.assertRaises(ValidationError):
            CareerCard(projects=[{"title": "作品", "contribution": "个人贡献", "url": "javascript:alert(1)"}])
