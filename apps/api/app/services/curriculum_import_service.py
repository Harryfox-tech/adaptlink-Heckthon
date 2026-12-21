"""Owner-scoped raw-document intake, durable page checkpoints and dynamic catalogs."""
from __future__ import annotations
import copy
import hashlib
import uuid
from datetime import datetime,timezone
from pathlib import Path

from psycopg.types.json import Jsonb

from app.competition import catalog,document_intake as intake
from app.core.config import get_settings
from app.services import research_service,planning_service
from app.services.decision_service import connect,POOL,SLOTS

DDL=(Path(__file__).resolve().parents[2]/'migrations/009_curriculum_imports.sql').read_text(encoding='utf-8')


def get(owner,role,item_id):
    with connect() as conn:
        conn.execute(DDL)
        row=conn.execute('SELECT filename,source_sha256,status,pages,extractions,draft,error,catalog_digest,lease_until FROM app_curriculum_imports WHERE id=%s AND owner_id=%s AND role=%s',(item_id,owner,role)).fetchone()
        confirmed=conn.execute('SELECT metadata FROM app_research_catalogs WHERE owner_id=%s AND role=%s AND digest=%s',(owner,role,row[7])).fetchone() if row and row[7] else None
    if not row:raise ValueError('未找到当前账号的培养方案导入任务')
    status=row[2]
    if status=='running' and (row[8] is None or row[8]<datetime.now(timezone.utc)):status='interrupted'
    return {'id':item_id,'filename':row[0],'source_sha256':row[1],'status':status,'page_count':len(row[3]),'completed_pages':len(row[4]),'draft':row[5],'error':row[6],'catalog_digest':row[7],'confirmed_catalog':confirmed[0] if confirmed else None}


def create(owner,role,filename,content):
    name=Path(filename.replace('\\','/')).name[:180]
    try:pages=intake.pages_from_document(name,content)
    except ValueError:raise
    except Exception as exc:raise ValueError('文件无法读取，可能已损坏或格式不符；请重新导出PDF或DOCX后上传') from exc
    settings=get_settings()
    if settings.ai_provider!='openai' or not settings.openai_api_key:raise ValueError('尚未配置可用模型连接，原始文件未被模板分析替代')
    signature=hashlib.sha256(content).hexdigest()
    with connect() as conn:
        conn.execute(DDL);conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',('curriculum:'+role+':'+owner+':'+signature,))
        previous=conn.execute('SELECT id FROM app_curriculum_imports WHERE owner_id=%s AND role=%s AND source_sha256=%s ORDER BY created_at DESC LIMIT 1',(owner,role,signature)).fetchone()
        if previous:return get(owner,role,previous[0]),False
        item_id=uuid.uuid4().hex
        conn.execute("INSERT INTO app_curriculum_imports(id,owner_id,role,filename,source_sha256,model_id,content,pages,status) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'queued')",(item_id,owner,role,name,signature,settings.openai_model,content,Jsonb(pages)))
    return get(owner,role,item_id),True


def enqueue(owner,role,item_id):
    if not SLOTS.acquire(blocking=False):raise ValueError('处理队列已满，文件任务已保存，请稍后继续识别')
    def worker():
        try:execute(owner,role,item_id)
        finally:SLOTS.release()
    try:POOL.submit(worker)
    except Exception:SLOTS.release();raise


def resume(owner,role,item_id):
    item=get(owner,role,item_id)
    if item['status'] not in ('failed','interrupted','queued'):raise ValueError('当前任务无需恢复')
    with connect() as conn:
        conn.execute("UPDATE app_curriculum_imports SET status='queued',error=NULL,lease_token=NULL,lease_until=NULL,updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s AND (status IN ('failed','queued') OR (status='running' AND (lease_until IS NULL OR lease_until<NOW())))",(item_id,owner,role))
    return get(owner,role,item_id)


def execute(owner,role,item_id):
    token=uuid.uuid4().hex
    with connect() as conn:
        conn.execute(DDL)
        row=conn.execute("UPDATE app_curriculum_imports SET status='running',lease_token=%s,lease_until=NOW()+INTERVAL '5 minutes',updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s AND status='queued' RETURNING pages,extractions,source_sha256,model_id",(token,item_id,owner,role)).fetchone()
    if not row:return
    try:
        if row[3]!=get_settings().openai_model:raise ValueError('模型配置已变化')
        pages,extractions,signature=row[:3]
        for page in pages[len(extractions):]:
            result=intake.extract_page(page,'\n'.join(p['text'] for p in pages[:2]),planning_service.generate)
            extractions.append(result)
            with connect() as conn:
                changed=conn.execute("UPDATE app_curriculum_imports SET extractions=%s,lease_until=NOW()+INTERVAL '5 minutes',updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s AND lease_token=%s AND status='running'",(Jsonb(extractions),item_id,owner,role,token)).rowcount
                if not changed:raise ValueError('任务租约已变化')
        draft=intake.assemble(pages,extractions,signature)
        with connect() as conn:
            conn.execute("UPDATE app_curriculum_imports SET status='needs_confirmation',draft=%s,error=NULL,lease_until=NULL,updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s AND lease_token=%s",(Jsonb(draft),item_id,owner,role,token))
    except Exception:
        with connect() as conn:
            conn.execute("UPDATE app_curriculum_imports SET status='failed',error=%s,lease_until=NULL,updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s AND lease_token=%s",('文件识别未完成；已识别页保留，可继续识别或提供更清晰原件。未返回固定课程或分析。',item_id,owner,role,token))


