"""Create a local, source-bound editing/review handoff; no DB or model calls."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import shutil
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.competition import catalog
from app.competition.case_report import report
from app.competition.case_study import compiler_fingerprint
from app.services.research_service import export_bundle


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def table(path, rows):
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            out = {}
            for k, value in row.items():
                if isinstance(value, (dict, list)):
                    value = json.dumps(value, ensure_ascii=False)
                if isinstance(value, str) and value.startswith(('=', '+', '-', '@', '\t', '\r')):
                    value = "'" + value
                out[k] = value
            writer.writerow(out)


def build(pack_path: Path, work: Path, output: Path, tasks: list[Path], requirements: Path | None = None):
    pack = json.loads(gzip.decompress(pack_path.read_bytes()))
    catalog.validate(pack)
    if pack.get('case_compiler_fingerprint') != compiler_fingerprint():
        raise ValueError('Rebuild the reference catalog with current compiler before handoff')
    folders = ['01_报告原稿', '02_数据与来源', '03_方法与方案', '04_原始依据', '05_离线复算', '06_平台实际输出', '07_审查与改稿']
    output.mkdir(parents=True, exist_ok=True)
    for name in folders:
        (output / name).mkdir(exist_ok=True)
    manuscript = report(pack)
    (output / folders[0] / '企业赛方案报告_可修改原稿.md').write_text(manuscript, encoding='utf-8')
    campus = pack['campus']; followup = pack['case_analysis']['followup_analysis']
    core = [p for p in campus['plans'] + campus.get('comparison_plans', []) if p['major'] in ('软件工程', '计算机科学与技术') and p['program_type'] == '普通本科']
    core_ids = {p['source_id'] for p in core}
    core_names = {'北航_2021届毕业生就业质量报告.pdf', '北航_2022届毕业生就业质量报告.pdf'} | {s['filename'] for row in pack['reference']['rows'] for s in row['sources']}
    registry = {}
    for source in campus['sources']:
        registry[source['id']] = {**source, 'source_id': source['id']}
    for item in pack['corpus']:
        source = registry.setdefault(item['source_id'], {k: item[k] for k in ('source_id', 'filename', 'sha256', 'kind')})
        source.setdefault('methods', set()).add(item['method'])
    # Search only the known source roots, not runtimes or large recruitment trees.
    candidates = defaultdict(list)
    roots = [work/'buaa-input', work/'documents', work/'provincial-documents'] + sorted(work.glob('supplement-*'))
    for root in roots:
        for path in root.rglob('*'):
            if path.is_file() and path.suffix.lower() in ('.pdf', '.html', '.htm', '.docx', '.csv', '.txt', '.md'):
                candidates[path.name].append(path)
    for path in work.parent.iterdir():
        if path.is_file(): candidates[path.name].append(path)
    sources = []
    for sid, item in sorted(registry.items()):
        original = None
        for path in candidates[item['filename']]:
            if sha(path) == item['sha256']:
                original = path; break
        used = sid in core_ids or item['filename'] in core_names
        copied = ''
        if used:
            if original is None:
                raise ValueError('Missing original or digest mismatch: ' + item['filename'])
            destination = output/folders[3]/(sid + '_' + item['filename'])
            shutil.copy2(original, destination)
            if sha(destination) != item['sha256']:
                raise ValueError('Copied original differs')
            copied = destination.relative_to(output).as_posix()
        sources.append({'source_id': sid, '文件名': item['filename'], 'SHA256': item['sha256'],
                        '资料类别': item['kind'], '用于主报告': used, '源文件路径': str(original or ''), '交接副本': copied,
                        '登记网址': item.get('url', ''), '提取方法': sorted(item.get('methods', [])),
                        '核对状态': '本次文件指纹核对' if original else '未在本次限定目录找到；保留索引，不冒称原件已复制'})
        if used and original and original.with_suffix('.structured.json').is_file():
            derived=original.with_suffix('.structured.json');data=json.loads(derived.read_text(encoding='utf-8'))
            if data.get('sha256') != item['sha256']:
                raise ValueError('Structured scan belongs to another original')
            target=output/folders[1]/(sid+'_扫描结构化派生副本.json');shutil.copy2(derived,target)
            sources.append({'source_id':'DERIVED-'+sid,'文件名':derived.name,'SHA256':sha(derived),
                            '资料类别':'OCR与数值修订派生副本，非原件','用于主报告':True,'源文件路径':str(derived),
                            '交接副本':target.relative_to(output).as_posix(),'关联原件SHA256':item['sha256'],
                            '核对状态':'结构化副本绑定原件；含原OCR值/修改记录，不等于独立人工签核'})
    if requirements:
        registration=json.loads((requirements/'来源与校验.json').read_text(encoding='utf-8'))
        registered={x['sha256']:x for x in registration['downloads']}
        for original in sorted(requirements.iterdir()):
            if original.suffix.lower() not in ('.pdf','.docx'):continue
            fingerprint=sha(original)
            if fingerprint not in registered:raise ValueError('Unregistered official requirement: '+original.name)
            target=output/folders[3]/('赛事要求_'+original.name);shutil.copy2(original,target)
            if sha(target)!=fingerprint:raise ValueError('Copied requirement differs')
            sources.append({'source_id':'RULE-'+fingerprint[:24],'文件名':original.name,'SHA256':fingerprint,
                            '资料类别':'官网原题/数据材料入口，非观测数据','用于主报告':True,'源文件路径':str(original),
                            '交接副本':target.relative_to(output).as_posix(),'登记网址':registered[fingerprint]['url'],
                            '核对状态':'与2026-11-12官网核验登记指纹一致；未声称本次重新联网核验'})
        shutil.copy2(requirements/'来源与校验.json',output/folders[1]/'官网原题来源与校验.json')
    for item in pack['market']['sources']:
        original = work/'recruitment'/item['filename']
        if not original.is_file() or original.stat().st_size != item['bytes']:
            raise ValueError('Recruitment source absent or size changed')
        sources.append({'source_id': 'DATA-'+item['dataset'], '文件名': item['filename'], 'SHA256': item['sha256'],
                        '资料类别': '招聘原始CSV', '用于主报告': True, '源文件路径': str(original), '交接副本': '',
                        '字节': item['bytes'], '记录数': item['raw_records'],
                        '核对状态': 'SHA256沿用建库登记；本次核对字节数。约23GB原始CSV未重复打包，不能将大小核对冒充重新全文件哈希。'})
    table(output/folders[1]/'全部来源登记.csv', sources)
    write_json(output/folders[1]/'资料包版本.json', {'catalog_digest': catalog.fingerprint(pack), 'gzip_sha256': sha(pack_path),
               'case_compiler_fingerprint': compiler_fingerprint(), 'built_at': pack['built_at'], 'original_pack': str(pack_path)})
    scope = {'start_year': 2023, 'end_year': 2025, 'market_profile': 'digital'}
    demand = catalog.query(pack, scope)
    table(output/folders[1]/'主口径_需求术语.csv', demand['skills'])
    table(output/folders[1]/'主口径_岗位族.csv', demand['families'])
    table(output/folders[1]/'招聘敏感性六口径.csv', followup['demand_sensitivity'])
    table(output/folders[1]/'本校专业去向_原值与分母.csv', [r for r in campus['school_outcomes'] if r['major'] in ('软件工程', '计算机科学与技术')])
    table(output/folders[1]/'全国参照_原值与物理页表号.csv', pack['reference']['rows'])
    table(output/folders[1]/'招生资料_总体与适用边界.csv', campus['admissions_evidence'])
    courses = [{'major': p['major'], 'year': p['version'], 'program_type': p['program_type'], **row} for p in core for row in p['courses']]
    table(output/folders[1]/'主报告三份培养方案课程表.csv', courses)
    associations = []
    matrices = [('软件工程', campus.get('association_matrix', {}))] + [(p['major'], p.get('association_matrix', {})) for p in core if p['major'] == '计算机科学与技术']
    for major, matrix in matrices:
        for row in matrix.get('rows', []): associations.append({'major': major, **row})
    table(output/folders[1]/'正式课程毕业要求关联.csv', associations)
    table(output/folders[2]/'四门课程调整与原件定位.csv', followup['course_content_proposals'])
    table(output/folders[2]/'同条件三路线.csv', followup['route_comparison']['rows'])
    table(output/folders[2]/'资源预算压力测试.csv', followup['route_comparison']['resource_stress'])
    validation=followup['route_comparison'].get('implementation_validation')
    if validation:
        table(output/folders[2]/'课程实施三情景.csv',validation['rows'])
        write_json(output/folders[2]/'课程实施情景假设.json',{k:v for k,v in validation.items() if k!='rows'})
    table(output/folders[2]/'四年外部收入情景.csv', followup['external_four_year_outlook']['rows'])
    write_json(output/folders[2]/'趋势基线与滚动回测.json', followup['external_four_year_outlook']['backtests'])
    write_json(output/folders[2]/'招生反馈与指标口径.json', {'admissions': followup['admissions_mechanism'], 'metric_gates': followup['metric_gates']})
    (output/folders[2]/'分析思路与计算方法.md').write_text('''# 分析思路与计算方法

主对象是北航2024级普通本科软件工程，2023级作版本对照，计算机2024普通本科作同校对照。新增专业用于测试平台换输入能力，不用来扩大主报告结论。

1. 保持原件与版本：培养类别、年级、课程代码、理论/实验/实践、原件SHA256与物理页分别保存。扫描识别值经过守恒检查和有记录的修订；不宣称全部单元格经独立人工核对。原件158学分与分年小计156等冲突保留。
2. 招聘统计：两源原始表→北京2021—2026窗口→软件数字规则→精确去重；主分析取2023—2025。原始记录序号是CSV逻辑记录，不是换行序号；广告数不换算空缺数。market.rules、词表、分类优先顺序、事实列均在离线复算包内。术语占比=提及该术语广告数/同口径去重广告数；多术语可重叠。岗位族按单分类规则统计。规则准确率尚未独立标注验证。
3. 敏感性：全样本、两个来源、本科表述、应届组合、最近完整年分别计算；前12术语Jaccard=两集合交集/并集。它不是模型精度；相同排名不证明总体代表性。
4. 供给诊断：课程—毕业要求矩阵只代表设计支撑。课程列表包含可选项，不能全部相加作为每名学生毕业学分。标题和招聘词不能直接产生学生能力缺口分数。学校原有方向保留，候选选修路径每条限修6+任修6学分，三条是替代路线。
5. 方案比较：对同一组四门课程比较现状、既有实践内试点、实践试点与学时结构调整。总学分与总学时分别守恒，模块分别按理论、实验、实践守恒。新增实验需求=max(0,拟议实验-原实验)逐课累加；假定每课一个教学班开一次。0/8/16课时是压力条件，不能宣称学校有这些资源。
6. 规模：直接就业占比=直接就业人数/毕业人数；含升学去向=(直接就业+境内升学+境外升学)/毕业人数。保留原始报告标签与截止日期，不自行认定赛方最终口径。招生动态调整是一套连续同口径观测、容量门、评审和回退机制，不按广告数自动计算招生人数。2026决策、2027新招生按四年制通常2031毕业；不能解释2027—2030已在校学生人数变化。
7. 外部收入：全国软件工程2022—2025四届半年后月收入，比较last_value与drift；后两届各做一次只用过去值的一年滚动回测。同两折选方法不是独立测试。2027—2030的两个趋势基线各施加-5%/0/+5%年度冲击，冲击从2025最后观测届累计：income=baseline(year)*(1+shock)^(year-2025)。这是声明的压力假设，不是置信区间、北航起薪或课程收益。
8. 核心验证：官网原题PDF物理第3页要求前后/反事实/情景至少一种，就业率、起薪、技能匹配度是例子，三项全部预测不是统一必备门槛。本稿选择与课程动作相连的三情景教学供给/实施风险。对每专业同组课程比较，新增实验按0/50/100%完成；其他教学保持拟议安排，尚未补课时的缺口=新增实验需求*(1-完成比例)，已交付总学时=原总学时-缺口，实验及实践交付量=拟议实验+实践-缺口；理论变化单独保留。原有实验实践不能再计新增收益。预算先满足，师资机位和教学审批另行确认；原候选没有新增实验时情景自然相同。完成比例是压力条件，不是概率或能力提升。0%时允许没有供给收益且出现缺课风险，不隐藏不利结果。该验证支持条件化的教学机会与可执行性分析，不支持真实能力/就业因果收益；就业三指标继续作为口径明确后的扩展。
9. 后续实测：固定任务、量表、对照范围、评阅一致性、缺失和退出处理应在试点前锁定并记录；真实教学实施与追踪才可提供能力/就业效果证据。没有数据支持的响应系数不填任意提升。

参考稿的四门候选由分析者设定，再由共享程序编译和复算；平台实际任务则由成熟模型依据原始事实自行生成、复核、修订。两条来源不同，不把参考稿冒充平台自主输出。没有训练或微调大模型。离线复算不会调用模型或数据库；重生成模型方案需要在平台创建新任务。
''', encoding='utf-8')
    (output/folders[1]/'主报告到底用了哪些数据.md').write_text('''# 主报告使用范围

|资料|用途|没有用于什么|
|---|---|---|
|两份招聘全量CSV（8,996,146及9,870,395条）|建立北京窗口，再作数字专项筛选/去重；主口径2023—2025为18,718条；需求/岗位族/敏感性|不是空缺数、全市场需求或实际录用人数|
|北航软件普通本科2023、2024和计算机普通本科2024三份培养方案|课程、学分学时、既有方向、毕业要求关联及改课原件定位|不是全部选修项都必修，不是学生实测技能；不以双培替代|
|北航2021、2022届学校就业报告的相应专业行|毕业分母、直接就业/境内境外升学与原去向落实率|不拼成近五年专业序列，不提供本校起薪，不把升学算失业|
|赛方四份全国就业报告|172项全国/学科参照；主收入情景实际使用软件工程2022—2025四届7056、7061、7092、7227元|不是北航收入，不直接改名起薪；软件四届收入单元格保留看图转录记录，2025报告另有字库问题|
|招生/资源/学院背景公开资料|说明总体、届别和现实容量未确认；形成条件反馈机制|不拿全校人数、毕业生生源或地区大类计划填专业全国实际入学|
|政策及产业解读文本|在平台检索证据库中可查询；本稿不对其编造政策强度分数或因果系数|登记在库不等于每篇已用于主报告结论；原文类型保持区别|
|新增材料、物理、数学、英语、法学资料|平台换专业/培养类别的输入与真实运行覆盖|不把软件/计算机主结论推广给所有专业；英语法学不冒充已有现行完整方案|
|官网原题PDF与材料入口DOCX|核对任务/交付边界，附登记来源|不是就业或招聘观测数据|

工商聚合、气体漂移/轴承/发动机寿命链接不作为本稿专业调整量化输入。后者与当前赛题方向不同。已有数据不需要为了训练而拼成训练集；当前没有大模型训练。数据表是原件派生计算或索引，拟议课程模块/冲击/资源预算是设计与假设，两者在03分开。

全部来源登记中“用于主报告”主要标识主稿关键原件与支撑表；其余资料属于检索/扩展证据。请结合逐行审查表定位实际论断，不把全库277份原件都写成已逐一支持主报告。
''', encoding='utf-8')
    assumptions = [
        ('资源预算', '0/8/16新增实验课时；每门一班开一次', '设计压力测试', '不是学校实际容量；换班数须重算'),
        ('年度收入冲击', '-5%/0/+5%', '分析者声明假设', '不是增长率估计或置信区间'),
        ('招生上限', '0/5%/10%；连续观察2/3年', '可讨论控制参数', '不是校方制度或已估计最优值'),
        ('收入总体', '全国软件工程毕业半年后收入', '报告原指标', '不是北航起薪'),
        ('适用市场', '北京数字专项广告', '限定样本', '不是全国或专业全部就业市场'),
        ('课改收益', '无可识别的就业/收入改善参数', '未知', '不填任意提升系数'),
        ('实验执行比例', '0/50/100%', '声明的压力条件，不是概率或估计', '先满足预算；未上完且未补回则显示缺课，不声称实际总量守恒'),
        ('独立复核', '未有学科专家签核或锁定标签集', '待人工完成', '工程测试或模型自评不能替代'),
    ]
    table(output/folders[2]/'假设与未确认项.csv', [dict(zip(('事项','值或状态','性质','修改边界'), row)) for row in assumptions])
    # Exact frozen compiler+data replay. Includes bounded public evidence; no auth.
    result = catalog.brief(pack, scope)
    (output/folders[4]/'数据支撑_可复算包.zip').write_bytes(export_bundle(pack, scope, result))
    (output/folders[4]/'复算与改稿说明.md').write_text('''# 复算与改稿

将本目录ZIP解压到一个新文件夹，使用Python 3.10+运行 `python -S run.py`。只用标准库，不连模型、不连数据库。应显示PASS；实际复算筛选/占比、六口径敏感性、课程方案/路线资源、趋势与情景，并比较原报告文本。不是从约23GB原CSV重新清洗，也不是独立语义验证。

复制CSV做文字编辑不会自动改变平台计算。只改措辞：另存01中的Markdown并记改稿记录；计算结果、来源或参数改变：先改相应提取/分析代码或真实数据，再重建研究包、重算、生成报告和本交接目录。不要直接改ZIP中的结果去迎合数字。

仓库入口：apps/api/scripts/build_competition_research.py、build_competition_case.py、extend_competition_catalog.py；本交接生成器为build_competition_report_handoff.py。关键分析函数位于app/competition/case_followup.py、case_comparison.py、case_report.py；原始提取为campus.py、reference.py、curriculum_intake.py。命令行参数请运行相应脚本 --help。完整重建须保留登记表中的原件和招聘CSV；任何报错不能用手填PASS替代。
''', encoding='utf-8')
    task_rows=[]
    for path in tasks:
        with zipfile.ZipFile(path) as archive:
            context=json.loads(archive.read('input.json')); result=json.loads(archive.read('result.json'))
        destination=output/folders[5]/(path.parent.parent.name+'_'+path.parent.name+'_'+context['plan']['major']+'.zip')
        shutil.copy2(path,destination)
        task_rows.append({'文件':destination.name,'专业':context['plan']['major'],'培养类别':context['plan']['program_type'],
                          '输入指纹':catalog.fingerprint(context),'检查器':context['reviewer_version'],'模型':result['model_id'],
                          '状态':result['status'],'所选轮次':result['selected_iteration'],'轮数':len(result['iterations']),
                          '独立内容质量已验收':False,'改革效果已证实':False})
    table(output/folders[5]/'平台任务版本对照.csv',task_rows)
    (output/folders[5]/'平台与参考稿区别.md').write_text('''# 平台与参考稿区别

01中的报告是分析者设定候选、程序编译的参考稿；本目录ZIP来自真实账号的实际平台任务。平台输入不包含参考答案、case_analysis或人工报告。不要将不同候选课程不相同判为平台失败；应检查事实正确、建议具体、同条件取舍、可复核验证和边界。

ZIP解压后运行 `python -S verify.py`：检查文件指纹、课程/模块/分项守恒、路线、资源、原文定位、就业反馈；含模型内容复核的版本还检查复核契约，v14还重算教学执行三情景。验证通过不代表语义或教学效果通过。旧任务保留其原计算版本，不冒充已用新版本重跑。v11失败记录保留，不删去以美化成功率。

平台使用成熟模型分别生成与复核，失败保留候选与阶段，支持恢复。复核输出格式失效时最多再修一次；不是无限重试，也不会由程序替模型编造引文。最终仍须人工审查，不能宣称“与参考报告质量等价已证明”。
''', encoding='utf-8')
    section_sources = {
        '1': ['全部来源登记.csv','分析思路与计算方法.md'],
        '2': ['主报告三份培养方案课程表.csv','全部来源登记.csv'],
        '3': ['主口径_需求术语.csv','主口径_岗位族.csv','招聘敏感性六口径.csv','正式课程毕业要求关联.csv','本校专业去向_原值与分母.csv'],
        '4': ['四门课程调整与原件定位.csv','同条件三路线.csv','资源预算压力测试.csv'],
        '5': ['招生反馈与指标口径.json','招生资料_总体与适用边界.csv'],
        '6': ['课程实施三情景.csv','课程实施情景假设.json','全国参照_原值与物理页表号.csv','四年外部收入情景.csv','趋势基线与滚动回测.json','招生反馈与指标口径.json'],
        '7': ['假设与未确认项.csv','分析思路与计算方法.md'],
        '8': ['复算与改稿说明.md'], '9':['全部来源登记.csv','平台任务版本对照.csv']}
    ledger=[];section='1';heading=''
    for line, text in enumerate(manuscript.splitlines(),1):
        if text.startswith('## '):heading=text[3:];section=heading.split('.')[0]
        if not text.strip():continue
        ledger.append({'行号':line,'章节':heading,'原文':text,'行SHA256':hashlib.sha256(text.encode()).hexdigest(),
                       '核对入口':section_sources.get(section,[]),'事实_推断_建议_假设_边界':'待审查人逐项归类',
                       '审查状态':'待人工审查','审查人':'','原件物理页或表号':'','修改意见':''})
    table(output/folders[6]/'报告逐行审查表.csv',ledger)
    checks=[{'专业':p['major'],'课程':p['name'],'课程代码':p['course_id'],'原件source_id':p['source_id'],'物理页':p['page'],
             '原学时':p['before'],'拟议学时':p['after'],'建议':p['reason'],'拟议模块':p['proposed_modules'],
             '原文是否支持事实':'待审查','是否误把拟议当原教学内容':'待审查','先修与资源可行':'待审查','审核人':'','意见':''} for p in followup['course_content_proposals']]
    table(output/folders[6]/'课程建议专项复核.csv',checks)
    (output/folders[6]/'审查清单与改稿记录.md').write_text('''# 审查清单与改稿记录

- 打开04原件，按02课程表、去向表、全国参照表的物理页/表号核对。不要把PDF阅读器页和印刷页混用。
- 区分原件事实、程序计算、分析推断、拟议设计、参数假设；在逐行表填写审核人、日期、页码和意见。当前没有预填“专家通过”。
- 课程：理论/实验/实践、模块和学分分别守恒；标题不等于完整内容或学生能力。原表异常应保留，不覆盖原文件。
- 指标：去向包含升学；直接就业占比另列；全国半年收入不等于本校起薪；工作专业相关度不等于技能测评分。
- 方案：三路线同课程、同学分口径；资源是假设还是已证实？备选取舍和分流/回退是否具体？
- 效果：教学执行比例和收入冲击均是假设；核对理论调减、实验交付和未补回课时，不把资源可行写成能力或就业因果收益。原题至少选一种验证方式；三项就业示例指标不是齐备门槛。独立课程技能实测仍未完成。
- 赛方需确认：是否另有结构化就业汇总/标准评测；就业率和起薪允许什么口径。校方需确认：实际招生、机位师资、适用年级；这些不是重新开工的统一门槛。

|版本/日期|修改人|文件与行号|修改内容|证据/复算记录|审核人/状态|
|---|---|---|---|---|---|
|初始交接|待填|报告及表格|自动整理供人工审核|文件清单SHA256与离线复算日志|未签核|

PPT与视频按当前要求暂缓；旧草稿保留在企业赛交付物目录，本交接不将它们作为定稿。
''', encoding='utf-8')
    (output/'00_先读我.md').write_text(f'''# 企业赛报告审查与修改交接

主稿：01_报告原稿/企业赛方案报告_可修改原稿.md。先阅读，再用07的逐行表及课程专项表记录意见；02是已计算表格，03解释计算与方案，04是已核对指纹的关键原件副本，05可脱机复算，06是平台实际输出。

当前主稿是可审查工作稿，不是学校批准方案或最终赛事提交。参考报告与系统任务不是同一来源；方法文档明确说明。主案例为北航软件工程，计算机作对照，其他专业扩展不替代主结论。

先运行 `python -S verify_handoff.py` 可核对本交接文件指纹；科学内容仍需按07的表格审查。05的ZIP另有独立运行入口。

资料版本：{catalog.fingerprint(pack)}。关键原件均以SHA256匹配后复制。完整招聘CSV约23GB，保留原路径/建库登记指纹与字节数，不重复打包；ZIP中有聚合事实与有界公开证据，足以复算本稿，但不是全量原件重清洗。

建议审查顺序：先对课程与指标口径，再看三维诊断、方案取舍和验证，最后润色文字。改变计算或数据后须重新生成；仅修改措辞可在原稿另存新版本并留记录。不要把模型复核或工程测试改写为独立专家认可。

已完成：来源追溯、真实数据统计、具体课程/学时设计、同条件路线资源、课程实施三情景与缺课风险、补充的外部收入情景、程序复算、真实平台生成与复核链。原题允许至少一种验证方式，三项就业示例指标不是必须全部预测。尚未完成：真实课程技能/就业效果实测和人工签核；就业/起薪扩展先确认口径。没有训练/微调大模型；PPT与视频暂缓。

本目录仅在本地整理，未向任何人发送；不含.env、API密钥、登录令牌或本地测试账号密码。复制本目录给队友前，按赛事资料使用范围和团队权限处理原件；原文件路径可能需在另一台电脑重新定位。
''', encoding='utf-8')
    (output/'verify_handoff.py').write_text('''"""Check this frozen local handoff's file integrity, not scientific correctness."""
