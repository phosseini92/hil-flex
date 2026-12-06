from dataclasses import dataclass
import numpy as np
from scipy.linalg import expm
from scipy.optimize import linprog

DT = 0.5
N = 48
H = 12
START, END = 20, 26
REQUEST, ORIGINAL = 2., 1.5
METHODS = ('rule_dr','det_mpc','robust_fixed','robust_ledger','adaptive')
SCENARIOS = ('normal','weather_error','pv_drop','derating','preference','withdrawal','combined','cold_derating')

@dataclass(frozen=True)
class Thermal:
    ca: float; cm: float; rom: float; rmi: float; rio: float = np.inf
    def matrices(self):
        a,b,c = 1/self.rom,1/self.rmi,1/self.rio
        A=np.array([[-(b+c)/self.ca,b/self.ca],[b/self.cm,-(a+b)/self.cm]])
        B=np.array([[c/self.ca,.7/self.ca,1/self.ca],[a/self.cm,.3/self.cm,0.]])
        M=np.zeros((5,5)); M[:2,:2]=A; M[:2,2:]=B
        D=expm(M*DT)
        return D[:2,:2],D[:2,2:]

CTRL=Thermal(2.4,18.,2.,.65)
PLANT=Thermal(2.,20.,4.,.65,6.)
AC,BC=CTRL.matrices(); AP,BP=PLANT.matrices()

def cop(out): return np.clip(2.55+.045*(np.asarray(out)+5),1.6,3.8)
def net_import(base,u,pv): return np.maximum(0,np.asarray(base)+u-pv)
def active(t): return START <= t < END

def data(case,pv_peak=4.):
    if case not in SCENARIOS: raise ValueError(case)
    t=np.arange(N)*DT
    out=-5+2.5*np.cos((t-14)*np.pi/12)
    pv=pv_peak*np.maximum(0,np.sin(np.pi*(t-8)/8))
    gains=.6+1.0*((t>=8)&(t<18)); base=1.8+1.2*((t>=8)&(t<18))
    nom=np.stack([out,pv,gains,base],axis=1); obs=nom.copy()
    cap=np.full(N,6.); ref=np.full(N,21.5); allowed=np.ones(N,dtype=bool)
    if case in ('weather_error','combined'): obs[20:32,0]-=5
    if case in ('pv_drop','combined'): obs[21:29,1]*=.18
    if case in ('derating','cold_derating'): cap[20:30]=3.8
    if case in ('preference','combined'): ref[22:28]=22.5
    if case=='withdrawal': allowed[22:26]=False
    if case=='cold_derating': obs[16:32,0]-=10
    return nom,obs,cap,ref,allowed

def rule(x,w,cap,ref):
    # proportional thermostat with steady-state feedforward; uses observed inputs only
    return float(np.clip((.38*(ref-w[0])-w[2]+3.0*(ref-x[0]))/cop(w[0]),0,cap))

def step(x,u,w,A,B): return A@x+B@np.array([w[0],w[2],float(cop(w[0]))*u])

def forecast(nom,obs,cap,ref,allowed,t,robust):
    # No future observations or future permissions are accessed. Current conditions known.
    h=min(H,N-t); w=nom[t:t+h].copy(); w[0]=obs[t]
    cs=np.full(h,cap[t]); refs=np.full(h,ref[t]); auth=np.full(h,allowed[t]);
    if not robust: return [w],cs,refs,auth
    cold=w.copy(); cold[1:,0]-=2.5; cold[1:,1]*=.55; cold[1:,2]*=.85; cold[1:,3]+=.25
    warm=w.copy(); warm[1:,0]+=2.; warm[1:,1]*=1.15; warm[1:,2]*=1.1
    return [w,cold,warm],cs,refs,auth

def prediction(x,w):
    h=len(w); d=np.empty(h); M=np.zeros((h,h)); z=x.copy(); K=np.zeros((2,h))
    for i in range(h):
        z=AC@z+BC@np.array([w[i,0],w[i,2],0.]); K=AC@K; K[:,i]+=BC[:,2]*cop(w[i,0]); d[i]=z[0]; M[i]=K[0]
    return d,M

