"""Recompute saved physical and performance accounting independently; compare reruns."""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parents[1]
def audit(ts,s):
    assert s.run_id.is_unique and set(s.run_id)==set(ts.run_id)
    maxerr={}
    def check(name,a,b,tol=1e-8):
        err=float(np.max(np.abs(np.asarray(a,float)-np.asarray(b,float)))); maxerr[name]=max(maxerr.get(name,0.),err); assert err<=tol,(name,err)
    for rid,g in ts.groupby('run_id',sort=False):
        g=g.sort_values('step'); assert g.step.tolist()==list(range(48)); e=g[(g.step>=20)&(g.step<26)]; r=g[(g.step>=26)&(g.step<32)]; assert len(e)==6
        z=s[s.run_id==rid].iloc[0]; assert e.original.nunique()==1 and np.all(g.hp>=-1e-8) and np.all(g.hp<=g.cap+1e-8)
        assert (e.loc[~e.allowed,'local_target']==0).all(); assert (e.loc[~e.allowed,'status']=='user_fallback').all()
        check('grid_balance',g.import_kw-g.export_kw,g.base+g.hp-g.pv)
        check('import',g.import_kw,np.maximum(0,g.base+g.hp-g.pv))
        d=e.baseline_import-e.import_kw; short=np.maximum(0,e.original-d)
        check('delivered',e.delivered,d);check('interval_shortfall',e.original_shortfall,short)
        check('event_delivered_kwh',z.delivered_kwh,.5*d.sum());check('original_shortfall_kwh',z.original_shortfall_kwh,.5*short.sum());check('original_kwh',z.original_kwh,.5*e.original.sum())
        check('comfort',z.comfort_degree_hours,.5*np.maximum.reduce([np.zeros(len(g)),g.ref.to_numpy()-1-g.indoor.to_numpy(),g.indoor.to_numpy()-g.ref.to_numpy()-2]).sum())
        check('rebound',z.rebound_peak_kw,max(0,(r.import_kw-r.baseline_import).max()));assert bool(z.original_success)==bool((short<=.05).all())
    return dict(runs=len(s),intervals=len(ts),max_abs_residual=maxerr)
def compare(path1,path2,kind):
    a=pd.read_csv(path1);b=pd.read_csv(path2); key=['run_id']+(['step'] if kind=='timeseries' else []);a=a.sort_values(key).reset_index(drop=True);b=b.sort_values(key).reset_index(drop=True)
    assert a.shape==b.shape and set(a.columns)==set(b.columns)
    nums=[]; maxerr=0.
    for col in a:
        if pd.api.types.is_numeric_dtype(a[col]) and not pd.api.types.is_bool_dtype(a[col]):
            x=a[col].to_numpy(float);y=b[col].to_numpy(float);assert np.allclose(x,y,atol=1e-8,rtol=1e-9,equal_nan=True),col
            m=np.isfinite(x)&np.isfinite(y);maxerr=max(maxerr,float(np.max(np.abs(x[m]-y[m]))) if m.any() else 0); nums.append(col)
        else: assert a[col].fillna('').equals(b[col].fillna('')),col
    return dict(rows=len(a),numeric_columns=len(nums),max_abs_numeric_difference=maxerr)
def main():
    p=argparse.ArgumentParser();p.add_argument('--rerun-v03',type=Path);p.add_argument('--rerun-v02',type=Path);args=p.parse_args()
    out={}
    for version,folder,prefix in [('v02',ROOT/'results_v02','study'),('v03',ROOT/'results','v03')]:
        out[version]=audit(pd.read_csv(folder/f'{prefix}_timeseries.csv'),pd.read_csv(folder/f'{prefix}_summary.csv'))
        rerun=getattr(args,'rerun_'+version)
        if rerun: out[version]['fresh_rerun']={k:compare(folder/f'{prefix}_{k}.csv',rerun/f'{prefix}_{k}.csv',k) for k in ('summary','timeseries')}
    print(json.dumps(out,indent=2));(ROOT/'results'/'reproduction_audit.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':main()