import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent
rows=json.loads((root/'文件指纹清单.json').read_text(encoding='utf-8'))
for row in rows:
 p=(root/row['path']).resolve()
 if not p.is_relative_to(root):raise ValueError('Manifest path escapes handoff')
 if p.stat().st_size!=row['bytes']:raise ValueError('Size differs: '+row['path'])
 digest=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):digest.update(block)
 if digest.hexdigest()!=row['sha256']:raise ValueError('Digest differs: '+row['path'])
print('PASS handoff file integrity:',len(rows),'files; not content/effect approval')
''',encoding='utf-8')
    manifest=[{'path':str(path.relative_to(output).as_posix()),'bytes':path.stat().st_size,'sha256':sha(path)} for path in sorted(output.rglob('*')) if path.is_file() and path.name!='文件指纹清单.json']
    write_json(output/'文件指纹清单.json',manifest)
    print(json.dumps({'output':str(output),'source_registry_rows':len(sources),'copied_evidence_files':sum(bool(s['交接副本']) for s in sources),'report_lines':len(ledger),'actual_tasks':len(task_rows),'files':len(manifest)},ensure_ascii=False))


if __name__ == '__main__':
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser();p.add_argument('pack',type=Path);p.add_argument('work',type=Path);p.add_argument('output',type=Path);p.add_argument('--task',type=Path,action='append',default=[]);p.add_argument('--requirements',type=Path)
    args=p.parse_args();build(args.pack,args.work,args.output,args.task,args.requirements)
