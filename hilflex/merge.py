"""Merge the eight reproducible per-scenario study partitions."""
import json,platform,sys
from pathlib import Path
import numpy as np,pandas as pd,scipy
from .core import SCENARIOS
from .study import pareto_mask,matched_pairs

def main():
    dest=Path(__file__).resolve().parents[1]/'results'
    def read(kind):return pd.concat([pd.read_csv(dest/f'part_{i}_{kind}.csv') for i in range(len(SCENARIOS))],ignore_index=True)
    df,ts,unc=read('summary'),read('timeseries'),read('uncertainty')
    assert df.run_id.is_unique and set(df.case)==set(SCENARIOS) and len(ts)==48*len(df)
    df.to_csv(dest/'study_summary.csv',index=False);ts.to_csv(dest/'study_timeseries.csv',index=False);unc.to_csv(dest/'baseline_uncertainty.csv',index=False)
    sweep=df[df.group=='sweep'].copy();sweep['pareto']=False
    for case,g in sweep.groupby('case'):
        sweep.loc[g.index,'pareto']=pareto_mask(np.column_stack([-g.delivered_kwh,g.comfort_degree_hours,g.rebound_peak_kw]))
    sweep.to_csv(dest/'pareto.csv',index=False);pairs=matched_pairs(sweep);pairs.to_csv(dest/'matched_service.csv',index=False)
    msg=ts[(ts.event)&(ts.method.isin(['robust_ledger','adaptive']))][['run_id','case','step','revision_seq','allowed','original','proposed_revision','accepted_commitment','local_target','revision_status','revision_reason','revision_changed','delivered']].fillna('')
    with (dest/'mock_messages.jsonl').open('w') as f:
        for row in msg.to_dict('records'):f.write(json.dumps({'schema_version':'0.2','synthetic_protocol':True,**row},allow_nan=False)+'\n')
    (dest/'environment.json').write_text(json.dumps(dict(python=sys.version.split()[0],platform=platform.platform(),numpy=np.__version__,scipy=scipy.__version__,pandas=pd.__version__),indent=2))
    print('runs',len(df),'intervals',len(ts));print(df[df.group=='screen'].groupby(['method','screening'])[['actual_commitment_kw','delivered_kwh','original_shortfall_kwh','comfort_degree_hours','rebound_peak_kw','original_success']].mean().round(4).to_string());print('matches',pairs.matched.sum(),'of',len(pairs));print('solver fallbacks',df.solver_fallback_steps.sum(),'safety violations',df.safety_violations.sum())
if __name__=='__main__':main()
