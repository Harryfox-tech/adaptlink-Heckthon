"""Replay every local handoff export, refresh integrity manifest and package it."""
from __future__ import annotations
import argparse
import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path


def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def verify(root: Path, replay: Path):
    root=root.resolve();replay=replay.resolve();replay.mkdir(parents=True,exist_ok=True)
    if not (root/'00_先读我.md').is_file():raise ValueError('Not a report handoff directory')
    archives=[root/'05_离线复算/数据支撑_可复算包.zip',*sorted((root/'06_平台实际输出').glob('*.zip'))]
    results=[]
    for index,path in enumerate(archives):
        folder=(replay/str(index)).resolve();folder.mkdir(exist_ok=True)
        with zipfile.ZipFile(path) as z:
            if len(z.infolist())>1000 or sum(i.file_size for i in z.infolist())>100_000_000:raise ValueError('Unexpected export size')
            for item in z.infolist():
                if not (folder/item.filename).resolve().is_relative_to(folder):raise ValueError('Export path escapes replay directory')
                if Path(item.filename).name in ('.env','accounts.json'):raise ValueError('Private file in handoff')
            z.extractall(folder)
        script='run.py' if index==0 else 'verify.py'
        result=subprocess.run([sys.executable,'-S',str(folder/script)],capture_output=True,text=True,encoding='utf-8',timeout=120)
        results.append({'archive':path.name,'exit_code':result.returncode,'output':result.stdout.strip(),'error':result.stderr[-1200:]})
        if result.returncode:raise ValueError('Replay failed: '+path.name+'\n'+result.stderr[-1200:])
    (root/'05_离线复算/本次实际复算结果.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    manifest=[{'path':p.relative_to(root).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(root.rglob('*')) if p.is_file() and p.name!='文件指纹清单.json' and '__pycache__' not in p.parts]
    (root/'文件指纹清单.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    checked=subprocess.run([sys.executable,'-S',str(root/'verify_handoff.py')],capture_output=True,text=True,encoding='utf-8',timeout=120)
    if checked.returncode:raise ValueError(checked.stderr)
    target=root.with_suffix('.zip')
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(root.rglob('*')):
            if p.is_file() and '__pycache__' not in p.parts:z.write(p,str(Path(root.name)/p.relative_to(root)))
    print(json.dumps({'replays':results,'integrity':checked.stdout.strip(),'archive':str(target),'bytes':target.stat().st_size,'sha256':sha(target)},ensure_ascii=False))


if __name__=='__main__':
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser();parser.add_argument('handoff',type=Path);parser.add_argument('replay_directory',type=Path)
    args=parser.parse_args();verify(args.handoff,args.replay_directory)
