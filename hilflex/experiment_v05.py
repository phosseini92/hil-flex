"""Run the frozen deterministic design. Outputs are local to the chosen folder."""

import argparse
from pathlib import Path
import csv, json
from .office import cases, run, summarize, MODES, exposure
from .bridge import replay
from .paired import compare


def write(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def matched(traces):
    # Compare prompt rules at identical pre-response states. Decisions are nested
    # within scenarios. No values from the future simulated plant enter requests.
    for correction in (0, 1):
        stream = [
            r
            for r in traces
            if r["correction"] == correction
            and r["profile"] == "cooperative"
            and r["mode"] == "routine"
            and not r["locked_before"]
        ]
        for threshold in (0.5, 0.515, 0.55, 0.60, 0.65):
            for policy in MODES:
                cells = dict(
                    asked_flag=0, asked_clear=0, unasked_flag=0, unasked_clear=0
                )
                for r in stream:
                    q = policy == "always" or (
                        policy == "conditional" and r["disagree"]
                    )
                    flag = max(exposure((r["primary_temp"],) * 2)) > threshold
                    cells[
                        ("asked" if q else "unasked") + ("_flag" if flag else "_clear")
                    ] += 1
                yield dict(
                    correction=correction,
                    threshold=threshold,
                    policy=policy,
                    n=len(stream),
                    **cells,
                )


def build(dest):
    dest.mkdir(exist_ok=True, parents=True)
    summaries = []
    traces = []
    for c in cases():
        for mode in MODES:
            rows = run(c, mode)
            traces.extend(rows)
            summaries.append(summarize(rows))
    write(dest / "runs.csv", summaries)
    write(dest / "trace.csv", traces)
    write(dest / "matched.csv", list(matched(traces)))
    write(dest / "fixed_bias.csv", list(compare(traces, fixed=True)))
    write(dest / "paired.csv", list(compare(traces)))
    write(dest / "a3_bridge.csv", list(replay()))
    from .verify_v05 import check

    checked = check(dest)
    print(json.dumps(checked, indent=2))
    (dest / "checks.json").write_text(json.dumps(checked, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("replay_v05"))
    build(parser.parse_args().out)
