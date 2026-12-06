# Mathematical specification — HIL-Flex v0.1.0

## 1. Scope and units

One lumped heating zone; time step Δt = 0.5 h; 48 steps; event 10:00–13:00; recovery assessment 13:00–16:00; controller horizon up to 12 steps. Temperature in °C, R in K/kW, C in kWh/K, power in kW, energy in kWh. All parameters are illustrative, not identified from measurements. Initial air/mass temperatures 21.5/17.5 °C.

| Parameter | Controller | Plant |
|---|---:|---:|
| C_air | 2.4 | 2.0 |
| C_mass | 18 | 20 |
| R_out_mass | 2 | 4 |
| R_mass_air | 0.65 | 0.65 |
| R_out_air | infinity (no direct branch) | 6 |

Thermal model: C_a dT_a/dt = (T_m−T_a)/R_ma + (T_o−T_a)/R_oa + 0.7 Q_gain + COP P_hp. C_m dT_m/dt = (T_o−T_m)/R_om + (T_a−T_m)/R_ma + 0.3 Q_gain. COP = clip(2.55 + 0.045(T_o+5), 1.6, 3.8); 0 ≤ P_hp ≤ cap. These are assumed curves and limits, not manufacturer data. Matrices A_c, B_c in continuous time are converted to discrete matrices by an augmented matrix exponential under piecewise-constant inputs. No inverse of A is needed. The 3R2C plant shares the general RC family but differs in parameters and direct heat-loss pathway. The controller receives exact simulated indoor temperature at each step; latent mass is propagated with the controller model. Sensor noise and state-estimator calibration are outside scope.

Grid import = max(0, base + hp − PV); export = max(0, PV − base − hp). No battery, curtailment or export revenue. PV is an assumed daylight sinusoid (nominal peak 4 kW), not a pvlib/irradiance model. Base load and internal gains are synthetic schedules.

## 2. Baseline, event and authorisation

A no-event thermostat uses u = clip((0.38(T_ref−T_out) − Q_gain + 3(T_ref−T_air))/COP, 0, cap). Run independently on the same simulated plant, with identical realised exogenous inputs, capacity and user reference. This gives a known *simulation counterfactual*, not a measurement-and-verification baseline proven in a building. The controller's forecast baseline instead uses the lower-order model and its own simulated past baseline state. It has no access to the actual plant's counterfactual future.

The synthetic grid requests 2 kW of import reduction for three hours; the imposed initial local commitment is 1.5 kW (4.5 kWh). It is held fixed across methods, **not screened or certified before acceptance**. Sensitivity uses 0.5 and 1.0 kW. No-event reference 21.5 °C; preferred range [reference−1, reference+2]. Preference stress changes reference to 22.5 °C. Withdrawal removes permission for DR and applies normal thermostat control. Pre-event thermal conditions are part of the controller outcome. This version does not assign individual occupant identities or solve multi-zone preference conflicts.

## 3. Receding-horizon MPC

At each t, choose common electrical inputs u_0,...,u_(H−1) for the available forecast trajectories s. Each predicted indoor trajectory is affine: T_s = d_s + M_s u. Nominal uses one trajectory; scenario-aware uses nominal, colder/lower-PV and warmer/higher-PV variants (fixed deterministic perturbations). Current observed exogenous inputs are shared by all trajectories. Future weather/PV/gains/base forecasts originate from the synthetic nominal schedule, with specified perturbations; current capacity and preference are held constant in the forecast. Future realised shocks and permissions are not supplied to the optimisation. This is finite-scenario open-loop planning with feedback by re-solving, not chance-constrained, probability-calibrated or multi-stage stochastic MPC.

For each s,k define nonnegative epigraph g for grid import, l/r for preference violations, f for event delivery deficit, b for recovery demand above the forecast baseline. Enforce g ≥ base+u−PV, u within equipment limits, predicted 18 ≤ T ≤ 25 at step ends, T+l ≥ ref−1, T−r ≤ ref+2. Outside event use T+l ≥ ref−0.3. During event f ≥ g−baseline+target; during recovery b ≥ g−baseline. All slack variables nonnegative. Minimise summed scenario-average weighted terms (Δt times import weight 0.25 during event/0.15 otherwise; 40 for temperature slack; 5 for event deficit; 1.5 for rebound), plus 0.002 sum(u). These numerical weights are illustrative; not tariffs or welfare calibration. Import epigraph tight at optimum because import carries positive cost. Apply only first action, then update model and re-solve. On optimisation failure or user withdrawal, use thermostat fallback; the actual building safety performance is not guaranteed by this fallback.

## 4. Remaining-event feasibility and commitment ledger

