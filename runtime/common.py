from pathlib import Path
from datetime import datetime,timezone
import csv,hashlib,json,os
PACKAGE=Path(__file__).resolve().parent
def digest(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024**2),b''):h.update(b)
    return h.hexdigest()
def read_json(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def write_json(p,v):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name('.'+p.name+'.'+str(os.getpid())+'.tmp')
    tmp.write_text(json.dumps(v,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8');tmp.replace(p)
def write_csv(p,rows):
    if not rows:return
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with p.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)
def within(p,r):
    try:return os.path.commonpath([str(Path(p).resolve()),str(Path(r).resolve())])==str(Path(r).resolve())
    except ValueError:return False
def verify_marker(root,record):
    for n,h in record['sha256'].items():
        p=Path(root)/n
        if not within(p,root) or digest(p)!=h:raise RuntimeError('Changed saved file '+n)
def verify_package():verify_marker(PACKAGE,read_json(PACKAGE/'package_manifest.json'))
def freeze_parameters(module):
    module.eval()
    for p in module.parameters():p.requires_grad_(False)
    return module
def event(root,name,**v):
    with (Path(root)/'events.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(dict(time_utc=datetime.now(timezone.utc).isoformat(),event=name,**v))+'\n')
def notes(root,status):
    txt=[]
    for lang in ('zh','en'):
        t='Status / 状态: '+status+'\n\n'+(PACKAGE/('README_'+lang+'.md')).read_text(encoding='utf-8')
        (Path(root)/('README_'+lang+'.md')).write_text(t,encoding='utf-8');txt.append(t)
    for name in ('README.md','README_results.txt'):(Path(root)/name).write_text('\n\n---\n\n'.join(txt),encoding='utf-8')
