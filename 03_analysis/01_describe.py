"""
03_analysis/01_describe.py
Descriptive census of the 2016-2019 DiD panel and 2019 baseline Level 2 cohort:
  - Reverse-engineers the empirical Palo Alto tariff ($0.23/kWh + $2.00/hr after ~30m grace)
  - Computes site-level revenue, idle squatting, and exact minute-grid occupancy (53 ports x 525,600 min)
  - Produces Figure 1 (Natural Experiment Timeline) and Figure 2 (24-Hour Asymmetry)
  - Writes CSV tables and updates 04_output/metrics.json
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "04_output"
FIG_DIR = OUT_DIR / "figures"
TAB_DIR = OUT_DIR / "tables"
METRICS_PATH = OUT_DIR / "metrics.json"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.titleweight": "bold",
    "axes.labelsize": 9,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.dpi": 300,
})


def compute_minute_grid_occupancy(df19: pd.DataFrame) -> dict:
    """Exact minute-by-minute occupancy census for 2019 (525,600 minutes)."""
    t0 = pd.Timestamp("2019-01-01 00:00:00")
    n_min = 365 * 24 * 60
    start_m = np.floor((df19["start_dt"] - t0).dt.total_seconds() / 60.0).astype(int).clip(0, n_min - 1)
    chg_end_m = np.ceil(start_m + df19["chg_min"]).astype(int).clip(0, n_min)
    end_m = np.ceil(start_m + df19["tot_min"]).astype(int).clip(0, n_min)

    hour_of_min = (np.arange(n_min) // 60) % 24
    dow_of_min = (np.arange(n_min) // 1440 + 1) % 7  # 2019-01-01 was Tuesday (dow=1)
    is_peak_min = (hour_of_min >= 8) & (hour_of_min <= 19)
    is_wkday_min = dow_of_min < 5
    is_wkday_peak = is_peak_min & is_wkday_min

    site_stats = {}
    hourly_tot_occ = np.zeros(24)
    hourly_idle_occ = np.zeros(24)
    total_ports = 0

    for site, grp in df19.groupby("site"):
        ports = sorted(grp["port_id"].unique())
        m = len(ports)
        total_ports += m
        idx = grp.index.values

        # Difference-array accumulation for active charging and total occupancy
        diff_tot = np.zeros(n_min + 1, dtype=np.int32)
        diff_chg = np.zeros(n_min + 1, dtype=np.int32)
        np.add.at(diff_tot, start_m.loc[idx].values, 1)
        np.add.at(diff_tot, end_m.loc[idx].values, -1)
        np.add.at(diff_chg, start_m.loc[idx].values, 1)
        np.add.at(diff_chg, chg_end_m.loc[idx].values, -1)

        occ_tot = np.minimum(np.cumsum(diff_tot[:-1]), m)
        occ_chg = np.minimum(np.cumsum(diff_chg[:-1]), occ_tot)
        occ_idle = np.maximum(occ_tot - occ_chg, 0)

        site_full_all = (occ_tot >= m).mean() * 100.0
        site_full_peak = (occ_tot[is_wkday_peak] >= m).mean() * 100.0
        util_peak = occ_tot[is_wkday_peak].mean() / m * 100.0
        idle_share_peak = (
            occ_idle[is_wkday_peak].sum() / max(occ_tot[is_wkday_peak].sum(), 1) * 100.0
        )

        # Hourly weekday occupancy accumulation
        for h in range(24):
            mask = is_wkday_min & (hour_of_min == h)
            hourly_tot_occ[h] += occ_tot[mask].mean()
            hourly_idle_occ[h] += occ_idle[mask].mean()

        site_stats[site] = {
            "ports": int(m),
            "occ_port_hours": round(float(occ_tot.sum() / 60.0), 1),
            "chg_port_hours": round(float(occ_chg.sum() / 60.0), 1),
            "idle_port_hours": round(float(occ_idle.sum() / 60.0), 1),
            "peak_idle_port_hours": round(float(occ_idle[is_peak_min].sum() / 60.0), 1),
            "peak_tot_port_hours": round(float(occ_tot[is_peak_min].sum() / 60.0), 1),
            "site_full_all_pct": round(float(site_full_all), 2),
            "site_full_wkday_peak_pct": round(float(site_full_peak), 2),
            "util_wkday_peak_pct": round(float(util_peak), 2),
            "idle_share_wkday_peak_pct": round(float(idle_share_peak), 2),
        }

    hourly_util_pct = (hourly_tot_occ / total_ports) * 100.0
    hourly_idle_pct = (hourly_idle_occ / total_ports) * 100.0
    return {
        "total_ports": int(total_ports),
        "sites": site_stats,
        "hourly_wkday_util_pct": [round(float(x), 2) for x in hourly_util_pct],
        "hourly_wkday_idle_pct": [round(float(x), 2) for x in hourly_idle_pct],
    }


def make_figure1(df_did: pd.DataFrame, monthly: pd.DataFrame):
    """Figure 1: Natural Experiment Timeline (Treated vs Rinconada + Network Revenue)."""
    df_did["ym_dt"] = pd.to_datetime(df_did["ym"] + "-01")
    piv = df_did.pivot_table(index="ym_dt", columns="treated", values="idle_min", aggfunc="mean")
    piv.columns = ["Control: Rinconada Library ($0.23/kWh only)", "Treated: 7 Sites ($0.23/kWh + $2/hr overstay)"]

    m_sub = monthly[(monthly["ym"] >= "2016-01") & (monthly["ym"] <= "2019-12")].copy()
    m_sub["ym_dt"] = pd.to_datetime(m_sub["ym"] + "-01")

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.2, 5.4), sharex=True, gridspec_kw={"height_ratios": [1.3, 1.0]})

    ax1.plot(piv.index, piv.iloc[:, 1], color="#1f4e79", lw=2.2, marker="o", ms=3.5, label=piv.columns[1])
    ax1.plot(piv.index, piv.iloc[:, 0], color="#c0392b", lw=2.0, ls="--", marker="s", ms=3.5, label=piv.columns[0])
    policy_dt = pd.Timestamp("2017-08-01")
    ax1.axvline(policy_dt, color="#2c3e50", lw=1.4, ls=":")
    ax1.axvspan(policy_dt, pd.Timestamp("2019-12-31"), color="#eaf2f8", alpha=0.45, zorder=0)
    ax1.annotate(
        "Aug 1, 2017 Tariff Launch\n$0.23/kWh all sites;\n$2/hr overstay on 7 sites only",
        xy=(policy_dt, 48), xytext=(pd.Timestamp("2017-10-15"), 52),
        fontsize=8, fontweight="bold", color="#1b2631",
        arrowprops=dict(arrowstyle="->", color="#2c3e50", lw=1.0),
    )
    ax1.set_ylabel("Mean Post-Charge Idle Time\n(minutes / session)")
    ax1.set_ylim(0, 68)
    ax1.legend(loc="upper right", frameon=True, facecolor="white", framealpha=0.9, fontsize=8)
    ax1.set_title("A. Quasi-Experimental Structural Break in Post-Charge Idle Time (2016-2019)")
    ax1.grid(axis="y", alpha=0.25)

    ax2.bar(m_sub["ym_dt"], m_sub["total_rev"] / 1000.0, width=22, color="#2e86c1", alpha=0.82, label="Total Monthly Revenue ($k)")
    ax2.bar(m_sub["ym_dt"], m_sub["excess_rev"] / 1000.0, width=22, color="#e67e22", alpha=0.95, label="Overstay Penalty Revenue ($k)")
    ax2.axvline(policy_dt, color="#2c3e50", lw=1.4, ls=":")
    ax2.set_ylabel("Monthly Revenue\n($ thousands)")
    ax2.set_xlabel("Month (2016 - 2019)")
    ax2.legend(loc="upper left", frameon=True, facecolor="white", fontsize=8)
    ax2.set_title("B. Monthly Network Revenue Decomposition (Energy vs. Overstay Fees)")
    ax2.xaxis.set_major_locator(mdates.MonthLocator(interval=6))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax2.grid(axis="y", alpha=0.25)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig1_tariff_natural_experiment.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_figure2(df19: pd.DataFrame, occ_info: dict):
    """Figure 2: 24-Hour Weekday Congestion vs. Overnight Idle Asymmetry."""
    wk = df19[df19["is_weekend"] == 0]
    hp = wk.groupby("hour").agg(
        sessions=("kwh", "size"),
        mean_idle=("idle_min", "mean"),
        mean_kwh=("kwh", "mean"),
    ).reindex(range(24), fill_value=0)

    hours = np.arange(24)
    util = np.array(occ_info["hourly_wkday_util_pct"])
    idle_occ = np.array(occ_info["hourly_wkday_idle_pct"])
    chg_occ = np.maximum(util - idle_occ, 0)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.8, 3.8))

    ax1.bar(hours, chg_occ, color="#2471a3", label="Active Charging Occupancy (%)")
    ax1.bar(hours, idle_occ, bottom=chg_occ, color="#e67e22", label="Idle-Squatting Occupancy (%)")
    ax1.axvspan(7.5, 19.5, color="#fef5e7", alpha=0.55, zorder=0, label="Peak Window (08:00-19:00)")
    ax1.set_title("A. Weekday Port Occupancy Decomposition (53 L2 Ports)")
    ax1.set_xlabel("Hour of Day (Pacific Time)")
    ax1.set_ylabel("Network Port Utilization (%)")
    ax1.set_xticks([0, 4, 8, 12, 16, 20, 23])
    ax1.legend(loc="upper right", fontsize=7.5, frameon=True, facecolor="white")
    ax1.grid(axis="y", alpha=0.25)

    ax2.plot(hours, hp["mean_idle"], color="#c0392b", lw=2.2, marker="o", ms=4, label="Mean Idle Time (min/session)")
    ax2_r = ax2.twinx()
    ax2_r.plot(hours, hp["mean_kwh"], color="#1e8449", lw=2.0, ls="--", marker="s", ms=3.5, label="Mean Energy Drawn (kWh)")
    ax2_r.spines["top"].set_visible(False)
    ax2.axvspan(20.5, 23.5, color="#ebdef0", alpha=0.45, zorder=0)
    ax2.axvspan(-0.5, 5.5, color="#ebdef0", alpha=0.45, zorder=0, label="Overnight Off-Peak (21:00-05:00)")
    ax2.set_title("B. Overnight High-Energy / High-Idle Asymmetry")
    ax2.set_xlabel("Session Start Hour (Pacific Time)")
    ax2.set_ylabel("Mean Idle Time (minutes)", color="#c0392b")
    ax2_r.set_ylabel("Mean Energy per Session (kWh)", color="#1e8449")
    ax2.set_xticks([0, 4, 8, 12, 16, 20, 23])
    ax2.grid(axis="y", alpha=0.25)

    lines1, labels1 = ax2.get_legend_handles_labels()
    lines2, labels2 = ax2_r.get_legend_handles_labels()
    ax2.legend(lines1 + lines2, labels1 + labels2, loc="upper center", fontsize=7.2, frameon=True, facecolor="white")

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig2_hourly_asymmetry.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    TAB_DIR.mkdir(parents=True, exist_ok=True)

    df_did = pd.read_csv(OUT_DIR / "clean_did_panel_2016_2019.csv", parse_dates=["start_dt", "end_dt"])
    df19 = pd.read_csv(OUT_DIR / "clean_2019_l2.csv", parse_dates=["start_dt", "end_dt"])
    monthly = pd.read_csv(OUT_DIR / "clean_monthly_network_2011_2020.csv")

    # Reverse-engineer empirical 2019 overstay tariff on treated sites
    tr19_ex = df19[(df19["treated"] == 1) & (df19["overstay_fee_est"] > 0.15)].copy()
    slope, intercept = np.polyfit(tr19_ex["idle_min"] / 60.0, tr19_ex["overstay_fee_est"], 1)
    implied_grace = -intercept / slope * 60.0
    r2_tariff = np.corrcoef(tr19_ex["idle_min"] / 60.0, tr19_ex["overstay_fee_est"])[0, 1] ** 2

    # Minute-grid occupancy for 2019
    occ_info = compute_minute_grid_occupancy(df19)

    # Site-level 2019 baseline summary table
    site_rows = []
    for site, grp in df19.groupby("site"):
        o = occ_info["sites"][site]
        site_rows.append({
            "site": site,
            "overstay_regime": "Exempt ($0/hr)" if site == "Rinconada Library" else "Active ($2/hr)",
            "ports": o["ports"],
            "sessions_2019": int(len(grp)),
            "energy_kwh": round(float(grp["kwh"].sum()), 1),
            "total_rev_usd": round(float(grp["fee"].sum()), 2),
            "energy_rev_usd": round(float(grp["energy_fee_est"].sum()), 2),
            "overstay_rev_usd": round(float(grp["overstay_fee_est"].sum()), 2),
            "pct_charged_overstay": round(float(grp["has_overstay_fee"].mean() * 100.0), 2),
            "mean_chg_min": round(float(grp["chg_min"].mean()), 2),
            "mean_idle_min": round(float(grp["idle_min"].mean()), 2),
            "pct_idle_gt30": round(float(grp["idle_gt30"].mean() * 100.0), 2),
            "peak_idle_port_hrs": o["peak_idle_port_hours"],
            "wkday_peak_util_pct": o["util_wkday_peak_pct"],
            "wkday_peak_full_pct": o["site_full_wkday_peak_pct"],
        })
    site_df = pd.DataFrame(site_rows).sort_values("sessions_2019", ascending=False)
    site_df.to_csv(TAB_DIR / "table_2019_site_baseline.csv", index=False)

    # 2x2 DiD descriptive cells
    cells = []
    for (tr, po), grp in df_did.groupby(["treated", "post"]):
        cells.append({
            "group": "Treated (7 Sites)" if tr == 1 else "Control (Rinconada Library)",
            "period": "Post (Aug 2017-2019)" if po == 1 else "Pre (2016-Jul 2017)",
            "sessions": int(len(grp)),
            "pct_paid": round(float((grp["fee"] > 0).mean() * 100.0), 2),
            "pct_overstay_fee": round(float(grp["has_overstay_fee"].mean() * 100.0), 2),
            "mean_kwh": round(float(grp["kwh"].mean()), 2),
            "mean_chg_min": round(float(grp["chg_min"].mean()), 2),
            "mean_idle_min": round(float(grp["idle_min"].mean()), 2),
            "p90_idle_min": round(float(grp["idle_min"].quantile(0.90)), 2),
            "pct_idle_gt30": round(float(grp["idle_gt30"].mean() * 100.0), 2),
            "pct_idle_gt60": round(float(grp["idle_gt60"].mean() * 100.0), 2),
        })
    cells_df = pd.DataFrame(cells)
    cells_df.to_csv(TAB_DIR / "table_did_cells_descriptive.csv", index=False)

    make_figure1(df_did, monthly)
    make_figure2(df19, occ_info)

    # Save into metrics.json
    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8")) if METRICS_PATH.exists() else {}
    rinc_19 = df19[df19["treated"] == 0]
    tr_19 = df19[df19["treated"] == 1]
    overnight_19 = df19[df19["is_overnight"] == 1]
    peak_19 = df19[df19["is_peak_hour"] == 1]

    metrics["descriptive"] = {
        "tariff_reverse_engineered": {
            "energy_rate_usd_kwh": 0.23,
            "ols_overstay_slope_usd_hr": round(float(slope), 3),
            "ols_implied_grace_min": round(float(implied_grace), 1),
            "ols_r2": round(float(r2_tariff), 3),
        },
        "baseline_2019": {
            "sessions": int(len(df19)),
            "total_kwh": round(float(df19["kwh"].sum()), 1),
            "total_rev_usd": round(float(df19["fee"].sum()), 2),
            "energy_rev_usd": round(float(df19["energy_fee_est"].sum()), 2),
            "overstay_rev_usd": round(float(df19["overstay_fee_est"].sum()), 2),
            "overstay_rev_share_pct": round(float(df19["overstay_fee_est"].sum() / df19["fee"].sum() * 100.0), 2),
            "mean_idle_all_min": round(float(df19["idle_min"].mean()), 2),
            "mean_idle_treated_min": round(float(tr_19["idle_min"].mean()), 2),
            "mean_idle_rinconada_min": round(float(rinc_19["idle_min"].mean()), 2),
            "mean_idle_peak_min": round(float(peak_19["idle_min"].mean()), 2),
            "mean_idle_overnight_min": round(float(overnight_19["idle_min"].mean()), 2),
            "mean_kwh_peak": round(float(peak_19["kwh"].mean()), 2),
            "mean_kwh_overnight": round(float(overnight_19["kwh"].mean()), 2),
            "total_idle_port_hours": round(float(sum(s["idle_port_hours"] for s in occ_info["sites"].values())), 1),
            "peak_idle_port_hours": round(float(sum(s["peak_idle_port_hours"] for s in occ_info["sites"].values())), 1),
            "peak_tot_port_hours": round(float(sum(s["peak_tot_port_hours"] for s in occ_info["sites"].values())), 1),
            "peak_idle_share_pct": round(
                float(
                    sum(s["peak_idle_port_hours"] for s in occ_info["sites"].values())
                    / sum(s["peak_tot_port_hours"] for s in occ_info["sites"].values())
                    * 100.0
                ),
                2,
            ),
            "overnight_overstay_rev_usd": round(float(overnight_19["overstay_fee_est"].sum()), 2),
            "overnight_overstay_sessions": int(overnight_19["has_overstay_fee"].sum()),
        },
        "site_baseline_2019": site_rows,
        "did_cells": cells,
        "minute_grid_2019": occ_info,
    }
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(
        f"[01_describe] 2019 Rev=${df19['fee'].sum():,.2f} (Overstay=${df19['overstay_fee_est'].sum():,.2f}) | "
        f"Empirical slope=${slope:.2f}/hr, grace={implied_grace:.1f}m | "
        f"Peak idle port-hrs={metrics['descriptive']['baseline_2019']['peak_idle_port_hours']:,.1f}"
    )


if __name__ == "__main__":
    main()
