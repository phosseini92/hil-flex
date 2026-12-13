# Computational protocol and interpretation

## Scope

The analytical unit in the rollout is one six-hour room episode. Each deterministic case runs once per policy. Temperature bands, response rules, margins, the fallback and the one-counteroffer limit are modelling choices for exploration. The results have no sampling interpretation. No build here can be connected to a device.

## Mandate and events

The default mandate is inactive. A joint grant increments a revision. A reply binds the session, interval, revision, attempt, whole proposed option and approval requirement. State is immutable. A caller must serialise the episode, use the returned next_state and reserve a unique session. The software models a single decision process with no network, identities, persistent storage, timer or actuator. An earlier withdrawal is never cleared by a positive rights check. Only a fresh joint grant can reinstate delegation.

| Event | Consequence in the model |
| --- | --- |
| Inactive, absent evidence or no admissible action | Try the standing local agreement. |
| Routine delegation | Notify both. A completed no-objection window is represented by pass. Missing replies block the offer. |
| Conditional approval | Require two yes votes if the two top action IDs differ. Otherwise notify. |
| Always ask | Require two yes votes for every eligible first proposal. |
| First veto with valid replies and active rights | Discard the offer. Try the next ranked available option once. Both must explicitly approve it. |
| Silence, stale reply, invalid votes, a second veto or no alternative | Stop the proposal. Try the standing rule. |
| Withdrawal | Disable discretion. Check current rights again before selecting and before attempting a counteroffer. |
| No eligible fallback | Return operator and no action. The experiment raises an error if this happens. |

The standing rule selects the feasible room forecast nearest 23 °C, then lower energy. It is independent of the grant. A veto blocks a proposal under the mandate. It does not create an absolute exclusion zone for a physical power level under the standing agreement. A field protocol must address this distinction explicitly. A real withdrawal channel would need independent delivery even during failures, atomic execution checks and durable state.

## Exposure and proposal ranking

| Occupant | Preferred °C | Acceptable °C |
| --- | --- | --- |
| A | 21–22 | 20–24 |
| B | 24–25 | 22–26 |

For a preferred interval [l,h], endpoint exposure e(T) = 0.5 × max(0, l−T, T−h) in °C·h. Both occupants are continuously present with equal weights. This approximation ignores within-step peaks, individual thermal sensitivity and attendance. Acceptable limits are distinct from preferences.

F accumulates prior predictions for executed levels. R accumulates desk readings for the same levels. The simulated physical ledger is reserved for evaluation. All ledgers start at zero and include fallback steps. From 25 powers between 0 and 6 kW in increments of 0.25, retain forecasts within each acceptable interval shrunk inward by margin m. For each history H rank by the largest individual H_i + e_i(next prediction), then by electrical input in kWh, then by ID. Round the first two scores to ten decimal places for comparisons. Both desks share the same predicted room air. Different top IDs trigger disagreement even if scores nearly tie. All three policies start from the R winner.

A procedural indicator records authorisation. Distributional diagnostics report the maximum cumulative individual burden and the absolute difference between the two. Neither is a survey measure. An action can satisfy its mandate and still breach a person's simulated limit.

## Design grid

| Factor | Values |
| --- | --- |
| Thermal equations | Matched 2R2C or mismatched 3R2C plant, both with a 2R2C predictor |
| Weather | Normal or 5 °C colder from 10:00 in the observation window |
| Desk gradient g | −0.35, 0, +0.35 °C applied as +g and −g |
| Additive desk sensor errors | Zero or all four sign pairs with magnitude 0.25 °C |
| Inward margin | 0 or 0.4 °C |
| Response profile | Cooperative, reserved, timeout, revoke |
| Prediction correction | None or previous room residual |

This gives 960 cases × 3 policies × 12 half-hours. The window runs from 08:00 to 14:00. Case IDs contain plant, weather, gradient, both sensor offsets, margin, profile and correction. The weather_error name is inherited. Current outdoor conditions and gains are observed at decision time. There is no future weather look-ahead.

The initial air and mass temperatures are 23 and 19 °C. A synthetic 2 kW prior step uses the opening weather to initialise a residual. This step is excluded from energy and burden totals. The prediction model receives exact room air at every step and propagates the mass estimate. The corrected arm adds the preceding realised room-air temperature minus its raw prediction to every candidate's next forecast. The heat-pump COP and exact linear discretisation are defined in hilflex/core.py. Desk offsets are applied to realised air, followed by fixed sensor errors. Desk readings are not a second state estimator.

The cooperative script always approves or acknowledges. Reserved occupants veto if asked and their forecast incremental deviation exceeds 0.515 °C·h for the primary or 0.620 for the alternative. A times out on requested intervals 3, 6, 9 and 12 in the timeout profile. B withdraws before interval 6 of the revoke profile, even during monitoring lock. Late withdrawal during a transaction is covered by tests. No renewal occurs in the grid. All other responses follow the cooperative rule.

A recorded temperature outside either original acceptable interval locks discretionary selection from the next step through the end of the episode. A true excursion is counted once per interval even if both people are affected. An unflagged excursion requires no sensor flag for either desk. A room-level flag can hide a wrong attribution. Monitoring cannot prevent an excursion already experienced.

## Interpreting each output

- trace.csv contains pre-action F and R, decisions, log, eligibility, rights, executed power ID, predicted room temperature, actual desk temperatures, readings and cumulative realised burdens. Empty choices mark suspended selection. A request is one joint approval round. Notifications are excluded. Alternative requests count separately.
- runs.csv contains episode sums and final individual burdens. The maximum and gap in the brief are means of episode-level values. Different policies can change later states. Conditional requested 6,542 rounds versus 11,457 for universal approval. The relative reduction is 4,915 / 11,457. This count does not measure attention time.
- matched.csv replays prompt triggers on 2,512 eligible cooperative routine observations. The flag is a strict threshold on the larger predicted incremental deviation of the R proposal. There are 1,220 uncorrected and 1,292 corrected observations. The five thresholds probe sensitivity. No response or physical state is changed. These counts omit alternative rounds.
- paired.csv evaluates R against F and against a rule with zero previous burden. Each comparison takes one simulated plant step from the identical preceding state. The delta is R minus the comparator. Absolute differences up to 1e−9 °C·h count as equal. Subsequent actions remain those of the cooperative routine path. These paths vary across sensor conditions.
- fixed_bias.csv holds even the reference path and monitoring schedule fixed. For each of 492 eligible states from the zero-error subset, accumulate five hypothetical histories using only past desk temperatures. Change the reading history while holding the F comparator fixed. This isolates the ranking channel. An alternative history might itself have caused an alarm in a live run. The exercise intentionally excludes that feedback.
- a3_bridge.csv covers only the five nominal rows from the older action menu with zero margin and slack along a forecast path. That experiment excludes the first interval from eligibility. The new matched analyses include it. The counts have different denominators.
- checks.json records the output checker. tests.log records the software suite. One test enumerates 7,500 combinations of policy, history, first replies, second replies and final rights. Some branches ignore second replies. This is bounded exploration.

## Next falsification test

Before collecting further outcomes, specify a separate training grid and held-out rooms. Compare disagreement alone against uncertainty in the identity of the more burdened occupant at an equal request budget. Retain unconditional withdrawal, explicit approvals where required and separate checks for excess excursions. Treat calibration drift, missing observations, disputed evidence, attendance changes and independent fallback assessment as open work. After ethics review and consent, elicit private objections in matched scenarios and measure each person's perceived procedural fairness. Use the lower rating within each pair as a candidate primary endpoint and account for repeated measures by pair.
