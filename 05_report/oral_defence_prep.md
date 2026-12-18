# Oral Defence Preparation & Top-10 Numbers Lineage

## 1. Core 30-Second Pitch
Palo Alto's 2019 flat EV tariff (`$0.23/kWh`, `$2/hr` 24/7 overstay on 7 sites, Rinconada exempt) runs a `-$3,130/yr` deficit (`OCR = 0.97`) while wasting `9,653` peak idle port-hours and punishing overnight residential chargers. Using Palo Alto's Aug 1, 2017 natural experiment (`N = 184,301` L2 sessions), TWFE DiD proves that overstay fees cut idle time by `-24.21 min/session` while energy fees alone do not (`+1.27 min` at Rinconada). Our constrained nonlinear optimizer proves **Tinbergen's Rule**: you need BOTH Time-of-Use energy pricing (`$0.30/$0.21/kWh`) AND peak-only overstay pricing (`$3.75/hr`, `15m` grace, `$0` overnight, all 8 sites) to swing to `+$12,725/yr` surplus (`OCR = 1.12`) and cut peak idle port-hours by `58.1%`.

## 2. Top-10 Numbers Lineage Cheat Sheet
1. **259,415** raw rows → **184,301** DiD panel (2016–2019 L2) → **47,380** 2019 cohort (`02_clean/02_clean.py`).
2. **$1.95/hr** empirical OLS overstay slope & **31.4 min** implied grace period (`03_analysis/01_describe.py`).
3. **-24.21 min/session** TWFE DiD causal effect (SE `1.66m`, Boot 95% CI `[-27.36, -20.92]`, Pre-trend Wald `p = 0.56`) (`03_analysis/02_causal_did.py`).
4. **-6.16 min** Within-User FE intensive-margin effect vs. **-18.05 min** extensive-margin squatter-exit effect (`03_analysis/02_causal_did.py`).
5. **beta_idle = 0.6472** calibrated exponential decay per `$/hr` (`03_analysis/02_causal_did.py`).
6. **-$3,130/yr** (`OCR = 0.97`) Status Quo B0 operating deficit (`03_analysis/03_optimise_tariff.py`).
7. **-$7,196/yr** (`OCR = 0.94`) Overstay-Only B3 deficit — the **Pigouvian Laffer Paradox** (`03_analysis/03_optimise_tariff.py`).
8. **+$12,725/yr** (`+$15,855/yr` turnaround, `OCR = 1.12`) Joint Dynamic OPT surplus (`03_analysis/03_optimise_tariff.py`).
9. **-58.1%** peak idle port-hour reduction & **20.3 min** Rinconada idle time under OPT (`03_analysis/03_optimise_tariff.py`).
10. **+$17,222/yr** fiscal cushion of OPT over B0 under **S4 (+35% wholesale electricity cost shock)** (`03_analysis/04_robustness.py`).

## 3. Anticipated Q&A
- **Q: Why did raising the overstay fee from $2.00 to $3.75/hr reduce overstay revenue?**
  *A: That's the Pigouvian Laffer curve. At `$3.75/hr` after `15m`, behavioral contraction (`exp(-0.6472 * 3.75)`) is so strong that billable idle hours fall faster than the hourly rate rises — cutting penalty revenue from `$9,741` to `$4,793`. That's why overstay fees are a congestion tool, not a revenue tool, and must be paired with TOU energy pricing.*
- **Q: Why did the Aug 2016 placebo show -7.45m when the pre-trend Wald test passed at p = 0.56?**
  *A: In early 2016 (2016Q1–Q3), Rinconada Library was ramping up with lower idle time (`25–32m`) before converging to the 7 treated sites in 2016Q4–2017Q2 (`Diff = +1.1m, -0.5m, +1.9m`, Wald `p = 0.56`). Reporting both tests transparently shows the true Aug 2017 structural break (`-24.21m`) is over 3x larger and instantaneous.*
