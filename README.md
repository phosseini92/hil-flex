# HIL-Flex

**Human-in-the-loop building decision authority under uncertain thermal evidence**

Research preview · v0.5.2 · Parisa Hosseini · MIT

HIL-Flex is a synthetic shared-office testbed for studying when an intelligent building should act under delegated authority, seek renewed bilateral approval, use a separately authorised fallback, or stop and request an operator. It is not a building-control product and has no physical-device interface.

![Research workflow](docs/workflow.svg)

## Start here

- [Interactive trace explorer](demo/index.html): open locally in a browser (no server, network or installation needed). The static Pages entry point is `docs/index.html`; enable publishing from `main` / `docs` after merging. It replays selected recorded A.7 scenarios, not a live controller.
- [Reproducibility instructions](docs/REPRODUCIBILITY.md) · [Scientific protocol](docs/METHODS.md) · [Limitations](LIMITATIONS.md) · [Release notes](CHANGELOG.md)
- [Archived results](results_v052/summary.csv) · [Numerical audit](results_v052/audit.json) · [Data dictionary](docs/DATA.md)

## Research question

When should uncertain thermal evidence reopen a specific delegated building decision for both occupants, and how does preserving individual authority affect operational performance and the distribution of exposure?

The prototype separates a bilateral mandate, explicit approval, individual incremental exposure bounds and a separate standing fallback agreement. A simulated withdrawal disables discretion; lack of fallback consent triggers an operator stop. A.7 uses an in-memory scripted mandate; the separate SQLite revocation prototype is retained for regression research, not integrated into every simulation.

## Selected findings (synthetic, descriptive)

| Observation | Result |
| --- | ---: |
| Automated baseline tests | 223 |
| Holdout episodes / trace rows (including stops) | 11,520 / 108,106 |
| Fixed-path menu coverage | 4,608 / 4,608 |
| Guarded nonreference delegations | 346 |
| Guarded delegated incremental exposure above 0.05 °C·h | 0 / 346 |
| Guarded endpoint excursions (all fallback) | 3,264 / 20,487 executed slots |
| Guarded vs unguarded operator stops | 763 vs 697 |
| Matched complete guarded vs unguarded episodes | 1,541 |
| Mean change in worst-person cumulative exposure | +0.112 °C·h |
| Matched-budget missed events (uncertainty vs uniform expectation) | 48 vs 44 of 88 |

Wide uncertainty intervals limit delegation; the trigger did not outperform uniform selection and cumulative fairness did not improve. Permission does not guarantee thermal protection. No human trials, field deployment, external peer review or statistical generalisation are claimed.

## Quick start

Tested reference environment: Python 3.13.5, Linux x86_64. Other platforms require verification.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python -m pytest -q
python scripts/verify_release.py --sample
```

For full reproduction run `python scripts/verify_release.py --full` (generates a separate output directory, never overwrites the archive). For the standalone numerical audit of existing traces use the instructions in the reproduction guide.

## Repository map

| Path | Purpose |
| --- | --- |
| `hilflex/calibrated.py` | Frozen v0.5.2 calibration, controller, synthetic experiments |
| `hilflex/online.py`, `authority.py`, `revocation.py` | Inherited mechanisms and separate authority prototypes |
| `tests/`, `baseline/` | Regression, property and solver tests; minimal prior fixtures |
| `results_v052/` | Archived synthetic outputs |
| `scripts/` | Independent numerical replay, reproduction and demo generation |
| `demo/` | Offline trace explorer |
| `.github/workflows/` | Proposed CI checks (remote execution pending) |

## Citation and status

See [CITATION.cff](CITATION.cff). The publication title is HIL-Flex: Human-in-the-loop building decision authority under uncertain thermal evidence. This package is the v0.5.2 release candidate for the existing [HIL-Flex repository](https://github.com/phosseini92/hil-flex). The [v0.4.0 release](https://github.com/phosseini92/hil-flex/releases/tag/v0.4.0) is the earlier energy-flexibility study; the new preview investigates shared decision authority. No v0.5.2 release or DOI has been verified. No institutional affiliation or endorsement is implied. Please cite the version-specific DOI once it is registered, rather than inventing a DOI.
