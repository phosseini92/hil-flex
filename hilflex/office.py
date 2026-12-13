"""Synthetic office wrapper around the v0.4 RC models. No device access."""

from __future__ import annotations
from dataclasses import dataclass
from itertools import product
from functools import lru_cache
import numpy as np
from .core import AC, BC, AP, BP, step, data, DT
from .authority import (
    Mandate,
    Option,
    YES,
    ZERO,
    MODES,
    add,
    exposure,
    eligible,
    decide,
    Reply,
    LIMIT,
)

PROFILES = ("cooperative", "reserved", "timeout", "revoke")
BIASES = ((0.0, 0.0), (0.25, 0.25), (-0.25, -0.25), (-0.25, 0.25), (0.25, -0.25))


@dataclass(frozen=True)
class Case:
    plant: str
    weather: str
    gradient: float
    sensor: tuple[float, float]
    margin: float
    profile: str
    correction: bool = False

    @property
    def name(self):
        return f"{self.plant}_{self.weather}_{self.gradient:g}_{self.sensor[0]:g}_{self.sensor[1]:g}_{self.margin:g}_{self.profile}_c{int(self.correction)}"


def cases():
    for combo in product(
        ("matched", "mismatch"),
        ("normal", "weather_error"),
        (-0.35, 0.0, 0.35),
        BIASES,
        (0.0, 0.4),
        PROFILES,
        (False, True),
    ):
        yield Case(*combo)


@lru_cache(None)
def weather(name):
    return data(name)[1][16:28].copy()


def response(profile, t, o):
    """Deterministic scripts for comparisons, never estimates of human behaviour."""
    votes = ["yes" if o.needs_yes else "pass"] * 2
    if profile == "reserved" and o.needs_yes:
        # A and B raise otherwise unvoiced objections to large predicted deviations.
        votes = [
            "veto" if x > (0.515 if o.attempt == 1 else 0.62) else "yes"
            for x in exposure(o.option.desk)
        ]
    if profile == "timeout" and o.needs_yes and t in (2, 5, 8, 11):
        votes[0] = "silent"

    return Reply(o, tuple(votes))


def menu(est, w, correction=0.0):
    # Exact affine one-step response, for 0..6 kW in 0.25 kW increments.
    base = step(est, 0.0, w, AC, BC)[0]
    slope = step(est, 1.0, w, AC, BC)[0] - base
    return tuple(
        Option(f"p{i:02}", (float(base + slope * i / 4 + correction),) * 2, i / 4 * DT)
        for i in range(25)
    )


