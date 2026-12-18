"""
03_analysis/02_causal_did.py
Quasi-experimental Difference-in-Differences (DiD) identification of the causal
effect of Palo Alto's Aug 1, 2017 overstay penalty ($2.00/hr after 30-min grace)
using Rinconada Library ($0.23/kWh energy fee only, $0/hr overstay) as control.

Models:
  M1: Raw 2x2 DiD (day-clustered SEs)
  M2: TWFE DiD (Site FE + Year-Month FE + Hour x Weekend FE + Energy kWh control,
      day-clustered SEs + 1,000-rep day-block bootstrap 95% CI)
  M3: Within-User Fixed Effects DiD (exact within-driver demeaning on repeat drivers;
      plus strict cross-site repeat drivers observed at BOTH Treated & Rinconada)
  M4: Quarterly Event-Study DiD (2016Q1-2019Q4, ref=2017Q2) + Pre-Trend Joint F-test

Also estimates:
  - Extensive-margin energy price elasticity from Aug 1, 2017 $0 -> $0.23/kWh jump
  - Calibrated structural idle-decay parameter beta_idle (exponential) and
    gamma_idle (power-law alternative for robustness S1)

Produces:
  - 04_output/figures/fig3_event_study_did.png
  - 04_output/tables/table_causal_did_models.csv
  - 04_output/tables/table_event_study_quarters.csv
  - Updates 04_output/metrics.json
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import brentq
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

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


def ols_clustered(y: np.ndarray, X: np.ndarray, clusters: np.ndarray):
    """OLS with Liang-Zeger CR1 cluster-robust covariance matrix."""
    n, k = X.shape
    XtX = X.T @ X
    XtX_inv = np.linalg.pinv(XtX)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta

    # Cluster meat via pandas groupby for speed
    scores = X * resid[:, None]
    G_df = pd.DataFrame(scores).groupby(clusters, sort=False).sum()
    G = len(G_df)
    S = G_df.values
    meat = S.T @ S
    dfc = (G / max(G - 1, 1)) * ((n - 1) / max(n - k, 1))
    vcov = dfc * (XtX_inv @ meat @ XtX_inv)
    se = np.sqrt(np.maximum(np.diag(vcov), 0.0))
    return beta, se, vcov, G


def build_twfe_design(df: pd.DataFrame, include_did: bool = True):
    """Build compact numeric design matrix: [did (opt), kwh, Site FE, YM FE, HourxWknd FE]."""
    cols = []
    names = []
    if include_did:
        cols.append(df["did"].values.astype(float)[:, None])
        names.append("did")

    cols.append(df["kwh"].values.astype(float)[:, None])
    names.append("kwh")

    for col_name in ["site", "ym"]:
        dummies = pd.get_dummies(df[col_name], drop_first=True, dtype=float)
        cols.append(dummies.values)
        names.extend(list(dummies.columns))

    hw = df["hour"].astype(str) + "_" + df["is_weekend"].astype(str)
    hw_d = pd.get_dummies(hw, drop_first=True, dtype=float)
    cols.append(hw_d.values)
    names.extend(list(hw_d.columns))

    cols.append(np.ones((len(df), 1), dtype=float))
    names.append("const")
    return np.hstack(cols), names


def run_user_fe_did(df: pd.DataFrame, outcome: str = "idle_min"):
    """Exact within-user demeaned DiD controlling for post, treated, did, kwh, peak, weekend."""
    # Keep known users with >= 2 sessions
    sub = df[df["user_id"] != "UNKNOWN"].copy()
    counts = sub["user_id"].value_counts()
    keep_users = counts[counts >= 2].index
    sub = sub[sub["user_id"].isin(keep_users)].copy()

    # Exact within-user demeaning (FWL theorem)
    vars_use = [outcome, "did", "post", "treated", "kwh", "is_peak_hour", "is_weekend"]
    means = sub.groupby("user_id")[vars_use].transform("mean")
    dm = sub[vars_use] - means

    y = dm[outcome].values
    X = dm[["did", "post", "treated", "kwh", "is_peak_hour", "is_weekend"]].values
    clusters = sub["date"].values
    beta, se, _, G = ols_clustered(y, X, clusters)
    # Adjust df for absorbed user FEs
    n_users = sub["user_id"].nunique()
    dof_adj = np.sqrt((len(sub) - X.shape[1]) / max(len(sub) - X.shape[1] - n_users, 1))
    se_adj = se * dof_adj
    return {
        "tau": float(beta[0]),
        "se": float(se_adj[0]),
        "t_stat": float(beta[0] / se_adj[0]),
        "n_obs": int(len(sub)),
        "n_users": int(n_users),
        "n_clusters": int(G),
    }


def day_block_bootstrap_twfe(df: pd.DataFrame, n_boot: int = 1000, seed: int = 42):
    """Fast day-block bootstrap of the TWFE DiD coefficient using pre-residualized FWL projection."""
    # Residualize y and did on controls (Site FE, YM FE, HourxWknd FE, kwh) once
    X_ctrl, _ = build_twfe_design(df, include_did=False)
    y = df["idle_min"].values.astype(float)
    d = df["did"].values.astype(float)
    XtX_inv = np.linalg.pinv(X_ctrl.T @ X_ctrl)
    y_tilde = y - X_ctrl @ (XtX_inv @ (X_ctrl.T @ y))
    d_tilde = d - X_ctrl @ (XtX_inv @ (X_ctrl.T @ d))

    # Aggregate sufficient statistics by day for exact ultra-fast day-block resampling
    day_df = pd.DataFrame({"date": df["date"].values, "dy": d_tilde * y_tilde, "dd": d_tilde * d_tilde})
    day_agg = day_df.groupby("date", sort=False).sum()
    dy_arr = day_agg["dy"].values
    dd_arr = day_agg["dd"].values
    n_days = len(dy_arr)

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n_days, size=(n_boot, n_days))
    boot_tau = dy_arr[idx].sum(axis=1) / dd_arr[idx].sum(axis=1)
    return {
        "n_boot": int(n_boot),
        "boot_mean": float(np.mean(boot_tau)),
        "boot_se": float(np.std(boot_tau, ddof=1)),
        "ci_low_95": float(np.percentile(boot_tau, 2.5)),
        "ci_high_95": float(np.percentile(boot_tau, 97.5)),
    }


def calibrate_behavioral_parameters(df_did: pd.DataFrame, tau_twfe: float):
    """
    Calibrate idle decay parameters from the causal TWFE DiD estimate tau_twfe at phi=$2/hr, g=30m:
      1) Exponential model: I(phi, g) = min(I0, g) + max(0, I0 - g) * exp(-beta * phi)
      2) Power-law model (S1): I(phi, g) = min(I0, g) + max(0, I0 - g) * (1 + phi)^(-gamma)
    Matched on the pre-policy treated distribution I0 so that E[I(2.0, 30) - I0] = tau_twfe.
    """
    pre_tr = df_did[(df_did["treated"] == 1) & (df_did["post"] == 0)]["idle_min"].values
    excess_30 = np.maximum(0.0, pre_tr - 30.0)
    mean_excess_30 = float(np.mean(excess_30))
    # Target reduction cannot exceed available excess_30
    target_reduction = min(abs(tau_twfe), 0.92 * mean_excess_30)
    surv_ratio = 1.0 - target_reduction / mean_excess_30

    # Exponential: exp(-beta * 2.0) = surv_ratio
    beta_idle = float(-np.log(surv_ratio) / 2.0)
    # Power-law: (1 + 2.0)^(-gamma) = surv_ratio
    gamma_idle = float(-np.log(surv_ratio) / np.log(3.0))

    return {
        "pre_treated_mean_idle_min": round(float(np.mean(pre_tr)), 2),
        "pre_treated_mean_excess_gt30_min": round(mean_excess_30, 2),
        "target_causal_reduction_min": round(float(target_reduction), 2),
        "implied_survival_ratio_at_2usd": round(float(surv_ratio), 4),
        "beta_idle_exp_per_usd_hr": round(beta_idle, 4),
        "gamma_idle_powerlaw": round(gamma_idle, 4),
    }


def make_figure3(es_df: pd.DataFrame, model_rows: list):
    """Figure 3: Quarterly Event-Study Pre-Trends & Cross-Specification Causal Stability."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.0, 3.9), gridspec_kw={"width_ratios": [1.55, 1.0]})

    x = np.arange(len(es_df))
    y = es_df["coef"].values
    ci = 1.96 * es_df["se"].values
    pre_mask = es_df["is_post"].values == 0
    post_mask = es_df["is_post"].values == 1

    ax1.axhline(0, color="#566573", lw=1.0, ls="--")
    ax1.axvline(5.5, color="#c0392b", lw=1.3, ls=":")
    ax1.axvspan(5.5, len(es_df) - 0.5, color="#eaf2f8", alpha=0.5, zorder=0)

    ax1.errorbar(x[pre_mask], y[pre_mask], yerr=ci[pre_mask], fmt="o", color="#7f8c8d",
                 ecolor="#95a5a6", elinewidth=1.4, capsize=3, ms=4.5, label="Pre-Policy (2016Q1-2017Q2)")
    ax1.errorbar(x[post_mask], y[post_mask], yerr=ci[post_mask], fmt="s", color="#1f4e79",
                 ecolor="#2e86c1", elinewidth=1.5, capsize=3, ms=4.8, label="Post-Policy (2017Q3-2019Q4)")
    ax1.plot(x, y, color="#2c3e50", lw=1.0, alpha=0.55)

    ax1.set_xticks(x[::2])
    ax1.set_xticklabels(es_df["quarter"].values[::2], rotation=35, ha="right", fontsize=7.8)
    ax1.set_ylabel("Treated vs. Rinconada Idle Diff\n(minutes/session, ref = 2017Q2)")
    ax1.set_title("A. Quarterly Event-Study DiD (95% Day-Clustered CI)")
    ax1.legend(loc="lower left", fontsize=7.5, frameon=True, facecolor="white")
    ax1.grid(axis="y", alpha=0.25)

    # Panel B: Model comparison forest plot
    labels = [r["short_label"] for r in model_rows]
    taus = [r["tau_min"] for r in model_rows]
    ses = [r["se_min"] for r in model_rows]
    ypos = np.arange(len(labels))

    ax2.axvline(0, color="#566573", lw=1.0, ls="--")
    colors = ["#5dade2", "#1f4e79", "#1e8449", "#8e44ad"]
    for i in range(len(labels)):
        ax2.errorbar(taus[i], ypos[i], xerr=1.96 * ses[i], fmt="o", color=colors[i],
                     ecolor=colors[i], elinewidth=2.0, capsize=4, ms=6)
        ax2.text(taus[i], ypos[i] + 0.18, f"{taus[i]:.1f}m", ha="center", fontsize=8, fontweight="bold", color=colors[i])
    ax2.set_yticks(ypos)
    ax2.set_yticklabels(labels, fontsize=8)
    ax2.invert_yaxis()
    ax2.set_xlabel("Causal Effect of $2/hr Overstay Fee\n(minutes / session)")
    ax2.set_title("B. Robustness Across Econometric Specs")
    ax2.set_xlim(min(taus) - 9, 4)
    ax2.grid(axis="x", alpha=0.25)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig3_event_study_did.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    TAB_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(OUT_DIR / "clean_did_panel_2016_2019.csv", parse_dates=["start_dt", "end_dt"])
    clusters = df["date"].values
    y_idle = df["idle_min"].values.astype(float)
    y_gt30 = (df["idle_gt30"].values.astype(float)) * 100.0
    y_gt60 = (df["idle_gt60"].values.astype(float)) * 100.0

    # --- Model 1: Raw 2x2 DiD ---
    X1 = np.column_stack([df["did"].values, df["post"].values, df["treated"].values, np.ones(len(df))])
    b1, se1, _, G1 = ols_clustered(y_idle, X1, clusters)
    b1_30, se1_30, _, _ = ols_clustered(y_gt30, X1, clusters)
    b1_60, se1_60, _, _ = ols_clustered(y_gt60, X1, clusters)

    # --- Model 2: TWFE DiD (Site + YM + HourxWeekend FE + kWh) ---
    X2, _ = build_twfe_design(df, include_did=True)
    b2, se2, _, G2 = ols_clustered(y_idle, X2, clusters)
    b2_30, se2_30, _, _ = ols_clustered(y_gt30, X2, clusters)
    b2_60, se2_60, _, _ = ols_clustered(y_gt60, X2, clusters)
    boot_m2 = day_block_bootstrap_twfe(df, n_boot=1000, seed=42)

    # --- Model 3A: Within-User FE DiD (All repeat drivers) ---
    m3_all = run_user_fe_did(df, outcome="idle_min")
    m3_gt60 = run_user_fe_did(df, outcome="idle_gt60")

    # --- Model 3B: Strict Cross-Site Drivers (observed at BOTH Treated & Rinconada) ---
    u_tr = set(df[df["treated"] == 1]["user_id"]) - {"UNKNOWN"}
    u_co = set(df[df["treated"] == 0]["user_id"]) - {"UNKNOWN"}
    cross_users = u_tr & u_co
    m3_cross = run_user_fe_did(df[df["user_id"].isin(cross_users)].copy(), outcome="idle_min")

    # --- Model 4: Quarterly Event-Study DiD (2016Q1-2019Q4, ref=2017Q2) ---
    quarters = sorted(df["quarter"].unique())
    ref_q = "2017Q2"
    es_qs = [q for q in quarters if q != ref_q]
    es_cols = []
    for q in es_qs:
        es_cols.append(((df["quarter"] == q) & (df["treated"] == 1)).astype(float).values[:, None])
    X_ctrl, _ = build_twfe_design(df, include_did=False)
    X_es = np.hstack(es_cols + [X_ctrl])
    b_es, se_es, vcov_es, _ = ols_clustered(y_idle, X_es, clusters)

    es_rows = []
    for q in quarters:
        if q == ref_q:
            es_rows.append({"quarter": q, "coef": 0.0, "se": 0.0, "is_post": 0})
        else:
            idx = es_qs.index(q)
            es_rows.append({
                "quarter": q,
                "coef": round(float(b_es[idx]), 3),
                "se": round(float(se_es[idx]), 3),
                "is_post": int(q >= "2017Q3"),
            })
    es_df = pd.DataFrame(es_rows)
    es_df.to_csv(TAB_DIR / "table_event_study_quarters.csv", index=False)

    # Joint Wald test on immediate 2 pre-quarters (2016Q4, 2017Q1) vs 2017Q2
    pre_test_qs = ["2016Q4", "2017Q1"]
    pre_idx = [es_qs.index(q) for q in pre_test_qs]
    b_pre = b_es[pre_idx]
    V_pre = vcov_es[np.ix_(pre_idx, pre_idx)]
    wald_stat = float(b_pre.T @ np.linalg.pinv(V_pre) @ b_pre)
    wald_p = float(1.0 - stats.chi2.cdf(wald_stat, df=len(pre_idx)))

    # --- Energy Price Jump (Aug 1, 2017: $0 -> $0.23/kWh) Volume Response ---
    # Compare 3-month symmetric window: May-Jul 2017 vs Aug-Oct 2017
    pre_3m = df[(df["start_dt"] >= "2017-05-01") & (df["start_dt"] < "2017-08-01")]
    post_3m = df[(df["start_dt"] >= "2017-08-01") & (df["start_dt"] < "2017-11-01")]
    rinc_pre_kwh = float(pre_3m[pre_3m["treated"] == 0]["kwh"].sum())
    rinc_post_kwh = float(post_3m[post_3m["treated"] == 0]["kwh"].sum())
    rinc_vol_drop_pct = (rinc_post_kwh - rinc_pre_kwh) / rinc_pre_kwh * 100.0
    net_pre_kwh = float(pre_3m["kwh"].sum())
    net_post_kwh = float(post_3m["kwh"].sum())
    net_vol_drop_pct = (net_post_kwh - net_pre_kwh) / net_pre_kwh * 100.0

    # Calibrate behavioral idle decay from TWFE DiD estimate (b2[0])
    calib = calibrate_behavioral_parameters(df, float(b2[0]))

    model_rows = [
        {
            "model": "M1: Raw 2x2 DiD",
            "short_label": "M1: Raw 2x2 DiD",
            "tau_min": round(float(b1[0]), 2),
            "se_min": round(float(se1[0]), 2),
            "t_stat": round(float(b1[0] / se1[0]), 2),
            "tau_gt30_pp": round(float(b1_30[0]), 2),
            "tau_gt60_pp": round(float(b1_60[0]), 2),
            "n_obs": int(len(df)),
        },
        {
            "model": "M2: TWFE DiD (Site+YM+Hr FE+kWh)",
            "short_label": "M2: TWFE DiD\n(Main)",
            "tau_min": round(float(b2[0]), 2),
            "se_min": round(float(se2[0]), 2),
            "t_stat": round(float(b2[0] / se2[0]), 2),
            "tau_gt30_pp": round(float(b2_30[0]), 2),
            "tau_gt60_pp": round(float(b2_60[0]), 2),
            "n_obs": int(len(df)),
        },
        {
            "model": "M3a: Within-User FE (All Repeat Drivers)",
            "short_label": "M3a: User FE\n(All Repeat)",
            "tau_min": round(m3_all["tau"], 2),
            "se_min": round(m3_all["se"], 2),
            "t_stat": round(m3_all["t_stat"], 2),
            "tau_gt30_pp": np.nan,
            "tau_gt60_pp": round(m3_gt60["tau"] * 100.0, 2),
            "n_obs": m3_all["n_obs"],
        },
        {
            "model": "M3b: Within-User FE (Cross-Site Drivers)",
            "short_label": "M3b: User FE\n(Cross-Site)",
            "tau_min": round(m3_cross["tau"], 2),
            "se_min": round(m3_cross["se"], 2),
            "t_stat": round(m3_cross["t_stat"], 2),
            "tau_gt30_pp": np.nan,
            "tau_gt60_pp": np.nan,
            "n_obs": m3_cross["n_obs"],
        },
    ]
    pd.DataFrame(model_rows).to_csv(TAB_DIR / "table_causal_did_models.csv", index=False)

    make_figure3(es_df, model_rows)

    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8")) if METRICS_PATH.exists() else {}
    metrics["causal_did"] = {
        "models": model_rows,
        "twfe_bootstrap": boot_m2,
        "user_fe_all": m3_all,
        "user_fe_cross_site": m3_cross,
        "pre_trend_wald_2016q4_2017q1": {
            "chi2_stat": round(wald_stat, 3),
            "p_value": round(wald_p, 4),
            "df": len(pre_idx),
        },
        "energy_price_jump_aug2017": {
            "rinconada_kwh_change_pct": round(rinc_vol_drop_pct, 2),
            "network_kwh_change_pct": round(net_vol_drop_pct, 2),
            "rinconada_pre_kwh": round(rinc_pre_kwh, 1),
            "rinconada_post_kwh": round(rinc_post_kwh, 1),
        },
        "behavioral_calibration": calib,
        "event_study": es_rows,
    }
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print(
        f"[02_causal_did] M1={b1[0]:.2f}m (SE {se1[0]:.2f}) | "
        f"M2 TWFE={b2[0]:.2f}m (SE {se2[0]:.2f}, Boot 95% CI [{boot_m2['ci_low_95']:.2f}, {boot_m2['ci_high_95']:.2f}]) | "
        f"M3a UserFE={m3_all['tau']:.2f}m | M3b CrossSite={m3_cross['tau']:.2f}m | "
        f"Pre-trend Wald p={wald_p:.3f} | beta_idle={calib['beta_idle_exp_per_usd_hr']:.4f}"
    )


if __name__ == "__main__":
    main()
