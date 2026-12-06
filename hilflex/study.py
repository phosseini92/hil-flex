"""Version 0.2: finite synthetic stress cases, not probabilities."""
import json, platform, sys
from pathlib import Path
import numpy as np
import pandas as pd
import scipy
from .core import *
from .experiment import summarize
LEVELS=(.25,.5,1.5)
WEIGHTS=(10.,40.,120.)
METHODS2=('robust_fixed','adaptive')
def pareto_mask(values,tol=1e-9):
    a=np.asarray(values,float)
    return np.array([not np.any(np.all(a<=v+tol,axis=1)&np.any(a<v-tol,axis=1)) for v in a])
def matched_pairs(df,tol=.15):
    out=[]
    for (case,w),g in df.groupby(['case','comfort_weight']):
        a=g[g.method=='adaptive']; b=g[g.method=='robust_fixed']
        for _,p in a.iterrows():
            if b.empty: continue
            q=b.loc[(b.delivered_kwh-p.delivered_kwh).abs().idxmin()]; gap=abs(p.delivered_kwh-q.delivered_kwh)
            out.append(dict(case=case,comfort_weight=w,adaptive_id=p.run_id,fixed_id=q.run_id,adaptive_commit=p.commitment_kw,fixed_commit=q.commitment_kw,adaptive_delivered=p.delivered_kwh,fixed_delivered=q.delivered_kwh,gap_kwh=gap,matched=bool(gap<=tol),comfort_delta=p.comfort_degree_hours-q.comfort_degree_hours,rebound_delta=p.rebound_peak_kw-q.rebound_peak_kw,shortfall_delta=p.original_shortfall_kwh-q.original_shortfall_kwh))
    return pd.DataFrame(out)
def baseline_sensitivity(g,biases=(-.5,-.2,0.,.2,.5)):
    e=g[g.event]; out=[]
    for bias in biases:
        b=np.maximum(0,e.baseline_import.to_numpy()+bias); delivered=b-e.import_kw.to_numpy(); short=np.maximum(0,e.original.to_numpy()-delivered)
        out.append(dict(bias_kw=bias,delivered_kwh=delivered.sum()*DT,shortfall_kwh=short.sum()*DT,success=bool((short<=.05).all())))
    return out
def main(case_subset=SCENARIOS, part=None):
    dest=Path(__file__).resolve().parents[1]/'results'; dest.mkdir(exist_ok=True)
    summaries=[]; times=[]; uncertainty=[]; counter=0
    def execute(case,method,level,weight,screen,policy,group):
        nonlocal counter
        counter+=1; run_id=f'R{counter:04d}'
        g=pd.DataFrame(run(case,method,level,screening=screen,common_warmup=True,weights=(weight,5.,1.5),revision_policy=policy));g.insert(0,'run_id',run_id); times.append(g)
        e=g[g.event]; info=dict(run_id=run_id,case=case,method=method,commitment_kw=level,comfort_weight=weight,screening=screen,revision_policy=policy,group=group,screen_capacity_kw=e.screen_capacity_kw.iloc[0],screen_status=e.screen_status.iloc[0],actual_commitment_kw=e.original.iloc[0],accepted_kwh=e.accepted_commitment.sum()*DT,accepted_shortfall_kwh=e.accepted_shortfall.sum()*DT,request_rejection_kwh=(e.requested-e.original).sum()*DT,**summarize(g).to_dict()); summaries.append(info)
        if group=='screen': uncertainty.extend(dict(run_id=run_id,case=case,method=method,screening=screen,**r) for r in baseline_sensitivity(g))
    for case in case_subset:
        for method in METHODS2:
            for level in LEVELS:
                for weight in WEIGHTS: execute(case,method,level,weight,False,'pending','sweep')
            for screen in (False,True): execute(case,method,1.5,40.,screen,'pending','screen')
        for method in ('rule_dr','det_mpc','robust_ledger'): execute(case,method,1.5,40.,False,'pending','controls')
        for policy in ('accept','reject'): execute(case,'adaptive',1.5,40.,True,policy,'protocol')
    df=pd.DataFrame(summaries); ts=pd.concat(times,ignore_index=True);
    if part is not None:
        df['run_id']=str(part)+'_'+df.run_id; ts['run_id']=str(part)+'_'+ts.run_id
        ud=pd.DataFrame(uncertainty); ud['run_id']=str(part)+'_'+ud.run_id
        df.to_csv(dest/f'part_{part}_summary.csv',index=False);ts.to_csv(dest/f'part_{part}_timeseries.csv',index=False);ud.to_csv(dest/f'part_{part}_uncertainty.csv',index=False);return
    df.to_csv(dest/'study_summary.csv',index=False);ts.to_csv(dest/'study_timeseries.csv',index=False)
    sweep=df[df.group=='sweep'].copy(); sweep['pareto']=False
    for case,g in sweep.groupby('case'):
        # Use request-relative shortfall instead of rewarding small commitments.
        sweep.loc[g.index,'pareto']=pareto_mask(np.column_stack([-g.delivered_kwh,g.comfort_degree_hours,g.rebound_peak_kw]))
    sweep.to_csv(dest/'pareto.csv',index=False); matched_pairs(sweep).to_csv(dest/'matched_service.csv',index=False); pd.DataFrame(uncertainty).to_csv(dest/'baseline_uncertainty.csv',index=False)
    msg=ts[(ts.event)&(ts.method.isin(['robust_ledger','adaptive']))][['run_id','case','step','revision_seq','allowed','original','proposed_revision','accepted_commitment','local_target','revision_status','revision_reason','revision_changed','delivered']]
    with (dest/'mock_messages.jsonl').open('w') as f:
        for row in msg.to_dict('records'): f.write(json.dumps({'schema_version':'0.2','synthetic_protocol':True,**row},allow_nan=False)+'\n')
    (dest/'environment.json').write_text(json.dumps(dict(python=sys.version.split()[0],platform=platform.platform(),numpy=np.__version__,scipy=scipy.__version__,pandas=pd.__version__),indent=2))
    print('runs',len(df),'intervals',len(ts)); print(df[df.group=='screen'].groupby(['method','screening'])[['actual_commitment_kw','delivered_kwh','original_shortfall_kwh','comfort_degree_hours','rebound_peak_kw','original_success']].mean().round(4).to_string()); print('matches',matched_pairs(sweep).matched.sum(),'of',len(matched_pairs(sweep))); print('solver fallbacks',df.solver_fallback_steps.sum(),'safety violations',df.safety_violations.sum())
if __name__=='__main__':
    if len(sys.argv)>1:
        i=int(sys.argv[1]); main((SCENARIOS[i],),i)
    else: main()
