# Scientific protocol — v0.5.2

The unit is a six-hour synthetic episode (12 half-hour intervals). Five policies (uniform, unguarded, guarded, always ask, reference) run on 384 constructed holdout cases and six scripted profiles. Case factors: four plant parameters sets, two weather profiles, three desk gradients, two initial shifts, eight sensor fault types. See `cases()` and `run()` for the exact design. The physical model is a two-state linear thermal balance discretised by a matrix exponential. Desk temperatures add opposite spatial gradients to room air; evaluator truth is used only after action selection.

## Prediction and calibration

Fit an affine endpoint prediction over heating power 0–6 kW, centered at 3 kW. Features include current room air, latent mass estimate, outdoor temperature, previous power, discrepancy and prior desk readings. Least-squares correction estimates two desk-specific midpoint and slope coefficients. Calibration uses group maxima of standardised residuals across both desks, both coefficients and 12 slots; rank ceil((384+1)*0.95)=366. Fit plants: extra1/2/3, fit4/5 (480 episodes); calibration plants cal1–4 (384); holdout test2–5 (384). Fixed randomized excitation is used for fit/calibration. Pilot test1 is excluded. No statistical exchangeability claim.

For power p, f=p/6−0.5, temperature center = midpoint + f*slope; radius = midpoint radius + |f|*slope radius. Robust candidates have their complete predicted endpoint ranges inside each desk's acceptable band. A prefers 21–22 °C (acceptable 20–24), B prefers 24–25 °C (acceptable 22–26). Endpoint exposure e(T)=0.5 max(l−T,T−h,0), °C·h. Rank candidates by maximum individual cumulative measured exposure plus predicted increment. The guarded menu additionally bounds each local increase in exposure relative to the nominal reference using a common-error piecewise maximum and a differential Lipschitz bound. Threshold 0.05 °C·h. This is a local comparator, not a welfare proof.

## Authority and causal timing

Only past readings and currently observed conditions inform the decision. Explicit approval requires two scripted affirmative votes. Delegation requires active bilateral authority and no monitoring lock; no guarded option triggers fallback. At slot 6 the revoke profile disables discretion; fallback-withdraw also removes a separate fallback right. No fallback agreement means stop, with no future rollout. A sensor excursion causes persistent lock beginning in the next interval. For non-always policies, at most one query per two-slot block, with a second-slot default if unused and eligible. The fixed-path analysis compares only blocks with both slots eligible, against exact uniform expectation, not random realisation. Future outcome regret is evaluator-only. This is a causal online information restriction, not causal inference about people.

## Verification

The independent numerical replay solves the same two thermal balances through eigendecomposition and compares physical endpoints, cumulative exposure, reference contrasts and selected recorded authority invariants to tolerance 1e-8. Twelve solver tests also use solve_ivp. Earlier version tests and fixtures are retained. The archived results are descriptive; no p-values or independence assumptions.

See `historical_v050_protocol.md` only for legacy v0.5.0 mechanics, not v0.5.2 behavior. See `prior_art_notes.md` for a focused historical novelty review, not a systematic review. See `../LIMITATIONS.md` for the scientific ceiling.
