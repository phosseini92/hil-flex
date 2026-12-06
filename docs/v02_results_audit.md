# Results audit — HIL-Flex v0.2.0

Executed 216 labelled runs (10,368 interval records), including deliberate repeated configurations. 47 pytest cases passed (6.82 s in the recorded environment); no solver fallback or end-step temperature outside the illustrative 18–25 °C bounds across the 216 runs. This is not physical safety certification. The v0.1 audit is retained as a historical document only.

## Screening versus forced commitment (eight cases per cell)

| Controller | Screen | Mean original kW | Signed delivered kWh | Original shortfall kWh | Preference °C·h | Rebound kW | Successful events |
|---|---|---:|---:|---:|---:|---:|---:|
| Fixed | No | 1.5000 | 3.1242 | 1.8271 | 0.5954 | 0.6168 | 0/8 |
| Fixed | Yes | 0.2627 | 1.7942 | 0.0621 | 0.2523 | 0.1415 | 6/8 |
| Adaptive | No | 1.5000 | 2.0539 | 2.4461 | 0.1365 | 0.3202 | 0/8 |
| Adaptive | Yes | 0.2627 | 1.7218 | 0.1205 | 0.1931 | 0.1266 | 6/8 |

Screening reduces the candidate commitment by 82.5%, accepting only 13.1% of the 2 kW request. The screen is the same for all cases because disturbances begin after screening. Improved original-target success is largely obtained by refusing service, not increasing delivered flexibility. Both methods still fail under withdrawal and cold/derating. Screened adaptive increases full-day preference violations relative to its unscreened counterpart; no universal improvement claim. Signed event energy and sum of positive deficits differ because overdelivery cannot offset an interval miss.

## Approximate matched service and Pareto

51/72 adaptive sweep records have a fixed comparator within 0.15 kWh at identical case and comfort weight (33 distinct matched fixed run IDs); 21 are unmatched. Among matched records adaptive yields lower preference degree-hours in 18, equal within 1e-8 in 33; lower rebound in 27, equal in 24. Mean differences −0.01185 °C·h and −0.05440 kW. Original deficit lower in 3, higher in 15, tied in 33; unequal commitments make these deficit comparisons descriptive. These are dependent repeated cases, not statistically independent samples or evidence of superiority. There are 117 nondominated records among 144, including ties: 60 fixed and 57 adaptive; exact distinct objective triples within cases total 28. Report as finite grid outcomes only. Adaptive results did not change materially across the tested three comfort weights, while fixed results changed slightly (mean energy 2.4252 vs 2.4203 kWh, weights 10 vs 40/120). This sweep is not broad enough to identify a calibrated trade-off curve; adaptive feasibility constraints/target revision may dominate weight effects.

## Baseline and communication

Among 16 screened runs, 12 satisfy the original event criterion under the exact synthetic baseline, 3 with −0.5 kW baseline bias, and 16 with +0.5 kW. Baseline uncertainty can materially alter apparent success. Biases are hypothetical. Mock accept/reject policies differ in accepted targets under withdrawal, combined and cold/derating conditions; for withdrawal the accepted target energy is 0.262710 kWh vs 0.788130 kWh. Physical control and original performance do not change between policies. This is an accounting demonstration, not market negotiation. No field validation, behavioural modelling, live BMS or probability-calibrated reliability.

## Release status

Research demonstrator for internal review. No third-party datasets or PDFs included. No independent simulator benchmark and no old external-tool archive test rerun. No public publication, software license or authorship decision was made. Preserve negative findings. A future study needs identified parameters, independent simulation and measured-data validation, calibrated uncertainty and permissions, and more systematic objective/commitment exploration.