def baseline_forecast(x,w,cs,refs):
    a=[]; z=x.copy()
    for wi,ci,ri in zip(w,cs,refs):
        u=rule(z,wi,ci,ri); a.append(float(net_import(wi[3],u,wi[1]))); z=step(z,u,wi,AC,BC)
    return np.array(a)

def solve(x,xb,ws,cs,refs,t,target,mode='control', weights=(40.,5.,1.5), capacity_hard_preferences=True):
    """LP shared open-loop input sequence, scenario-specific states; apply first action only.
    Capacity mode maximises a constant reduction across remaining event within hard comfort bands.
    Control mode uses soft preference bounds and hard operational temperature bounds.
    """
    h=len(cs); ns=len(ws); event=np.array([active(t+i) for i in range(h)])
    recovery=np.array([END<=t+i<END+6 for i in range(h)])
    # u, then per scenario (import, comfort-low, comfort-high, shortfall, rebound), then q
    nv=h+ns*5*h+1; qidx=nv-1; c=np.zeros(nv); c[:h]=.002
    bounds=[(0,float(v)) for v in cs]+[(0,None)]*(nv-h-1)+[(0,0)]
    if mode=='capacity':
        if not event.any(): return 0.,'no_event'
        c[qidx]=-1; bounds[-1]=(0,float(target)); c[:h]=0
    rows=[]; rhs=[]
    def add(items,b):
        row=np.zeros(nv)
        for idx,val in items: row[idx]+=val
        rows.append(row); rhs.append(float(b))
    for s,w in enumerate(ws):
        d,M=prediction(x,w); base=baseline_forecast(xb,w,cs,refs); off=h+s*5*h
        for i in range(h):
            g,l,r,f,b=off+i,off+h+i,off+2*h+i,off+3*h+i,off+4*h+i
            thermal=list(enumerate(M[i])); neg=[(j,-v) for j,v in thermal]
            add([(i,1),(g,-1)],w[i,1]-w[i,3])
            add(thermal,25.-d[i]); add(neg,d[i]-18.)
            if mode=='capacity':
                if capacity_hard_preferences:
                    add(thermal,refs[i]+2.-d[i]); add(neg,d[i]-(refs[i]-1.))
                if event[i]: add([(g,1),(qidx,1)],base[i])
                continue
            add(thermal+[(r,-1)],refs[i]+2.-d[i]); add(neg+[(l,-1)],d[i]-(refs[i]-1.))
            c[g]=DT/ns*(.25 if event[i] else .15); c[l]=c[r]=DT*weights[0]/ns
            if event[i]:
                add([(g,1),(f,-1)],base[i]-target); c[f]=DT*weights[1]/ns
            else:
                # Outside event the controller follows normal preferred temperature rather than arbitrary deep setback.
                add(neg+[(l,-1)],d[i]-(refs[i]-.3))
            if recovery[i]:
                add([(g,1),(b,-1)],base[i]); c[b]=DT*weights[2]/ns
    res=linprog(c,A_ub=np.asarray(rows),b_ub=np.asarray(rhs),bounds=bounds,method='highs')
    if not res.success: return None,f'lp_{res.status}'
    return float(res.x[qidx] if mode=='capacity' else res.x[0]),'ok'

@dataclass(frozen=True)
class Ledger:
    original: float=ORIGINAL
    current: float=ORIGINAL
    def revise(self,capacity):
        return Ledger(self.original,min(self.current,max(0.,float(capacity))))

