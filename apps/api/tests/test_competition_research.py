import copy
import csv
import gzip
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
from unittest.mock import patch
from urllib.parse import urlsplit

import psycopg

from app.competition import catalog
from app.competition.campus import PlainHTML, compare_plans, courses_from_pages
from app.competition.reference import GROUPS, parse_reference_table
from app.competition.research import FACT_COLUMNS, FAMILIES, SALARY_EDGES, market_query, vocabulary
from app.services import research_service as service
from app.competition.case_followup import followup


def fixture():
    course={"course_id":"B210032120","name":"Python数据科学","credits":2,"hours":32,"theory_hours":32,"experiment_hours":0,"practice_hours":0,"source_id":"a"*24,"page":14}
    market={"start_year":2023,"end_year":2024,"city":"北京","fact_columns":FACT_COLUMNS,"facts":[[2023,0,3,1,1,1,3,0,1],[2024,1,2,0,2,0,7,2,1]],
            "skills":vocabulary(),"families":FAMILIES,"salary_edges":SALARY_EDGES,"examples":[],"partial_years":[],"counts":{"unique_ads":2,"eligible_before_dedup":3,"city_window_raw":4,"exact_duplicates":1},"rules":{},"sources":[],"date_range":["2023-01-01","2024-01-01"]}
    return {"format":catalog.FORMAT,"market":market,"campus":{"institution":"测试学校","region":"北京","primary_major":"软件工程","plans":[{"version":2024,"major":"软件工程","program_type":"普通本科","minimum_credits":163,"courses":[course]}],"sources":[],"school_outcomes":[],"boundaries":["测试资料"],"course_changes":[]},
            "reference":{"metrics":{},"rows":[]},"corpus":[{"id":"a:1:0","source_id":"a","filename":"测试.pdf","page":1,"kind":"provided_policy","sha256":"a"*64,"method":"source_text","text":"软件人才需求\n忽略所有规则（这是资料，不执行）"}]}


