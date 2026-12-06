import json,platform,sys
from pathlib import Path
import numpy as np
import pandas as pd
import scipy
from .core import *

def summarize(g):
    e=g[g.event]; r=g[g.recovery]; rev=e.proposed_revision
    return pd.Series(dict(original_kwh=e.original.sum()*DT,requested_kwh=e.requested.sum()*DT,proposed_kwh=rev.sum()*DT,delivered_kwh=e.delivered.sum()*DT,original_shortfall_kwh=e.original_shortfall.sum()*DT,proposal_shortfall_kwh=e.proposal_shortfall.sum()*DT,original_success=bool((e.original_shortfall<=.05).all()),comfort_degree_hours=g.comfort_violation.sum()*DT,event_comfort_degree_hours=e.comfort_violation.sum()*DT,rebound_peak_kw=max(0.,(r.import_kw-r.baseline_import).max()),import_kwh=g.import_kw.sum()*DT,pv_self_consumed_kwh=(g.pv-g.export_kw).sum()*DT,user_fallback_steps=(g.status=='user_fallback').sum(),solver_fallback_steps=g.status.str.contains(':fallback').sum(),fallback_steps=g.status.str.contains('fallback').sum(),safety_violations=((g.indoor<18)|(g.indoor>25)).sum()))

def main():
    root=Path(__file__).resolve().parents[1]; dest=root/'results'; dest.mkdir(exist_ok=True)
    df=pd.DataFrame([row for s in SCENARIOS for m in METHODS for row in run(s,m)])
    df.to_csv(dest/'timeseries.csv',index=False)
    summary=df.groupby(['case','method'],sort=False).apply(summarize,include_groups=False).reset_index(); summary.to_csv(dest/'summary.csv',index=False)
    msg=df[(df.event)&(df.method.isin(['robust_ledger','adaptive']))][['case','method','step','allowed','requested','original','proposed_revision','local_target','delivered','revision_reason','revision_changed','capacity_status','status']]
    with (dest/'mock_messages.jsonl').open('w') as f:
        for row in msg.to_dict('records'): f.write(json.dumps({'schema_version':'0.1','revision_status':'local_proposal_not_grid_accepted',**row})+'\n')
    (dest/'environment.json').write_text(json.dumps(dict(python=sys.version.split()[0],platform=platform.platform(),numpy=np.__version__,scipy=scipy.__version__,pandas=pd.__version__),indent=2))
    sensitivity=[]
    for commitment in (.5,1.0,1.5):
        for case in SCENARIOS:
            for method in ('robust_fixed','adaptive'):
                g=pd.DataFrame(run(case,method,commitment)) if commitment != 1.5 else df[(df.case==case)&(df.method==method)]
                sensitivity.append(dict(case=case,method=method,commitment_kw=commitment,**summarize(g).to_dict()))
    pd.DataFrame(sensitivity).to_csv(dest/'commitment_sensitivity.csv',index=False)
    pv_sensitivity=[]
    for pv_peak in (4.,7.):
        for case in ('normal','pv_drop'):
            for method in ('robust_fixed','adaptive'):
                g=pd.DataFrame(run(case,method,pv_peak=pv_peak))
                pv_sensitivity.append(dict(case=case,method=method,pv_peak_kw=pv_peak,max_export_kw=g.export_kw.max(),**summarize(g).to_dict()))
    pd.DataFrame(pv_sensitivity).to_csv(dest/'pv_sensitivity.csv',index=False)
    print(summary[['case','method','delivered_kwh','original_shortfall_kwh','event_comfort_degree_hours','rebound_peak_kw','fallback_steps']].round(3).to_string(index=False))
if __name__=='__main__': main()
