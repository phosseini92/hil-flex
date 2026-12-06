"""Synthetic v0.3 diagnostics; not external simulator validation."""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.integrate import solve_ivp
from .core import *
from .experiment import summarize
ROOT=Path(__file__).resolve().parents[1]
DEV=tuple(range(100,108)); HOLD=tuple(range(200,208))
PROFILES=((40.,5.,1.5),(10.,5.,.5),(120.,5.,4.),(40.,20.,.5),(40.,2.,4.),(10.,20.,4.),(120.,2.,.5),(120.,20.,4.))
def independent_step(model,x,u,w):
    heat=float(np.clip(2.55+.045*(w[0]+5),1.6,3.8))*u
    def rhs(t,z):
        air,mass=z; am=(mass-air)/model.rmi
        oa=0. if np.isinf(model.rio) else (w[0]-air)/model.rio
        om=(w[0]-mass)/model.rom
        return [(am+oa+.7*w[2]+heat)/model.ca,(-am+om+.3*w[2])/model.cm]
    r=solve_ivp(rhs,(0,DT),x,rtol=1e-11,atol=1e-12,method='DOP853'); assert r.success
    return r.y[:,-1]
def verify_integrator():
    rng=np.random.default_rng(491); records=[]
    for name,model,A,B in [('controller',CTRL,AC,BC),('plant',PLANT,AP,BP)]:
        for k in range(64):
            x=rng.uniform([18,10],[25,25]); u=rng.uniform(0,6); w=np.array([rng.uniform(-25,8),rng.uniform(0,7),rng.uniform(0,4),3.]); z=step(x,u,w,A,B); independent=independent_step(model,x,u,w)
            records.append(dict(model=name,trial=k,max_abs_K=float(np.max(np.abs(z-independent)))))
        nom,obs,cap,ref,allowed=data('cold_derating'); a=b=np.array([21.5,17.5]);
        for k,w in enumerate(obs):
            u=rule(a,w,cap[k],ref[k]); a=step(a,u,w,A,B); b=independent_step(model,b,u,w)
            records.append(dict(model=name+'_trajectory',trial=k,max_abs_K=float(np.max(np.abs(a-b)))))
    return pd.DataFrame(records)
def screen_audit():
    nom,obs,cap,ref,allowed=data('normal'); t=END-H; x=np.array([21.5,17.5]); est=x.copy(); eb=x.copy()
    for i in range(t):
        w=obs[i]; est[0]=x[0]; u=rule(x,w,cap[i],ref[i]); x=step(x,u,w,AP,BP); est=step(est,u,w,AC,BC); eb=step(eb,rule(eb,w,cap[i],ref[i]),w,AC,BC)
    est[0]=x[0]; ws,cs,refs,auth=forecast(nom,obs,cap,ref,allowed,t,True); rows=[]
    for name,scens in [('nominal',ws[:1]),('cold',ws[1:2]),('warm',ws[2:]),('joint_shared',ws)]:
        for pref in (True,False):
            q,status=solve(est,eb,scens,cs,refs,t,2.,'capacity',capacity_hard_preferences=pref)
            rows.append(dict(scenario_set=name,hard_preferences=pref,cap_kw=q,status=status))
    for pref in (True,False):
        qs=[r['cap_kw'] for r in rows if r['scenario_set'] not in ('joint_shared','min_individual_relaxation') and r['hard_preferences']==pref]
        rows.append(dict(scenario_set='min_individual_relaxation',hard_preferences=pref,cap_kw=min(qs) if all(q is not None for q in qs) else None,status='upper_bound_if_all_feasible'))
    return pd.DataFrame(rows)
def synthetic(seed):
    if seed not in DEV+HOLD: raise ValueError(seed)
    r=np.random.default_rng(seed); nom,obs,cap,ref,allowed=data('normal'); a=float(r.normal(0,3.)); b=float(r.uniform(.15,1.35)); c=float(r.uniform(.75,1.25)); d=float(r.normal(0,.30))
    obs[20:32,0]+=a; obs[20:32,1]*=b; obs[20:32,2]*=c; obs[20:32,3]=np.maximum(0,obs[20:32,3]+d)
    derate=bool(r.random()<.35); withdrawal=bool(r.random()<.35); preference=bool(r.random()<.5)
    if derate: cap[20:30]=float(r.uniform(2.8,4.5))
    if preference: ref[22:28]+=float(r.uniform(.5,1.5))
    if withdrawal: allowed[23:26]=False
    return (nom,obs,cap,ref,allowed),dict(seed=seed,split='development' if seed in DEV else 'holdout',outdoor_error_K=a,pv_factor=b,gain_factor=c,base_error_kw=d,derating=derate,withdrawal=withdrawal,preference=preference)
