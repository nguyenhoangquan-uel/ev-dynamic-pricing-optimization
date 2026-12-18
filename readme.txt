================================================================================
UNIVERSITY OF ECONOMICS AND LAW (UEL) - FACULTY OF ECONOMIC MATHEMATICS
FINAL EXAMINATION (1ST SEMESTER, ACADEMIC YEAR 2026-2027)
Special Topic 1: Applied Mathematics in Economics, Management and Finance
================================================================================

Student Full Name : Nguyen Hoang Quan (Nguyễn Hoàng Quân)
Student ID        : K234131618
Instructor        : Le Thi Thanh An (Lê Thị Thanh An)
Submission Date   : 30/11/2026
Project Topic     : Dynamic Time-of-Use Pricing and Overstay Penalty Optimization
                    for Municipal EV Charging (City of Palo Alto Utilities)
Archive Name      : K234131618_NguyenHoangQuan.zip
Google Drive Link : https://drive.google.com/drive/folders/1aHF_3NQNc2mVRED7D8dYwQEy_7UPzmsj?usp=sharing

--------------------------------------------------------------------------------
1. FOLDER STRUCTURE & SUBMISSION CONTENTS
--------------------------------------------------------------------------------
  K234131618_NguyenHoangQuan/
  |-- EMM4010_D6_NguyenHoangQuan_K234131618.pdf   [Main Final Report (<=10 body pp) + Appendices A-E]
  |-- readme.txt                                  [This documentation & reproducibility guide]
  |-- clip.mp4                                    [<=60-second camera reflection video]
  |-- requirements.txt                            [Python package dependencies]
  |-- run_all.py                                  [Single-command clean-slate pipeline orchestrator]
  |-- build_submission_zip.py                     [Deterministic submission folder & ZIP builder]
  |-- analysis_log.md                             [Engineering, econometric & QA verification log]
  |-- 01_raw/
  |   |-- paloalto_ev_sessions.csv                [Immutable raw open dataset: 259,415 rows, 33 cols]
  |   `-- README.md                               [MD5 & SHA-256 checksum manifest]
  |-- 02_clean/
  |   |-- 01_load.py                              [Streaming MD5/SHA-256 verification -> provenance.json]
  |   `-- 02_clean.py                             [Deterministic rules R1-R9 -> 2016-2019 DiD & 2019 L2]
  |-- 03_analysis/
  |   |-- 01_describe.py                          [Tariff reverse-engineering, 53-port minute grid, Figs 1-2]
  |   |-- 02_causal_did.py                        [TWFE DiD, User-FE decomposition, Event Study, Fig 3]
  |   |-- 03_optimise_tariff.py                   [Coupled TOU + Erlang-B + SLSQP Nonlinear Program, Fig 4]
  |   `-- 04_robustness.py                        [Stress tests S1-S4, Placebo DiD, 2020-2026 ex-post, Fig 5]
  |-- 04_output/
  |   |-- clean_did_panel_2016_2019.csv           [184,301 L2 sessions across 8 sites (2016-2019)]
  |   |-- clean_2019_l2.csv                       [47,380 L2 sessions on 53 ports (2019 baseline)]
  |   |-- clean_monthly_network_2011_2020.csv     [10-year monthly network trajectory]
  |   |-- metrics.json & provenance.json          [Dynamic metric stores read by build_report.py]
  |   |-- figures/                                [300-dpi PNG exhibits: fig1..fig5]
  |   `-- tables/                                 [Standalone CSV tables: cleaning, DiD, benchmarks, S1-S4]
  `-- 05_report/
      |-- build_report.py                         [Programmatic ReportLab PDF compiler (<=10 body pp guard)]
      |-- EMM4010_D6_NguyenHoangQuan_K234131618.pdf
      |-- W3.2_PartB_Question_Registration.md     [Formal 5-slot question & decision registration]
      |-- video_clip_script_60s.md                [Speaking script (VN/EN) for <=60s reflection clip]
      `-- oral_defence_prep.md                    [Oral defence pitch, Q&A & Top 10 numbers lineage]

--------------------------------------------------------------------------------
2. MAPPING TO FINAL EXAMINATION RUBRIC (10.0 POINTS TOTAL)
--------------------------------------------------------------------------------
- Question 1 (CLO1 - 2.0 pts): Section 1
  * Job position: Utilities Pricing & Revenue Analyst (CPAU EV Charging Operations).
  * Decision: FY 2020-2021 Dynamic TOU & Overstay Tariff Schedule (all 8 sites, 53 L2 ports).
  * Pre-registered criteria:
      (C1) Peak idle port-hour reduction >= 35.0% AND Rinconada mean idle <= 22.0 min;
      (C2) Operating Cost Recovery Ratio OCR >= 1.10 (surplus turnaround >= +$15k/yr);
      (C3) Avg energy rate <= $0.29/kWh AND overnight overstay fee = $0.00/hr.

- Question 2.1 (CLO2 - 4.0 pts): Sections 2-4
  * Natural experiment (Aug 1, 2017): $0.23/kWh all 8 sites; $2/hr overstay on 7 sites only
    (Rinconada Library exempt -> clean Difference-in-Differences control group).
  * TWFE DiD (-24.21m), User-FE decomposition (-6.16m intensive vs. -18.05m squatter exit),
    Event-Study pre-trends (Wald p=0.56), coupled TOU + Erlang-B + SLSQP nonlinear optimization,
    5 policy benchmarks (B0-B3, OPT), and robustness checks S1-S4 + Aug 2016 placebo.

- Question 2.2 (CLO3 - 4.0 pts): Executive Summary & Sections 4-6
  * Standalone Page 1 Executive Summary stating Recommendation FIRST, then Evidence.
  * Two counter-to-expectation findings: (1) Squatter-Exit vs. Intensive-Margin Decomposition;
    (2) Pigouvian Laffer Paradox (overstay-only redesign B3 worsens deficit to -$7,196/yr).
  * Zero-CapEx 4-step rollout, directional limitations, 2020-2026 ex-post validation, AI disclosure.

--------------------------------------------------------------------------------
3. HOW TO REPRODUCE EVERYTHING FROM SCRATCH (< 90 SECONDS)
--------------------------------------------------------------------------------
1. Install Python 3.10+ dependencies:
     pip install -r requirements.txt
2. Run the master clean-slate pipeline:
     python run_all.py
3. (Optional) Build the submission folder and ZIP archive:
     python build_submission_zip.py
================================================================================
