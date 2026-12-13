"""Causal half-hour synthetic decision experiment. No physical actuation.
Scores never see simulated counterfactual truth. Fixed pair budgets are ex ante.
"""
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from math import cos,pi,inf
import csv,json,random
from pathlib import Path

# Scalar model parameters inherited from the A.5 independent reconstruction.
P={'matched':(2.4,18,2,.65,inf),'mismatch':(2,20,4,.65,6),
   'extra1':(2.2,16,3,.58,9),'extra2':(2.6,21,2.4,.71,12),'extra3':(1.9,22,3.5,.60,7)}
PREF=((21.,22.),(24.,25.)); LIMIT=((20.,24.),(22.,26.))
DELTA=.65; EPS=.05; THRESHOLD=.10
POLICIES=('uniform','disagreement','uncertainty','safeguard','always')
FAULTS=('accurate','common+25','common-25','opposite','drift','lag','exchanged','common+50')
PROFILES=('cooperative','reserved','timeout','revoke')
ZERO=(0.,0.)
def plus(a,b): return tuple(x+y for x,y in zip(a,b))
def cost(x,band): return .5*max(band[0]-x,x-band[1],0.)
def exposure(x): return tuple(cost(t,b) for t,b in zip(x,PREF))
def outside(x): return any(not lo<=v<=hi for v,(lo,hi) in zip(x,LIMIT))
def weather(w,j): return -5+2.5*cos(pi*(j/2-6)/12)-5*(w=='weather_error' and j>=4)
@lru_cache(None)
def operator(key,out,dt):
    ca,cm,ro,ri,ra=P[key]
    def series(a,b,c,kw):
        u,v=a,b
        for n in range(1,23):
            k=c if n==1 else 0.; q=(v-u)/ri
            u,v=dt/n/ca*(q+(k*out-u)/ra+1.12*k+(2.55+.045*(out+5))*kw*(n==1)),dt/n/cm*(-q+(k*out-v)/ro+.48*k)
            a+=u;b+=v
        return a,b
    return series(1,0,0,0),series(0,1,0,0),series(0,0,1,0),series(0,0,0,1)
def temp(kind,x,out,i,dt=.5):
    a,b,c,d=operator(kind,out,dt)
    return tuple(x[0]*a[k]+x[1]*b[k]+c[k]+i/4*d[k] for k in (0,1))
def sensor(fault,x,prev,j):
    if fault=='lag': return prev if prev is not None else x
    if fault=='exchanged': return x[::-1]
    b={'accurate':ZERO,'common+25':(.25,.25),'common-25':(-.25,-.25),'opposite':(-.25,.25),'drift':(.5*j/11,)*2,'common+50':(.5,.5)}[fault]
    return plus(x,b)
def history(past,b=ZERO):
    h=ZERO
    for s in past: h=plus(h,exposure(plus(s,b)))
    return h
def rank(menu,h): return min(menu,key=lambda i:(round(max(plus(h,exposure((menu[i],)*2))),10),i))
def robust_menu(menu,delta=DELTA):
    return {i:v for i,v in menu.items() if all(lo<=v-delta and v+delta<=hi for lo,hi in LIMIT)}
def worst_individual_change(a,b,delta=DELTA):
    # Exact max over a shared per-desk additive endpoint error for paired actions.
    # Piecewise-linear difference: evaluate endpoints and every kink.
    out=[]
    for band in PREF:
        knots=[-delta,delta]+[k-v for k in band for v in (a,b) if -delta<=k-v<=delta]
        out.append(max(cost(a+e,band)-cost(b+e,band) for e in knots))
    return tuple(out)
@dataclass(frozen=True)
class Proposal:
    baseline:int
    reading:int
    regret_score:float
    harm:tuple
    disagreement:bool

def propose(menu,forecast_h,past,delta=DELTA):
    return _propose(tuple(menu.items()),forecast_h,tuple(past),delta)