def fit_synthetic():
    meta=pd.DataFrame([synthetic(s)[1] for s in DEV]); return {k:[float(meta[k].quantile(.1)),float(meta[k].quantile(.9))] for k in ('outdoor_error_K','pv_factor','gain_factor','base_error_kw')}
def fitted_forecast(bounds):
    def f(nom,obs,cap,ref,allowed,t,robust):
        ws,cs,refs,auth=forecast(nom,obs,cap,ref,allowed,t,False); w=ws[0]
        if not robust: return ws,cs,refs,auth
        lo=w.copy(); hi=w.copy()
        for z,cold in ((lo,True),(hi,False)):
            z[1:,0]+=bounds['outdoor_error_K'][0 if cold else 1]; z[1:,1]*=bounds['pv_factor'][0 if cold else 1]; z[1:,2]*=bounds['gain_factor'][0 if cold else 1]; z[1:,3]=np.maximum(0,z[1:,3]+bounds['base_error_kw'][1 if cold else 0])
        return [w,lo,hi],cs,refs,auth
    return f
def run_row(case,method,weights,*,screen=False,override=None,ff=forecast,seed=None,design='weights'):
    g=pd.DataFrame(run(case,method,1.5,screening=screen,common_warmup=True,weights=weights,data_override=override,forecast_fn=ff)); e=g[g.event]
    return dict(design=design,case=case,seed=seed,method=method,screening=screen,w_comfort=weights[0],w_shortfall=weights[1],w_rebound=weights[2],commitment_kw=e.original.iloc[0],screen_status=e.screen_status.iloc[0],positive_commitment=bool(e.original.iloc[0]>1e-8),**summarize(g).to_dict()),g
def study(part,dest):
    dest.mkdir(parents=True,exist_ok=True); summaries=[]; series=[]
    def record(*args,**kwargs):
        r,g=run_row(*args,**kwargs); rid=f'{part}_{len(summaries):03d}'; r['run_id']=rid; g.insert(0,'run_id',rid); summaries.append(r); series.append(g)
    if part.startswith('w'):
        case=('normal','combined','withdrawal','cold_derating')[int(part[1:])]
        for weights in PROFILES:
            for method in ('robust_fixed','adaptive'): record(case,method,weights)
    elif part.startswith('h'):
        seed=HOLD[int(part[1:])]; arr,meta=synthetic(seed); ff=fitted_forecast(fit_synthetic())
        for method in ('robust_fixed','adaptive'):
            for name,func in [('original_envelope',forecast),('development_fit',ff)]: record('normal',method,PROFILES[0],screen=True,override=arr,ff=func,seed=seed,design=name)
    else: raise ValueError(part)
    pd.DataFrame(summaries).to_csv(dest/f'{part}_summary.csv',index=False);pd.concat(series,ignore_index=True).to_csv(dest/f'{part}_timeseries.csv',index=False); print(part,len(summaries),flush=True)
def merge(dest):
    parts=[f'w{i}' for i in range(4)]+[f'h{i}' for i in range(8)]
    for kind in ('summary','timeseries'):
        df=pd.concat([pd.read_csv(dest/f'{part}_{kind}.csv') for part in parts],ignore_index=True); df.to_csv(dest/f'v03_{kind}.csv',index=False)
    summary=pd.read_csv(dest/'v03_summary.csv'); ts=pd.read_csv(dest/'v03_timeseries.csv'); assert summary.run_id.is_unique and len(ts)==len(summary)*N
    pd.DataFrame([synthetic(s)[1] for s in DEV+HOLD]).to_csv(dest/'synthetic_design.csv',index=False); (dest/'development_quantiles.json').write_text(json.dumps(fit_synthetic(),indent=2))
    design=pd.read_csv(dest/'synthetic_design.csv'); held=design[design.split=='holdout'].copy(); bounds=fit_synthetic()
    for k,v in bounds.items(): held[k+'_inside']=held[k].between(*v)
    held['all_marginal_inside']=held[[k+'_inside' for k in bounds]].all(axis=1); held.to_csv(dest/'holdout_marginal_coverage.csv',index=False)
    verify_integrator().to_csv(dest/'independent_integrator.csv',index=False);screen_audit().to_csv(dest/'screen_audit.csv',index=False)
    print('runs',len(summary),'intervals',len(ts));print(summary.groupby(['design','method'])[['commitment_kw','positive_commitment','original_success','delivered_kwh','original_shortfall_kwh','comfort_degree_hours','rebound_peak_kw','solver_fallback_steps','safety_violations']].mean().round(4).to_string());print(screen_audit().to_string(index=False))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('part');p.add_argument('--out',type=Path,default=ROOT/'results');a=p.parse_args(); merge(a.out) if a.part=='merge' else study(a.part,a.out)