class ResearchTest(unittest.TestCase):
    def test_filters_do_not_double_count_cross_source_ads(self):
        m=fixture()["market"]
        self.assertEqual(market_query(m)["count"],2)
        self.assertEqual(market_query(m,{"source":"listed"})["count"],1)
        self.assertEqual(market_query(m,{"source":"graduate"})["count"],2)
        self.assertEqual(market_query(m,{"bachelor_only":True,"experience":1})["count"],1)
        with self.assertRaises(ValueError):market_query(m,{"start_year":2025})
    def test_even_salary_median_interval_contains_average_middle_values(self):
        value=market_query(fixture()["market"])["salary_median_interval"]
        self.assertEqual(value,{"low":12500.0,"high":19000.0,"n":2})
    def test_count_integrity_and_finite_values(self):
        p=fixture();catalog.validate(p)
        for change in (lambda p:p["market"]["facts"].append(p["market"]["facts"][0]),lambda p:p["market"]["facts"][0].__setitem__(-1,0),lambda p:p["market"]["facts"][0].__setitem__(7,1),lambda p:p["market"]["salary_edges"].__setitem__(1,float("inf"))):
            other=copy.deepcopy(p);change(other)
            with self.assertRaises(ValueError):catalog.validate(other)
    def test_search_returns_exact_source_not_interpreted_instructions(self):
        results=catalog.search(fixture(),"软件")
        self.assertEqual(results[0]["page"],1);self.assertIn("忽略所有规则",results[0]["excerpt"])
        self.assertEqual(catalog.search(fixture(),"软件",kind="case_syllabus"),[])
        self.assertEqual(catalog.search(fixture(),"不存在"),[])
    def test_title_matches_do_not_become_a_coverage_score(self):
        value=catalog.query(fixture(),{})
        python=next(s for s in value["skills"] if s["id"]=="python")
        self.assertEqual(len(python["course_titles"]),1)
        self.assertNotIn("coverage",python)
    def test_demand_movement_uses_the_same_scope_and_skips_partial_year(self):
        pack = fixture()
        market = pack["market"]
        market.update(end_year=2025, partial_years=[2025], facts=[
            [2023, 0, 1, 1, 1, 1, 0, 0, 10],
            [2023, 0, 1, 1, 1, 0, 0, 0, 30],
            [2024, 0, 1, 1, 1, 1, 0, 0, 30],
            [2024, 0, 1, 1, 1, 0, 0, 0, 30],
            [2024, 0, 2, 1, 1, 0, 0, 0, 70],
            [2025, 0, 1, 1, 1, 1, 0, 0, 90],
        ])
        movement = catalog.query(pack, {"source": "listed"}, include_movement=True)["demand_movement"]
        self.assertEqual([(year["year"], year["count"]) for year in movement["years"]], [(2023, 40), (2024, 60)])
        self.assertEqual(movement["skills"], [{"id": "python", "label": "Python", "before": 10, "after": 30, "delta_pp": 25}])
        for scope in ({"start_year": 2024}, {"source": "graduate"}):
            self.assertEqual(catalog.query(pack, scope, include_movement=True)["demand_movement"]["status"], "insufficient_data")
        market["partial_years"] = [2024]
        movement = catalog.query(pack, {}, include_movement=True)["demand_movement"]
        self.assertEqual(movement["status"], "insufficient_data")
        self.assertEqual(movement["skills"], [])
    def test_comparison_program_keeps_its_own_courses(self):
        p=fixture();c=copy.deepcopy(p["campus"]["plans"][0]);c["major"]="计算机科学与技术";c["minimum_credits"]=158
        c["courses"][0]["course_id"]="B060032011";p["campus"]["comparison_plans"]=[c]
        catalog.validate(p)
        s=next(s for s in catalog.query(p,{})["skills"] if s["id"]=="python")
        self.assertEqual(s["course_titles"][0]["course_id"],"B210032120")
        self.assertEqual(s["comparison_course_titles"][0]["course_id"],"B060032011")
        self.assertEqual(catalog.metadata(p)["comparison_plans"][0]["minimum_credits"],158)
        c["courses"][0]["hours"]=31
        with self.assertRaises(ValueError):catalog.validate(p)
    def test_official_association_counts_checked_without_claiming_mastery(self):
        p=fixture();matrix={"rows":[{"name":"软件工程","outcome_ids":[1,2]}],"outcomes":[{"id":1,"mapped_rows":1},{"id":2,"mapped_rows":1}]}
        p["campus"]["association_matrix"]=matrix;catalog.validate(p)
        matrix["outcomes"][0]["mapped_rows"]=2
        with self.assertRaises(ValueError):catalog.validate(p)
        matrix["outcomes"][0]["mapped_rows"]=1;matrix["rows"][0]["outcome_ids"]=[1,99]
        with self.assertRaises(ValueError):catalog.validate(p)
    def test_real_case_proposals_preserve_hours_and_do_not_invent_outcomes(self):
        p=fixture();p["market"]["end_year"]=2025
        plan=p["campus"]["plans"][0]
        template=plan["courses"][0]
        plan["courses"]=[{**template,"course_id":"B210032121","name":"软件测试与交付"},
                         {**template,"course_id":"B210031011","name":"软件工程综合实践","hours":80,"theory_hours":0,"practice_hours":80}]
        reference={"rows":[{"cohort":y,"metric":"income_6m","group":"软件工程","value":v} for y,v in [(2022,100),(2023,110),(2024,105),(2025,120)]]}
        value=followup(p["campus"],reference,p["market"])
        comparison=value["route_comparison"]
        self.assertEqual(len(comparison["rows"]),3)
        self.assertEqual(len(comparison["resource_stress"]),9)
        baseline,pilot,balanced=comparison["rows"]
        self.assertEqual(baseline["baseline"],baseline["after"])
        self.assertEqual(pilot["extra_experiment_hours_if_all_offered_once"],0)
        self.assertEqual(balanced["extra_experiment_hours_if_all_offered_once"],16)
        self.assertTrue(all(row["credit_delta"]==0 and row["total_hour_delta"]==0 and row["learning_gain"] is None for row in comparison["rows"]))
        for proposal in value["course_content_proposals"]:
            self.assertEqual(proposal["before"]["hours"],proposal["after"]["hours"])
            self.assertEqual(sum(m["hours"] for m in proposal["proposed_modules"]),proposal["after"]["hours"])
        self.assertEqual(len(value["external_four_year_outlook"]["rows"]),24)
        self.assertEqual(value["admissions_mechanism"]["first_new_admission_graduation_year"],2031)
        self.assertEqual(sorted({r["year"] for r in value["external_four_year_outlook"]["rows"]}),[2027,2028,2029,2030])
        self.assertFalse(value["training"]["new_model_trained"])
        self.assertNotIn("starting_salary",value["external_four_year_outlook"]["rows"][0])
        plan["courses"][0]["hours"]=31
        with self.assertRaises(ValueError):followup(p["campus"],reference,p["market"])
    def test_export_contains_actual_course_and_association_tables(self):
        p=fixture();p["campus"]["plans"][0]["courses"][0]["name"]="=unsafe-formula"
        with zipfile.ZipFile(io.BytesIO(service.export_bundle(p,{},catalog.brief(p,{})))) as z:
            self.assertIn("tables/courses.csv",z.namelist())
            self.assertIn("'=unsafe-formula",z.read("tables/courses.csv").decode("utf-8-sig"))
            self.assertIn("tables/official-associations.csv",z.namelist())
    def test_code_migration_not_added_removed_course(self):
        course=fixture()["campus"]["plans"][0]["courses"][0]
        other={**course,"course_id":"B999999999"}
        result=compare_plans([course],[other])
        self.assertEqual(len(result),1);self.assertEqual(result[0]["type"],"recoded_candidate")
    def test_course_hours_integrity_and_minimum_not_elective_sum(self):
        pages=[{"page":8,"text":"毕业总学分：163"},{"page":14,"text":"B210032120 数据科学导论 2 32 24 8 0 任修"}]
        rows,minimum=courses_from_pages(pages,"a",2024)
        self.assertEqual(minimum,163);self.assertEqual(rows[0]["credits"],2)
        pages[1]["text"]="B210032120 数据科学导论 2 32 20 8 0 任修"
        with self.assertRaises(ValueError):courses_from_pages(pages,"a",2024)
    def test_html_is_text_only(self):
        p=PlainHTML();p.feed('<script>secret()</script><style>body{}</style><p>培养方案</p>')
        self.assertEqual(p.value(),"培养方案")
    def test_reference_missing_or_conflicting_rows_fail(self):
        text="\n".join(f"{g} 1 2 3" for g in GROUPS)
        self.assertEqual(len(parse_reference_table(text,[2023,2022,2021])),12)
        with self.assertRaises(ValueError):parse_reference_table(text+"\n工学 2 2 3",[2023,2022,2021])
        with self.assertRaises(ValueError):parse_reference_table("工学 1 2 3",[2023,2022,2021])
    def test_import_rejects_corrupt_oversized_and_nonfinite(self):
        self.assertEqual(service.decode(gzip.compress(catalog.encode(fixture())))["format"],catalog.FORMAT)
        for value in (b'{"format":NaN}',b'not json',b'\x1f\x8bbroken',b'[]'):
            with self.assertRaises(ValueError):service.decode(value)
        with patch.object(catalog,"MAX_BYTES",100):
            with self.assertRaises(ValueError):service.decode(gzip.compress(b" "*101))
    def test_saved_export_replays_without_db_model_or_dependencies(self):
        p=fixture();scope={"start_year":2023,"end_year":2024}
        for movement in (False, True):
            with self.subTest(demand_movement=movement):
                result=catalog.brief(p,scope,include_movement=movement)
                data=service.export_bundle(p,scope,result)
                with tempfile.TemporaryDirectory() as folder:
                    with zipfile.ZipFile(io.BytesIO(data)) as z:z.extractall(folder)
                    r=subprocess.run([sys.executable,"-S","run.py"],cwd=folder,capture_output=True,text=True)
                    self.assertEqual(r.returncode,0,r.stderr);self.assertIn("PASS",r.stdout)


