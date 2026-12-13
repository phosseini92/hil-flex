"""Reconstruct the A.3 zero-slack comparison with the v0.5 ranking engine."""

from itertools import product
from .authority import Mandate, Option, YES, ZERO, add, exposure, rank


def replay():
    m = Mandate("A3", YES)
    for sensor in [ZERO, (0.25, -0.25), (-0.25, 0.25), (0.25, 0.25), (-0.25, -0.25)]:
        counts = dict(eligible=0, changed=0, lower=0, same=0, higher=0)
        for b in product((-0.5, -0.25, 0.0, 0.25, 0.5), repeat=2):
            f = r = truth = ZERO
            for t in range(12):
                menu = [
                    Option(str(x), (x, x), 0.35 + 0.09 * (x - 22))
                    for x in (22.0, 22.5, 23.0, 23.5, 24.0)
                ]
                if t % 3 != 2:
                    menu.append(Option("local", (22.5, 23.5), 0.54))
                u, v = (rank(m, menu, h)[0] for h in (f, r))
                counts["eligible"] += int(t > 0)

                def burden(a):
                    return add(truth, exposure(add(a.desk, b)))

                if u != v:
                    counts["changed"] += 1
                    delta = max(burden(v)) - max(burden(u))
                    counts[
                        "lower" if delta < 0 else "higher" if delta > 0 else "same"
                    ] += 1
                f = add(f, exposure(u.desk))
                r = add(r, exposure(add(add(u.desk, b), sensor)))
                truth = burden(u)
        yield dict(sensor_A=sensor[0], sensor_B=sensor[1], **counts)
