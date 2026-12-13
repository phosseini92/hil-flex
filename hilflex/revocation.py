"""Durable, local authority ledger, not an authenticated device interface.

Transactions serialize simulated commit and independently delivered withdrawals.
A commit receipt is not physical actuation. No auto-renewal or re-use of sessions.
"""
import sqlite3
from contextlib import contextmanager

class Ledger:
    def __init__(self, path):
        self.path = str(path)
        with self.tx() as db:
            db.execute('CREATE TABLE IF NOT EXISTS rights(session TEXT PRIMARY KEY, a INTEGER NOT NULL, b INTEGER NOT NULL, epoch INTEGER NOT NULL, last_period INTEGER NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, session TEXT NOT NULL, kind TEXT NOT NULL, epoch INTEGER NOT NULL, period INTEGER, actor INTEGER)')
    @contextmanager
    def tx(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        try:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('BEGIN IMMEDIATE')
            yield db
            db.execute('COMMIT')
        except BaseException:
            if db.in_transaction: db.execute('ROLLBACK')
            raise
        finally: db.close()
    def create(self, session, approvals):
        if type(session) is not str or not session or approvals != (True,True) or any(type(x) is not bool for x in approvals):
            raise ValueError('fresh session requires two explicit grants')
        with self.tx() as db:
            db.execute('INSERT INTO rights VALUES(?,1,1,0,-1)', (session,))
            db.execute('INSERT INTO events(session,kind,epoch) VALUES(?,\'grant\',0)', (session,))
    @staticmethod
    def _read(db,session):
        r=db.execute('SELECT a,b,epoch,last_period FROM rights WHERE session=?',(session,)).fetchone()
        if r is None: raise KeyError(session)
        return r
    def snapshot(self,session):
        with self.tx() as db: return self._read(db,session)
    def withdraw(self,session,actor):
        if type(actor) is not int or actor not in (0,1): raise ValueError('actor')
        with self.tx() as db:
            a,b,e,p=self._read(db,session)
            if (a,b)[actor]:
                if actor==0: a=0
                else: b=0
                e+=1
                db.execute('UPDATE rights SET a=?,b=?,epoch=? WHERE session=?',(a,b,e,session))
                db.execute('INSERT INTO events(session,kind,epoch,actor) VALUES(?,\'withdraw\',?,?)',(session,e,actor))
            return e
    def commit(self,session,epoch,period):
        if type(epoch) is not int or type(period) is not int or period<0: return False
        with self.tx() as db:
            a,b,e,p=self._read(db,session)
            if not(a and b and e==epoch and period>p): return False
            db.execute('UPDATE rights SET last_period=? WHERE session=?',(period,session))
            db.execute('INSERT INTO events(session,kind,epoch,period) VALUES(?,\'commit\',?,?)',(session,e,period))
            return True


def decide_durable(ledger, mandate, options, forecast, reading, mode, respond, rights, fallback):
    """Legacy synchronous negotiation with durable final commit gate.

    Ledger session must have been created by trusted grant handler. Independent
    withdrawal may arrive during callbacks. Bound reply withdrawals are also
    persisted. Return a non-actuation decision on a failed final commit.
    Storage exceptions propagate; caller must fail closed, not reuse old action.
    """
    from dataclasses import replace
    from .authority import decide, Reply, flags, eligible
    session=mandate.session
    a,b,epoch,_=ledger.snapshot(session)
    m=mandate.retain((bool(a),bool(b)))
    def reply(o):
        r=respond(o)
        if isinstance(r,Reply) and r.offer==o and isinstance(r.votes,tuple) and len(r.votes)==2:
            for i,v in enumerate(r.votes):
                if type(v) is str and v=='withdraw': ledger.withdraw(session,i)
        return r
    def final(o):
        f=rights(o)
        if not flags(f): f=(False,False)
        for i,v in enumerate(f):
            if not v: ledger.withdraw(session,i)
        x,y,_,_=ledger.snapshot(session)
        return bool(x),bool(y)
    d=decide(m,options,forecast,reading,mode,reply,final,fallback)
    if d.authorised and not ledger.commit(session,epoch,m.period):
        x,y,_,_=ledger.snapshot(session)
        fallback_ok=fallback is not None and eligible(m,fallback)
        return replace(d,next_state=d.next_state.retain((bool(x),bool(y))),selected=fallback if fallback_ok else None,outcome='fallback' if fallback_ok else 'operator',reason='durable_commit_rejected',log=d.log+('durable_commit_rejected',))
    x,y,_,_=ledger.snapshot(session)
    return replace(d,next_state=d.next_state.retain((bool(x),bool(y))))
