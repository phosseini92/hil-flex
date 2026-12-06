"""Finite synthetic scenario-tree screening and causal policy replay (not external validation)."""
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import linprog
from .core import (DT,H,START,END,AC,BC,AP,BP,REQUEST,data,forecast,rule,step,prediction,net_import,solve)

T0=END-H
@dataclass
class Leaf:
    weather:int
    withdraw:bool
    probability:float
    w:np.ndarray
    cap:np.ndarray
    ref:np.ndarray
    auth:np.ndarray

def initial():
    nom,obs,cap,ref,allowed=data('normal'); x=np.array([21.5,17.5]); est=x.copy(); eb=x.copy()
    for i in range(T0):
        w=obs[i]; est[0]=x[0]; u=rule(x,w,cap[i],ref[i]); x=step(x,u,w,AP,BP); est=step(est,u,w,AC,BC); eb=step(eb,rule(eb,w,cap[i],ref[i]),w,AC,BC)
    est[0]=x[0]
    ws,cs,refs,auth=forecast(nom,obs,cap,ref,allowed,T0,True)
    return x,est,eb,ws,cs,refs

def leaves(p_withdraw=0.):
    if not 0<=p_withdraw<1: raise ValueError('p_withdraw')
    _,_,_,ws,cs,refs=initial(); ls=[]
    for j,w in enumerate(ws):
        for wd,p in [(False,1-p_withdraw),(True,p_withdraw)]:
            if p==0: continue
            a=np.ones(H,dtype=bool)
            if wd:a[START-T0+2:]=False
            ls.append(Leaf(j,wd,p/3,w.copy(),cs.copy(),refs.copy(),a))
    return ls

def node(l,i,reveal,permission_reveal=True):
    # Weather branches are distinguishable from the current observation at i=1.
    # A later reveal is an intentional information restriction. Permission only branches when observed.
    return (i,l.weather if i>=reveal else -1,int(l.withdraw) if permission_reveal and i>=START-T0+2 else -1)

def base_schedule(x,l,A,B):
    z=x.copy(); us=[]; ps=[]
    for w,c,r in zip(l.w,l.cap,l.ref):
        u=rule(z,w,c,r); us.append(u); ps.append(float(net_import(w[3],u,w[1]))); z=step(z,u,w,A,B)
    return np.array(us),np.array(ps)

def tree_lp(ls,reveal=1,selected=None,candidate=REQUEST):
    """One variable per information node; all leaves obey physical/preference constraints.
    Selected leaves must deliver q in every event interval. On withdrawal the fixed local
    no-event schedule is imposed, and authorised service is zero. This is a synthetic
    fallback schedule, not a model of measured thermostat behaviour.
    """
    if reveal<0:raise ValueError('reveal')
    _,x,xb,*_=initial(); selected=set(range(len(ls))) if selected is None else set(selected)
    keys=sorted({node(l,i,reveal) for l in ls for i in range(H)}); idx={k:j for j,k in enumerate(keys)}; n=len(keys)+1; q=n-1
    bounds=[(0,6.)]*(n-1)+[(0,candidate)]; rows=[]; rhs=[]
    def add(items,b):
        a=np.zeros(n)
        for j,v in items:a[j]+=v
        rows.append(a);rhs.append(float(b))
    for s,l in enumerate(ls):
        ids=[idx[node(l,i,reveal)] for i in range(H)]; d,M=prediction(x,l.w); ub,pb=base_schedule(xb,l,AC,BC)
        for i,j in enumerate(ids):
            lo,hi=bounds[j]; bounds[j]=(lo,min(hi,l.cap[i]))
            th=list(zip(ids,M[i])); add(th,min(25.,l.ref[i]+2)-d[i]);add([(k,-v) for k,v in th],d[i]-max(18.,l.ref[i]-1))
            if not l.auth[i]:
                add([(j,1)],ub[i]);add([(j,-1)],-ub[i])
            if s in selected and START<=T0+i<END:
                if not l.auth[i]:add([(q,1)],0.)
                else:
                    add([(q,1)],pb[i]);add([(j,1),(q,1)],pb[i]+l.w[i,1]-l.w[i,3])
    c=np.zeros(n);c[q]=-1
    kw=dict(A_ub=np.asarray(rows),b_ub=np.asarray(rhs),bounds=bounds,method='highs')
    r=linprog(c,**kw)
    if not r.success:return None,None,r.message
    cap=max(0.,float(r.x[q])); # secondary objective: minimise expected electricity at fixed q
    c2=np.zeros(n)
    for l in ls:
        for i in range(H):c2[idx[node(l,i,reveal)]]+=l.probability*DT
    kw['bounds']=bounds[:-1]+[(max(0.,cap-1e-9),cap)]
    r2=linprog(c2,**kw); v=r2.x if r2.success else r.x
    return cap,{k:float(v[j]) for k,j in idx.items()},'ok'

def risk_screen(ls,alpha,reveal=1):
    if not 0<=alpha<1:raise ValueError('alpha')
    best=None
    for n in range(len(ls)+1):
        for drop in combinations(range(len(ls)),n):
            excluded=sum(ls[i].probability for i in drop)
            if excluded>alpha+1e-10:continue
            selected=set(range(len(ls)))-set(drop); q,p,st=tree_lp(ls,reveal,selected)
            if q is None:continue
            score=(round(q,9),-excluded)
            if best is None or score>best[0]:best=(score,q,p,drop)
    return best

