import csv
import pytest
from itertools import product
from dataclasses import replace
from hilflex.authority import *
from hilflex.bridge import replay
from hilflex.office import Case, menu, run, summarize
from hilflex.core import AC, BC, step, data
from pathlib import Path
import numpy as np

M = Mandate("test").grant(YES)
A = Option("cool", (22.0, 22.0), 0.8)
B = Option("middle", (23.0, 23.0), 1.0)
C = Option("warm", (24.0, 24.0), 1.2)
BACK = Option("local", (22.8, 22.8), 0.95)
GOOD = (A, B, C)
ALT = (3.0, 0.0)


def ok(o):
    return Reply(o, ("yes", "yes"))


def choose(
    mode="conditional",
    f=ZERO,
    h=ALT,
    first=("yes", "yes"),
    second=("yes", "yes"),
    state=M,
    opts=GOOD,
    fb=BACK,
    live=YES,
):
    return decide(
        state,
        opts,
        f,
        h,
        mode,
        lambda o: Reply(o, first if o.attempt == 1 else second),
        lambda o: live,
        fb,
    )


def test_bridge():
    with (Path(__file__).resolve().parents[1] / "baseline/a3.csv").open() as f:
        rows = [
            r
            for r in csv.DictReader(f)
            if r["path"] == "forecast" and float(r["margin"]) == float(r["slack"]) == 0
        ]
    assert len(rows) == 5
    assert all(
        all(float(a[k]) == v for k, v in b.items()) for a, b in zip(rows, replay())
    )


def test_passive_default_and_renewal():
    s = Mandate("office")
    assert not choose(state=s).authorised
    with pytest.raises(ValueError):
        s.grant((True, False))
    assert s.grant(YES).revision == 1


def test_conditional_default():
    r = choose(h=ZERO, first=("pass", "pass"))
    assert r.outcome == "delegated" and r.selected == B and not r.questions
    r = choose()
    assert (
        r.selected == A
        and r.forecast == B
        and r.questions == 1
        and r.outcome == "approved"
    )


def test_pass_is_not_consent():
    assert choose(first=("pass", "pass")).outcome == "fallback"


def test_revocation_persists():
    r = choose(first=("withdraw", "veto"))
    assert r.reason == "withdrawal" and not r.authorised
    n = r.next_state.retain(YES)
    assert not choose(state=n).authorised
    assert choose(state=n.grant(YES)).authorised


def test_single_alternative():
    r = choose(first=("veto", "yes"))
    assert r.selected == B and r.outcome == "counterapproved" and r.questions == 2
    assert choose(first=("veto", "yes"), second=("yes", "veto")).reason == "deadlock"
    assert choose(first=("veto", "yes"), opts=(A,)).reason == "deadlock"


def test_counter_means_two_express_approvals():
    assert not choose(
        "routine", first=("pass", "veto"), second=("pass", "yes")
    ).authorised
    assert choose("routine", first=("pass", "veto")).questions == 1


def test_stale_reply():
    for key, v in [
        ("period", 1),
        ("session", "elsewhere"),
        ("revision", 12),
        ("option", C),
        ("attempt", 2),
        ("needs_yes", False),
    ]:
        r = decide(
            M,
            GOOD,
            ZERO,
            ALT,
            "conditional",
            lambda o: ok(replace(o, **{key: v})),
            lambda _: YES,
            BACK,
        )
        assert r.reason == "unbound_reply" and not r.authorised


def test_missing_history():
    for h in (None, (float("nan"), 0.0), (-1.0, 0.0), (2.0,), ("no", 3.0)):
        assert choose(h=h).reason == "evidence_unavailable"


def test_impossible_intersection():
    m = replace(M, margin=1.1)
    assert choose(state=m).outcome == "operator"
    assert choose(state=m).selected is None


def test_bad_values():
    for bad in (-1.0, float("nan"), float("inf"), True):
        with pytest.raises(ValueError):
            Option("x", ZERO, bad)
    with pytest.raises(ValueError):
        Mandate("x", active=(True, 1))
    with pytest.raises(ValueError):
        choose(opts=(A, A))
    with pytest.raises(ValueError):
        choose("unsupported")
    with pytest.raises(ValueError):
        replace(M, preferred=((25.0, 26.0), PREF[1]))


def test_bad_reply():
    for v in [("yes",), ("yes", True), ("y", "y")]:
        assert not choose(first=v).authorised


def test_late_withdrawal_before_and_after_counter():
    assert not choose(live=(True, False)).authorised
    events = iter([YES, (False, True)])
    r = decide(
        M,
        GOOD,
        ZERO,
        ALT,
        "always",
        lambda o: ok(o) if o.attempt == 2 else Reply(o, ("veto", "yes")),
        lambda _: next(events),
        BACK,
    )
    assert (
        not r.authorised
        and r.reason == "late_withdrawal"
        and r.next_state.active == (False, True)
    )


