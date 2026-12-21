import copy
import unittest
from unittest.mock import patch

from app.competition import catalog, planning
from app.competition.curriculum_intake import parse_native_plan
from app.competition.case_comparison import compare_routes
from app.services import research_service
from test_competition_research import fixture


class MultiMajorTest(unittest.TestCase):
    def test_source_page_uses_physical_identity_across_intake_prefixes(self):
        pack=fixture();p=pack["corpus"][0];p.update(id="supp:other:1:0",source_id="other",offset=0)
        with patch.object(research_service,"load",return_value=pack) as load:
            result=research_service.source_page("school-a","school","digest","other",1)
            load.assert_called_once_with("school-a","school","digest")
            self.assertEqual(result["id"],"supp:other:1:0")
        with patch.object(research_service,"load",return_value=pack):
            with self.assertRaises(ValueError):research_service.source_page("school-a","school","digest","other",2)

    def test_process_route_keeps_existing_hours_even_when_candidate_adds_more_lab(self):
        before={"credits":2,"hours":32,"theory_hours":16,"experiment_hours":16,"practice_hours":0}
        result=compare_routes([{"major":"材料科学与工程","course_id":"C1","before":before,"after":before|{"theory_hours":8,"experiment_hours":24}}])
        pilot=next(r for r in result["rows"] if r["route"]=="process_pilot")
        self.assertEqual(pilot["after"],before)
        self.assertEqual(pilot["extra_experiment_hours_if_all_offered_once"],0)
        full=next(r for r in result["rows"] if r["route"]=="balanced_practice")
        self.assertEqual(full["extra_experiment_hours_if_all_offered_once"],8)
    def test_same_year_tracks_require_exact_source_and_matching_demand(self):
        pack=fixture();plan=pack["campus"]["plans"][0]
        plan["source_id"]="a"*24
        special=copy.deepcopy(plan);special.update(program_type="实验班",source_id="b"*24)
        pack["campus"]["comparison_plans"]=[special]
        request={"major":"软件工程","version":2024,"goal":"依据原件调整课程内容","decision_year":2026}
        with self.assertRaisesRegex(ValueError,"多个培养类别"):planning.build_context(pack,{},request)
        context=planning.build_context(pack,{},request|{"source_id":"b"*24})
        self.assertEqual(context["plan"]["program_type"],"实验班")
        with self.assertRaisesRegex(ValueError,"不对应"):planning.build_context(pack,{},request|{"source_id":"b"*24,"market_profile":"materials"})

    def test_profiles_preserve_counts_and_prevent_unrelated_course_lookup(self):
        pack=fixture();plan=copy.deepcopy(pack["campus"]["plans"][0]);plan.update(major="材料科学与工程",source_id="b"*24,market_profile_ids=["materials"])
        plan["courses"][0].update(name="材料Python实验",source_id="b"*24)
        pack["campus"]["comparison_plans"]=[plan]
        market=copy.deepcopy(pack["market"]);market["profile"]={"id":"materials","label":"材料专项","majors":["材料科学与工程"]};pack["market_profiles"]={"materials":market}
        catalog.validate(pack)
        result=catalog.query(pack,{"market_profile":"materials"})
        self.assertEqual(result["count"],2)
        self.assertEqual(result["skills"][0]["course_titles"][0]["name"],"材料Python实验")
        context=planning.build_context(pack,{}, {"major":"材料科学与工程","version":2024,"market_profile":"materials","goal":"复核材料课程与需求","decision_year":2026})
        self.assertEqual(context["evidence"][0]["facts"]["profile"]["id"],"materials")
        for change in (lambda p:p["market_profiles"]["materials"]["profile"].pop("label"),lambda p:p["campus"]["comparison_plans"][0].update(market_profile_ids=None)):
            invalid=copy.deepcopy(pack);change(invalid)
            with self.assertRaises(ValueError):catalog.validate(invalid)
        market["facts"][0][-1]+=1
        with self.assertRaises(ValueError):catalog.validate(pack)

    def test_native_parser_handles_bilingual_codes_duplicate_rows_and_chapter_end(self):
        text="毕业总学分：161.5\n四、课程设置与学分分布表\n"
        for i in range(40):text+=f"B1A{i:06d}\n物理课程{i}\nPhysics {i}\n2\n32\n16\n16\n0\n二\n春\n必修\n"
        text+="B1A000000\n物理课程0\nPhysics 0\n2\n32\n16\n16\n0\n二\n春\n必修\n"
        pages=[{"page":1,"text":text},{"page":2,"text":"五、核心课程先修逻辑关系图\nB1A999999 误识别课程 2 32 32 0 0"}]
        plan=parse_native_plan(pages,source_id="a"*24,major="应用物理学",version=2022,program_type="普通本科",major_code="070202",market_profile_ids=["physical"])
        self.assertEqual(len(plan["courses"]),40)
        self.assertEqual(plan["courses"][0]["name"],"物理课程0")
        self.assertEqual(len(plan["intake_audit"]["duplicate_occurrences"]),1)
        self.assertEqual(plan["minimum_credits"],161.5)


if __name__=="__main__":unittest.main()
