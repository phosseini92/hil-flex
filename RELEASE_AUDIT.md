# Local release-readiness audit — 13 December 2026

Decision: **local candidate qualified; public publication pending author approval and remote checks.**

| Check | Observed result |
| --- | --- |
| A.7 source archive integrity | 93/93 SHA-256 entries verified |
| Baseline automated tests | 223/223 passed, Python 3.13.5 Linux |
| Frozen public code, regression tests, baseline fixtures and A.7 data | compared byte-for-byte against source archive; unchanged |
| Full rerun, separate working directory | 11,520 episodes; 108,106 trace rows |
| Experiment and audit output comparison | 9/9 byte-identical: calibration.json, trace.csv, summary.csv, fixed.csv, coarse.csv, audit.json, matched_budget.csv, resolution.csv, plant_metrics.csv |
| Separate physical trace audit | 0 recorded discrepancies outside 1e-8 tolerance; max 2.504663143554353e-13 |
| New sample runner | 7 cases, 210 episodes, 2,071 trace rows; calibration and three CSVs matched |
| Offline demo content | 4 cases × 6 profiles × 5 policies; 120 episode selections, 1,178 archived trace rows |
| Chromium content smoke | all 120 combinations first/final slot; next button; withdrawal stop and no action; no JavaScript errors; desktop/mobile screenshots captured |
| Citation metadata | CFF YAML and Zenodo JSON parsed, names/version/license consistent; no DOI invented |
| CI | proposed workflow only; remote Linux/macOS/Windows not yet executed |

Full rerun and physical audit were executed directly in a separate directory, using the unchanged experiment and audit scripts. The new convenience wrapper's sample mode was tested; its full mode orchestrates those same commands and comparisons but has not been separately rerun. Chromium policy blocked direct file:// navigation in this environment; the same self-contained HTML was loaded via set_content for interactive checks. Browser-hosted GitHub Pages and Safari are not tested. CFF and Zenodo metadata were checked locally for parsing and consistency, not submitted to a remote schema validator or deposit service. Dependencies are directly pinned, not a fully locked supply chain. No external vulnerability audit, user study, field validation, peer review or exhaustive rights audit was performed.

Source: original `HIL_Flex_v0.5.2_TU_Delft_A7.zip`; private application documents, prior large result files, internal PDFs and previous demo excluded. Source code and public-intended archived A.7 data retained. The demo intentionally selects four cases with contrasting outcomes and does not compute new decisions. Attribution and MIT license inherited from A.7; author must verify rights and AI-assisted contributions before publication. No public repository, tag, release, Pages site or DOI created in this step.

## A.9 local re-audit / 13 December 2026

Original A.8 candidate: 61/61 manifest entries, 223/223 regression tests, 7 sample cases / 210 episodes / 2,071 rows, four sample files matched. The existing public repository `phosseini92/hil-flex` has a verified v0.4.0 release and MIT license. v0.5.2 candidate changes only release documentation, metadata and static Pages setup. The Pages entry is an exact copy of the offline demo. GitHub connector cannot upload the local archive as a batch or create releases or configure Pages; Git CLI network DNS unavailable in this environment. No Zenodo connector found. No remote changes were made; cross-platform CI, rights sign-off, hosted Pages and DOI remain pending.