@lru_cache(maxsize=65536)
def _propose(items,forecast_h,past,delta):
    menu=dict(items)
    f=rank(menu,forecast_h); r=rank(menu,history(past)); score=0.
    # Finite ambiguity stress grid, not a probabilistic or continuous regret bound.
    for ba,bb in product((-.25,0.,.25),repeat=2):
        h=history(past,(ba,bb))
        for ea,eb in product((-delta,0.,delta),repeat=2):
            z={i:max(plus(h,exposure((v+ea,v+eb)))) for i,v in menu.items()}
            score=max(score,z[r]-min(z.values()))
    return Proposal(f,r,score,worst_individual_change(menu[r],menu[f],delta),f!=r)

def query(policy,j,p,used,coin):
    # One explicit request per fixed pair of calendar slots, no borrowing.
    if policy=='always': return True
    if used: return False
    if j%2: return True
    if policy=='uniform': return coin
    if policy=='disagreement': return p.disagreement
    if policy=='uncertainty': return p.regret_score>THRESHOLD
    if policy=='safeguard': return max(p.harm)>EPS or p.regret_score>THRESHOLD
    raise ValueError(policy)

def decide(policy,j,p,menu,used,coin,profile):
    ask=query(policy,j,p,used,coin)
    selected=p.reading
    if not ask and policy=='safeguard' and max(p.harm)>EPS: selected=p.baseline
    response='pass'
    if ask:
        response='yes'
        if profile=='timeout' and j%3==2: response='silent'
        if profile=='reserved' and max(exposure((menu[selected],)*2))>.515: response='veto'
    return selected,ask,response

def cases():
    # These plants were already seen by A.5, not an untouched external holdout.
    for k,w,g,m,c in product(('extra1','extra2','extra3'),('normal','weather_error'),(-.35,0.,.35),(0.,.4),(0,1)):
        yield k,w,g,m,c