For adaptive and logging-only methods, at each active event step solve an additional LP with shared u and one constant q in [0, last local proposal]. Impose hard *predicted preference* bounds over the remaining horizon, hard operating bounds and g ≥ base+u−PV, g+q ≤ forecast no-event import for each remaining event interval and each scenario. Maximise q. This is a restricted finite-scenario feasible reduction, not a calibrated confidence interval, optimal market bid or full power-energy envelope. The capacity LP uses the preference band rather than the tighter outside-event operating target. It does not explicitly constrain rebound. If infeasible, flag `capacity_not_certified` and propose zero; zero is not proof of feasibility. Withdrawal likewise proposes zero. Revisions are downward-only during the event (a design choice for this prototype); reopening commitments is not implemented. Immutable initial value and each step's proposal are separate; no external acknowledgement is simulated. The adaptive controller tracks the local proposal, while the logging-only variant tracks the unchanged original. The shared weights and scenario sets are identical otherwise. Revision does not itself impose a physical command. Actual comfort bounds can be violated despite predicted feasibility.

## 5. Comparators and outcomes

- `rule_dr`: thermostat reference lowered by 1°C during the event when authorised.
- `det_mpc`: one forecast, original target.
- `robust_fixed`: finite-scenario MPC, original target.
- `robust_ledger`: identical physical controller to robust_fixed, but calculate and record proposed revisions. Negative-control ablation.
- `adaptive`: same scenario MPC tracks updated local target. All methods use the normal thermostat if permission is withdrawn.

Signed delivered reduction F = P_import,baseline − P_import,actual. Energy = Δt Σ F. Original shortfall = Δt Σ max(0, F_orig−F), without crediting overdelivery at another step. Proposal shortfall is separately calculated. Original event success requires each step to miss its target by at most 0.05 kW; reported success counts are across deterministic cases, not statistical probabilities. Report preference violation degree-hours from end-step indoor temperatures, rebound peak max(0, import−baseline) in a 3-hour recovery window, total import and PV self-consumption. Safety violations count actual end-step temperatures outside 18–25°C; intra-step excursions are not monitored. No IAQ model is present.

## 6. Cases

Normal synthetic winter; −5°C unexpected weather deviation; PV drop to 18% of expected generation; 3.8 kW capacity derating; +1°C preference; withdrawal during last four event intervals; combined weather/PV/preference changes; −10°C cold stress plus derating. Exact timing in `data()`. Forecast deviations are deliberately not calibrated. At 4 kW nominal PV, net import stays positive, so common PV cancels in paired import reductions; a high-PV diagnostic at 7 kW illustrates nonlinearity when the baseline approaches zero. Same input series for all methods within a case. No independent observed weather or measured user interventions.

## 7. Methodological positioning

These sources motivate comparison, not claims of novelty or reproduction of their algorithms:

- Rousseau et al. (2026), *Uncertainty-Aware Flexibility of HVAC Systems in Buildings: From Quantification to Provision*, IEEE TSG 17, 269–282. https://doi.org/10.1109/TSG.2025.3611455 — chance constraints and affine recourse; our finite-scenario LP is simpler.
- Yan, Wang & Wang (2027; online 2026), *Availability-adjusted flexibility modeling and hierarchical dispatch of HVAC/TCL clusters under sustained demand response*, Energy and Buildings 374, 118464. https://doi.org/10.1016/j.enbuild.2026.118464 — rolling capacity, requested/accepted/delivered separation, override stress, distinct validation plant; our single-zone heating example does not reproduce aggregation or discomfort-memory model.
- Kaspar et al. (2024), *Effects of occupant thermostat preferences and override behavior on residential demand response in CityLearn*. https://doi.org/10.1016/j.enbuild.2024.114830 — simulated override behaviour; ours is scripted, not behavioural inference.
- Zhang et al. (2026), *IoT-enabled occupant-in-the-loop MPC for responsive built environment control and its implementation in a living lab*. https://doi.org/10.1016/j.jobe.2026.115648 — real occupant feedback and field implementation, neither achieved here.
- Nunna et al. (2025), *Optimal control of a bio-based phase change material thermal energy storage for demand response*. https://doi.org/10.1016/j.enconman.2024.119476 — ZEB heating/TES context, not a data source or calibration for this model.
- Pereira et al. (2025), *A semantics-driven framework to enable demand flexibility control applications in real buildings*. https://doi.org/10.1016/j.aei.2024.103049 and Pereira et al. (2026), *Bridging semantics, control specifications and assessment*. https://doi.org/10.1016/j.conengprac.2026.106899 — actual portability/semantics research; our JSONL is only a mock message record and does not establish semantic interoperability.

The applicant's submitted systematic review (113 independent studies) motivates the distinction between model-based results and operational evidence. The demonstrator is original example code, not a replication or validation of that review's proposed framework. No third-party PDF or prior private archive is bundled.