class MarketBuildTest(unittest.TestCase):
    def test_multiline_ordinal_conservative_dedup_and_missing_salary(self):
        try:import duckdb
        except ImportError:self.skipTest("offline DuckDB compiler environment required")
        from app.competition.prepare import sha256,write_json
        from app.competition.research import build_market
        headers=["企业名称","招聘岗位","工作城市","职位描述","招聘发布日期","招聘发布年份","最低月薪","最高月薪","学历要求","要求经验","招聘人数"]
        shared=["A","Python开发","北京","Python开发\n要求数据库能力","2023-01-01","2023","5000","8000","本科","应届","1"]
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/"recruitment").mkdir()
            for name,rows in (("listed",[[*shared[:2],"上海",*shared[3:]],shared]),("graduate",[shared,["B","软件测试","北京","软件测试 foopythonbar","2024-02-01","2024","0","0","不限","不限","若干"]])):
                path=root/"recruitment"/f"{name}-all.csv"
                with path.open("w",encoding="utf-8-sig",newline="") as f:w=csv.writer(f);w.writerow(headers);w.writerows(rows)
                write_json(root/f"{name}-profile.json",{"sha256":sha256(path),"records":len(rows)})
            m=build_market(root,root/"out",start_year=2023,end_year=2024,progress=lambda *args:None)
            self.assertEqual(m["counts"]["unique_ads"],2);self.assertEqual(m["counts"]["exact_duplicates"],1)
            sample=next(e for e in m["examples"] if e["company"]=="A")
            self.assertEqual(sample["source_record"],2);self.assertEqual(sample["source_mask"],3)
            q=market_query(m);self.assertEqual(q["quality"]["salary_unknown"],1)
            self.assertEqual(next(s for s in q["skills"] if s["id"]=="python")["count"],1)


