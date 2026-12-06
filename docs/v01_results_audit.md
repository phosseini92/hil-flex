# Executed results and scientific audit

Local run: 40 central runs (8 scenarios × 5 strategies), 32 additional commitment-sensitivity runs, 8 PV diagnostic runs. 38 pytest checks passed; see `test_log.txt`. Main output has 1,920 step records. The additional sensitivity table includes 16 central runs already in the main results. These are deterministic paired scenario results, not statistically representative outcomes.

## Central commitment (1.5 kW for 3 hours)

Mean over eight equally weighted cases (kWh, °C·h, kW, fraction of cases):

```text
               delivered_kwh  original_shortfall_kwh  event_comfort_degree_hours  rebound_peak_kw  original_success
method                                                                                                             
adaptive               2.021                   2.479                       0.030            0.336               0.0
det_mpc                2.973                   1.965                       0.501            0.665               0.0
robust_fixed           3.089                   1.860                       0.457            0.626               0.0
robust_ledger          3.089                   1.860                       0.457            0.626               0.0
rule_dr                1.440                   3.060                       0.174            0.644               0.0
```

The adaptive method has lower mean event temperature-preference violation and rebound than the fixed scenario MPC but a larger original-target shortfall and lower delivery. All methods fail the stringent per-step original success criterion in every central case. The ledger-only variant has identical physical trajectories to robust_fixed, confirming that recording revisions alone does not improve the plant. No actual end-step temperature outside 18–25°C was observed in the central simulation. No solver-triggered fallback was observed; permission-triggered fallback was exercised. Comfort deviations still occurred, and these checks do not imply safety under other conditions.

## Commitment sensitivity

```text
                            delivered_kwh  original_shortfall_kwh  event_comfort_degree_hours  rebound_peak_kw  original_success
commitment_kw method                                                                                                            
0.5           adaptive              1.931                   0.275                       0.039            0.357              0.75
              robust_fixed          2.316                   0.190                       0.192            0.603              0.75
1.0           adaptive              1.944                   1.057                       0.037            0.354              0.00
              robust_fixed          2.784                   0.816                       0.400            0.634              0.00
1.5           adaptive              2.021                   2.479                       0.030            0.336              0.00
              robust_fixed          3.089                   1.860                       0.457            0.626              0.00
```

At 0.5 kW both scenario-aware methods meet the original success criterion in six of eight scenarios. The fraction is a descriptive case count, not a reliability probability. At 1.0 and 1.5 kW neither meets the criterion in these cases. No general optimum commitment has been established.

## PV diagnostic

```text
 pv_peak_kw    case       method  delivered_kwh  original_shortfall_kwh  max_export_kw
        4.0  normal robust_fixed          3.478                   1.460            0.0
        4.0  normal     adaptive          2.506                   1.994            0.0
        4.0 pv_drop robust_fixed          3.478                   1.460            0.0
        4.0 pv_drop     adaptive          2.506                   1.994            0.0
        7.0  normal robust_fixed          0.906                   3.594            0.0
        7.0  normal     adaptive          0.906                   3.594            0.0
        7.0 pv_drop robust_fixed          3.265                   1.446            0.0
        7.0 pv_drop     adaptive          2.862                   2.349            0.0
```

At 4 kW, PV drops do not change paired delivery in the standalone PV-drop case; common generation cancels as long as both import values are positive and the optimal actions do not change. At 7 kW, results change as the model's grid-import objective and constraints interact with generation. This does not establish PV benefits.

## What is and is not supported

- Numerical feasibility of a small scenario MPC and local downward revision mechanism is demonstrated for these synthetic conditions.
- The comparison does NOT support a claim that adaptive revision improves original-target delivery. The policy sacrifices some delivery for preference/rebound improvements at central weights. It is not optimally tuned and targets are imposed rather than accepted from a pre-event feasibility check.
- The no-event counterfactual is known only because this is simulation. A prospective M&V baseline and its uncertainty require research with actual data.
- Real override behaviour, multi-zone coordination, grid acknowledgement, consent management, BMS transport, semantic mappings, model calibration, and field experiments are not implemented.
- Identical physical outcomes from logging-only ablation should not be mistaken for an improvement in actual decision quality. A future study can test whether reporting changes decisions when a grid/operator counterpart responds.
- Next technical priority: compare strategies at equivalent offered/delivered service levels, add a pre-event offer-screening policy, examine objective-weight sensitivity, and test against an independently benchmarked building model or permitted measurements. Do not overstate this prototype as an empirical validation or new algorithm.
