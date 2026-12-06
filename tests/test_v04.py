import numpy as np
import pytest
from hilflex.recourse import *

def test_shared_matches_v03():
    q,_,_=tree_lp(leaves(),12)
    assert q==pytest.approx(.26271016175041684,abs=1e-7)

def test_causal_bound_and_delays():
    qs=[tree_lp(leaves(),r)[0] for r in [0,1,2,4,6,8,12]]
    assert all(a+1e-7>=b for a,b in zip(qs,qs[1:]))
    assert qs[0]==pytest.approx(.9189792964326484,abs=1e-7)

def test_observation_node_nonanticipative():
    ls=leaves(.2); a,b=ls[0],ls[1]
    h=[]
    for i in range(8):
        h.append((a.w[i],bool(a.auth[i])))
        assert observed_node(ls,h,1)==node(a,i,1)==node(b,i,1)
    assert observed_node(ls,h+[(a.w[8],True)],1)!=observed_node(ls,h+[(b.w[8],False)],1)
    with pytest.raises(ValueError):observed_node(ls,[(a.w[0]+999,True)],1)
    with pytest.raises(ValueError):observed_node(ls,h,0)

def test_risk_budget_and_zero_commitment():
    ls=leaves(.2); a=risk_screen(ls,.1); b=risk_screen(ls,.2)
    assert a[1]==pytest.approx(0.) and b[1]>0
    assert sum(ls[i].probability for i in b[3])<=.2+1e-10

def test_replay_withdrawal_and_original():
    ls=leaves(.2); _,q,p,drop=risk_screen(ls,.2)
    g=pd.DataFrame(replay(ls,p,q,1,set(range(len(ls)))-set(drop),'test'))
    assert (g.original_kw==q).all()
    assert (g.loc[~g.allowed,'authorised_delivered_kw']==0).all()
    assert (g.loc[(~g.allowed)&g.event,'shortfall_kw']==q).all()
    assert (g.hp>=0).all() and (g.hp<=6+1e-7).all()
    assert g[(g.model=='controller')&g.selected&g.event].shortfall_kw.max()<1e-6
    assert g[(g.model=='plant')&g.selected].comfort_violation_K.max()>0

def test_reject_zero_commitment_fallback():
    ls=leaves(.2); _,q,p,drop=risk_screen(ls,0.)
    g=pd.DataFrame(replay(ls,p,q,1,set(range(len(ls)))-set(drop),'reject'))
    assert (g.authorised_delivered_kw==0).all()
    x=g[g.model=='plant']; assert np.allclose(x.hp,x.baseline_hp)
