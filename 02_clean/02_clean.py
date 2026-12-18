"""
02_clean/02_clean.py
Deterministic cleaning rules R1-R9 for the Palo Alto EV Dynamic Pricing &
Overstay Penalty Optimization study.

Produces:
  - 04_output/clean_did_panel_2016_2019.csv   (DiD quasi-experiment panel: 2016-2019 L2)
  - 04_output/clean_2019_l2.csv               (2019 L2 calibration & optimization cohort)
  - 04_output/clean_monthly_network_2011_2020.csv (Full 10-year monthly series)
  - 04_output/tables/table_cleaning_audit.csv (Rule-by-rule attrition audit)
  - Updates 04_output/metrics.json with cleaning audit summary
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = ROOT / "01_raw" / "paloalto_ev_sessions.csv"
OUT_DIR = ROOT / "04_output"
TAB_DIR = OUT_DIR / "tables"
METRICS_PATH = OUT_DIR / "metrics.json"

POLICY_DATE = pd.Timestamp("2017-08-01 00:00:00")
FLAT_ENERGY_RATE = 0.23  # $/kWh introduced Aug 1, 2017

SITE_NAME_MAP = {
    "PALO ALTO CA / BRYANT": "Bryant",
    "PALO ALTO CA / CAMBRIDGE": "Cambridge",
    "PALO ALTO CA / HAMILTON": "Hamilton",
    "PALO ALTO CA / HIGH": "High",
    "PALO ALTO CA / MPL": "MPL",
    "PALO ALTO CA / RINCONADA LIB": "Rinconada Library",
    "PALO ALTO CA / TED THOMPSON": "Ted Thompson",
    "PALO ALTO CA / WEBSTER": "Webster",
}


def parse_hms_to_minutes(series: pd.Series) -> pd.Series:
    parts = series.astype(str).str.strip().str.split(":", expand=True)
    if parts.shape[1] != 3:
        return pd.Series(np.nan, index=series.index)
    h = pd.to_numeric(parts[0], errors="coerce")
    m = pd.to_numeric(parts[1], errors="coerce")
    s = pd.to_numeric(parts[2], errors="coerce")
    return h * 60.0 + m + s / 60.0


def canonical_site(station_name: pd.Series) -> pd.Series:
    base = (
        station_name.astype(str)
        .str.strip()
        .str.replace(r"\s*#?\d+$", "", regex=True)
        .str.strip()
    )
    return base.map(SITE_NAME_MAP).fillna(base)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    TAB_DIR.mkdir(parents=True, exist_ok=True)

    raw = pd.read_csv(RAW_PATH, low_memory=False)
    audit = []

    def log_step(rule_id: str, description: str, before: int, after: int):
        audit.append(
            {
                "rule_id": rule_id,
                "description": description,
                "rows_before": int(before),
                "rows_dropped": int(before - after),
                "rows_after": int(after),
                "pct_retained": round(after / before * 100.0, 3) if before else 0.0,
            }
        )

    df = raw.copy()
    n0 = len(df)

    # Parse timestamps and numeric fields
    df["start_dt"] = pd.to_datetime(df["Start Date"], format="mixed", errors="coerce")
    df["end_dt"] = pd.to_datetime(df["End Date"], format="mixed", errors="coerce")
    df["tot_min"] = parse_hms_to_minutes(df["Total Duration (hh:mm:ss)"])
    df["chg_min"] = parse_hms_to_minutes(df["Charging Time (hh:mm:ss)"])
    df["kwh"] = pd.to_numeric(df["Energy (kWh)"], errors="coerce")
    df["fee"] = pd.to_numeric(df["Fee"], errors="coerce").fillna(0.0)
    df["site"] = canonical_site(df["Station Name"])
    df["port_id"] = (
        df["Station Name"].astype(str).str.strip()
        + "::P"
        + df["Port Number"].astype(str).str.strip()
    )
    df["user_id"] = df["User ID"].astype(str).str.strip()
    df["user_id"] = df["user_id"].replace({"nan": "UNKNOWN", "None": "UNKNOWN", "": "UNKNOWN"})

    # R1: Deduplicate exact Plug In Event Id + Station Name + Start Date
    b = len(df)
    df = df.drop_duplicates(subset=["Plug In Event Id", "Station Name", "Start Date"], keep="first")
    log_step("R1", "Drop exact duplicate plug-in event records", b, len(df))

    # R2: Valid Start/End timestamps and positive duration
    b = len(df)
    df = df[df["start_dt"].notna() & df["end_dt"].notna() & (df["tot_min"] > 0) & (df["chg_min"] >= 0)]
    log_step("R2", "Require valid timestamps and positive total duration", b, len(df))

    # R3: Non-negative energy and physically valid L2 power (0.1 kWh <= energy <= 120 kWh)
    b = len(df)
    df = df[df["kwh"].notna() & (df["kwh"] >= 0.1) & (df["kwh"] <= 120.0)]
    log_step("R3", "Filter non-energy/sensor-glitch sessions (0.1 <= kWh <= 120)", b, len(df))

    # R4: Cap extreme telemetry-stuck sessions (> 24 hours = 1,440 min)
    b = len(df)
    df = df[df["tot_min"] <= 1440.0]
    log_step("R4", "Remove telemetry-stuck sessions (> 24 hours / 1,440 min)", b, len(df))

    # R5: Require Charging Time <= Total Duration (+2 min clock rounding tolerance)
    b = len(df)
    df = df[df["chg_min"] <= df["tot_min"] + 2.0]
    df["chg_min"] = np.minimum(df["chg_min"], df["tot_min"])
    df["idle_min"] = (df["tot_min"] - df["chg_min"]).clip(lower=0.0)
    log_step("R5", "Enforce physical bound: Charging Time <= Total Duration (+2m tol)", b, len(df))

    # R6: Restrict to Level 2 ports (exclude obsolete Level 1 ports)
    b = len(df)
    df = df[df["Port Type"].astype(str).str.strip() == "Level 2"]
    log_step("R6", "Restrict to Level 2 AC public charging ports", b, len(df))

    # Save full 2011-2020 monthly L2 trajectory before temporal windowing
    df["year"] = df["start_dt"].dt.year
    df["ym"] = df["start_dt"].dt.to_period("M").astype(str)
    df["excess_fee"] = (df["fee"] - FLAT_ENERGY_RATE * df["kwh"]).clip(lower=0.0)
    monthly = (
        df.groupby("ym", as_index=False)
        .agg(
            sessions=("kwh", "size"),
            total_kwh=("kwh", "sum"),
            total_rev=("fee", "sum"),
            excess_rev=("excess_fee", "sum"),
            pct_paid=("fee", lambda s: (s > 0).mean() * 100.0),
            mean_tot_min=("tot_min", "mean"),
            mean_chg_min=("chg_min", "mean"),
            mean_idle_min=("idle_min", "mean"),
            pct_idle_gt30=("idle_min", lambda s: (s > 30.0).mean() * 100.0),
        )
        .sort_values("ym")
    )
    monthly.to_csv(OUT_DIR / "clean_monthly_network_2011_2020.csv", index=False)

    # R7: Restrict to the 8 canonical municipal sites
    b = len(df)
    df = df[df["site"].isin(SITE_NAME_MAP.values())]
    log_step("R7", "Restrict to the 8 canonical City of Palo Alto municipal sites", b, len(df))

    # R8: Quasi-experimental DiD window (2016-01-01 to 2019-12-31, pre-COVID)
    b = len(df)
    df_did = df[df["year"].between(2016, 2019)].copy()
    log_step("R8", "Select pre-COVID quasi-experimental DiD window (2016-2019)", b, len(df_did))

    # Construct DiD & pricing features
    df_did["post"] = (df_did["start_dt"] >= POLICY_DATE).astype(int)
    df_did["treated"] = (df_did["site"] != "Rinconada Library").astype(int)
    df_did["did"] = df_did["post"] * df_did["treated"]
    df_did["quarter"] = df_did["start_dt"].dt.to_period("Q").astype(str)
    df_did["date"] = df_did["start_dt"].dt.strftime("%Y-%m-%d")
    df_did["hour"] = df_did["start_dt"].dt.hour
    df_did["end_hour"] = df_did["end_dt"].dt.hour
    df_did["dow"] = df_did["start_dt"].dt.dayofweek
    df_did["is_weekend"] = (df_did["dow"] >= 5).astype(int)
    df_did["is_peak_hour"] = df_did["hour"].between(8, 19).astype(int)
    df_did["is_overnight"] = ((df_did["hour"] >= 21) | (df_did["hour"] <= 5)).astype(int)
    df_did["energy_fee_est"] = np.where(df_did["post"] == 1, FLAT_ENERGY_RATE * df_did["kwh"], 0.0)
    df_did["overstay_fee_est"] = np.where(
        df_did["post"] == 1, np.maximum(0.0, df_did["fee"] - df_did["energy_fee_est"]), 0.0
    )
    df_did["has_overstay_fee"] = (df_did["overstay_fee_est"] > 0.15).astype(int)
    df_did["idle_gt30"] = (df_did["idle_min"] > 30.0).astype(int)
    df_did["idle_gt60"] = (df_did["idle_min"] > 60.0).astype(int)

    keep_cols = [
        "Plug In Event Id", "Station Name", "site", "port_id", "user_id",
        "start_dt", "end_dt", "date", "year", "ym", "quarter",
        "hour", "end_hour", "dow", "is_weekend", "is_peak_hour", "is_overnight",
        "tot_min", "chg_min", "idle_min", "idle_gt30", "idle_gt60",
        "kwh", "fee", "energy_fee_est", "overstay_fee_est", "has_overstay_fee",
        "post", "treated", "did",
    ]
    df_did = df_did[keep_cols].sort_values("start_dt").reset_index(drop=True)
    df_did.to_csv(OUT_DIR / "clean_did_panel_2016_2019.csv", index=False)

    # R9: Extract 2019 full-year L2 baseline cohort for tariff optimization
    b = len(df_did)
    df_2019 = df_did[df_did["year"] == 2019].copy().reset_index(drop=True)
    log_step("R9", "Extract 2019 pre-COVID baseline cohort for tariff optimization", b, len(df_2019))
    df_2019.to_csv(OUT_DIR / "clean_2019_l2.csv", index=False)

    audit_df = pd.DataFrame(audit)
    audit_df.to_csv(TAB_DIR / "table_cleaning_audit.csv", index=False)

    metrics = {}
    if METRICS_PATH.exists():
        with METRICS_PATH.open("r", encoding="utf-8") as f:
            metrics = json.load(f)

    metrics["cleaning"] = {
        "raw_rows": int(n0),
        "did_panel_rows": int(len(df_did)),
        "did_pre_rows": int((df_did["post"] == 0).sum()),
        "did_post_rows": int((df_did["post"] == 1).sum()),
        "did_treated_rows": int((df_did["treated"] == 1).sum()),
        "did_control_rows": int((df_did["treated"] == 0).sum()),
        "cohort_2019_rows": int(len(df_2019)),
        "cohort_2019_sites": int(df_2019["site"].nunique()),
        "cohort_2019_ports": int(df_2019["port_id"].nunique()),
        "cohort_2019_users": int(df_2019["user_id"].nunique()),
        "audit_rules": audit,
    }
    with METRICS_PATH.open("w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    print(
        f"[02_clean] Raw={n0:,} -> DiD Panel (2016-2019)={len(df_did):,} "
        f"-> 2019 L2 Cohort={len(df_2019):,} ({df_2019['port_id'].nunique()} ports, "
        f"{df_2019['site'].nunique()} sites)"
    )


if __name__ == "__main__":
    main()
