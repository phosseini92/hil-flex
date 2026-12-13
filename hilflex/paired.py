"""One-step fairness diagnostics. Never used to choose live proposals."""

from itertools import groupby
import numpy as np
from .core import AC, BC, AP, BP, step, DT
from .office import weather, menu, BIASES
from .authority import Mandate, YES, ZERO, add, rank, exposure


def compare(traces, fixed=False):
    # The cooperative routine path fixes prior exposure and state. Each
    # alternative gets one simulated step, then is discarded.
    source = (
        r for r in traces if r["mode"] == "routine" and r["profile"] == "cooperative"
    )
    for name, stream in groupby(source, lambda r: r["case"]):
        rows = list(stream)
        first = rows[0]
        if fixed and (first["sensor_A"] or first["sensor_B"]):
            continue
        ledger = {bias: ZERO for bias in BIASES}
        m = Mandate(name, YES, margin=first["margin"])
        a, b = (AC, BC) if first["plant"] == "matched" else (AP, BP)
        w = weather(first["weather"])
        init = np.array([23.0, 19.0])
        state = step(init, 2.0, w[0], a, b)
        est = step(init, 2.0, w[0], AC, BC)
        hist = ZERO
        for r, d in zip(rows, w, strict=True):
            if r["locked_before"]:
                break
            est[0] = state[0]
            options = menu(est, d, r["used"])
            R = rank(m, options, (r["R_A"], r["R_B"]))[0]
            F = rank(m, options, (r["F_A"], r["F_B"]))[0]
            N = rank(m, options, ZERO)[0]
            if R.key != r["executed"] or F.key != r["forecast_choice"]:
                raise ValueError("reference trajectory mismatch")

            def burden(u):
                air = float(step(state, u.kwh / DT, d, a, b)[0])
                g = r["gradient"]
                return add(hist, exposure((air + g, air - g)))

            ref = burden(R)
            if (
                max(abs(ref[i] - r["cumulative_" + k]) for i, k in enumerate("AB"))
                > 1e-9
            ):
                raise ValueError("reference burden mismatch")
            pairs = [
                ("forecast", F, R, (r["sensor_A"], r["sensor_B"])),
                ("no_history", N, R, (r["sensor_A"], r["sensor_B"])),
            ]
            if fixed:
                # Change only the recorded history. Keep even the lock schedule fixed.
                pairs = [
                    ("forecast", F, rank(m, options, ledger[bias])[0], bias)
                    for bias in BIASES
                ]
            for label, u, candidate, bias in pairs:
                judged = burden(candidate)
                other = burden(u)
                delta = max(judged) - max(other)
                yield dict(
                    case=name,
                    interval=r["interval"],
                    correction=r["correction"],
                    sensor_A=bias[0],
                    sensor_B=bias[1],
                    comparator=label,
                    reading=candidate.key,
                    alternative=u.key,
                    changed=int(u.key != candidate.key),
                    maximum_reading=max(judged),
                    maximum_alternative=max(other),
                    delta=delta,
                    direction="equal"
                    if abs(delta) <= 1e-9
                    else "lower"
                    if delta < 0
                    else "higher",
                    delta_gap=abs(judged[0] - judged[1]) - abs(other[0] - other[1]),
                    delta_kwh=candidate.kwh - u.kwh,
                )
            if fixed:
                for bias in BIASES:
                    measured = add((r["actual_A"], r["actual_B"]), bias)
                    ledger[bias] = add(ledger[bias], exposure(measured))
            hist = ref
            state = step(state, R.kwh / DT, d, a, b)
            est = step(est, R.kwh / DT, d, AC, BC)
