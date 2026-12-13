"""A.7 synthetic testbed. Model fit/calibration/holdout separated by plant.
Controller consumes only observable state and frozen calibration. Truth is evaluator-only.
No device interface or human data. Units: kW, Celsius, degree-hours, half-hours.
"""
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
import math, json, csv, random
from pathlib import Path
import numpy as np
from scipy.linalg import expm
from .online import P, temp, weather, sensor, PREF, LIMIT, FAULTS

# Chosen before evaluation; not a representative population of buildings.
PLANTS={**P,'cal1':(2.1,17,2.7,.62,8),'cal2':(2.7,23,3.4,.74,11),
 'cal3':(1.8,19,4.2,.57,7.5),'cal4':(2.5,15,2.2,.68,14),
 'test1':(2.3,20,3.1,.64,10),'test2':(1.95,24,3.8,.55,6.5),
 'test3':(2.85,17,2.15,.77,13),'test4':(1.65,25,4.6,.49,5),'test5':(2.45,22,3.6,.70,8.5), 'fit4':(1.75,25,4.3,.52,5.5),'fit5':(2.9,16,2.1,.78,15)}
SPLITS={'fit':('extra1','extra2','extra3','fit4','fit5'),'calibration':('cal1','cal2','cal3','cal4'),'holdout':('test2','test3','test4','test5')}
EPS=.05; ALPHA=.05; RISK=.10
PROFILES=('cooperative','reserved','timeout','revoke','fallback_withdraw','no_fallback')
POLICIES=('uniform','unguarded','guarded','always','reference')

def exposure(x):
    x=np.asarray(x); lo=np.array(PREF)[:,0]; hi=np.array(PREF)[:,1]
    return .5*np.maximum(np.maximum(lo-x,x-hi),0.)
def outside(x):
    return bool(np.any((x<np.array(LIMIT)[:,0])|(x>np.array(LIMIT)[:,1])))
@lru_cache(None)
def physical_operator(plant,out,dt=.5):
    ca,cm,ro,ri,ra=PLANTS[plant]
    # Independently implemented augmented matrix exponential, not online Taylor routine.
    A=np.array([[-(1/ri+1/ra)/ca,1/ri/ca],[1/ri/cm,-(1/ri+1/ro)/cm]])
    b=np.array([(out/ra+1.12)/ca,(out/ro+.48)/cm]); u=np.array([(2.55+.045*(out+5))/ca,0.])
    M=np.zeros((4,4)); M[:2,:2]=A; M[:2,2]=b; M[:2,3]=u
    E=expm(dt*M);return E[:2,:2],E[:2,2],E[:2,3]
def physical(plant,x,out,power,dt=.5):
    A,b,u=physical_operator(plant,out,dt);return A@x+b+u*power

def cases(split):
    return list(product(SPLITS[split],('normal','weather_error'),(-.35,0.,.35),(0.,.5),FAULTS))
def ident(case): return '|'.join(map(str,case))

def init(case):
    k,w,g,shift,f=case
    x=np.array([23.+shift,19.-shift]); model=np.array(temp('matched',tuple(x),-5,8))
    true=physical(k,x,-5,2.); s=np.array(sensor(f,tuple(true[0]+np.array([g,-g])),None,0))
    return true,model,s,None

def observable(room,model,out,s,prev,last_power=2.):
    # room is a separate exact room-air observation (inherited idealisation).
    # prior desk sensor offset may be faulty; bounded features avoid unbounded leverage.
    return np.array([1.,(room-23)/2,(model[1]-20)/3,(out+5)/5,
                     np.clip(room-model[0],-3,3), (last_power-3)/3, np.clip(room-model[0],-3,3)*(last_power-3)/3,np.clip(np.mean(s)-room,-2,2),
                     np.clip((s[0]-s[1])/2,-1.5,1.5),0 if prev is None else np.clip(np.mean(s-prev),-2,2)])
def nominal(room,model,out):
    x=(float(room),float(model[1])); a=temp('matched',x,out,0)[0]; b=temp('matched',x,out,24)[0]
    return np.array([(a+b)/2,b-a])
def residual_targets(case,true,nom,out):
    k,w,g,shift,f=case; grad=np.array([g,-g]); a=physical(k,true,out,0)[0]+grad; b=physical(k,true,out,6)[0]+grad
    return np.stack([(a+b)/2-nom[0],b-a-nom[1]])
