import io
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from zipfile import ZipFile

from app.services import practice_setup, recommendation_service


class StudentPracticeSetupTest(unittest.TestCase):
    def test_import_groups_material_by_topic_and_keeps_source_lines(self):
        text = "第一个任务是提交项目原型\n课程截止时间是下周五\n问题是两项任务冲突\n"
        result = practice_setup.prepare_material("项目.md", text.encode(), "project")
        self.assertEqual([x["label"] for x in result["observations"]], ["任务与目标", "截止与安排", "冲突与卡点"])
        self.assertEqual(result["observations"][1]["location"], "第 2 行")
        self.assertIn("课程截止时间是下周五", result["suggested_situation"])

    def test_zip_accepts_text_and_reports_unreadable_items(self):
        content = io.BytesIO()
        with ZipFile(content, "w") as archive:
            archive.writestr("小组/对话.md", "甲：怎么安排任务？\n乙：建议明天提交进度。\n甲：我负责初稿。")
            archive.writestr("视频.mp4", b"unreadable")
        result = practice_setup.prepare_material("材料.zip", content.getvalue(), "team")
        self.assertEqual(result["skipped"], ["视频.mp4"])
        self.assertEqual(result["interaction"][0], {"speaker": "成员 1", "acts": ["询问", "确认"]})
        self.assertEqual(result["observations"][0]["file"], "对话.md")

    def test_practice_focus_records_and_resume_have_separate_evidence(self):
        report = {"url": "/student/simulators/lab?session=existing", "criteria": [
            {"label": "证据核验", "independent_level": 2, "assisted_level": None},
            {"label": "反思", "independent_level": None, "assisted_level": None},
        ]}
        draft = SimpleNamespace(resume_text="技能：Python、SQL\n负责使用 Python 分析项目数据", analysis=SimpleNamespace(target_job="数据分析师"))
        with (
            patch.object(practice_setup, "get_settings", return_value=SimpleNamespace(simulator_v2_enabled=True)),
            patch.object(practice_setup.repository, "list_sessions", return_value=[]),
            patch.object(practice_setup, "learning_context", return_value={"reports": [report]}),
            patch.object(practice_setup, "get_resume_draft", return_value=draft),
        ):
            result = practice_setup.practice_focus("owner")
        self.assertEqual(result["target_job"], "数据分析师")
        self.assertEqual([(i["skill"], i["kind"]) for i in result["items"]], [("证据核验", "observation"), ("SQL", "resume")])

    def test_live_recommendations_dont_invent_when_no_database(self):
        with patch.object(recommendation_service, "get_psycopg_conninfo", return_value=None):
            result = recommendation_service.get_job_recommendations("owner")
        self.assertEqual(result.status, "empty")
        self.assertEqual(result.items, [])

    def test_live_job_coverage_uses_resume_text_and_leaves_unknown_blank(self):
        connection = MagicMock()
        connection.execute.return_value.fetchall.return_value = [
            ("open-role", "开发实习", "企业", ["Java", "TypeScript"]),
            ("no-requirements", "协作实习", "企业", []),
        ]
        with (
            patch.object(recommendation_service, "get_psycopg_conninfo", return_value="isolated"),
            patch.object(recommendation_service.psycopg, "connect") as connect,
            patch.object(recommendation_service, "get_resume_draft", return_value=SimpleNamespace(resume_text="JavaScript、TypeScript")),
        ):
            connect.return_value.__enter__.return_value = connection
            result = recommendation_service.get_job_recommendations("owner")
        self.assertEqual(result.status, "available")
        self.assertEqual([i.match_score for i in result.items], [50, None])
        self.assertIn("简历提到 1 / 2 项岗位技能", result.items[0].reasons)