def observed_node(ls,history,reveal):
    """Select information node from observations only; reject unrepresented histories.
    Each observation is (weather vector, current permission). No future values or leaf ID.
    """
    i=len(history)-1
    if reveal==0: raise ValueError('clairvoyant diagnostic is not causal')
    compatible=[l for l in ls if all(np.allclose(l.w[j],w,rtol=0,atol=1e-9) and bool(l.auth[j])==a for j,(w,a) in enumerate(history))]
    keys={node(l,i,reveal) for l in compatible}
    if len(keys)!=1:raise ValueError('off-tree or ambiguous observation history')
    return keys.pop()

def replay(ls,policy,q,reveal,selected,design):
    """Replay the precomputed causal node policy on CTRL and mismatched PLANT.
    No replanning, and no off-tree generalisation. On PLANT, withdrawal hands control
    to the local thermostat; actual net reduction is not credited as authorised service.
    """
    xp,xc,xb,*_=initial(); rows=[]
    for label,A,B,xinit,binit in [('controller',AC,BC,xc,xb),('plant',AP,BP,xp,xp)]:
        for s,l in enumerate(ls):
            x=xinit.copy(); z=binit.copy(); history=[]
            for i in range(H):
                w=l.w[i]; cap=l.cap[i]; ref=l.ref[i]; base_u=rule(z,w,cap,ref); z=step(z,base_u,w,A,B)
                history.append((w.copy(),bool(l.auth[i])))
                key=node(l,i,reveal) if reveal==0 else observed_node(ls,history,reveal)
                if q<=1e-7: u=rule(x,w,cap,ref) # no commitment: local operation
                else: u=policy[key] if l.auth[i] or label=='controller' else rule(x,w,cap,ref)
                x=step(x,u,w,A,B); delivered=float(net_import(w[3],base_u,w[1])-net_import(w[3],u,w[1])); authorised=delivered if l.auth[i] and q>1e-7 else 0.; event=START<=T0+i<END
                rows.append(dict(design=design,model=label,leaf=s,weather=l.weather,withdraw=l.withdraw,probability=l.probability,selected=s in selected,step=T0+i,event=event,allowed=bool(l.auth[i]),node=str(key),hp=u,baseline_hp=base_u,indoor=x[0],original_kw=q,physical_delivered_kw=delivered,authorised_delivered_kw=authorised,shortfall_kw=max(0,q-authorised) if event else 0.,comfort_violation_K=max(0,ref-1-x[0],x[0]-ref-2),safety_violation_K=max(0,18-x[0],x[0]-25)))
    return rows

def experiment(out):
    out.mkdir(parents=True,exist_ok=True); caps=[]; ts=[]
    ls=leaves()
    for reveal in [0,1,2,4,6,8,12]:
        q,p,st=tree_lp(ls,reveal); name=f'weather_reveal_{reveal}'; caps.append(dict(design=name,reveal_step=reveal,p_withdraw=0.,alpha=0.,capacity_kw=q,excluded_probability=0.,excluded_leaves='',status=st))
        if p is not None:ts.extend(replay(ls,p,q,reveal,set(range(len(ls))),name))
    for prob in [.1,.2,.35]:
        ls=leaves(prob)
        for alpha in [0.,.1,.2,.35,.5]:
            name=f'withdraw_{prob}_risk_{alpha}'; best=risk_screen(ls,alpha)
            if best is None:caps.append(dict(design=name,reveal_step=1,p_withdraw=prob,alpha=alpha,capacity_kw=np.nan,excluded_probability=np.nan,excluded_leaves='',status='infeasible'));continue
            _,q,p,drop=best; caps.append(dict(design=name,reveal_step=1,p_withdraw=prob,alpha=alpha,capacity_kw=q,excluded_probability=sum(ls[i].probability for i in drop),excluded_leaves=';'.join(map(str,drop)),status='ok'));ts.extend(replay(ls,p,q,1,set(range(len(ls)))-set(drop),name))
    cf=pd.DataFrame(caps);tf=pd.DataFrame(ts); summary=[]
    for (design,model,leaf),g in tf.groupby(['design','model','leaf']):
        e=g[g.event]; q=float(e.original_kw.iloc[0]); summary.append(dict(design=design,model=model,leaf=leaf,probability=e.probability.iloc[0],selected=e.selected.iloc[0],capacity_kw=q,positive_commitment=q>1e-7,success=(bool((e.shortfall_kw<=1e-6).all()) if q>1e-7 else None),authorised_energy_kwh=float(e.authorised_delivered_kw.sum()*DT),physical_energy_kwh=float(e.physical_delivered_kw.sum()*DT),shortfall_kwh=float(e.shortfall_kw.sum()*DT),comfort_degree_hours=float(g.comfort_violation_K.sum()*DT),safety_violation_steps=int((g.safety_violation_K>1e-7).sum()),joint_success=(bool((e.shortfall_kw<=1e-6).all() and (g.comfort_violation_K<=1e-7).all() and (g.safety_violation_K<=1e-7).all()) if q>1e-7 else None)))
    sf=pd.DataFrame(summary); cf.to_csv(out/'screening.csv',index=False);tf.to_csv(out/'replay_timeseries.csv',index=False);sf.to_csv(out/'replay_summary.csv',index=False)
    print(cf.to_string(index=False)); print('replays',len(sf),'intervals',len(tf))
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path(__file__).resolve().parents[1]/'results_v04');experiment(p.parse_args().out)