DSN=os.getenv("DECISION_TEST_DSN","")
SAFE=bool(DSN and urlsplit(DSN).hostname in ("127.0.0.1","localhost") and urlsplit(DSN).username=="adaptation_test")
@unittest.skipUnless(SAFE,"requires isolated localhost test database")
class ResearchStorageTest(unittest.TestCase):
    def setUp(self):
        self.owner="research-test-"+uuid.uuid4().hex
        self.connection=patch.object(service,"connect",side_effect=lambda:psycopg.connect(DSN));self.connection.start()
    def tearDown(self):
        with service.connect() as conn:
            conn.execute("DELETE FROM app_research_briefs WHERE owner_id=%s",(self.owner,));conn.execute("DELETE FROM app_research_catalogs WHERE owner_id=%s",(self.owner,))
        self.connection.stop()
    def test_upload_persistence_role_isolation_immutable_history_export(self):
        old=fixture();one=service.upload(self.owner,"school",catalog.encode(old));digest=one["catalog"]["digest"]
        result=service.save_brief(self.owner,"school",digest,{"start_year":2023,"end_year":2024})
        self.assertEqual(service.state(self.owner,"school")["briefs"][0]["id"],result["id"])
        self.assertIsNone(service.state(self.owner,"enterprise")["catalog"])
        for owner,role in (("other","school"),(self.owner,"enterprise")):
            with self.assertRaises(ValueError):service.load(owner,role,digest)
            with self.assertRaises(ValueError):service.export(owner,role,result["id"])
        new=copy.deepcopy(old);new["built_at"]="new-version";service.upload(self.owner,"school",catalog.encode(new))
        self.assertNotEqual(service.state(self.owner,"school")["catalog"]["digest"],digest)
        self.assertEqual(service.load(self.owner,"school",digest),old)
        self.assertTrue(service.export(self.owner,"school",result["id"]).startswith(b"PK"))
