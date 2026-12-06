# HIL-Flex v0.4.0

**Human-in-the-Loop Predictive Control and Reliability-Constrained Energy Flexibility**

A Python-based computational research framework for investigating flexibility commitment feasibility, forecast uncertainty, occupant permissions and the relationship between modelled flexibility and verified delivery in a synthetic heating-dominated, PV-integrated building.

**Research software candidate | Version 0.4.0 | Synthetic data only.** The source, citation and licence are subject to final human review before public release. This software is not intended to control occupied buildings or energy markets.

## Research question

How much flexibility is lost through conservative commitment screening, and under what conditions can causal recourse recover some of that capacity without compromising user permission and thermal preferences? HIL-Flex distinguishes modelled capacity, authorised service and delivered service, rather than treating a reduced commitment as proof of better control.

## Computational methods

- Reduced-order 2R2C controller and structurally distinct 3R2C virtual plant; state-space dynamics, exact discretisation under piecewise-constant inputs and explicit grid import/export accounting.
- Earlier receding-horizon MPC, rule-based and deterministic comparators, finite-scenario uncertainty-aware optimisation, mock commitment accounting, finite-grid Pareto analysis and sensitivity to baseline bias.
- Version 0.4: finite scenario-tree linear optimisation for pre-commitment screening; one decision per observable information node; non-anticipativity; assumed permission-withdrawal branches and scenario-mass risk budgets; causal policy replay on both thermal models.
- Numerical verification against separately implemented scalar heat balances using DOP853 (v0.3); regression tests and reproducible archived experiments.

The version 0.4 scenario-tree experiment is **not closed-loop scenario-tree MPC**: it replays a precomputed policy without temperature-feedback reoptimisation. Earlier MPC implementations remain in `hilflex/core.py`.

## Key findings (synthetic experiments)

| Comparison | Result |
|---|---:|
| Shared scenario control | 0.262710 kW |
| Causal tree, distinguishable weather branches | 0.918979 kW |
| Perfect-information diagnostic bound | 0.918979 kW |
| Delivery on mismatched plant, three causal weather paths | 3/3 |
| Joint delivery and thermal-preference compliance, same paths | 0/3 |

The capacity comparison holds only for the specified artificial three-path weather family and its revelation structure; it is not evidence of a real building's capacity. With an assigned withdrawal mass of 20%, a 10% risk budget admits no positive sustained commitment, while a 20% budget admits 0.918979 kW by excluding withdrawal leaves from the delivery constraints, not from the predicted thermal bounds or permission constraints. Assigned scenario masses are not empirical probabilities. Refusal to commit is not counted as delivery success. The negative joint-compliance result motivates model calibration and feedback-based control; it is not evidence of controller superiority.

Version 0.4 contains 22 screening designs, 222 model/leaf replays and 2,664 interval records. Repeated paths are not independent statistical samples. See [the mathematical specification and audit](docs/v04_specification_and_audit.md) for definitions, assumptions and results. Earlier numerical and sensitivity studies are retained in `results/` and `results_v02/`.

## Quick start

The recorded reproducibility environment uses Python 3.13.5, NumPy 2.3.5, SciPy 1.17.0 and pandas 2.2.3 on Linux. Python 3.13 is recommended. The dependency versions are pinned in `requirements.txt`.

```bash
python3 -m venv .venv
source .venv/bin/activate  # macOS/Linux; Windows: .venv\\Scripts\\activate
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m pytest -q
python -m hilflex.recourse --out .replay
python scripts/check_replay.py .replay
python scripts/manifest.py check
```

The replay checker reports exact file hashes and independently compares numeric columns within a documented tolerance (absolute 1e-7, relative 1e-8), nonnumeric columns exactly and row order unchanged. Exact byte identity is expected in the recorded environment, but is not guaranteed across platforms or solver builds. A cross-platform numerical discrepancy should be investigated, not silently accepted. CI configuration is supplied; no remote workflow run is claimed.

## Repository map

| Path | Purpose |
|---|---|
| `hilflex/` | Thermal models, optimisation, scenario-tree replay and historical experiment entry points |
| `tests/` | 59 existing automated software tests |
| `results_v04/` | Original version 0.4 screening and replay outputs, environment and logs |
| `results/`, `results_v02/` | Historical numerical studies and archived results |
| `docs/` | Mathematical specifications, limitations and external benchmark protocol |
| `scripts/` | Release verification utilities |
| `.github/workflows/ci.yml` | Proposed continuous-integration workflow |
| `SHA256SUMS.txt` | Integrity manifest for the release candidate |

## Evidence boundaries

No measured building or occupant data, empirical risk calibration, real BMS or semantic integration, field control, external BOPTEST/EnergyPlus benchmark or peer review is included. The virtual plant is an alternative RC model, not an independent building simulator. Off-tree or ambiguous observations raise an exception in the scenario-tree replay. The six-hour v0.4 horizon does not assess post-event rebound; earlier versions include rebound experiments. No safety or actual reliability guarantee is made. See [external benchmarking protocol](docs/external_benchmark_protocol.md) for proposed future validation and [development provenance](docs/development_provenance.md) for contribution and review status.

## Literature context

The cited studies motivate this research; HIL-Flex does not reproduce their exact algorithms or claim priority over them. See [v0.1 specification](docs/v01_mathematical_specification.md) and [v0.4 audit](docs/v04_specification_and_audit.md).

- Rousseau et al. (2026), IEEE Transactions on Smart Grid. https://doi.org/10.1109/TSG.2025.3611455
- Yan et al. (2027; online 2026), Energy and Buildings. https://doi.org/10.1016/j.enbuild.2026.118464
- Zhang et al. (2026), Journal of Building Engineering. https://doi.org/10.1016/j.jobe.2026.115648
- de Andrade Pereira et al. (2025), Advanced Engineering Informatics. https://doi.org/10.1016/j.aei.2024.103049
- Nunna et al. (2025), Energy Conversion and Management. https://doi.org/10.1016/j.enconman.2024.119476

## Citation and licence

Proposed creator and citation metadata are supplied separately in the publication-review bundle, pending confirmation of contribution and rights. A public repository URL and DOI have not been assigned. No open-source licence is granted by this candidate; the proposed MIT terms require the rights holder's explicit approval. After approval, add the final `CITATION.cff`, `LICENSE` and `.zenodo.json` at repository root and update this section and the manifest before tagging the release.
