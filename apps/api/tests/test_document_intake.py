import copy
import io
import json
import os
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlsplit

import psycopg
from docx import Document

from app.competition import document_intake as intake,catalog,planning
from app.services import curriculum_import_service as service,research_service
from test_competition_research import fixture


TEXT='未知学校 陌生交互专业 2025级 普通本科\nX-77 交互实验 2 32 16 8 8\nQ/99 动态系统设计 2 32 16 8 8'


def extraction(text=TEXT):
    return {'institution':'未知学校','major':'陌生交互专业','version':2025,'program_type':'普通本科','minimum_credits':None,
            'courses':[{'course_id':code,'name':name,'credits':2,'hours':32,'theory_hours':16,'experiment_hours':8,'practice_hours':8,'quote':quote} for code,name,quote in [('X-77','交互实验','X-77 交互实验 2 32 16 8 8'),('Q/99','动态系统设计','Q/99 动态系统设计 2 32 16 8 8')]],'issues':[]}


class DocumentIntakeTest(unittest.TestCase):
    def test_arbitrary_codes_real_docx_and_exact_quoted_numbers(self):
        doc=Document();doc.add_paragraph(TEXT);stream=io.BytesIO();doc.save(stream)
        pages=intake.pages_from_document('unknown.docx',stream.getvalue())
        result=intake.extract_page(pages[0],TEXT,lambda *_:extraction())
        self.assertEqual(len(result['courses']),2)
        self.assertEqual(result['courses'][0]['course_id'],'X-77')
        self.assertEqual(result['courses'][1]['course_id'],'Q/99')
        bad=extraction();bad['courses'][0]['hours']=99
        result=intake.extract_page(pages[0],TEXT,lambda *_:bad)
        self.assertEqual(len(result['courses']),1);self.assertTrue(result['unresolved'][0]['issues'])

    def test_two_component_source_is_explicit_and_never_guessed_as_no_experiments(self):
        row=extraction();row['courses']=row['courses'][:1];row['courses'][0].update(experiment_hours=None,practice_hours=16,quote='X-77 交互实验 2 32 16 16')
        result=intake.extract_page({'page':1,'locator_kind':'physical_page','text':'X-77 交互实验 2 32 16 16'},'',lambda *_:row)
        self.assertEqual(len(result['courses']),1)
        self.assertEqual(result['courses'][0]['source_hour_scheme'],'theory_practice')
        self.assertIn('不表示没有实验',result['courses'][0]['normalization_note'])

    def test_conflicted_code_is_not_reintroduced_by_later_page(self):
        page={'page':1,'text':TEXT,'locator_kind':'physical_page'};first=intake.extract_page(page,TEXT,lambda *_:extraction());second=copy.deepcopy(first)
        second['courses'][0]['credits']=3
        draft=intake.assemble([page],[first,second,first],'a'*64)
        self.assertNotIn('X-77',[c['course_id'] for c in draft['courses']])
        self.assertTrue(draft['issues'])

    def test_partial_components_remain_unknown_and_are_not_blocked_or_backfilled(self):
        raw=extraction();raw['courses']=raw['courses'][:1]
        raw['courses'][0].update(theory_hours=None,practice_hours=None,quote='X-77 交互实验 2 32 8')
        page={'page':1,'text':'X-77 交互实验 2 32 8','locator_kind':'physical_page'}
        result=intake.extract_page(page,'',lambda *_:raw)
        self.assertEqual(len(result['courses']),1)
        course=result['courses'][0]
        self.assertIsNone(course['theory_hours']);self.assertIsNone(course['practice_hours'])
        self.assertEqual(course['experiment_hours'],8)
        self.assertEqual(course['source_hour_scheme'],'partial')
        raw['courses'][0]['credits']=None
        self.assertEqual(len(intake.extract_page(page,'',lambda *_:raw)['courses']),0)


DSN=os.getenv('DECISION_TEST_DSN','')
SAFE=bool(DSN and urlsplit(DSN).hostname in ('localhost','127.0.0.1') and urlsplit(DSN).username=='adaptation_test')


