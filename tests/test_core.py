import dataclasses
import numpy as np
import pandas as pd
import pytest
from hilflex.core import *
from hilflex.experiment import summarize

@pytest.mark.parametrize('model',[CTRL,PLANT])
def test_thermal_equilibrium(model):
    A,B=model.matrices(); assert np.allclose(A@np.array([20.,20.])+B@np.array([20.,0.,0.]),[20.,20.])
    assert np.max(np.abs(np.linalg.eigvals(A)))<1

def test_distinct_plant(): assert not np.allclose(AP,AC) and not np.allclose(BP,BC)

def test_net_import():
    assert net_import(2,1,5)==0 and net_import(2,3,1)==4

def test_prediction_matches_rollout():
    w=data('normal')[0][:H]; x=np.array([21.,18.]); d,M=prediction(x,w); u=np.linspace(1.,4.,H); vals=[]
    for i in range(H): x=step(x,u[i],w[i],AC,BC); vals.append(x[0])
    assert np.allclose(d+M@u,vals,atol=1e-10)

def test_no_future_observation_leakage():
    nom,obs,cap,ref,allowed=data('combined'); t=19
    a=forecast(nom,obs,cap,ref,allowed,t,True); obs[t+1:]=999;cap[t+1:]=0;ref[t+1:]=99;allowed[t+1:]=False
    b=forecast(nom,obs,cap,ref,allowed,t,True)
    for x,y in zip(a,b): assert np.array_equal(x,y)

def test_ledger_immutable():
    l=Ledger(); a=l.revise(.7); b=a.revise(1.2); c=b.revise(-2)
    assert l.current==l.original==a.original==b.original==c.original==1.5
    assert a.current==b.current==.7 and c.current==0
    with pytest.raises(dataclasses.FrozenInstanceError): l.original=0

@pytest.fixture(scope='module')
def dataset(): return pd.DataFrame([r for c in SCENARIOS for m in METHODS for r in run(c,m)])

@pytest.mark.parametrize('case',SCENARIOS)
def test_physics_accounting(dataset,case):
    g=dataset[dataset.case==case]
    assert np.all(g.hp>=-1e-8) and np.all(g.hp<=g.cap+1e-8)
    assert np.allclose(g.import_kw-g.export_kw,g.base+g.hp-g.pv)
    assert np.allclose(g.delivered,g.baseline_import-g.import_kw)
    assert np.allclose(g.original_shortfall,np.where(g.event,np.maximum(0,g.original-g.delivered),0))
    assert np.all(g[g.event].original==ORIGINAL)
    assert np.all(g[g.event].proposed_revision<=ORIGINAL+1e-8)
    assert not g.status.str.contains(':fallback').any()
    assert g.groupby('step').baseline_import.nunique().max()==1

@pytest.mark.parametrize('case',SCENARIOS)
def test_logging_only_ablation(dataset,case):
    a=dataset[(dataset.case==case)&(dataset.method=='robust_fixed')];b=dataset[(dataset.case==case)&(dataset.method=='robust_ledger')]
    for col in ('hp','indoor','import_kw','delivered','original_shortfall'): assert np.array_equal(a[col].values,b[col].values)

@pytest.mark.parametrize('method',METHODS)
def test_withdrawal(dataset,method):
    g=dataset[(dataset.case=='withdrawal')&(dataset.method==method)&(~dataset.allowed)]
    assert len(g)==4 and (g.status=='user_fallback').all() and (g.local_target==0).all()
    # permission withdrawal overrides optimisation, but passive residual delivery may still occur.
    if method in ('adaptive','robust_ledger'): assert (g.proposed_revision==0).all()

@pytest.mark.parametrize('case',SCENARIOS)
def test_revision_monotonic(dataset,case):
    g=dataset[(dataset.case==case)&(dataset.method=='adaptive')&dataset.event]
    assert np.all(np.diff(g.proposed_revision)<=1e-8)
    assert (g.proposed_revision>=0).all()

def test_interval_energy():
    g=pd.DataFrame(run('normal','robust_fixed')); s=summarize(g); assert s.original_kwh==4.5
    assert s.original_shortfall_kwh>=max(0,s.original_kwh-s.delivered_kwh)-1e-8

def test_invalid_commitment():
    with pytest.raises(ValueError):run('normal','adaptive',3)
