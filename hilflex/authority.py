"""Finite, synchronous two-person mandate. Pure transitions, no actuation.

A callback closes the objection window for a given offer. A final, separate
rights check precedes every delegated or expressly approved selection.
"""

from __future__ import annotations
from dataclasses import dataclass, replace
from math import isfinite
from typing import Callable

Pair = tuple[float, float]
Bands = tuple[Pair, Pair]
Flags = tuple[bool, bool]
YES = (True, True)
ZERO = (0.0, 0.0)
PREF = ((21.0, 22.0), (24.0, 25.0))
LIMIT = ((20.0, 24.0), (22.0, 26.0))
MODES = ("routine", "conditional", "always")
VOTES = ("yes", "veto", "silent", "withdraw", "pass")


def valid(x):
    return type(x) in (float, int) and isfinite(x)


def pair(x):
    return isinstance(x, tuple) and len(x) == 2 and all(map(valid, x))


def flags(x):
    return isinstance(x, tuple) and len(x) == 2 and all(type(v) is bool for v in x)


@dataclass(frozen=True)
class Mandate:
    session: str
    active: Flags = (False, False)
    period: int = 0
    revision: int = 0
    preferred: Bands = PREF
    limits: Bands = LIMIT
    margin: float = 0.0

    def __post_init__(self):
        if (
            not self.session
            or not flags(self.active)
            or not valid(self.margin)
            or self.margin < 0
        ):
            raise ValueError("invalid mandate")
        if any(type(v) is not int or v < 0 for v in (self.period, self.revision)):
            raise ValueError("invalid version")
        for b in (self.preferred, self.limits):
            if not isinstance(b, tuple) or len(b) != 2 or not all(map(pair, b)):
                raise ValueError("invalid bands")
        for (a, b), (lo, hi) in zip(self.preferred, self.limits):
            if not lo <= a <= b <= hi:
                raise ValueError("preference outside limits")

    def grant(self, approvals: Flags):
        if not flags(approvals) or not all(approvals):
            raise ValueError("renewal requires two express grants")
        return replace(self, active=YES, revision=self.revision + 1)

    def retain(self, current: Flags):
        # An open bit cannot re-enable a previously revoked mandate.
        if not flags(current):
            current = (False, False)
        return replace(
            self, active=tuple(x and y for x, y in zip(self.active, current))
        )


@dataclass(frozen=True)
class Option:
    key: str
    desk: Pair
    kwh: float

    def __post_init__(self):
        if (
            not isinstance(self.key, str)
            or not self.key
            or not pair(self.desk)
            or not valid(self.kwh)
            or self.kwh < 0
        ):
            raise ValueError("invalid option")


def add(a, b):
    return a[0] + b[0], a[1] + b[1]


def exposure(t, preferred=PREF):
    """Endpoint degree-hours for a half-hour of equal occupancy."""
    return tuple(0.5 * max(0.0, lo - x, x - hi) for x, (lo, hi) in zip(t, preferred))


def eligible(m, a):
    return all(
        lo + m.margin <= t <= hi - m.margin for t, (lo, hi) in zip(a.desk, m.limits)
    )


def rank(m, options, history):
    if not pair(history) or min(history) < 0:
        raise ValueError("history")

    def score(a):
        worst = max(add(history, exposure(a.desk, m.preferred)))
        return (round(worst, 10), round(a.kwh, 10), a.key)

    return tuple(sorted((a for a in options if eligible(m, a)), key=score))


@dataclass(frozen=True)
class Offer:
    session: str
    period: int
    revision: int
    attempt: int
    option: Option
    needs_yes: bool


@dataclass(frozen=True)
class Reply:
    offer: Offer
    votes: tuple[str, str]


@dataclass(frozen=True)
class Decision:
    next_state: Mandate
    forecast: Option | None
    reading: Option | None
    selected: Option | None
    outcome: str
    reason: str
    questions: int
    log: tuple[str, ...]

    @property
    def authorised(self):
        return self.outcome in ("delegated", "approved", "counterapproved")


def decide(
    m: Mandate,
    options: tuple[Option, ...],
    forecast_history: Pair,
    reading_history: Pair | None,
    mode: str,
    respond: Callable[[Offer], Reply],
    final_rights: Callable[[Offer], Flags],
    fallback: Option | None,
) -> Decision:
    """An immutable snapshot enters. Only next_state may be used next period.

    The fallback is a distinct, pre-agreed standing rule. An operator takes over
    if this rule has no eligible option. Responses are bound to the full offer.
    """
    if mode not in MODES or len({a.key for a in options}) != len(options):
        raise ValueError("unknown policy or duplicate action")
    log = []
    questions = 0
    fore = read = None

    def finish(option, outcome, reason):
        log.append(outcome + ":" + reason)
        return Decision(
            replace(m, period=m.period + 1),
            fore,
            read,
            option,
            outcome,
            reason,
            questions,
            tuple(log),
        )

    def stop(reason):
        if fallback is not None and eligible(m, fallback):
            return finish(fallback, "fallback", reason)
        return finish(None, "operator", reason)

    if not all(m.active):
        return stop("inactive")
    if any(not pair(h) or min(h) < 0 for h in (forecast_history, reading_history)):
        return stop("evidence_unavailable")
    ranked = rank(m, options, reading_history)
    if not ranked:
        return stop("infeasible")
    fore = rank(m, options, forecast_history)[0]
    read = ranked[0]
    changed = fore.key != read.key
    log.append("different" if changed else "same")
    for j, a in enumerate(ranked[:2]):
        required = bool(j or mode == "always" or (mode == "conditional" and changed))
        o = Offer(m.session, m.period, m.revision, j + 1, a, required)
        questions += int(required)
        log.append(("ask:" if required else "notify:") + a.key)
        r = respond(o)
        if not isinstance(r, Reply) or r.offer != o:
            return stop("unbound_reply")
        # Trusted, offer-bound slots: preserve a valid withdrawal even if its
        # sibling is malformed. A malformed slot never authorises a decision.
        if isinstance(r.votes, tuple) and len(r.votes) == 2:
            if any(type(v) is str and v == "withdraw" for v in r.votes):
                m = m.retain(tuple(not (type(v) is str and v == "withdraw") for v in r.votes))
                if not all(m.active):
                    # Preserve the original log for completely valid replies.
                    if all(type(v) is str and v in VOTES for v in r.votes):
                        log.append("/".join(r.votes))
                    return stop("withdrawal")
        if (
            not isinstance(r.votes, tuple)
            or len(r.votes) != 2
            or any(type(v) is not str or v not in VOTES for v in r.votes)
        ):
            return stop("invalid_reply")
        log.append("/".join(r.votes))
        m = m.retain(tuple(v != "withdraw" for v in r.votes))
        if not all(m.active):
            return stop("withdrawal")
        if "silent" in r.votes or (required and "pass" in r.votes):
            return stop("no_consent")
        if "veto" in r.votes:
            if j or len(ranked) == 1:
                return stop("deadlock")
            # After rejection, re-check rights before even proposing another action.
            m = m.retain(final_rights(o))
            if not all(m.active):
                return stop("late_withdrawal")
            continue
        if required and r.votes != ("yes", "yes"):
            return stop("no_consent")
        m = m.retain(final_rights(o))
        if not all(m.active):
            return stop("late_withdrawal")
        return finish(
            a,
            "counterapproved" if j else ("approved" if required else "delegated"),
            "selected",
        )
    raise RuntimeError("incomplete resolution")