def advance(case,true,model,s,prev,j,out,power):
    k,w,g,shift,f=case; nxt=physical(k,true,out,power); desk=nxt[0]+np.array([g,-g]); reading=np.array(sensor(f,tuple(desk),tuple(true[0]+np.array([g,-g])),j))
    # online nominal model uses exact observed room air and latent model mass only.
    mod=np.array(temp('matched',(float(true[0]),float(model[1])),out,power*4))
    return nxt,mod,reading,s,desk

def collect(split):
    X=[];Y=[];G=[]
    for case in cases(split):
        true,model,s,prev=init(case); last_power=2.; rng=random.Random(ident(case))
        for j in range(12):
            out=weather(case[1],j); nom=nominal(true[0],model,out)
            X.append(observable(true[0],model,out,s,prev,last_power));Y.append(residual_targets(case,true,nom,out));G.append(ident(case))
            # Fixed randomized excitation, not selected on residuals.
            power=rng.choice((1.,2.,3.,4.,5.,6.))
            true,model,s,prev,_=advance(case,true,model,s,prev,j,out,power); last_power=power
    return np.array(X),np.array(Y),np.array(G)

@dataclass(frozen=True)
class Calibration:
    beta: np.ndarray
    scale: np.ndarray
    q: float
    n: int
    order: int
    def center(self,features,nom):
        return np.array([[nom[0]]*2,[nom[1]]*2])+np.einsum('i,ijk->jk',features,self.beta)
    def radii(self): return self.q*self.scale
    def to_dict(self): return dict(beta=self.beta.tolist(),scale=self.scale.tolist(),q=self.q,n=self.n,order=self.order,alpha=ALPHA,split=SPLITS)

def fit_calibration():
    X,Y,G=collect('fit'); beta=np.linalg.lstsq(X,Y.reshape(-1,4),rcond=None)[0].reshape(X.shape[1],2,2)
    err=Y-np.einsum('ni,ijk->njk',X,beta);scale=np.maximum(np.sqrt(np.mean(err**2,axis=0)),.015)
    Xc,Yc,Gc=collect('calibration'); residual=Yc-np.einsum('ni,ijk->njk',Xc,beta)
    score=np.max(np.abs(residual)/scale,axis=(1,2)); groups=np.unique(Gc)
    maxima=np.array([score[Gc==g].max() for g in groups]); n=len(maxima); order=math.ceil((n+1)*(1-ALPHA)); q=float(np.sort(maxima)[order-1]) if order<=n else math.inf
    return Calibration(beta,scale,q,n,order),dict(fit_episodes=len(np.unique(G)),calibration_episodes=n,calibration_covered=int(sum(maxima<=q)),fit_slots=len(X),calibration_slots=len(Xc))

def exact_common_difference(a,b,lo,hi,band):
    # worst change in piecewise-linear cost over common error interval
    z=[lo,hi]+[k-v for k in band for v in (a,b) if lo<=k-v<=hi]
    cost=lambda x:.5*max(band[0]-x,x-band[1],0)
    return max(cost(a+e)-cost(b+e) for e in z)
def bound_changes(center,rad,powers,base):
    # baseline error e0+f_b*e1; difference error (f_a-f_b)*e1.
    # common-error exact piecewise bound plus 0.5-Lipschitz differential bound.
    fs=powers/6-.5; fb=powers[base]/6-.5; predicted=center[0]+fs[:,None]*center[1]; ref=predicted[base]
    rb=rad[0]+abs(fb)*rad[1]; rd=np.abs(fs-fb)[:,None]*rad[1]
    # vectorised exact candidate common-error bound: endpoints and both action kinks
    result=np.zeros_like(predicted)
    for d,band in enumerate(PREF):
        a=predicted[:,d];b=ref[d];r=rb[d]
        knots=np.stack([np.full(len(a),-r),np.full(len(a),r),np.clip(band[0]-a,-r,r),np.clip(band[1]-a,-r,r),np.full(len(a),np.clip(band[0]-b,-r,r)),np.full(len(a),np.clip(band[1]-b,-r,r))])
        cost=lambda x:.5*np.maximum(np.maximum(band[0]-x,x-band[1]),0)
        result[:,d]=np.max(cost(a+knots)-cost(b+knots),axis=0)+.5*rd[:,d]
    return result

@dataclass
class Proposal:
    base:int; candidate:int; guarded:int; risk:float; safe:np.ndarray; harm:np.ndarray; mean:np.ndarray; radius:np.ndarray