def run(case,fault,profile,policy,seed=0,weather_override=None,ledger=None):
    k,w,g,m,c=case; name=f'{k}_{w}_{g}_{m}_{c}'; rng=random.Random(f'{seed}|{name}|{fault}|{profile}')
    coins=[bool(rng.randrange(2)) for _ in range(6)]
    session=f'{seed}|{name}|{fault}|{profile}|{policy}'
    if ledger is not None: ledger.create(session,(True,True))
    true=temp(k,(23.,19.),-5,8); model=temp('matched',(23.,19.),-5,8)
    F=T=ZERO; past=[]; prev=None; used=False; locked=False; rows=[]; active=True
    for j in range(12):
        if j%2==0: used=False
        if profile=='revoke' and j==5:
            active=False
            if ledger is not None: ledger.withdraw(session,1)
        if ledger is not None:
            a,b,epoch,_=ledger.snapshot(session); active=active and bool(a and b)
        out=weather(w,j) if weather_override is None else weather_override(w,j); init=(true[0],model[1]); adj=c*(true[0]-model[0])
        menu={i:temp('matched',init,out,i)[0]+adj for i in range(25)}
        menu={i:v for i,v in menu.items() if 22+m<=v<=24-m}
        if not menu: break  # explicit operator exit, no made-up continuation
        robust=robust_menu(menu); back=min(menu,key=lambda i:(abs(menu[i]-23),i))
        p=None; selected=back; asked=False; contact=False; reason='fallback'; response='none'; delegated=False; choice=None; event=0; regret=0.; harmful=0; actual_harm=0.; harmA=harmB=0.; truth_regret=0.; gate_envelope=0
        if active and not locked and robust:
            p=propose(robust,F,past)
            choice,asked,response=decide(policy,j,p,robust,used,coins[j//2],profile)
            used|=asked; contact=True
            if response in ('veto','silent'): reason=response
            else:
                if ledger is not None and not ledger.commit(session,epoch,j):
                    reason='durable_commit_rejected'
                else:
                    selected=choice; reason='approved' if asked else 'delegated'; delegated=not asked
            # Evaluator only: future outcome and alternatives are not passed to policy.
            def desk(i):
                z=temp(k,true,out,i)[0]; return z+g,z-g
            z={i:max(plus(T,exposure(desk(i)))) for i in robust}
            regret=z[p.reading]-min(z.values()); event=int(regret>EPS+1e-10)
            truth_regret=z[selected]-min(z.values()) if selected in z else max(plus(T,exposure(desk(selected))))-min(z.values())
            if delegated:
                diff=tuple(a-b for a,b in zip(exposure(desk(selected)),exposure(desk(p.baseline))))
                harmA,harmB=diff; actual_harm=max(diff); harmful=int(actual_harm>EPS+1e-10)
        elif not active: reason='revoked_fallback'
        elif locked: reason='alarm_fallback'
        else: reason='uncertain_fallback'
        tnext=temp(k,true,out,selected); x=(tnext[0]+g,tnext[0]-g); s=sensor(fault,x,prev,j)
        # Fine samples are descriptive, not a continuous compliance guarantee.
        fine=any(outside((v+g,v-g)) for v in (temp(k,true,out,selected,h/12)[0] for h in range(1,7)))
        gate_envelope=int(max(abs(v-menu[selected]) for v in x)>DELTA+1e-10)
        T=plus(T,exposure(x)); F=plus(F,exposure((menu[selected],)*2)); past.append(s); prev=x
        rows.append(dict(case=name,plant=k,weather=w,gradient=g,margin=m,correction=c,fault=fault,profile=profile,policy=policy,seed=seed,slot=j+1,eligible=int(p is not None),active=int(active),locked=int(locked),robust_options=len(robust),ask=int(asked),contact=int(contact),reason=reason,delegated=int(delegated),baseline=p.baseline if p else '',reading=p.reading if p else '',chosen=selected,proposal=choice if choice is not None else '',score=p.regret_score if p else '',harm_bound_A=p.harm[0] if p else '',harm_bound_B=p.harm[1] if p else '',opportunity=event,miss=int(event and not asked),proposal_regret=regret,realised_regret=truth_regret,unapproved_harm=harmful,harm_A=harmA,harm_B=harmB,endpoint_out=int(outside(x)),fine_out=int(fine),envelope_miss=gate_envelope,reading_alarm=int(outside(s)),A=T[0],B=T[1],temp_A=x[0],temp_B=x[1],sensor_A=s[0],sensor_B=s[1],kwh=selected/8))
        locked|=outside(s); true=tnext; model=temp('matched',init,out,selected)
    return rows

def write(path,rows):
    rows=list(rows)
    with path.open('w',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)

def summarize(rows):
    from collections import defaultdict
    groups=defaultdict(list)
    for r in rows: groups[r['policy']].append(r)
    ans=[]
    for pol,rs in groups.items():
        ends=[r for i,r in enumerate(rs) if i==len(rs)-1 or (r['case'],r['fault'],r['profile'],r['seed'])!=(rs[i+1]['case'],rs[i+1]['fault'],rs[i+1]['profile'],rs[i+1]['seed'])]
        ans.append(dict(policy=pol,episodes=len(ends),complete=sum(r['slot']==12 for r in ends),intervals=len(rs),eligible=sum(r['eligible'] for r in rs),ask=sum(r['ask'] for r in rs),contacts=sum(r['contact'] for r in rs),opportunities=sum(r['opportunity'] for r in rs),miss=sum(r['miss'] for r in rs),delegated=sum(r['delegated'] for r in rs),unapproved_harm=sum(r['unapproved_harm'] for r in rs),outside=sum(r['endpoint_out'] for r in rs),fine_out=sum(r['fine_out'] for r in rs),envelope_miss=sum(r['envelope_miss'] for r in rs),uncertain_fallback=sum(r['reason']=='uncertain_fallback' for r in rs),A=sum(r['A'] for r in ends)/len(ends),B=sum(r['B'] for r in ends)/len(ends),worst=sum(max(r['A'],r['B']) for r in ends)/len(ends),energy=sum(r['kwh'] for r in rs)/len(ends)))
    return ans

def fixed_path(case,fault,seed=0):
    # A fixed thermostat path; no decisions from tested policies feed the plant.
    # At most one query per pair, equality on complete two-opportunity blocks.
    k,w,g,m,c=case; name=f'{k}_{w}_{g}_{m}_{c}'; rng=random.Random(f'fixed|{seed}|{name}|{fault}')
    coins=[bool(rng.randrange(2)) for _ in range(6)]
    true=temp(k,(23.,19.),-5,8); model=temp('matched',(23.,19.),-5,8); T=F=ZERO; past=[];prev=None; used={}; rows=[]
    for j in range(12):
        if j%2==0: used={p:False for p in POLICIES[:-1]}
        out=weather(w,j); init=(true[0],model[1]); adj=c*(true[0]-model[0]); menu={i:temp('matched',init,out,i)[0]+adj for i in range(25)}
        menu={i:v for i,v in menu.items() if 22+m<=v<=24-m}
        if not menu: break
        back=min(menu,key=lambda i:(abs(menu[i]-23),i)); robust=robust_menu(menu)
        if robust:
            p=propose(robust,F,past)
            def desk(i):
                z=temp(k,true,out,i)[0]; return z+g,z-g
            z={i:max(plus(T,exposure(desk(i)))) for i in robust}; regret=z[p.reading]-min(z.values())
            for pol in POLICIES[:-1]:
                ask=query(pol,j,p,used[pol],coins[j//2]);used[pol]|=ask
                rows.append(dict(case=name,fault=fault,plant=k,block=j//2,slot=j+1,policy=pol,ask=int(ask),regret=regret,event=int(regret>EPS+1e-10),miss=int(regret>EPS+1e-10 and not ask),captured=regret*ask))
        tn=temp(k,true,out,back);x=(tn[0]+g,tn[0]-g); past.append(sensor(fault,x,prev,j));prev=x;T=plus(T,exposure(x));F=plus(F,exposure((menu[back],)*2));true=tn;model=temp('matched',init,out,back)
    return rows

def experiment(dest):
    from collections import Counter
    dest.mkdir(exist_ok=True,parents=True); rows=[]; fixed=[]
    for case,fault in product(cases(),FAULTS):
        fixed.extend(fixed_path(case,fault))
        for profile,pol in product(PROFILES,POLICIES): rows.extend(run(case,fault,profile,pol))
    write(dest/'trace.csv',rows); write(dest/'summary.csv',summarize(rows)); write(dest/'fixed_path.csv',fixed)
    counts=Counter((r['case'],r['fault'],r['block']) for r in fixed if r['policy']=='uniform')
    valid={k for k,v in counts.items() if v==2}
    matched=[r for r in fixed if (r['case'],r['fault'],r['block']) in valid]
    metrics=[]
    for plant in ('all','extra1','extra2','extra3'):
        for pol in POLICIES[:-1]:
            rs=[r for r in matched if r['policy']==pol and (plant=='all' or r['plant']==plant)]
            assert sum(r['ask'] for r in rs)*2==len(rs)
            metrics.append(dict(plant=plant,policy=pol,slots=len(rs),queries=sum(r['ask'] for r in rs),events=sum(r['event'] for r in rs),miss=sum(r['miss'] for r in rs),captured=sum(r['captured'] for r in rs)))
    write(dest/'matched_budget.csv',metrics)
    print(json.dumps({'closed_loop_rows':len(rows),'fixed_path_rows':len(fixed),'matched_blocks':len(valid),'summary':summarize(rows),'matched_budget':metrics[:4]},indent=2))

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,default=Path('results_v051'));experiment(parser.parse_args().out)
