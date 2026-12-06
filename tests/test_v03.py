import numpy as np
import pytest
from hilflex.validation import *

@pytest.mark.parametrize('model,A,B',[(CTRL,AC,BC),(PLANT,AP,BP)])
def test_independent_scalar_integration(model,A,B):
    x=np.array([20.,15.]); w=np.array([-14.,2.,1.8,3.]); u=4.5
    np.testing.assert_allclose(step(x,u,w,A,B),independent_step(model,x,u,w),atol=1e-9,rtol=0)

def test_screen_relaxations():
    x=screen_audit().pivot(index='scenario_set',columns='hard_preferences',values='cap_kw')
    assert (x[True]<=x[False]+1e-9).all()
    assert x.loc['joint_shared',True]<=x.loc['min_individual_relaxation',True]+1e-9
    assert x.loc['joint_shared',True]==pytest.approx(.262710,abs=1e-5)

def test_split_frozen_and_repeatable():
    assert not set(DEV)&set(HOLD)
    a,meta=synthetic(HOLD[0]); b,meta2=synthetic(HOLD[0]); assert meta==meta2
    for x,y in zip(a,b):np.testing.assert_array_equal(x,y)
    assert fit_synthetic()==fit_synthetic()

def test_fitted_no_future_leakage():
    f=fitted_forecast(fit_synthetic()); nom,obs,cap,ref,allowed=synthetic(HOLD[0])[0]; t=19
    a=f(nom,obs,cap,ref,allowed,t,True); obs[t+1:]=999;cap[t+1:]=0;ref[t+1:]=99;allowed[t+1:]=False
    b=f(nom,obs,cap,ref,allowed,t,True)
    for x,y in zip(a,b):np.testing.assert_array_equal(x,y)

def test_original_envelope_regression():
    a=run('normal','adaptive',screening=True); b=run('normal','adaptive',screening=True,data_override=data('normal'),forecast_fn=forecast)
    assert a==b