def propose(cal,features,nom,powers,h):
    f=powers[:,None]/6-.5; center=cal.center(features,nom); rad=cal.radii()
    mean=center[0]+f*center[1]; radius=rad[0]+np.abs(f)*rad[1]
    limits=np.array(LIMIT); safe=np.flatnonzero(np.all((mean-radius>=limits[:,0])&(mean+radius<=limits[:,1]),axis=1))
    # A separate standing thermostat reference targets nominal 23 C, not a guaranteed safe action.
    base=int(np.argmin(np.abs(nom[0]+f[:,0]*nom[1]-23)))
    harm=bound_changes(center,rad,powers,base)
    objective=np.max(h+exposure(mean),axis=1)
    if len(safe)==0: return Proposal(base,base,base,0.,safe,harm,mean,radius)
    # deterministic lexicographic ranking (first index breaks ties).
    cand=int(safe[np.argmin(objective[safe])]); feasible=safe[np.max(harm[safe],axis=1)<=EPS+1e-12]
    guard=int(feasible[np.argmin(objective[feasible])]) if len(feasible) else -1
    high=np.max(h+np.maximum(exposure(mean-radius),exposure(mean+radius)),axis=1)
    # lower cost bound is zero when an interval overlaps the preference band.
    low=np.max(h+exposure(np.clip(np.broadcast_to(np.mean(PREF,axis=1),mean.shape),mean-radius,mean+radius)),axis=1)
    risk=float(max(0.,high[cand]-np.min(low[safe])))
    return Proposal(base,cand,guard,risk,safe,harm,mean,radius)

def ask_rule(policy,j,used,coin,p):
    if policy=='reference':return False
    if policy=='always':return True
    if used:return False
    if j%2:return True
    if policy=='uniform':return coin
    return p.risk>RISK or np.max(p.harm[p.candidate])>EPS

def votes(profile,j,p):
    if profile=='timeout' and j%3==2:return ('silent','yes')
    if profile=='reserved':return tuple('veto' if v>EPS else 'yes' for v in p.harm[p.candidate])
    return ('yes','yes')

def fallback_allowed(rights): return len(rights)==2 and all(type(x) is bool and x for x in rights)

