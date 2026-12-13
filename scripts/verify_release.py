"""Rebuild representative or full v0.5.2 experiments without overwriting archive."""
import argparse, csv, hashlib, json, os, subprocess, sys, tempfile
from pathlib import Path
from itertools import product
import numpy as np
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hilflex.calibrated import cases, ident, fit_calibration, run, POLICIES, PROFILES, write
FILES = ['calibration.json','trace.csv','summary.csv','fixed.csv','coarse.csv','audit.json','matched_budget.csv','resolution.csv','plant_metrics.csv']
ARCH = ROOT/'results_v052'

def same(a,b,path='root'):
    if isinstance(a,dict):
        assert isinstance(b,dict) and a.keys()==b.keys(), path
        for k in a: same(a[k],b[k],path+'.'+k)
    elif isinstance(a,list):
        assert isinstance(b,list) and len(a)==len(b),path
        for i,(v,w) in enumerate(zip(a,b)): same(v,w,path+f'[{i}]')
    elif isinstance(a,float):
        assert isinstance(b,(float,int)) and abs(a-b)<=1e-8, (path,a,b)
    else: assert type(a)==type(b) and a==b, (path,a,b)

def compare_csv(a,b):
    assert list(a.columns)==list(b.columns) and a.shape==b.shape
    for k in a.columns:
        x,y=a[k],b[k]; assert x.isna().equals(y.isna()),k
        if pd.api.types.is_integer_dtype(x) and pd.api.types.is_integer_dtype(y): assert x.equals(y),k
        elif pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y): np.testing.assert_allclose(x,y,atol=1e-8,rtol=0,equal_nan=True,err_msg=k)
        else: assert x.fillna('').equals(y.fillna('')),k

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def manifest():
    n=0
    for line in (ROOT/'SHA256SUMS.txt').read_text().splitlines():
        h,name=line.split('  ',1); assert digest(ROOT/name)==h, name; n+=1
    return n

def sample(out):
    cal,meta=fit_calibration(); same(json.loads((ARCH/'calibration.json').read_text()),json.loads(json.dumps(cal.to_dict()|meta)))
    cs=cases('holdout'); selected=[next(c for c in cs if c[0]==p) for p in dict.fromkeys(c[0] for c in cs)]
    demo_ids=json.loads((ROOT/'demo/cases.json').read_text()); selected=list(dict.fromkeys(selected+[c for c in cs if ident(c) in demo_ids]))
    ids=[ident(c) for c in selected]; rows=[]; fixed=[]; coarse=[]
    for c in selected:
        for profile,pol in product(PROFILES,POLICIES): rows.extend(run(c,cal,pol,profile))
        fixed.extend(run(c,cal,'reference','cooperative',fixed=True))
        for pol in ('unguarded','guarded'): coarse.extend(run(c,cal,pol,'cooperative',step=.25))
    for name,data in [('trace.csv',rows),('fixed.csv',fixed),('coarse.csv',coarse)]:
        write(out/name,data); a=pd.read_csv(ARCH/name); a=a[a.case.isin(ids)].reset_index(drop=True); b=pd.read_csv(out/name)
        # Preserve source order (selection order may differ).
        keys=['case','profile','policy','slot']; compare_csv(a.sort_values(keys).reset_index(drop=True),b.sort_values(keys).reset_index(drop=True))
    return {'cases':len(selected),'episodes':len(selected)*len(PROFILES)*len(POLICIES),'trace_rows':len(rows),'files_compared':4,'status':'pass'}

def full(out):
    env=dict(os.environ,PYTHONPATH=str(ROOT)+os.pathsep+os.environ.get('PYTHONPATH',''))
    dest=out/'results_v052'; subprocess.run([sys.executable,'-m','hilflex.calibrated','--out',str(dest)],cwd=ROOT,env=env,check=True,stdout=subprocess.DEVNULL)
    subprocess.run([sys.executable,str(ROOT/'scripts/audit_v052.py')],cwd=out,env=env,check=True,stdout=subprocess.DEVNULL)
    identical=[]
    for name in FILES:
        a,b=ARCH/name,dest/name
        if digest(a)==digest(b): identical.append(name)
        elif name.endswith('.json'): same(json.loads(a.read_text()),json.loads(b.read_text()))
        else: compare_csv(pd.read_csv(a),pd.read_csv(b))
    return {'files_compared':len(FILES),'byte_identical':identical,'status':'pass'}

if __name__=='__main__':
    p=argparse.ArgumentParser();m=p.add_mutually_exclusive_group(required=True);m.add_argument('--sample',action='store_true');m.add_argument('--full',action='store_true');a=p.parse_args()
    count=manifest(); base=ROOT/'reproduction_runs';base.mkdir(exist_ok=True);out=Path(tempfile.mkdtemp(prefix='full-' if a.full else 'sample-',dir=base));result=full(out) if a.full else sample(out); result.update(manifest_verified=count,output=str(out));print(json.dumps(result,indent=2))