def test_bad_rights():
    for rights in [None, (), (True, 1), (True,)]:
        assert not choose(live=rights).authorised


def test_bounds_and_tie():
    x = Option("cheaper", B.desk, 0.25)
    assert rank(M, (B, x), ZERO)[0] == x
    assert rank(replace(M, margin=0.05), GOOD, ALT) == (B,)
    assert not choose(opts=(Option("bad", (24.1, 24.1), 1.0),), fb=None).authorised


def test_permutation_and_relabel():
    alt = replace(M, limits=LIMIT[::-1], preferred=PREF[::-1])
    for h in product(range(4), repeat=2):
        assert rank(M, GOOD, h) == rank(M, GOOD[::-1], h) == rank(alt, GOOD, h[::-1])


def test_bounded_state_exploration():
    count = 0
    for mode, history, x, y, late in product(
        MODES,
        [ZERO, ALT],
        product(VOTES, repeat=2),
        product(VOTES, repeat=2),
        [YES, (False, True)],
    ):
        r = choose(mode, h=history, first=x, second=y, live=late)
        required = mode == "always" or (mode == "conditional" and history != ZERO)
        allowed = (
            all(late)
            and not set(x) & {"silent", "withdraw"}
            and not (required and "pass" in x)
        )
        expected = allowed and (y == ("yes", "yes") if "veto" in x else True)
        assert r.authorised == expected
        assert r.questions <= 2 and r.next_state.period == 1
        if r.authorised:
            assert eligible(M, r.selected) and all(r.next_state.active)
            if "veto" in x:
                assert r.selected != r.reading
        count += 1
    assert count == 7500


def test_menu_vs_model():
    z = np.array([23.0, 19.0])
    w = data("normal")[1][16]
    for a in menu(z, w, 0.27):
        assert abs(a.desk[0] - step(z, a.kwh / 0.5, w, AC, BC)[0] - 0.27) < 1e-10


def test_revocation_even_during_lock():
    for mode in MODES:
        c = Case("mismatch", "normal", 0.35, ZERO, 0.0, "revoke")
        x = run(c, mode)
        assert all(r["active_after"] == 0 and not r["authorised"] for r in x[5:])
        assert all(r["reason"] == "inactive" for r in x[5:])


def test_no_reading_lookahead():
    base = Case("matched", "normal", 0.0, ZERO, 0.0, "cooperative")
    for mode in MODES:
        assert (
            run(base, mode)[0]["executed"]
            == run(replace(base, sensor=(0.25, -0.25)), mode)[0]["executed"]
        )


def test_cooperative_same_commands():
    for correction in (False, True):
        c = Case(
            "mismatch", "weather_error", -0.35, ZERO, 0.4, "cooperative", correction
        )
        x = [run(c, m) for m in MODES]
        assert len({tuple(r["executed"] for r in rows) for rows in x}) == 1
        assert summarize(x[0])["requests"] == 0
        assert summarize(x[1])["requests"] <= summarize(x[2])["requests"]


def test_fixed_bias_holds_the_same_menus_and_history():
    from hilflex.paired import compare
    from hilflex.office import BIASES

    runs = run(Case("matched", "normal", -0.35, ZERO, 0.0, "cooperative"), "routine")
    before = [r.copy() for r in runs]
    observed = list(compare(runs, fixed=True))
    assert runs == before
    assert len(observed) == len(BIASES) * 12
    for t, row in enumerate(runs, 1):
        subset = [e for e in observed if e["interval"] == t]
        assert {e["alternative"] for e in subset} == {row["forecast_choice"]}
        assert len({e["maximum_alternative"] for e in subset}) == 1
        assert subset[0]["reading"] == row["executed"]
        assert subset[0]["maximum_reading"] == pytest.approx(
            max(row["cumulative_A"], row["cumulative_B"])
        )
    assert len({e["reading"] for e in observed if e["interval"] == 1}) == 1


def test_one_step_pairs_compare_actual_outcomes():
    from hilflex.paired import compare

    runs = run(
        Case("mismatch", "normal", -0.35, ZERO, 0.0, "cooperative", True), "routine"
    )
    pairs = list(compare(runs))
    assert {p["comparator"] for p in pairs} == {"forecast", "no_history"}
    assert all(
        p["delta"] == pytest.approx(p["maximum_reading"] - p["maximum_alternative"])
        for p in pairs
    )
    assert all(p["direction"] == "equal" for p in pairs if not p["changed"])
    assert len(pairs) == 2 * sum(not r["locked_before"] for r in runs)
