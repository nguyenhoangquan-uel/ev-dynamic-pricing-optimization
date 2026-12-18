# Dynamic EV Charging Pricing & Overstay Penalty Optimization

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Econometrics](https://img.shields.io/badge/Causal%20Inference-TWFE%20DiD%20%26%20Event%20Study-1F4E79)](#3-methodology--analytical-pipeline)
[![Optimization](https://img.shields.io/badge/Optimization-Constrained%20SLSQP%20%2B%20Erlang--B-1E8449)](#4-key-findings--business-impact)
[![Reproducible](https://img.shields.io/badge/Pipeline-1--Command%20Reproducible-E67E22)](#6-how-to-reproduce)

> **Quasi-Experimental Causal Inference (2016–2019) & Constrained Nonlinear Tariff Design for the City of Palo Alto Utilities (53 Level 2 Public EV Ports, 259,415 Sessions)**

---

## 1. Executive Summary & Business Impact

Public Level 2 EV charging networks face a dual bottleneck: **operating deficits under flat energy rates** and **daytime congestion from post-charge idle squatting**. Auditing **259,415 real-world charging sessions** from the City of Palo Alto Open Data Portal, I uncovered a clean **August 1, 2017 natural experiment**—where all 8 municipal sites introduced `$0.23/kWh` energy fees, but **7 sites added a `$2.00/hr` overstay penalty while Rinconada Library was exempted (`0.00%` overstay billing)**.

By combining **Two-Way Fixed Effects Difference-in-Differences (TWFE DiD)**, **Within-User Fixed Effects decomposition**, **exact 53-port minute-grid occupancy accounting**, and **constrained nonlinear optimization (SLSQP + Erlang-B congestion recapture)**, this project designs a **zero-CapEx dynamic tariff** that delivers:

| Key Metric | 2019 Status Quo (`B0`) | Recommended Tariff (`OPT`) | Net Impact |
|---|---:|---:|---:|
| **Annual Net Operating Surplus** | `-$3,130 / yr` (Deficit) | **`+$12,725 / yr`** | **`+$15,855 / yr` turnaround** |
| **Operating Cost Recovery (OCR)** | `0.97` | **`1.12`** | **`+15 pp` margin improvement** |
| **Peak Idle Port-Hours (08:00–19:00)** | `10,598 hrs` | **`4,442 hrs`** | **`-58.1%` (`6,156 hrs` freed/yr)** |
| **Rinconada Library Mean Idle Time** | `38.1 min / session` | **`20.3 min / session`** | **`-46.7%` squatting reduction** |
| **Overnight Overstay Penalties (20:00–07:00)** | `$1,404 / yr` (206 sessions) | **`$0 / yr`** | **100% eliminated (equity win)** |
| **Peak Site-Full Blocking Probability** | `6.88%` | **`5.01%`** | **`-1.87 pp` congestion relief** |

**Recommended Tariff Vector (`OPT`)**:
- **Time-of-Use (TOU) Energy Rate**: **`$0.30/kWh`** Peak (`08:00–19:00`) | **`$0.21/kWh`** Off-Peak (`20:00–07:00`) *(volume-weighted avg `$0.286/kWh`, below California public L2 median `$0.32/kWh`)*.
- **Peak Overstay Penalty**: **`$3.75/hr`** after a **`15-minute`** grace period across **all 8 sites** (closing Rinconada Library's unpriced exemption).
- **Off-Peak / Overnight Overstay Penalty**: **`$0.00/hr`** (`20:00–07:00`), eliminating economically pointless penalties on high-energy overnight chargers when ports are >85% empty.

---

## 2. Key Analytical Discoveries

### Discovery A: Clean Quasi-Experimental Separation of Energy vs. Overstay Pricing
- **Energy pricing alone did not reduce idle squatting**: At Rinconada Library (`$0.23/kWh` energy fee only, `$0/hr` overstay), mean idle duration stayed flat (`37.24 min` pre vs. `37.14 min` post).
- **Overstay pricing caused an immediate `-24.21 min/session` drop** (TWFE DiD, day-clustered SE `1.66m`, 1,000-rep day-block bootstrap 95% CI `[-27.36, -20.92]`, immediate pre-trend Wald `p = 0.56`).

![Natural Experiment Timeline](04_output/figures/fig1_tariff_natural_experiment.png)

### Discovery B: Within-Driver Decomposition — 75% "Squatter Exit" vs. 25% Behavioral Discipline
- Absorbing exact **User Fixed Effects** across **9,384 repeat drivers (`171,174` sessions)** attenuates the within-individual effect to **`-6.16 min/session`** (`t = -2.91`).
- **Economic insight**: ~25% of the total idle reduction comes from continuing drivers unplugging faster (*intensive margin*), while **~75% (`-18.05 min`)** comes from chronic all-day parking squatters exiting penalized garages (*extensive-margin screening*).

![Event Study and Specification Robustness](04_output/figures/fig3_event_study_did.png)

### Discovery C: The Pigouvian Laffer Paradox & Tinbergen's Rule
- Raising the peak overstay penalty to `$3.75/hr` (15m grace) **cuts overstay penalty revenue in half** (`$9,741` → `$4,793/yr`) due to strong behavioral contraction.
- Redesigning overstay fees *alone* (`B3`) **worsens** the municipal deficit (`-$3,130` → `-$7,196/yr`). Only the **Joint Dynamic TOU + Peak Overstay (`OPT`)** satisfies congestion relief, financial sustainability, and ratepayer equity simultaneously.

![Tariff Optimization & 5-Policy Benchmark](04_output/figures/fig4_tariff_optimization.png)

### Discovery D: Robustness Stress Tests (`S1–S4`) & 2020–2026 Real-World Validation
- Tested across **Power-Law heavy-tail decay (`S1`)**, **±50% demand elasticity shifts (`S2`)**, **20-minute statutory grace floor (`S3`)**, **Aug 2016 in-time placebo**, and a **`+35%` wholesale electricity cost shock (`S4`)** where `OPT` cushions Palo Alto by **`+$17,222/yr`** vs. Status Quo (`-$24,068/yr`).
- **Ex-post validation**: Palo Alto's actual post-2020 EV rate hikes (`$0.23 → $0.29 → $0.35/kWh`) independently corroborate our model's 2019–2020 diagnosis.

![Robustness Stress Tests](04_output/figures/fig5_robustness_validation.png)

---

## 3. Methodology & Analytical Pipeline

```text
01_raw/paloalto_ev_sessions.csv (259,415 rows, 33 cols — immutable open data)
   │
   ├── 02_clean/01_load.py            # Streaming MD5/SHA-256 checksum & schema audit
   ├── 02_clean/02_clean.py           # 9 deterministic rules (R1–R9) → 184,301 DiD panel & 47,380 2019 L2
   ├── 03_analysis/01_describe.py     # Tariff OLS reverse-engineering & 53×525,600 minute-grid census
   ├── 03_analysis/02_causal_did.py   # TWFE DiD, Day-Block Bootstrap, User-FE FWL, Event Study, β calibration
   ├── 03_analysis/03_optimise_tariff.py # Coupled TOU Demand + Erlang-B Recapture + SLSQP Nonlinear Program
   ├── 03_analysis/04_robustness.py   # S1–S4 stress tests, Aug 2016 placebo, 2020–2026 ex-post validation
   └── 05_report/build_report.py      # Programmatic ReportLab executive PDF compiler (zero hardcoded numbers)
```

---

## 4. Repository Structure

| Path | Description |
|---|---|
| `02_clean/` | Data provenance verification (`01_load.py`) and deterministic cleaning (`02_clean.py`) |
| `03_analysis/` | Descriptive census, causal DiD econometrics, SLSQP tariff optimizer, and S1–S4 robustness suite |
| `04_output/figures/` | Publication-grade 300-DPI exhibits (`fig1`–`fig5`) |
| `04_output/tables/` | Clean CSV outputs (cleaning audit, DiD models, 5-policy benchmarks, site counterfactuals, S1–S4) |
| `05_report/` | Programmatic PDF compiler (`build_report.py`) and executive report (`EMM4010_D6_NguyenHoangQuan_K234131618.pdf`) |
| `run_all.py` | Single-command clean-slate pipeline orchestrator |

---

## 5. Tech Stack

- **Data Engineering & Analytics**: Python 3.12, `pandas`, `numpy`
- **Econometrics & Optimization**: `scipy.optimize` (SLSQP constrained NLP), `scipy.stats`, Frisch-Waugh-Lovell demeaning, Liang-Zeger CR1 cluster-robust SEs, Day-Block Bootstrap, Erlang-B queueing theory
- **Visualization & Automated Reporting**: `matplotlib` (300-DPI multi-panel figures), `reportlab`, `pypdf`

---

## 6. How to Reproduce

1. **Download the raw open dataset** (*City of Palo Alto Electric Vehicle Charging Station Usage, 2011–2020*, 259,415 rows) from the [City of Palo Alto Open Data Portal](https://data.cityofpaloalto.org/) and place it at `01_raw/paloalto_ev_sessions.csv`.
2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
3. **Run the entire 7-stage clean-slate pipeline** (~2 minutes):
   ```bash
   python run_all.py
   ```

---

## Author
**Nguyen Hoang Quan** — Applied Economic Mathematics & Data Analytics  
*Faculty of Economic Mathematics, University of Economics and Law (UEL)*
