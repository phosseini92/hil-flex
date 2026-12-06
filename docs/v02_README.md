# HIL-Flex v0.2.0
## Commitment Feasibility, Reliability and Human-Autonomy Trade-offs

A Python research demonstrator for heating-dominated PV-integrated buildings. Extends v0.1 with pre-event feasibility screening, approximate matched-service comparisons, finite-grid Pareto analysis, comfort penalty sensitivity, postprocessing baseline bias, and a mock acceptance ledger. All data are synthetic; no measured-building calibration, live BMS, semantic interoperability, market transaction or field-tested controller. Research development assisted by AI; review before attribution or distribution.

### Reproduce

Python 3.11+ (tested 3.13.5), pinned dependencies in requirements.txt. From extracted project directory:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for i in 0 1 2 3 4 5 6 7; do python -m hilflex.study "$i"; done
python -m hilflex.merge
python -m pytest -q
```

Partitioned execution allows incremental completion; merge produces combined tables and verifies run counts/IDs. `python -m hilflex.study` is a one-shot equivalent (run identifiers differ). `python -m hilflex.experiment` is the retained v0.1 regression runner, not needed for v0.2 reproduction. No internet needed after dependencies are installed.

### Results

216 runs, 10,368 time intervals, 47 tests passed. At a 1.5 kW candidate, screening accepted 0.2627 kW (same pre-shock information in all cases); original-target success rose from 0/8 to 6/8 for each primary controller, with reduced delivered energy. The adaptive controller did not improve original shortfall relative to fixed MPC at equal screened commitment. Approximate matched-service analysis found 51/72 matches (not independent), with smaller rebound in 27 and smaller preference violations in 18. Baseline bias materially altered success counts. See `docs/results_audit.md` for full interpretation and limitations.

### Files
- `hilflex/core.py`: physical models, synthetic scenarios, LP MPC, screening, local/accepted commitment tracking.
- `hilflex/study.py`, `hilflex/merge.py`: study runner and output assembly.
- `tests/`: 38 retained tests and 9 new cases.
- `docs/mathematical_specification.md`: v0.2 protocol and assumptions; v0.1 specification and audit retained as historical reference.
- `results/study_summary.csv`, `study_timeseries.csv`: aggregate and interval records.
- `results/pareto.csv`, `matched_service.csv`, `baseline_uncertainty.csv`, `mock_messages.jsonl`: diagnostic tables.
- `results/part_*`: actual partition outputs, retained to reproduce merge.
- `results/*log.txt`, `environment.json`: execution evidence and environment.

The request is 2 kW; candidate commitments and the screened original are separate. The finite-scenario LP does not guarantee uncertain future human consent. Original, proposed and mock-accepted commitments remain distinct. No public license is assigned; review rights and authorship before public release.
