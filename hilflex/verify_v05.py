"""Check exported records separately from the transition and ranking code."""

from pathlib import Path
from collections import Counter
from itertools import groupby
import csv
import math
import argparse


def require(truth, msg):
    if not truth:
        raise ValueError(msg)


def records(p):
    with p.open(encoding="utf8") as f:
        yield from csv.DictReader(f)


def check(directory):
    root = Path(directory)
    runs = list(records(root / "runs.csv"))
    require(len(runs) == 2880, "incomplete runs")
    freq = Counter()

    def key(r):
        return r["case"], r["mode"]

    groups = groupby(records(root / "trace.csv"), key)
    seen = set()
    for s in runs:
        k, stream = next(groups)
        require(k == key(s) and k not in seen, "duplicate/misaligned run")
        seen.add(k)
        xs = list(stream)
        require(len(xs) == 12, "length")
        cum = [0.0, 0.0]
        f = [0.0, 0.0]
        h = [0.0, 0.0]
        energy = 0.0
        locked = False
        for j, r in enumerate(xs, 1):

            def i(k):
                return int(r[k])

            def x(k):
                return float(r[k])

            def validate(b):
                require(b, (k, j, "trace invariant"))

            validate(i("interval") == j)
            freq["intervals"] += 1
            revoked = s["profile"] == "revoke" and j >= 6
            validate(i("withdraw_event") == (s["profile"] == "revoke" and j == 6))
            validate(i("locked_before") == locked)
            validate(i("active_before") == i("active_after") == int(not revoked))
            eligible = not (locked or revoked)
            q = r["outcome"]
            freq[q] += 1
            validate(q in ("delegated", "approved", "counterapproved", "fallback"))
            ok = q != "fallback"
            validate(i("authorised") == ok)
            if revoked:
                freq["withdrawn_intervals"] += 1
            if not eligible:
                validate(
                    not ok
                    and not i("requests")
                    and not r["forecast_choice"]
                    and not r["reading_choice"]
                )
            events = r["log"].split("|")
            validate(events[-1] == q + ":" + r["reason"])
            validate(sum(e.startswith("ask:") for e in events) == i("requests"))
            validate(i("disagree") == int(r["forecast_choice"] != r["reading_choice"]))
            if eligible:
                need = s["mode"] == "always" or (
                    s["mode"] == "conditional" and i("disagree")
                )
                validate(
                    events[1] == ("ask:" if need else "notify:") + r["reading_choice"]
                )
                validate(bool(r["reading_choice"] and r["forecast_choice"]))
                validate(i("veto_rounds") == sum("veto" in v for v in events))
                if q == "delegated":
                    validate(not need and events[2] == "pass/pass")
                if q in ("approved", "counterapproved"):
                    validate(
                        events[-2] == "yes/yes" and events[-3] == "ask:" + r["executed"]
                    )
                if q == "counterapproved":
                    validate(
                        "veto" in events[2] and r["reading_choice"] != r["executed"]
                    )
                if ok and q != "counterapproved":
                    validate(r["executed"] == r["reading_choice"])
                if "silent" in r["log"] or r["reason"] == "deadlock":
                    validate(not ok)
            if not ok:
                validate(r["executed"] == r["fallback_key"])
                if i("veto_rounds") and any(
                    e == "ask:" + r["executed"] for e in events
                ):
                    freq["fallback_matches_a_vetoed_level"] += 1
            kw = int(r["executed"][1:]) / 4
            validate(0 <= kw <= 6 and x("kwh") == kw * 0.5)
            energy += kw * 0.5
            validate(
                22 + x("margin") - 1e-9 <= x("forecast_temp") <= 24 - x("margin") + 1e-9
            )
            flags = []
            true = []
            for idx, person in enumerate("AB"):
                lo = 21 + 3 * idx

                def penalty(temp):
                    return 0.5 * max(0, lo - temp, temp - lo - 1)

                actual = x("actual_" + person)
                reading = x("reading_" + person)
                validate(abs(reading - actual - x("sensor_" + person)) < 1e-9)
                validate(
                    abs(actual - x("room_air") - (1 - 2 * idx) * x("gradient")) < 1e-9
                )
                validate(
                    abs(f[idx] - x("F_" + person)) < 1e-8
                    and abs(h[idx] - x("R_" + person)) < 1e-8
                )
                f[idx] += penalty(x("forecast_temp"))
                h[idx] += penalty(reading)
                cum[idx] += penalty(actual)
                validate(abs(cum[idx] - x("cumulative_" + person)) < 1e-8)
                true.append(abs(actual - (22 + 2 * idx)) > 2)
                flags.append(abs(reading - (22 + 2 * idx)) > 2)
            validate(any(true) == i("violation") and any(flags) == i("flag"))
            locked |= any(flags)
            freq["room_requests"] += i("requests")
            freq["violations"] += i("violation")
            freq["unflagged_violations"] += int(any(true) and not any(flags))
        for field, value in [
            ("A", cum[0]),
            ("B", cum[1]),
            ("maximum", max(cum)),
            ("gap", abs(cum[0] - cum[1])),
            ("energy", energy),
        ]:
            require(math.isclose(float(s[field]), value, abs_tol=1e-8), field)
        for field, col in [
            ("violations", "violation"),
            ("requests", "requests"),
            ("authorised", "authorised"),
        ]:
            require(int(s[field]) == sum(int(x[col]) for x in xs), field)
    require(next(groups, None) is None, "extra records")
    require(len({k[0] for k in seen}) == 960, "incomplete grid")
    require(freq["withdrawn_intervals"] == 5040, "withdrawals")
    hist = list(records(Path(__file__).resolve().parents[1] / "baseline/a3.csv"))
    expected = [
        v
        for v in hist
        if v["path"] == "forecast" and float(v["slack"]) == float(v["margin"]) == 0
    ]
    found = list(records(root / "a3_bridge.csv"))
    require(len(expected) == len(found) == 5, "A3 size")
    for a, b in zip(expected, found):
        require(all(float(a[k]) == float(v) for k, v in b.items()), "A3 mismatch")
    paired = list(records(root / "matched.csv"))
    fixed = list(records(root / "fixed_bias.csv"))
    zero = {
        (r["case"], r["interval"]): r
        for r in records(root / "paired.csv")
        if r["comparator"] == "forecast"
        and float(r["sensor_A"]) == float(r["sensor_B"]) == 0
    }
    require(len(fixed) == 2460 and len(zero) == 492, "fixed bias design")
    for key, rows in groupby(fixed, lambda r: (r["case"], r["interval"])):
        bunch = list(rows)
        require(
            len(bunch) == 5
            and {(float(x["sensor_A"]), float(x["sensor_B"])) for x in bunch}
            == {(0, 0), (0.25, 0.25), (-0.25, -0.25), (-0.25, 0.25), (0.25, -0.25)},
            "bias grid",
        )
        require(
            zero.pop(key) in bunch
            and len({(r["alternative"], r["maximum_alternative"]) for r in bunch}) == 1,
            "reference changed",
        )
    require(not zero, "missing fixed reference")
    changes = list(records(root / "paired.csv"))
    require(len(changes) == 5024, "comparison size")
    flat = set()
    for r in changes:
        tag = r["case"], r["interval"], r["comparator"]
        require(
            tag not in flat and tag[2] in ("no_history", "forecast"), "comparison key"
        )
        flat.add(tag)
        d = float(r["maximum_reading"]) - float(r["maximum_alternative"])
        require(abs(float(r["delta"]) - d) < 1e-9, "comparison delta")
        require(
            r["direction"]
            == ("equal" if abs(d) <= 1e-9 else "lower" if d < 0 else "higher"),
            "sign",
        )
        require(int(r["changed"]) == (r["reading"] != r["alternative"]), "choice")
        if not int(r["changed"]):
            require(abs(d) < 1e-9, "unchanged choice")
    require(len({x[:2] for x in flat}) == 2512, "comparison pairs")
    require(len(paired) == 30, "paired design")
    for r in paired:
        require(
            sum(
                int(r[k])
                for k in ("asked_flag", "asked_clear", "unasked_flag", "unasked_clear")
            )
            == int(r["n"]),
            "pairing",
        )
    return dict(runs=len(seen), a3_matches=5, counts=dict(freq), audit="passed")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    print(check(p.parse_args().directory))
