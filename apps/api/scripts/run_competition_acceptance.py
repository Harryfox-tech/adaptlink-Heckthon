"""Run predeclared real catalogs through the authenticated platform, never mock AI."""
from __future__ import annotations
import argparse
import json
import subprocess
import sys
import time
import uuid
import zipfile
from pathlib import Path

import httpx


def write(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')


def run(api,accounts_file,catalog_path,cases_file,output,timeout):
    accounts=json.loads(accounts_file.read_text(encoding='utf-8'))
    cases=json.loads(cases_file.read_text(encoding='utf-8'))['cases']
    meta=json.loads(catalog_path.with_name('catalog-metadata.json').read_text(encoding='utf-8'))
    output.mkdir(parents=True,exist_ok=True);write(output/'acceptance-plan.json',json.loads(cases_file.read_text(encoding='utf-8')))
    client=httpx.Client(base_url=api.rstrip('/'),timeout=90,trust_env=False,limits=httpx.Limits(max_keepalive_connections=0))
    headers={role:{'Authorization':'Bearer '+accounts[role]['token']} for role in {c['role'] for c in cases}}
    for role,h in headers.items():
        with catalog_path.open('rb') as stream:r=client.post('/organization/research/catalog',headers=h,files={'file':('catalog.json.gz',stream,'application/gzip')})
        r.raise_for_status()
    pending=list(cases);active={};finished=[];deadline=time.monotonic()+timeout
    while (pending or active) and time.monotonic()<deadline:
        for case in list(pending):
            role=case['role']
            if role in active:continue
            folder=output/case['id'];folder.mkdir(exist_ok=True)
            if (folder/'job.json').exists():
                saved=json.loads((folder/'job.json').read_text(encoding='utf-8'));run_id=saved['id']
            else:
                plan=next(p for p in meta['plans']+meta['comparison_plans'] if (p['major'],p['version'],p['program_type'])==(case['major'],case['version'],case['track']))
                payload={'digest':meta['digest'],'scope':{'start_year':2023,'end_year':2025,'market_profile':case['profile']},
                    'request':{'major':case['major'],'version':case['version'],'source_id':plan['source_id'],'market_profile':case['profile'],
                    'goal':case['goal'],'decision_year':2026,'max_iterations':3,'max_lab_conversion':case['conversion']},'request_key':'acceptance-'+uuid.uuid4().hex}
                write(folder/'request.json',payload)
                r=client.post('/organization/research/planning/runs',headers=headers[role],json=payload);r.raise_for_status();saved=r.json();run_id=saved['id'];write(folder/'job.json',saved)
            active[role]={'case':case,'folder':folder,'id':run_id,'last':None};pending.remove(case)
            print(case['id'],'task',run_id,flush=True)
        for role,item in list(active.items()):
            url='/organization/research/planning/runs/'+item['id'];folder=item['folder']
            r=client.get(url,headers=headers[role]);r.raise_for_status();job=r.json();write(folder/'job.json',job)
            state=(job['status'],job['phase'],len(job['iterations']))
            if state!=item['last']:print(item['case']['id'],state,flush=True);item['last']=state
            if job['status'] in ('failed','interrupted') and not (folder/'resume.json').exists():
                write(folder/'resume.json',{'reason':job['status'],'saved_iterations':len(job['iterations']),'policy':'one recovery only'})
                r=client.post(url+'/resume',headers=headers[role]);r.raise_for_status();print(item['case']['id'],'resumed saved checkpoint',flush=True);continue
            if job['status'] in ('queued','running'):continue
            receipt={'case':item['case'],'task_id':item['id'],'status':job['status'],'selected_iteration':None,'replay_exit':None}
            if job['result']:
                r=client.get(url+'/export',headers=headers[role]);r.raise_for_status();archive=folder/'task.zip';archive.write_bytes(r.content)
                replay=folder/'replay';replay.mkdir(exist_ok=True)
                with zipfile.ZipFile(archive) as z:
                    if any('/' in n or '\\' in n for n in z.namelist()):raise ValueError('Unexpected task export path')
                    z.extractall(replay)
                check=subprocess.run([sys.executable,'-S',str(replay/'verify.py')],capture_output=True,text=True,encoding='utf-8',timeout=120)
                (folder/'verify.log').write_text(check.stdout+check.stderr,encoding='utf-8')
                receipt.update(selected_iteration=job['result']['selected_iteration'],replay_exit=check.returncode,content_resolution=job['result'].get('content_resolution'))
            write(folder/'receipt.json',receipt);finished.append(receipt);del active[role]
            write(output/'batch-receipt.json',{'finished':finished,'pending':[c['id'] for c in pending],'active':[i['id'] for i in active.values()]})
            print(item['case']['id'],'finished','selected',receipt['selected_iteration'],'replay',receipt['replay_exit'],flush=True)
        if pending or active:time.sleep(5)
    if pending or active:raise TimeoutError('Batch limit reached; saved tasks remain resumable. No duplicate tasks required.')
    print('Batch finished:',len(finished),'real platform tasks',flush=True)


if __name__=='__main__':
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser();p.add_argument('--api',required=True);p.add_argument('--accounts-file',type=Path,required=True);p.add_argument('--catalog',type=Path,required=True);p.add_argument('--cases',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--timeout',type=int,default=2400)
    a=p.parse_args();run(a.api,a.accounts_file,a.catalog,a.cases,a.output,a.timeout)