@unittest.skipUnless(SAFE,'requires isolated localhost database')
class ImportStorageTest(unittest.TestCase):
    def setUp(self):
        self.owner='intake-test-'+uuid.uuid4().hex
        self.patches=[patch.object(s,'connect',side_effect=lambda:psycopg.connect(DSN)) for s in (service,research_service)]
        self.patches += [patch.object(service,'get_settings',return_value=SimpleNamespace(ai_provider='openai',openai_api_key='test-only',openai_model='test-only'))]
        for p in self.patches:p.start()
        self.pack=fixture();self.pack['case_analysis']={'secret_answer':'Never inherit this fixed reference'}
        self.pack['campus']['school_outcomes']=[{'major':'Old major','cohort':2022,'graduates':100}]
        self.digest=research_service.upload(self.owner,'school',catalog.encode(self.pack))['catalog']['digest']

    def tearDown(self):
        with service.connect() as conn:
            conn.execute('DELETE FROM app_curriculum_imports WHERE owner_id=%s',(self.owner,))
            conn.execute('DELETE FROM app_research_catalogs WHERE owner_id=%s',(self.owner,))
        for p in reversed(self.patches):p.stop()

    def create(self,pages=None):
        page={'page':1,'text':TEXT,'locator_kind':'physical_page'}
        with patch.object(intake,'pages_from_document',return_value=pages or [page]):return service.create(self.owner,'school','unknown.pdf',b'not-a-real-pdf-test-fixture')[0]

    def test_new_major_is_dynamically_bound_without_old_school_answers_or_outcomes(self):
        item=self.create()
        with patch.object(service.planning_service,'generate',side_effect=lambda *_:extraction()):service.execute(self.owner,'school',item['id'])
        self.assertEqual(service.get(self.owner,'school',item['id'])['status'],'needs_confirmation')
        for owner,role in [(self.owner,'enterprise'),('other','school')]:
            with self.assertRaises(ValueError):service.get(owner,role,item['id'])
        result=service.confirm(self.owner,'school',item['id'],{'institution':'未知学校','major':'陌生交互专业','version':2025,'program_type':'普通本科'},self.digest,'digital')
        new=research_service.load(self.owner,'school',result['catalog']['digest'])
        self.assertNotIn('case_analysis',new)
        self.assertEqual(new['campus']['school_outcomes'],[])
        self.assertEqual(new['campus']['primary_major'],'陌生交互专业')
        context=planning.build_context(new,{},dict(major='陌生交互专业',version=2025,source_id=item['source_sha256'][:24],market_profile='digital',decision_year=2026,goal='依据本次原件改善课程任务与评价'))
        self.assertEqual({e['course_id'] for e in context['evidence'] if e['kind']=='course'},{'X-77','Q/99'})
        other=copy.deepcopy(self.pack);other['campus']['institution']='后来导入的另一个单位'
        research_service.upload(self.owner,'school',catalog.encode(other))
        repeated=service.confirm(self.owner,'school',item['id'],{'institution':'不应覆盖原确认学校','major':'不应覆盖原专业','version':2026,'program_type':'其他'},self.digest,'digital')
        self.assertEqual(repeated['catalog']['digest'],result['catalog']['digest'])
        self.assertEqual(research_service.state(self.owner,'school')['catalog']['institution'],'未知学校')
        self.assertEqual(service.get(self.owner,'school',item['id'])['confirmed_catalog']['major'],'陌生交互专业')

    def test_bad_file_returns_recoverable_message_without_provider_or_parser_details(self):
        with patch.object(intake,'pages_from_document',side_effect=RuntimeError('private parser internal detail')):
            with self.assertRaisesRegex(ValueError,'文件无法读取'):service.create(self.owner,'school','bad.pdf',b'bad file')

    def test_failed_second_page_resumes_without_redoing_first_page(self):
        pages=[{'page':n,'text':TEXT,'locator_kind':'physical_page'} for n in (1,2)]
        item=self.create(pages)
        with patch.object(service.planning_service,'generate',side_effect=[extraction(),RuntimeError('private-provider-detail')]):service.execute(self.owner,'school',item['id'])
        failed=service.get(self.owner,'school',item['id']);self.assertEqual(failed['completed_pages'],1);self.assertEqual(failed['status'],'failed');self.assertNotIn('private-provider',failed['error'])
        service.resume(self.owner,'school',item['id'])
        with patch.object(service.planning_service,'generate',return_value=extraction()) as model:service.execute(self.owner,'school',item['id'])
        self.assertEqual(model.call_count,1)
        self.assertEqual(service.get(self.owner,'school',item['id'])['status'],'needs_confirmation')
