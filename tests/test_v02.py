import numpy as np
import pandas as pd
import pytest
from hilflex.core import *
from hilflex.study import pareto_mask,matched_pairs,baseline_sensitivity

@pytest.fixture(scope='module')
def trials():
    return { (method,screen,policy):pd.DataFrame(run('withdrawal',method,screening=screen,common_warmup=True,revision_policy=policy)) for method,screen,policy in [('adaptive',True,'accept'),('adaptive',True,'reject'),('adaptive',True,'pending'),('robust_fixed',True,'pending'),('adaptive',False,'pending')]}

def test_pareto():
    assert pareto_mask([[1,2],[2,1],[2,2],[1,2]]).tolist()==[True,True,False,True]

def test_screen_shared_state(trials):
    a=trials['adaptive',True,'pending']; b=trials['robust_fixed',True,'pending']; c=trials['adaptive',False,'pending']; k=END-H
    for g in (b,c): assert np.array_equal(a.hp[:k],g.hp[:k]) and np.array_equal(a.indoor[:k],g.indoor[:k])
    assert a[a.event].original.nunique()==1 and a[a.event].original.iloc[0]==pytest.approx(b[b.event].original.iloc[0]); assert 0<a[a.event].original.iloc[0]<=1.5

def test_revision_protocol(trials):
    a=trials['adaptive',True,'accept'];r=trials['adaptive',True,'reject'];p=trials['adaptive',True,'pending'];
    for g in (r,p):
        assert np.array_equal(a.hp,g.hp) and np.array_equal(a.original_shortfall,g.original_shortfall)
        assert np.allclose(g[g.event].accepted_commitment,g[g.event].original)
    assert (a[a.event & ~a.allowed].accepted_commitment==0).all()
    assert (r[r.revision_changed].revision_status=='reject').all()
    assert (p[p.revision_changed].revision_status=='pending').all()
    assert (a[a.revision_changed].revision_status=='accept').all()

def test_baseline_sensitivity(trials):
    g=trials['adaptive',True,'pending']; b=baseline_sensitivity(g); assert np.all(np.diff([r['delivered_kwh'] for r in b])>=-1e-9); assert np.all(np.diff([r['shortfall_kwh'] for r in b])<=1e-9)
    e=g[g.event]; assert b[2]['delivered_kwh']==pytest.approx(e.delivered.sum()*DT)

def test_match_no_cross_case_or_weight():
    rows=[dict(case='a',comfort_weight=10,method='adaptive',run_id='a',commitment_kw=1,delivered_kwh=1,comfort_degree_hours=.1,rebound_peak_kw=.2,original_shortfall_kwh=.3),dict(case='a',comfort_weight=10,method='robust_fixed',run_id='b',commitment_kw=1,delivered_kwh=1.3,comfort_degree_hours=.1,rebound_peak_kw=.2,original_shortfall_kwh=.3),dict(case='a',comfort_weight=40,method='robust_fixed',run_id='c',commitment_kw=1,delivered_kwh=1,comfort_degree_hours=.1,rebound_peak_kw=.2,original_shortfall_kwh=.3)]
    x=matched_pairs(pd.DataFrame(rows));assert len(x)==1 and x.iloc[0].fixed_id=='b' and not x.iloc[0].matched

@pytest.mark.parametrize('weights',[(0,5,1.5),(float('nan'),5,1.5),(40,5)])
def test_invalid_weights(weights):
    with pytest.raises(ValueError):run('normal','adaptive',weights=weights)

def test_invalid_policy():
    with pytest.raises(ValueError):run('normal','adaptive',revision_policy='unknown')
