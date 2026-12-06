# HIL-Flex v0.3.0 — Independent Numerical Verification & Scientific Validation Audit

A synthetic computational research demonstrator. Development provenance is recorded in `development_provenance.md`. Extends v0.2.0 while retaining the historical results separately. Independent here means a separate numerical integration implementation and independent metric recomputation, NOT independent researcher or external building emulator validation.

## Run
Python 3.11+; dependencies pinned in requirements.txt. From this directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m pytest -q
for i in 0 1 2 3; do python -m hilflex.validation "w$i"; done
for i in 0 1 2 3 4 5 6 7; do python -m hilflex.validation "h$i"; done
python -m hilflex.validation merge
python -m hilflex.reproduce
```

The merge produces 96 new runs (64 joint-weight sensitivity and 32 paired holdout runs) / 4,608 intervals, independent numerical verification (224 comparisons), screening audit and development quantiles. `results/` contains executed outputs; `results_v02/` contains historical outputs. The supplied scripts work offline. To compare an additional fresh v0.3 rerun, run all partitions and merge with `--out /path/to/rerun`, then `python -m hilflex.reproduce --rerun-v03 /path/to/rerun`. To reproduce historical v0.2, extract the original archive into a separate directory, run its instructions and supply that results directory via `--rerun-v02`. The `reproduce` command overwrites its audit JSON with the current checks; retain prior outputs separately if needed.

## Scientific evidence boundaries
- Numerical verification: DOP853 scalar heat balances versus production matrix-exponential solution, identical physics; not external validation.
- Capacity conservatism: per-scenario and relaxed hard-preference diagnostics; perfect-information relaxation is not deployable.
- Holdout: artificial, development-fitted marginal quantiles from eight seeds; no real-world uncertainty calibration or statistical reliability guarantee.
- No BOPTEST/EnergyPlus execution (environment access blocker), ZEB data or real BMS, user experiment, actual contracts, or empirical comfort evaluation. See `docs/external_benchmark_protocol.md` and `results/external_access.log`.
- Not a finished field-ready release; user review, attribution and license decisions remain necessary before public publication.

See `docs/mathematical_specification.md`, `docs/results_audit.md`, and the earlier specification/audit files for exact definitions, assumptions and literature context. No public repository has been created or updated.