def run(case, mode):
    if case.profile not in PROFILES or case.plant not in ("matched", "mismatch"):
        raise ValueError("unknown case")
    m = Mandate(case.name + "_" + mode, margin=case.margin).grant(YES)
    truth = fh = rh = ZERO
    plant = np.array([23.0, 19.0])
    est = plant.copy()
    a, b = (AC, BC) if case.plant == "matched" else (AP, BP)
    rows = []
    last_bad = False
    # A synthetic pre-occupancy calibration step. Both arms start at identical states.
    # Infer a single additive residual from the previous half-hour at 2 kW.
    prior = step(plant, 2.0, weather(case.weather)[0], a, b)
    prior_hat = step(est, 2.0, weather(case.weather)[0], AC, BC)
    residual = float(prior[0] - prior_hat[0])
    plant = prior
    est = prior_hat
    for t, w in enumerate(weather(case.weather)):
        # Reference room air is observed separately and exactly. Desk records are noisy.
        est[0] = plant[0]
        withdrawal = case.profile == "revoke" and t == 5
        if withdrawal:
            m = m.retain((True, False))
        used = residual if case.correction else 0.0
        options = menu(est, w, used)
        available = [u for u in options if eligible(m, u)]
        standby = (
            min(available, key=lambda u: (abs(u.desk[0] - 23), u.kwh))
            if available
            else None
        )
        # Every episode starts with a separate agreement on the local thermostat.
        # Monitoring lock persists after a detected limit breach until manual review.
        before = m
        vetoes = []

        def reply(o):
            r = response(case.profile, t, o)
            vetoes.append(r.votes)
            return r

        res = decide(
            m,
            options,
            fh,
            rh if not last_bad else None,
            mode,
            reply,
            lambda o: YES,
            standby,
        )
        m = res.next_state
        if res.selected is None:
            raise RuntimeError(
                f"operator needed at {case.name}/{t}, no automatic continuation"
            )
        u = res.selected
        power = u.kwh / DT
        est = step(est, power, w, AC, BC)
        plant = step(plant, power, w, a, b)
        residual = float(plant[0] - est[0])
        true = tuple(float(plant[0] + sign * case.gradient) for sign in (1, -1))
        rd = add(true, case.sensor)
        actual_bad = any(not lo <= x <= hi for x, (lo, hi) in zip(true, LIMIT))
        observed_bad = any(not lo <= x <= hi for x, (lo, hi) in zip(rd, LIMIT))
        row = dict(
            case=case.name,
            plant=case.plant,
            weather=case.weather,
            gradient=case.gradient,
            sensor_A=case.sensor[0],
            sensor_B=case.sensor[1],
            margin=case.margin,
            profile=case.profile,
            correction=int(case.correction),
            used=used,
            withdraw_event=int(withdrawal),
            mode=mode,
            interval=t + 1,
            active_before=int(all(before.active)),
            active_after=int(all(m.active)),
            locked_before=int(last_bad),
            outdoor=w[0],
            gains=w[2],
            F_A=fh[0],
            F_B=fh[1],
            R_A=rh[0],
            R_B=rh[1],
            forecast_choice=res.forecast.key if res.forecast else "",
            primary_temp=res.reading.desk[0] if res.reading else "",
            reading_choice=res.reading.key if res.reading else "",
            disagree=int(res.forecast != res.reading),
            requests=res.questions,
            veto_rounds=sum("veto" in v for v in vetoes),
            outcome=res.outcome,
            reason=res.reason,
            authorised=int(res.authorised),
            fallback_key=standby.key if standby else "",
            executed=u.key,
            forecast_temp=u.desk[0],
            room_air=float(plant[0]),
            actual_A=true[0],
            actual_B=true[1],
            reading_A=rd[0],
            reading_B=rd[1],
            violation=int(actual_bad),
            flag=int(observed_bad),
            kwh=u.kwh,
            log="|".join(res.log),
        )
        last_bad |= observed_bad
        truth = add(truth, exposure(true))
        fh = add(fh, exposure(u.desk))
        rh = add(rh, exposure(rd))
        row.update(cumulative_A=truth[0], cumulative_B=truth[1])
        rows.append(row)
    return rows


def summarize(rows):
    r = rows[-1]

    def total(field):
        return sum(x[field] for x in rows)

    return {
        k: r[k]
        for k in (
            "case",
            "plant",
            "weather",
            "gradient",
            "sensor_A",
            "sensor_B",
            "margin",
            "profile",
            "correction",
            "mode",
        )
    } | dict(
        energy=total("kwh"),
        A=r["cumulative_A"],
        B=r["cumulative_B"],
        maximum=max(r["cumulative_A"], r["cumulative_B"]),
        gap=abs(r["cumulative_A"] - r["cumulative_B"]),
        requests=total("requests"),
        disagreements=total("disagree"),
        veto_rounds=total("veto_rounds"),
        fallback=sum(x["outcome"] == "fallback" for x in rows),
        missed=sum(x["violation"] and not x["flag"] for x in rows),
        false_alarm=sum(x["flag"] and not x["violation"] for x in rows),
        locked=total("locked_before"),
        violations=total("violation"),
        withdrawn=sum(not x["active_after"] for x in rows),
        authorised=total("authorised"),
        counterapproved=sum(x["outcome"] == "counterapproved" for x in rows),
    )
