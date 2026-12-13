from dataclasses import asdict
from itertools import product
from pathlib import Path
import importlib.util, sys, sqlite3, pytest
from hilflex import authority as a
from hilflex.revocation import Ledger,decide_durable
from hilflex import online as o

spec=importlib.util.spec_from_file_location('baseline_authority',Path(__file__).parents[1]/'baseline'/'authority_v050.py')
old=importlib.util.module_from_spec(spec);sys.modules[spec.name]=old;spec.loader.exec_module(old)

def select(api,policy,v1,v2,mask=(True,True)):
    m=api.Mandate('s').grant(api.YES)
    opts=tuple(api.Option(str(i),(float(i),)*2,.1*i) for i in range(22,25))
    return api.decide(m,opts,api.ZERO,(2.,0.),policy,lambda q:api.Reply(q,v1 if q.attempt==1 else v2),lambda q:mask,opts[1])

@pytest.mark.parametrize('policy,attempt,pos,sibling',list(product(a.MODES,(1,2),(0,1),(*a.VOTES,'broken',None))))
def test_bound_withdrawal(policy,attempt,pos,sibling):
    v=['withdraw','withdraw'];v[1-pos]=sibling
    r=select(a,policy,tuple(v) if attempt==1 else ('veto','yes'),tuple(v))
    assert not r.authorised and not r.next_state.active[pos]
    if sibling in a.VOTES:
        b=select(old,policy,tuple(v) if attempt==1 else ('veto','yes'),tuple(v))
        assert asdict(b)==asdict(r)

def test_all_valid_regression():
    n=0
    for pol,v1,v2,mask in product(a.MODES,product(a.VOTES,repeat=2),product(a.VOTES,repeat=2),(a.YES,(True,False))):
        assert asdict(select(old,pol,v1,v2,mask))==asdict(select(a,pol,v1,v2,mask));n+=1
    assert n==3750

@pytest.mark.parametrize('actor',[0,1])
def test_restart_and_stale_commit(tmp_path,actor):
    path=tmp_path/'r.db'; l=Ledger(path);l.create('s',a.YES)
    assert l.commit('s',0,0) and not l.commit('s',0,0)
    assert l.withdraw('s',actor)==1 and l.withdraw('s',actor)==1
    l=Ledger(path);assert not l.snapshot('s')[actor] and not l.commit('s',0,1) and not l.commit('s',1,1)
    with pytest.raises(sqlite3.IntegrityError):l.create('s',a.YES)
    l.create('new',a.YES);assert l.commit('new',0,0)

@pytest.mark.parametrize('when',['reply','rights','bound_invalid','before'])
def test_durable_integration(tmp_path,when):
    l=Ledger(tmp_path/'r.db');l.create('s',a.YES)
    m=a.Mandate('s').grant(a.YES); opts=tuple(a.Option(str(i),(float(i),)*2,.1*i) for i in range(22,25))
    if when=='before':l.withdraw('s',1)
    def reply(q):
        if when=='reply':l.withdraw('s',1)
        return a.Reply(q,('broken','withdraw') if when=='bound_invalid' else ('yes','yes'))
    def rights(q):
        if when=='rights':l.withdraw('s',1)
        return a.YES
    d=decide_durable(l,m,opts,a.ZERO,a.ZERO,'always',reply,rights,opts[1]); assert not d.authorised and not d.next_state.active[1]
    assert not l.commit('s',0,1)

def test_commit_and_duplicate(tmp_path):
    l=Ledger(tmp_path/'r.db');l.create('s',a.YES);m=a.Mandate('s').grant(a.YES);x=a.Option('x',(23.,23.),1.)
    args=(l,m,(x,),a.ZERO,a.ZERO,'always',lambda q:a.Reply(q,('yes','yes')),lambda q:a.YES,x)
    assert decide_durable(*args).authorised
    assert not decide_durable(*args).authorised

def test_between_final_check_and_commit(tmp_path,monkeypatch):
    l=Ledger(tmp_path/'r.db');l.create('s',a.YES);m=a.Mandate('s').grant(a.YES);x=a.Option('x',(23.,23.),1.)
    commit=l.commit
    def racing(*args):l.withdraw('s',0);return commit(*args)
    monkeypatch.setattr(l,'commit',racing)
    d=decide_durable(l,m,(x,),a.ZERO,a.ZERO,'always',lambda q:a.Reply(q,('yes','yes')),lambda q:a.YES,x)
    assert not d.authorised and d.reason=='durable_commit_rejected' and not d.next_state.active[0]

@pytest.mark.parametrize('policy',o.POLICIES)
def test_causal_future_perturbation(policy):
    case=next(o.cases());r=o.run(case,'accurate','cooperative',policy);s=o.run(case,'accurate','cooperative',policy,weather_override=lambda w,j:o.weather(w,j)+(5 if j>=4 else 0))
    assert r[:4]==s[:4] and len(r)>=4

@pytest.mark.parametrize('policy',o.POLICIES[:-1])
def test_budget(policy):
    for bits in product((False,True),repeat=4):
        for coin in (False,True):
            used=False;n=0
            for j,bit in enumerate(bits):
                if j%2==0:used=False
                p=o.Proposal(1,2,.2 if bit else 0.,(.1 if bit else 0.,0.),bit)
                ask=o.query(policy,j,p,used,coin);used|=ask;n+=ask
            assert n==2

def test_piecewise_bound_and_safeguard():
    for x,y in product((22.65,23.,23.35),repeat=2):
        h=o.worst_individual_change(x,y)
        for j in range(101):
            e=-o.DELTA+2*o.DELTA*j/100
            assert all(o.cost(x+e,b)-o.cost(y+e,b)<=v+1e-12 for b,v in zip(o.PREF,h))
        p=o.Proposal(0,1,1.,h,True)
        action,ask,_=o.decide('safeguard',1,p,{0:y,1:x},True,False,'cooperative')
        assert not ask and (action==0 or max(h)<=o.EPS)

def test_outside_envelope_not_certified():
    assert o.robust_menu({1:22.,2:23.,3:24.})=={2:23.}

def test_lag_and_missing_budget():
    assert o.sensor('lag',(21.,22.),(23.,24.),2)==(23.,24.)
    p=o.Proposal(1,1,0.,(0.,0.),False)
    assert not o.query('safeguard',0,p,False,False)
    assert o.query('safeguard',1,p,False,False)

@pytest.mark.parametrize('policy',o.POLICIES)
def test_online_durable_path(tmp_path,policy):
    case=next(o.cases());l=Ledger(tmp_path/'online.db');r=o.run(case,'drift','revoke',policy,ledger=l)
    assert r==o.run(case,'drift','revoke',policy)
    assert all(not x['active'] and x['reason']=='revoked_fallback' for x in r if x['slot']>=6)
    with l.tx() as db:
        assert db.execute("SELECT COUNT(*) FROM events WHERE kind='commit' AND period>=5").fetchone()[0]==0
