import csv
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from app.competition.prepare import CsvParts, audit_document_text, business_summary, decoded_name, export_jobs, inventory, iter_jobs, link_ocr_evidence, normalize_job, prepare_documents, profile_jobs, text_quality, unpack_member, write_json


class CompetitionImportTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.raw = {"招聘岗位": "数据分析", "企业名称": "某企业", "工作城市": "北京", "职位描述": '使用 SQL，制作报表\n解释"变化"',
                    "招聘发布日期": "2024-12-03 ", "招聘发布年份": "2024.0", "最低月薪": "0", "最高月薪": "", "招聘人数": "若干",
                    "关联股票代码": "1", "学历要求": "本科", "要求经验": "应届毕业生"}

    def csv(self, name, rows):
        path = self.root / name
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(self.raw))
            writer.writeheader()
            writer.writerows(rows)
        return path

    def test_verbatim_multiline_and_unknown_quantities(self):
        row, issues = normalize_job(self.raw, "graduate", "jobs.csv", 12)
        self.assertEqual(row["description"], self.raw["职位描述"])
        self.assertEqual(row["skills"], self.raw["职位描述"])
        self.assertIsNone(row["headcount"])
        self.assertIsNone(row["salary_min"])
        self.assertIn("salary_unknown", issues)
        self.assertEqual(row["stock_code"], "000001")
        self.assertEqual(row["posted_at"], "2024-12-03")
        self.assertEqual(row["posted_year"], "2024")
        self.assertEqual(row["source_record"], 12)
        path = self.csv("multiline.csv", [self.raw, self.raw])
        rows = list(iter_jobs(path, "graduate"))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][0]["source_record"], 2)
        self.assertEqual(rows[1][0]["description"], self.raw["职位描述"])
        one, _ = normalize_job({**self.raw, "招聘发布日期": ""}, "a", "first.csv", 1)
        two, _ = normalize_job({**self.raw, "招聘发布日期": ""}, "b", "second.csv", 1)
        self.assertNotEqual(one["record_key"], two["record_key"])

    def test_invalid_date_year_and_salary_do_not_become_values(self):
        row, issues = normalize_job({**self.raw, "招聘发布日期": "2024-02-30", "最低月薪": "9000", "最高月薪": "8000", "招聘人数": "2 人"}, "listed", "a.csv", 1)
        self.assertEqual(row["headcount"], 2)
        self.assertEqual(row["posted_at"], "")
        self.assertIsNone(row["salary_max"])
        self.assertIn("salary_order", issues)
        self.assertIn("invalid_date", issues)
        _, issues = normalize_job({**self.raw, "招聘发布年份": "2023"}, "listed", "a.csv", 1)
        self.assertIn("date_year_conflict", issues)
        _, issues = normalize_job({**self.raw, "招聘发布年份": "NaN"}, "listed", "a.csv", 1)
        self.assertIn("invalid_year", issues)

    def test_schema_by_names_rejects_truncated_csv(self):
        path = self.csv("bad.csv", [self.raw])
        with path.open("a", encoding="utf-8") as stream:
            stream.write("not,enough,fields\n")
        with self.assertRaisesRegex(ValueError, "列数"):
            list(iter_jobs(path, "graduate"))

    def test_complete_profile_is_not_labeled_as_sample_or_unique(self):
        path = self.csv("source.csv", [self.raw, {**self.raw, "招聘发布年份": "2025", "招聘发布日期": "2025-01-01"}])
        result = profile_jobs(path, "graduate", self.root / "profile.json")
        self.assertEqual(result["records"], 2)
        self.assertEqual(result["years"], {"2024": 1, "2025": 1})
        self.assertIn("尚未跨源去重", result["counts_are"])
        self.assertEqual(len(result["sha256"]), 64)

    def test_explicit_scope_exact_dedup_and_conflicting_ads(self):
        first = self.csv("first.csv", [self.raw, {**self.raw, "工作城市": "上海"}])
        second = self.csv("second.csv", [self.raw, {**self.raw, "最低月薪": "5000", "最高月薪": "8000"}, {**self.raw, "招聘发布年份": "2022"}])
        result = export_jobs([("graduate", first), ("listed", second)], self.root / "export", years={"2024"}, cities={"北京"})
        self.assertEqual(result["counts"], {"scanned": 5, "in_scope": 4, "exported": 2, "duplicate": 1, "rejected": 1})
        self.assertEqual(result["files"][0]["records"], 2)
        self.assertTrue(result["jobs_fit_empty_workspace_quota"])
        with (self.root / "export" / result["files"][0]["file"]).open(encoding="utf-8-sig", newline="") as stream:
            imported = next(csv.DictReader(stream))
        self.assertEqual(imported["skills"], self.raw["职位描述"])
        self.assertNotIn("description", imported)
        with self.assertRaisesRegex(ValueError, "明确"):
            export_jobs([], self.root / "another", years=set(), cities={"北京"})
        with self.assertRaisesRegex(ValueError, "为空"):
            export_jobs([], self.root / "export", years={"2024"}, cities={"北京"})

    def test_byte_and_record_shards_never_truncate_unicode(self):
        parts = CsvParts(self.root / "parts", "policy", ["title", "content"], max_bytes=150, max_rows=2)
        rows = [{"title": "政策", "content": "保留中文\n和引号\""} for _ in range(5)]
        for row in rows:
            parts.append(row)
        files = parts.close()
        self.assertEqual(len(files), 3)
        restored = []
        for file in files:
            self.assertLessEqual(file["bytes"], 150)
            with (self.root / "parts" / file["file"]).open(encoding="utf-8-sig", newline="") as stream:
                restored.extend(csv.DictReader(stream))
        self.assertEqual(restored, rows)
        with self.assertRaisesRegex(ValueError, "超过"):
            parts.append({"title": "x", "content": "文" * 100})

    def test_zip_metadata_repair_and_explicit_destination(self):
        original = "就业数据/本科报告.zip"
        self.assertEqual(decoded_name(original.encode("utf-8").decode("cp437")), original)
        archive = self.root / "source.zip"
        with zipfile.ZipFile(archive, "w") as stream:
            stream.writestr("../outside.txt", "原文")
            stream.writestr("data.csv", "field\nvalue\n")
            stream.writestr("__MACOSX/._junk", "unused")
        result = unpack_member(archive, "../outside.txt", self.root / "controlled" / "safe.txt")
        self.assertEqual((self.root / "controlled" / "safe.txt").read_text(encoding="utf-8"), "原文")
        self.assertEqual(len(result["sha256"]), 64)
        self.assertFalse((self.root.parent / "outside.txt").exists())
        self.assertEqual(len(inventory(self.root)["archives"][0]["members"]), 1)

    def test_business_aggregate_keeps_establishment_snapshot_definition(self):
        archive = self.root / "business.zip"
        text = "省份,成立年份,行业一级,登记状态,主体数,平均注册资本(万元)\n北京,2024,软件,存续,4,30\n北京,2023,软件,注销,2,20\n"
        with zipfile.ZipFile(archive, "w") as stream:
            stream.writestr("data/04_agg_prov_year_industry_status.csv", text)
        result = business_summary(archive, self.root / "business.json")
        self.assertEqual(result["sum_subjects"], 6)
        self.assertEqual(result["establishment_years"], {"2023": 2, "2024": 4})
        self.assertIn("不是各年", result["definition"])

    def test_visible_but_corrupt_pdf_text_is_not_treated_as_numbers(self):
        self.assertTrue(text_quality("\x13\x11\x13\x15\x01ᅷℂ͇") ["needs_encoding_or_ocr_review"])
        self.assertFalse(text_quality("2024 届毕业半年后月收入\n人民币元/月 6199") ["needs_encoding_or_ocr_review"])

    def test_document_text_keeps_tables_duplicates_and_conversion_failures(self):
        from docx import Document
        doc = Document()
        doc.add_paragraph("地方产业政策原文")
        table = doc.add_table(rows=1, cols=2)
        table.cell(0, 0).text, table.cell(0, 1).text = "产业", "软件"
        first, duplicate, old = self.root / "a.docx", self.root / "b.docx", self.root / "old.doc"
        doc.save(first)
        duplicate.write_bytes(first.read_bytes())
        old.write_bytes(b"legacy-document")
        result = prepare_documents([first, duplicate, old, self.root / "missing.pdf"], self.root / "text")
        self.assertEqual(len(result["documents"]), 1)
        self.assertEqual(result["documents"][0]["duplicates"], [str(duplicate.resolve())])
        self.assertEqual(len(result["failures"]), 2)
        data = json.loads((self.root / "text" / result["documents"][0]["text_file"]).read_text(encoding="utf-8"))
        self.assertIn("产业\t软件", data["sections"][1]["text"])
        self.assertTrue((self.root / "text" / "table-candidates.json").exists())

    def test_empty_scanned_pdf_is_not_marked_as_successful_text(self):
        output = self.root / "scanned"
        write_json(output / "pages.json", {"sections": [{"page": i, "text": ""} for i in range(1, 6)]})
        write_json(output / "manifest.json", {"documents": [{"source": "scanned.pdf", "sha256": "test", "text_file": "pages.json", "sections": 5, "empty_sections": [1, 2, 3, 4, 5]}]})
        result = audit_document_text(output)
        self.assertEqual(result["suspect_documents"], 1)
        entry = json.loads((output / "manifest.json").read_text(encoding="utf-8"))["documents"][0]
        self.assertTrue(entry["mostly_empty_requires_image_review"])
        self.assertEqual(entry["text_status"], "encoding_or_ocr_review_required")

    def test_ocr_partial_runs_join_by_source_hash_and_verify_page_signature(self):
        output, ocr = self.root / "text", self.root / "ocr"
        write_json(output / "manifest.json", {"documents": [{"source": "scan.pdf", "sha256": "source-hash", "sections": 2, "mostly_empty_requires_image_review": True}]})
        for i, provider in [(1, "cpu"), (2, "directml")]:
            run = ocr / str(i)
            write_json(run / "manifest.json", {"engine": "rapidocr-onnxruntime", "sha256": "source-hash", "all_selected_completed": True, "completed_pages": [i], "signature": str(i), "provider": provider})
            write_json(run / f"page-{i:04}.json", {"page": i, "signature": str(i), "text": "待复核"})
        result = link_ocr_evidence(output, [ocr])
        self.assertEqual(result["ocr_pages"], 2)
        self.assertTrue(result["all_flagged_covered"])
        write_json(ocr / "2" / "page-0002.json", {"page": 2, "signature": "other-model"})
        with self.assertRaisesRegex(ValueError, "签名"):
            link_ocr_evidence(output, [ocr])


if __name__ == "__main__":
    unittest.main()