def run(case,method,original=ORIGINAL,pv_peak=4., *, screening=False, common_warmup=False, weights=(40.,5.,1.5), revision_policy="pending", data_override=None, forecast_fn=forecast):
    if revision_policy not in ("pending","accept","reject"): raise ValueError(revision_policy)
    if len(weights)!=3 or any(not np.isfinite(v) or v<=0 for v in weights): raise ValueError("invalid weights")
    common_warmup = common_warmup or screening
    requested_commitment=original; screened_capacity=None; screen_status="not_screened"; accepted=original; revision_seq=0
    screen_step=END-H
    if method not in METHODS: raise ValueError(method)
    if not 0 <= original <= REQUEST: raise ValueError('invalid commitment')
    nom,obs,cap,ref,allowed=data(case,pv_peak) if data_override is None else data_override; x=np.array([21.5,17.5]); xb=x.copy(); est=x.copy(); eb=x.copy(); ledger=Ledger(original,original); rows=[]
    for t,w in enumerate(obs):
        u0=rule(xb,w,cap[t],ref[t]); xb=step(xb,u0,w,AP,BP); p0=float(net_import(w[3],u0,w[1]));
        # measured indoor temperature, propagated latent mass; no actual mass fed to MPC
        est[0]=x[0]
        ws,cs,refs,auth=forecast_fn(nom,obs,cap,ref,allowed,t,method!='det_mpc')
        if screening and t==screen_step:
            sw,sc,sr,sa=forecast_fn(nom,obs,cap,ref,allowed,t,True)
            screened_capacity,screen_status=solve(est,eb,sw,sc,sr,t,requested_commitment,'capacity')
            original=min(requested_commitment,max(0.,screened_capacity or 0.)) if allowed[t] and screen_status=='ok' else 0.
            ledger=Ledger(original,original); accepted=original
        target=original; status='rule'; reason=''; proposal=ledger.current; old_proposal=proposal; cap_status='not_checked'
        if method in ('robust_ledger','adaptive') and active(t):
            if not allowed[t]: cand=0.; reason='user_withdrawal'; cap_status='withdrawn'
            else:
                cand,st=solve(est,eb,ws,cs,refs,t,ledger.current,'capacity'); cap_status=st; reason='capacity_check' if st=='ok' else 'capacity_not_certified'
                if cand is None: cand=0.
            ledger=ledger.revise(cand); proposal=ledger.current
        revision_status='none'
        if active(t) and proposal<old_proposal-1e-8:
            revision_seq+=1
            revision_status=revision_policy
            if revision_policy=='accept': accepted=proposal
        if method=='adaptive': target=proposal
        if common_warmup and t<screen_step: u=rule(x,w,cap[t],ref[t]); status='common_warmup'
        elif not allowed[t]: u=rule(x,w,cap[t],ref[t]); status='user_fallback'
        elif method=='rule_dr': u=rule(x,w,cap[t],ref[t]-(1. if active(t) else 0.))
        else:
            u,status=solve(est,eb,ws,cs,refs,t,target,weights=weights)
            if u is None: u=rule(x,w,cap[t],ref[t]); status+=':fallback'
        x=step(x,u,w,AP,BP); est=step(est,u,w,AC,BC)
        # counterfactual baseline estimated solely from past observed disturbances using controller model
        ub=rule(eb,w,cap[t],ref[t]); eb=step(eb,ub,w,AC,BC)
        pi=float(net_import(w[3],u,w[1])); delivered=p0-pi
        rows.append(dict(case=case,method=method,step=t,hour=t*DT,event=active(t),recovery=END<=t<END+6,allowed=bool(allowed[t]),outdoor=w[0],pv=w[1],base=w[3],cap=cap[t],ref=ref[t],hp=u,baseline_hp=u0,indoor=x[0],baseline_indoor=xb[0],mass=x[1],import_kw=pi,export_kw=max(0.,w[1]-w[3]-u),baseline_import=p0,requested=REQUEST if active(t) else 0.,original=original if active(t) else 0.,proposed_revision=proposal if active(t) else 0.,local_target=target if active(t) and allowed[t] else 0.,delivered=delivered,original_shortfall=max(0.,original-delivered) if active(t) else 0.,proposal_shortfall=max(0.,proposal-delivered) if active(t) else 0.,comfort_violation=max(0.,ref[t]-1.-x[0],x[0]-ref[t]-2.),status=status,revision_reason=reason,capacity_status=cap_status,revision_changed=bool(active(t) and proposal<old_proposal-1e-8),screening=screening,common_warmup=common_warmup,requested_commitment=requested_commitment,screen_capacity_kw=screened_capacity,screen_status=screen_status,accepted_commitment=accepted if active(t) else 0.,accepted_shortfall=max(0.,accepted-delivered) if active(t) else 0.,revision_status=revision_status,revision_seq=revision_seq))
    return rows
