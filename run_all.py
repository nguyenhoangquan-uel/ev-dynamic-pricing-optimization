"""
run_all.py
Single-command clean-slate pipeline orchestrator for the EMM4010 Final Examination:
  Dynamic Time-of-Use Pricing and Overstay Penalty Optimization (City of Palo Alto)

Deletes all generated outputs in 04_output/ and 05_report/*.pdf, then executes
all 7 stages deterministically from immutable raw data (01_raw/paloalto_ev_sessions.csv).
"""
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "04_output"
PDF_NAME = "EMM4010_D6_NguyenHoangQuan_K234131618.pdf"

STAGES = [
    ("Stage 1/7: Verify Raw Data Provenance", ROOT / "02_clean" / "01_load.py"),
    ("Stage 2/7: Deterministic Cleaning (R1-R9)", ROOT / "02_clean" / "02_clean.py"),
    ("Stage 3/7: Descriptive Census & Minute-Grid Occupancy", ROOT / "03_analysis" / "01_describe.py"),
    ("Stage 4/7: Quasi-Experimental DiD & Event Study", ROOT / "03_analysis" / "02_causal_did.py"),
    ("Stage 5/7: Joint Dynamic TOU & Overstay Optimization", ROOT / "03_analysis" / "03_optimise_tariff.py"),
    ("Stage 6/7: Robustness Stress Tests (S1-S4) & Placebo", ROOT / "03_analysis" / "04_robustness.py"),
    ("Stage 7/7: Compile Programmatic PDF Report (<=10 body pp)", ROOT / "05_report" / "build_report.py"),
]


def clean_outputs():
    """Remove all generated files cleanly (OneDrive-safe on Windows)."""
    if OUT_DIR.exists():
        for f in OUT_DIR.rglob("*"):
            if f.is_file():
                try:
                    f.unlink()
                except PermissionError:
                    pass
    (OUT_DIR / "figures").mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "tables").mkdir(parents=True, exist_ok=True)
    for p in [ROOT / "05_report" / PDF_NAME, ROOT / PDF_NAME]:
        if p.exists():
            p.unlink()


def main():
    t_start = time.time()
    print("=" * 78)
    print("EMM4010 CLEAN-SLATE PIPELINE: DYNAMIC EV PRICING & OVERSTAY OPTIMIZATION")
    print("=" * 78)
    clean_outputs()
    print("[clean] Cleared 04_output/ and previous PDF builds.")

    for label, script in STAGES:
        t0 = time.time()
        print(f"\n>>> {label} ({script.relative_to(ROOT)})")
        res = subprocess.run([sys.executable, str(script)], cwd=str(ROOT))
        if res.returncode != 0:
            raise SystemExit(f"Pipeline aborted at {script} (exit code {res.returncode})")
        print(f"    Completed in {time.time() - t0:.1f}s")

    total_s = time.time() - t_start
    print("\n" + "=" * 78)
    print(f"ALL 7 STAGES SUCCEEDED IN {total_s:.1f}s | Output PDF: {PDF_NAME}")
    print("=" * 78)


if __name__ == "__main__":
    main()