def source_page(owner,role,item_id,page):
    with connect() as conn:
        conn.execute(DDL);row=conn.execute('SELECT pages FROM app_curriculum_imports WHERE id=%s AND owner_id=%s AND role=%s',(item_id,owner,role)).fetchone()
    if not row:raise ValueError('未找到当前账号的原件')
    value=next((p for p in row[0] if p['page']==page),None)
    if not value:raise ValueError('原件没有该页或逻辑节')
    return value


def confirm(owner,role,item_id,metadata,demand_digest,profile_id):
    item=get(owner,role,item_id)
    if item['status']=='committed':
        pack=research_service.load(owner,role,item['catalog_digest'])
        research_service.upload(owner,role,catalog.encode(pack))
        return {'catalog':catalog.metadata(pack),'import':item}
    if item['status']!='needs_confirmation':raise ValueError('请先完成原件识别')
    draft=item['draft']
    if len(draft['courses'])<2:raise ValueError('具有学分与总学时的课程不足两门；请核对缺失行并提供补充原件，暂不编造课程数值')
    if any('不一致' in s or '冲突' in s for s in draft['issues']):raise ValueError('原件包含不同专业/年级或冲突课程，请按培养方案拆分后上传')
    pack=copy.deepcopy(research_service.load(owner,role,demand_digest))
    available={'digital',*pack.get('market_profiles',{})}
    if profile_id not in available:raise ValueError('当前账号没有选定的需求数据，需先提供相关岗位资料')
    source_id=item['source_sha256'][:24]
    courses=[{**r,'version':metadata['version'],'requirement':'见上传原件','credit_scope':'列示课程含可选项，不等于每名学生修读量'} for r in draft['courses']]
    minimum=draft['metadata'].get('minimum_credits')
    if minimum is not None:
        import re
        all_text='\n'.join(p['text'] for p in [source_page(owner,role,item_id,n+1) for n in range(item['page_count'])])
        label=r'(?:毕业总学分|最低毕业学分|毕业学分(?:要求)?|总学分(?:要求)?)\s*[：:为共不低于]*\s*'
        if not re.search(label+re.escape(f'{minimum:g}')+r'(?:\.0+)?(?![\d.])',all_text):minimum=None
    plan={**metadata,'source_id':source_id,'minimum_credits':minimum,'minimum_credits_status':'source_extracted' if minimum is not None else 'not_provided',
          'structural_adjustments_allowed':not any(r.get('source_hour_scheme') in ('theory_practice','partial') for r in courses),
          'market_profile_ids':[profile_id],'courses':courses,'intake_audit':{'method':'model_document_extraction','unresolved_rows':draft['unresolved'],'notice':draft['notice']}}
    corpus=[p for p in pack['corpus'] if p['kind'] in ('provided_policy','industry_interpretation','national_report')]
    with connect() as conn:pages=conn.execute('SELECT pages FROM app_curriculum_imports WHERE id=%s AND owner_id=%s AND role=%s',(item_id,owner,role)).fetchone()[0]
    for page in pages:
        for offset in range(0,len(page['text']),6000):
            corpus.append({'id':f"{source_id}:{page['page']}:{offset}",'source_id':source_id,'filename':item['filename'],'sha256':item['source_sha256'],'page':page['page'],
                           'kind':'case_curriculum','method':'uploaded_document_text','locator_kind':page['locator_kind'],'offset':offset,'text':page['text'][offset:offset+6000]})
    pack['campus']={'institution':metadata['institution'],'primary_major':metadata['major'],'comparison_major':'','region':pack['market']['city'],
        'plans':[plan],'comparison_plans':[],'course_changes':[],'school_outcomes':[],'admissions_evidence':[],'syllabi':[],
        'sources':[{'id':source_id,'filename':item['filename'],'sha256':item['source_sha256'],'kind':'curriculum','pages':len(pages),'url':''}],
        'boundaries':['本方案由当前用户原始文件动态提取，确认的学校/专业/年级/培养类别为用户确认信息。',
                      '所关联岗位数据由用户明确选择，只代表该专项；没有继承其他学校的就业、招生、课程、方向或人工分析。',
                      '未列明分项学时的课程保留待核对；毕业最低学分缺失时不据此核验完整毕业约束。'],
        'program_readiness':[{'major':metadata['major'],'status':'curriculum_ready','plans':1,'courses':len(courses),'missing':[],'notice':'由本次上传原件提取，待分析和教学复核。'}]}
    pack['corpus']=corpus;pack['input_origin']='user_uploaded_document';pack['built_at']=datetime.now(timezone.utc).isoformat()
    for key in ('case_analysis','case_compiler_fingerprint','supplement'):pack.pop(key,None)
    catalog.validate(pack);meta=catalog.metadata(pack);research_service.upload(owner,role,catalog.encode(pack));digest=meta['digest']
    with connect() as conn:conn.execute("UPDATE app_curriculum_imports SET status='committed',catalog_digest=%s,updated_at=NOW() WHERE id=%s AND owner_id=%s AND role=%s AND status='needs_confirmation'",(digest,item_id,owner,role))
    return {'catalog':meta,'import':get(owner,role,item_id)}
