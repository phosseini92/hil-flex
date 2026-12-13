"""Independent trace replay using eigendecomposition of two heat balances.
No controller imports other than frozen input plant constants and case labels.
"""
import json,math
from pathlib import Path
from functools import lru_cache
from collections import defaultdict
import pandas as pd
import numpy as np
from hilflex.calibrated import PLANTS
ROOT=Path('results_v052')
@lru_cache(None)
def coeff(p,out):
    ca,cm,ro,ri,ra=PLANTS[p];a=np.array([[-(1/ri+1/ra)/ca,1/(ca*ri)],[1/(cm*ri),-(1/ro+1/ri)/cm]])
    l,v=np.linalg.eig(a);e=(v*np.exp(l*.5))@np.linalg.inv(v);integral=np.linalg.solve(a,e-np.eye(2));return e,integral@np.array([(out/ra+1.12)/ca,(out/ro+.48)/cm]),integral@np.array([(2.55+.045*(out+5))/ca,0.])
def evolve(p,out,x,power):
    a,b,c=coeff(p,out);return a@x+b+c*power
def loss(x):return np.array([max(21-x[0],x[0]-22,0),max(24-x[1],x[1]-25,0)])/2

def audit():
    df=pd.read_csv(ROOT/'trace.csv'); errors=defaultdict(int); maxdiff=0.; groups=0
    for keys,d in df.groupby(['case','profile','policy'],sort=False):
        case,profile,policy=keys;plant,w,g,shift,fault=case.split('|');g=float(g);shift=float(shift);x=evolve(plant,-5,np.array([23+shift,19-shift]),2.);h=np.zeros(2);groups+=1
        for block,dd in d.groupby((d.slot-1)//2):
            if policy!='always' and dd.ask.sum()>1:errors['budget']+=1
        for r in d.itertuples():
            if r.reason=='operator_stop':
                if r.executed or not pd.isna(r.chosen) or r.slot!=d.slot.max() or r.fallback_A*r.fallback_B:errors['stop']+=1
                continue
            if not r.executed:errors['executed']+=1
            if r.reason in ('approved','delegated'):
                if not r.active or r.locked:errors['authority']+=1
                if r.reason=='approved' and (r.vote_A!='yes' or r.vote_B!='yes' or not r.ask):errors['approval']+=1
                if r.reason=='delegated' and r.ask:errors['delegation']+=1
                if policy=='guarded' and r.reason=='delegated' and max(r.bound_A,r.bound_B)>.05+1e-9:errors['bound']+=1
            elif not (r.fallback_A and r.fallback_B):errors['fallback']+=1
            j=r.slot-1;out=-5+2.5*math.cos(math.pi*(j/2-6)/12)-5*(w=='weather_error' and j>=4);ref=evolve(plant,out,x,r.base);x=evolve(plant,out,x,r.chosen);desk=x[0]+np.array([g,-g]);refdesk=ref[0]+np.array([g,-g]);h+=loss(desk);diff=loss(desk)-loss(refdesk)
            delta=max(abs(desk[0]-r.temp_A),abs(desk[1]-r.temp_B),abs(h[0]-r.A),abs(h[1]-r.B),abs(diff[0]-r.harm_A),abs(diff[1]-r.harm_B));maxdiff=max(maxdiff,delta)
            if delta>1e-8:errors['thermal_replay']+=1
            if int(max(diff)>.05+1e-10 and r.reason=='delegated')!=r.harm_violation:errors['harm']+=1
            if int(desk[0]<20 or desk[0]>24 or desk[1]<22 or desk[1]>26)!=r.outside:errors['outside']+=1
    # fixed reference path, exactly matched budget, one request per eligible two-slot block.
    f=pd.read_csv(ROOT/'fixed.csv'); stats=[]
    for plant in ['all']+list(f.plant.unique()):
        blocks=[]
        for _,d in f[f.eligible==1].groupby(['case',(f.slot-1)//2],sort=False):
            if len(d)==2 and (plant=='all' or d.plant.iloc[0]==plant):blocks.append(d.sort_values('slot'))
        events=sum(int(b.event.sum()) for b in blocks);miss=0;capture=0.;uniform=events/2;disagree=0;score_nontrivial=0
        for b in blocks:
            a,c=list(b.itertuples());ask_first=a.risk>.10 or a.candidate_harm>.05; pick=a if ask_first else c;miss+=int(a.event+c.event-pick.event);capture+=pick.regret;score_nontrivial+=not ask_first
        stats.append(dict(plant=plant,blocks=len(blocks),queries=len(blocks),events=events,uncertainty_miss=miss,uniform_expected_miss=uniform,regret_captured=capture,uniform_expected_regret=sum(b.regret.sum()/2 for b in blocks),deferred=score_nontrivial))
    pd.DataFrame(stats).to_csv(ROOT/'matched_budget.csv',index=False)
    # comparable completed episodes, paired outcome contrast, no comparison of truncated totals.
    end=df.groupby(['case','profile','policy'],sort=False).tail(1);end=end[(end.slot==12)&(end.executed==1)]
    a=end[end.policy=='guarded'].set_index(['case','profile']);b=end[end.policy=='unguarded'].set_index(['case','profile']);join=a.join(b,lsuffix='_g',rsuffix='_u',how='inner');dA=join.A_g-join.A_u;dB=join.B_g-join.B_u;dw=join[['A_g','B_g']].max(axis=1)-join[['A_u','B_u']].max(axis=1)
    pair=dict(n=len(join),mean_A=float(dA.mean()),mean_B=float(dB.mean()),mean_worst=float(dw.mean()),worst_improved=int(sum(dw<-1e-10)),worst_worsened=int(sum(dw>1e-10)),pareto_improved=int(sum((dA<=1e-10)&(dB<=1e-10)&((dA<-1e-10)|(dB<-1e-10)))))
    coarse=pd.read_csv(ROOT/'coarse.csv');fine=df[df.profile=='cooperative'];sensitivity=[]
    for name,data in [('0.25 kW',coarse),('0.05 kW',fine)]:
        for p in ['unguarded','guarded']:
            t=data[data.policy==p];d=t[t.reason=='delegated'];sensitivity.append(dict(grid=name,policy=p,intervals=len(t),delegated=len(d),nonreference=int(d.nonreference.sum()),unapproved_harm=int(d.harm_violation.sum()),outside=int(t.outside.sum())))
    pd.DataFrame(sensitivity).to_csv(ROOT/'resolution.csv',index=False)
    plant_metrics=[]
    for (plant,p),t in df.groupby(['plant','policy']):
        ex=t[t.executed==1];d=ex[ex.reason=='delegated'];plant_metrics.append(dict(plant=plant,policy=p,executed=len(ex),coverage=int(ex.coverage.sum()),old_coverage=int(ex.old_coverage.sum()),delegated=len(d),nonreference=int(d.nonreference.sum()),outside=int(ex.outside.sum()),harm=int(d.harm_violation.sum())))
    pd.DataFrame(plant_metrics).to_csv(ROOT/'plant_metrics.csv',index=False)
    fixed_episode_coverage=f.groupby('case').menu_coverage.min();report=dict(rows=len(df),episodes=groups,errors=dict(errors),max_thermal_discrepancy=maxdiff,paired_complete=pair,matched_budget=stats,holdout_fixed_menu_coverage=int(f.menu_coverage.sum()),holdout_fixed_slots=len(f),holdout_fixed_episode_coverage=int(fixed_episode_coverage.sum()),holdout_fixed_episodes=len(fixed_episode_coverage),resolution=sensitivity)
    (ROOT/'audit.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
    assert not errors
if __name__=='__main__':audit()