def run(case,cal,policy,profile,step=.05,seed=0,fixed=False):
    powers=np.linspace(0,6,round(6/step)+1);true,model,s,prev=init(case)
    rng=random.Random(f'{ident(case)}|{seed}');coins=[bool(rng.randrange(2)) for _ in range(6)]
    last_power=2.; h=np.zeros(2); truth_h=np.zeros(2); active=True;rights=(True,True) if profile!='no_fallback' else (True,False); locked=False;used=False;rows=[]
    for j in range(12):
        if j%2==0:used=False
        if profile=='revoke' and j==5:active=False
        if profile=='fallback_withdraw' and j==5:rights=(False,True);active=False
        out=weather(case[1],j); nom=nominal(true[0],model,out); features=observable(true[0],model,out,s,prev,last_power)
        p=propose(cal,features,nom,powers,h)
        eligible=bool(active and not locked and len(p.safe)); ask=False; vote=('none','none'); reason='fallback'; chosen=p.base
        if fixed:reason='fixed_reference'
        elif policy=='reference':reason='reference'
        elif eligible:
            ask=ask_rule(policy,j,used,coins[j//2],p);used|=ask
            if ask:
                vote=votes(profile,j,p)
                if vote==('yes','yes'):chosen=p.candidate;reason='approved'
                else:reason='denied_fallback'
            elif policy=='guarded':
                if p.guarded>=0:chosen=p.guarded;reason='delegated'
                else:reason='no_guarded_action'
            else:chosen=p.candidate;reason='delegated'
        elif not active:reason='revoked_fallback'
        elif locked:reason='alarm_fallback'
        else:reason='uncertainty_fallback'
        isfallback=reason not in ('approved','delegated')
        stop=isfallback and not fallback_allowed(rights) and not fixed
        # Truth and counterfactuals are evaluated only after selection.
        z0=physical(case[0],true,out,0)[0];z1=physical(case[0],true,out,6)[0]; grad=np.array([case[2],-case[2]])
        actual=z0+powers[:,None]/6*(z1-z0)+grad
        costs=exposure(actual); regret=np.max(truth_h+costs,axis=1); candidate_regret=float(regret[p.candidate]-np.min(regret[p.safe])) if len(p.safe) else 0.
        covered=np.all(np.abs(actual-p.mean)<=p.radius+1e-10,axis=1); harm=costs[chosen]-costs[p.base];bound=p.harm[chosen]
        row=dict(case=ident(case),plant=case[0],fault=case[-1],profile=profile,policy=policy,step=step,slot=j+1,active=int(active),locked=int(locked),fallback_A=int(rights[0]),fallback_B=int(rights[1]),eligible=int(eligible),ask=int(ask),vote_A=vote[0],vote_B=vote[1],reason='operator_stop' if stop else reason,executed=int(not stop),base=float(powers[p.base]),candidate=float(powers[p.candidate]),guarded=float(powers[p.guarded]) if p.guarded>=0 else None,chosen=float(powers[chosen]) if not stop else None,robust_options=len(p.safe),risk=p.risk,candidate_harm=float(max(p.harm[p.candidate])),event=int(candidate_regret>EPS+1e-10),regret=candidate_regret,coverage=int(covered[chosen]) if not stop else None,menu_coverage=int(all(covered)),old_coverage=int(np.all(np.abs(actual[chosen]-(nom[0]+(powers[chosen]/6-.5)*nom[1]))<=.65+1e-10)) if not stop else None,bound_A=float(bound[0]),bound_B=float(bound[1]),harm_A=float(harm[0]),harm_B=float(harm[1]),harm_violation=int(max(harm)>EPS+1e-10 and reason=='delegated'),bound_miss=int(np.any(harm>bound+1e-10)),outside=int(outside(actual[chosen])) if not stop else None,robust_outside=int(outside(actual[chosen]) and chosen in p.safe) if not stop else None,nonreference=int(chosen!=p.base and reason=='delegated'),temp_A=float(actual[chosen,0]) if not stop else None,temp_B=float(actual[chosen,1]) if not stop else None,energy=float(powers[chosen]/2) if not stop else 0.,A=float(truth_h[0]),B=float(truth_h[1]))
        rows.append(row)
        if stop:break
        true,model,s,prev,desk=advance(case,true,model,s,prev,j,out,powers[chosen]);last_power=powers[chosen];truth_h+=exposure(desk);h+=exposure(s);locked|=outside(s)
        row['A'],row['B']=map(float,truth_h)
    return rows

def write(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def summary(rows):
    result=[]
    for pol in POLICIES:
        r=[x for x in rows if x['policy']==pol];ex=[x for x in r if x['executed']];d=[x for x in ex if x['reason']=='delegated'];ends=[x for i,x in enumerate(r) if i==len(r)-1 or r[i+1]['slot']==1];complete=[x for x in ends if x['slot']==12 and x['executed']]
        result.append(dict(policy=pol,episodes=len(ends),complete=len(complete),stops=len(ends)-len(complete),executed=len(ex),asks=sum(x['ask'] for x in r),eligible=sum(x['eligible'] for x in r),delegated=len(d),nonreference=sum(x['nonreference'] for x in d),unapproved_harm=sum(x['harm_violation'] for x in d),coverage=sum(x['coverage'] for x in ex),old_coverage=sum(x['old_coverage'] for x in ex),menu_coverage=sum(x['menu_coverage'] for x in r),outside=sum(x['outside'] for x in ex),delegated_outside=sum(x['outside'] for x in d),bound_misses=sum(x['bound_miss'] for x in d),mean_complete_worst=float(np.mean([max(x['A'],x['B']) for x in complete])) if complete else None,mean_complete_A=float(np.mean([x['A'] for x in complete])) if complete else None,mean_complete_B=float(np.mean([x['B'] for x in complete])) if complete else None))
    return result

def experiment(dest):
    dest.mkdir(exist_ok=True,parents=True);cal,meta=fit_calibration();(dest/'calibration.json').write_text(json.dumps(cal.to_dict()|meta,indent=2));
    rows=[];fixed=[];coarse=[]
    for case in cases('holdout'):
        for profile,pol in product(PROFILES,POLICIES):rows.extend(run(case,cal,pol,profile))
        fixed.extend(run(case,cal,'reference','cooperative',fixed=True))
        # Coarse-grid sensitivity on the same cases, two policies and same profile.
        for pol in ('unguarded','guarded'):coarse.extend(run(case,cal,pol,'cooperative',step=.25))
    write(dest/'trace.csv',rows);write(dest/'summary.csv',summary(rows));write(dest/'fixed.csv',fixed);write(dest/'coarse.csv',coarse)
    print(json.dumps({'calibration':meta,'q':cal.q,'summary':summary(rows)},indent=2))
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('results_v052'));experiment(p.parse_args().out)
