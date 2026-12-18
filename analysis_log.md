# Analysis & QA Verification Log — Dynamic EV Pricing & Overstay Optimization

## 1. Project Rebuild & Direction Pivot
- **Archived legacy project**: Moved prior hardware-siting ILP project to `_archive_old/` while preserving immutable raw telemetry `01_raw/paloalto_ev_sessions.csv` (259,415 rows, 85,061,386 bytes, MD5 `1af598605682...`).
- **New Direction**: Quasi-experimental Difference-in-Differences (DiD) causal identification of Palo Alto's August 1, 2017 tariff reform + Constrained Nonlinear Dynamic TOU & Overstay Penalty Optimization (`03_analysis/`).

## 2. Key Empirical & Numerical Audits
1. **Tariff Reverse-Engineering (`01_describe.py`)**:
   - OLS of excess fee (`Fee - 0.23 * kWh`) on idle hours recovers `$1.95/hr` slope and `31.4 min` grace period, confirming ChargePoint's `$2.00/hr` after 30-min grace on 7 sites, and `0.00%` overstay billing at Rinconada Library.
2. **Exact B0 Calibration Identity (`03_optimise_tariff.py`)**:
   - Removed artificial 600-min cap on inverted latent `idle_free` so Status Quo B0 reproduces 2019 baseline idle port-hours with **0.00% numerical discrepancy**.
3. **Econometric Integrity (`02_causal_did.py`, `04_robustness.py`)**:
   - Reported both local pre-trend Wald test (`2016Q4–2017Q1`, `p = 0.56`) and full-pre-period Aug 2016 placebo (`-7.45m`) transparently in prose and Figure 5.
   - Reported Within-User FE attenuation (`-6.16m` intensive margin vs. `-24.21m` total TWFE) as Counter-to-Expectation Finding #1 (75% squatter exit vs. 25% behavioral discipline).
4. **PDF Rubric Guard (`05_report/build_report.py`)**:
   - Programmatic `pypdf` check enforces body pages `<= 10` (excluding Appendices A–E) and dynamically reads every statistic from `04_output/metrics.json`.
