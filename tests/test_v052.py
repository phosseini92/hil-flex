import itertools
import numpy as np
import pytest
from scipy.integrate import solve_ivp
from hilflex.calibrated import *

@pytest.fixture(scope='module')
def calibrated():return fit_calibration()[0]

def test_split():
    assert not any(set(a)&set(b) for a,b in itertools.combinations(SPLITS.values(),2))
    assert 'test1' not in sum(SPLITS.values(),())

def test_calibration(calibrated):
    assert calibrated.order==366 and calibrated.n==384 and np.isfinite(calibrated.q)
    assert np.all(calibrated.radii()>0)

@pytest.mark.parametrize('p',SPLITS['holdout'])
@pytest.mark.parametrize('power',[0.,3.,6.])
def test_independent_integrator(p,power):
    ca,cm,ro,ri,ra=PLANTS[p];out=-8.;x=np.array([23.,19.])
    def rhs(t,z):
        a,b=z;return [( (b-a)/ri+(out-a)/ra+1.12+(2.55+.045*(out+5))*power)/ca,((a-b)/ri+(out-b)/ro+.48)/cm]
    y=solve_ivp(rhs,[0,.5],x,rtol=1e-11,atol=1e-12).y[:,-1]
    assert np.max(np.abs(y-physical(p,x,out,power)))<1e-8

@pytest.mark.parametrize('base',[0,4,8])
def test_bound(base):
    rng=np.random.default_rng(12);powers=np.linspace(0,6,9)
    for _ in range(15):
        center=np.array([[23.,23.],[3.,3.]])+rng.normal(0,.4,(2,2));rad=np.array([[.6,.4],[.3,.6]])
        bound=bound_changes(center,rad,powers,base)
        for _ in range(20):
            pert=center+rng.uniform(-1,1,(2,2))*rad;truth=pert[0]+(powers[:,None]/6-.5)*pert[1];c=exposure(truth)
            assert np.all(c-c[base]<=bound+1e-10)
        assert np.max(np.abs(bound[base]))<1e-12

@pytest.mark.parametrize('rights,expected',[((True,True),True),((False,True),False),((True,False),False),((False,False),False),((1,True),False),((True,),False)])
def test_fallback_consent(rights,expected):assert fallback_allowed(rights)==expected

@pytest.mark.parametrize('profile',PROFILES)
def test_authority(calibrated,profile):
    for case in cases('holdout')[::47]:
        r=run(case,calibrated,'guarded',profile)
        for i,x in enumerate(r):
            if x['reason']=='delegated':
                assert x['active'] and not x['locked'] and max(x['bound_A'],x['bound_B'])<=EPS+1e-10
            if x['reason']=='approved':assert (x['vote_A'],x['vote_B'])==('yes','yes') and x['active']
            if x['executed'] and x['reason'] not in ('approved','delegated'):assert x['fallback_A'] and x['fallback_B']
            if x['reason']=='operator_stop':assert i==len(r)-1 and not x['executed'] and x['chosen'] is None
        for a,b in zip(r[::2],r[1::2]):assert a['ask']+b['ask']<=1

def test_guard_can_move():
    # Constructed narrow calibrated region: use a feasible near-reference different action.
    c=Calibration(np.zeros((1,2,2)),np.array([[.04,.04],[.02,.02]]),1,1,1)
    p=propose(c,np.ones(1),np.array([23.,2.]),np.linspace(0,6,121),np.array([0.,2.]))
    assert p.guarded!=p.base and max(p.harm[p.guarded])<=EPS+1e-10

def test_causal_prefix(calibrated,monkeypatch):
    import hilflex.calibrated as mod
    case=cases('holdout')[15];before=run(case,calibrated,'guarded','cooperative');original=mod.weather
    monkeypatch.setattr(mod,'weather',lambda w,j:original(w,j)+(8 if j>=6 else 0))
    after=run(case,calibrated,'guarded','cooperative');assert before[:6]==after[:6]
