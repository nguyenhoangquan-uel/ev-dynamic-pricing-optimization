"""
03_analysis/03_optimise_tariff.py
Coupled Dynamic Time-of-Use (TOU) Energy & Peak Overstay Penalty Optimization
for the City of Palo Alto (53 Level 2 ports across 8 municipal sites, 2019 baseline).

Evaluates 5 Tariff Benchmarks:
  B0  : Status Quo 2019 ($0.23/kWh flat, $2.00/hr overstay after 30m on 7 sites, Rinconada exempt)
  B1  : Close Rinconada Loophole Only (extend $2.00/hr after 30m to Rinconada)
  B2  : Pure TOU Energy Pricing Only (optimize p_peak, p_off; keep status-quo overstay)
  B3  : Pure Peak Overstay Redesign Only (flat $0.23/kWh; optimize phi_peak, g_peak, phi_off=0, all 8 sites)
  OPT : Joint Dynamic TOU + Peak Overstay Tariff (recommended global optimum via SLSQP + grid check)

Produces:
  - 04_output/figures/fig4_tariff_optimization.png
  - 04_output/tables/table_tariff_benchmarks.csv
  - 04_output/tables/table_site_counterfactual_opt.csv
  - Updates 04_output/metrics.json
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "04_output"
FIG_DIR = OUT_DIR / "figures"
TAB_DIR = OUT_DIR / "tables"
METRICS_PATH = OUT_DIR / "metrics.json"

# Economic & engineering cost parameters (CPAU FY 2020-2021 benchmarks)
P0_FLAT = 0.23           # 2019 flat energy tariff ($/kWh)
PHI0_TREATED = 2.00      # 2019 treated overstay rate ($/hr)
G0_TREATED = 30.0        # 2019 treated grace period (min)
C_ELEC_PEAK = 0.145      # CPAU/CAISO wholesale peak electricity cost ($/kWh, 08:00-19:00)
C_ELEC_OFF = 0.085       # CPAU/CAISO wholesale off-peak electricity cost ($/kWh, 20:00-07:00)
PROC_FEE_RATE = 0.03     # ChargePoint / payment card processing fee (3.0% of gross revenue)
FIXED_OM_PER_PORT = 950.0  # Annual network + warranty + field O&M per port ($/port/yr, CMR #8020)
V_CONG_USD_HR = 1.50     # Municipal shadow value of freed peak port-hour ($/port-hr)
EPS_OWN = -0.35          # Own-price elasticity of EV charging energy demand
EPS_CROSS = 0.12         # Cross-period peak <-> off-peak load-shifting elasticity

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


def erlang_b(A: float, m: int) -> float:
    """Exact recursive Erlang-B blocking probability for offered load A and m ports."""
    if A <= 0 or m <= 0:
        return 0.0
    b = 1.0
    for k in range(1, m + 1):
        b = (A * b) / (k + A * b)
    return float(b)


def invert_erlang_b_offered_load(util_frac: float, m: int) -> float:
    """Recover offered load A from observed utilization u = A*(1 - B(A,m))/m via bisection."""
    target_carried = max(1e-6, min(util_frac * m, m - 1e-4))
    lo, hi = 1e-5, m * 5.0
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        carried = mid * (1.0 - erlang_b(mid, m))
        if carried < target_carried:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


class TariffSimulator:
    """Vectorized structural simulator over all 2019 L2 sessions and 8 municipal sites."""

    def __init__(self, df19: pd.DataFrame, occ_sites: dict, beta_idle: float,
                 gamma_idle: float = None, eps_own: float = EPS_OWN,
                 eps_cross: float = EPS_CROSS, c_peak: float = C_ELEC_PEAK,
                 c_off: float = C_ELEC_OFF, decay_mode: str = "exp"):
        self.beta_idle = beta_idle
        self.gamma_idle = gamma_idle
        self.eps_own = eps_own
        self.eps_cross = eps_cross
        self.c_peak = c_peak
        self.c_off = c_off
        self.decay_mode = decay_mode

        self.n_ports = sum(s["ports"] for s in occ_sites.values())
        self.fixed_om = self.n_ports * FIXED_OM_PER_PORT

        self.site_arr = df19["site"].values
        self.treated_arr = df19["treated"].values.astype(bool)
        self.peak_arr = df19["is_peak_hour"].values.astype(bool)
        self.overnight_arr = df19["is_overnight"].values.astype(bool)
        self.kwh_arr = df19["kwh"].values.astype(float)
        self.chg_arr = df19["chg_min"].values.astype(float)
        self.idle_2019 = df19["idle_min"].values.astype(float)
        self.fee_2019 = df19["fee"].values.astype(float)
        self.overstay_2019 = df19["overstay_fee_est"].values.astype(float)

        # Calibrate empirical billing capture ratio on 2019 treated sessions
        theoretical_2019_ov = np.where(
            self.treated_arr,
            np.maximum(0.0, self.idle_2019 - G0_TREATED) / 60.0 * PHI0_TREATED,
            0.0,
        )
        self.capture_ratio = float(
            self.overstay_2019.sum() / max(theoretical_2019_ov.sum(), 1.0)
        )

        # Recover latent unpenalized idle time I_free for every 2019 session
        if decay_mode == "exp":
            inv_factor = np.exp(self.beta_idle * PHI0_TREATED)
        else:
            inv_factor = (1.0 + PHI0_TREATED) ** self.gamma_idle

        self.idle_free = np.where(
            self.treated_arr,
            np.minimum(self.idle_2019, G0_TREATED)
            + np.maximum(0.0, self.idle_2019 - G0_TREATED) * inv_factor,
            self.idle_2019,
        )

        # Precompute site-level baseline Erlang-B peak parameters
        self.sites = sorted(occ_sites.keys())
        self.site_masks = {s: (self.site_arr == s) for s in self.sites}
        self.site_peak_masks = {s: (self.site_arr == s) & self.peak_arr for s in self.sites}
        self.site_ports = {s: occ_sites[s]["ports"] for s in self.sites}
        self.site_base_A = {}
        self.site_base_B = {}
        self.site_base_service_min = {}
        for s in self.sites:
            m = self.site_ports[s]
            u = occ_sites[s]["util_wkday_peak_pct"] / 100.0
            A0 = invert_erlang_b_offered_load(u, m)
            self.site_base_A[s] = A0
            self.site_base_B[s] = erlang_b(A0, m)
            pm = self.site_peak_masks[s]
            self.site_base_service_min[s] = float(
                np.mean(self.chg_arr[pm] + self.idle_2019[pm])
            )

        # Baseline peak idle port-hours (session-summed)
        self.base_peak_idle_hrs = float(self.idle_2019[self.peak_arr].sum() / 60.0)
        self.base_rinc_idle_min = float(self.idle_2019[~self.treated_arr].mean())

    def _decay_factor(self, phi: np.ndarray) -> np.ndarray:
        if self.decay_mode == "exp":
            return np.exp(-self.beta_idle * phi)
        return (1.0 + phi) ** (-self.gamma_idle)

    def evaluate(
        self,
        p_peak: float,
        p_off: float,
        phi_peak: float,
        phi_off: float,
        g_peak: float,
        include_rinconada: bool = True,
        g_off: float = 30.0,
    ) -> dict:
        # 1. Assign per-session overstay rate and grace period
        phi_s = np.where(self.peak_arr, phi_peak, phi_off)
        g_s = np.where(self.peak_arr, g_peak, g_off)
        if not include_rinconada:
            phi_s = np.where(self.treated_arr, phi_s, 0.0)

        # 2. Counterfactual idle duration
        idle_cf = np.minimum(self.idle_free, g_s) + np.maximum(0.0, self.idle_free - g_s) * self._decay_factor(phi_s)
        billable_ov_hrs = np.maximum(0.0, idle_cf - g_s) / 60.0
        ov_rev_session = billable_ov_hrs * phi_s * self.capture_ratio

        # 3. TOU Energy demand response (own-price + cross-period load shifting)
        mult_peak_price = ((p_peak / P0_FLAT) ** self.eps_own) * ((p_off / P0_FLAT) ** self.eps_cross)
        mult_off_price = ((p_off / P0_FLAT) ** self.eps_own) * ((p_peak / P0_FLAT) ** self.eps_cross)

        # 4. Site-level Erlang-B congestion recapture of displaced peak arrivals
        kwh_peak_total = 0.0
        kwh_off_total = 0.0
        ov_rev_total = 0.0
        peak_idle_hrs_total = 0.0
        weighted_block_before = 0.0
        weighted_block_after = 0.0
        total_peak_sessions = 0
        site_details = []

        for s in self.sites:
            pm = self.site_peak_masks[s]
            om = self.site_masks[s] & (~self.peak_arr)
            n_p = int(pm.sum())
            total_peak_sessions += n_p

            mean_serv_cf = float(np.mean(self.chg_arr[pm] + idle_cf[pm]))
            serv_ratio = mean_serv_cf / self.site_base_service_min[s]
            # Offered peak load scales with price demand & service time ratio
            A_cf = self.site_base_A[s] * mult_peak_price * serv_ratio
            B0 = self.site_base_B[s]
            B_cf = erlang_b(A_cf, self.site_ports[s])
            # Recapture multiplier relative to baseline carried traffic
            recap_mult = (1.0 - B_cf) / max(1.0 - B0, 1e-6)
            eff_peak_mult = mult_peak_price * recap_mult

            q_p = float(self.kwh_arr[pm].sum()) * eff_peak_mult
            q_o = float(self.kwh_arr[om].sum()) * mult_off_price
            ov_s = float(ov_rev_session[pm].sum()) * eff_peak_mult + float(ov_rev_session[om].sum()) * mult_off_price
            pk_idle_s = float(idle_cf[pm].sum() / 60.0) * eff_peak_mult

            kwh_peak_total += q_p
            kwh_off_total += q_o
            ov_rev_total += ov_s
            peak_idle_hrs_total += pk_idle_s
            weighted_block_before += B0 * n_p
            weighted_block_after += B_cf * n_p

            site_details.append({
                "site": s,
                "ports": self.site_ports[s],
                "base_mean_idle_min": round(float(self.idle_2019[self.site_masks[s]].mean()), 2),
                "cf_mean_idle_min": round(float(idle_cf[self.site_masks[s]].mean()), 2),
                "base_peak_block_pct": round(B0 * 100.0, 2),
                "cf_peak_block_pct": round(B_cf * 100.0, 2),
                "kwh_total": round(q_p + q_o, 1),
                "energy_rev_usd": round(p_peak * q_p + p_off * q_o, 2),
                "overstay_rev_usd": round(ov_s, 2),
            })

        # 5. Financial P&L
        energy_rev = p_peak * kwh_peak_total + p_off * kwh_off_total
        gross_rev = energy_rev + ov_rev_total
        elec_cost = self.c_peak * kwh_peak_total + self.c_off * kwh_off_total
        proc_cost = PROC_FEE_RATE * gross_rev
        total_opex = elec_cost + proc_cost + self.fixed_om
        net_surplus = gross_rev - total_opex
        ocr = gross_rev / total_opex

        total_kwh = kwh_peak_total + kwh_off_total
        avg_energy_price = energy_rev / max(total_kwh, 1.0)
        peak_idle_reduction_pct = (
            (self.base_peak_idle_hrs - peak_idle_hrs_total) / self.base_peak_idle_hrs * 100.0
        )
        freed_peak_hrs = self.base_peak_idle_hrs - peak_idle_hrs_total
        rinc_mean_idle = float(idle_cf[~self.treated_arr].mean())
        overnight_ov_rev = float(ov_rev_session[self.overnight_arr].sum()) * mult_off_price

        # Social-financial welfare objective: Net Operating Surplus + Monetized Peak Congestion Relief
        welfare_obj = net_surplus + V_CONG_USD_HR * freed_peak_hrs

        return {
            "p_peak": round(float(p_peak), 4),
            "p_off": round(float(p_off), 4),
            "phi_peak": round(float(phi_peak), 2),
            "phi_off": round(float(phi_off), 2),
            "g_peak": round(float(g_peak), 1),
            "include_rinconada": bool(include_rinconada),
            "total_kwh": round(float(total_kwh), 1),
            "kwh_peak": round(float(kwh_peak_total), 1),
            "kwh_off": round(float(kwh_off_total), 1),
            "avg_energy_price": round(float(avg_energy_price), 4),
            "energy_rev_usd": round(float(energy_rev), 2),
            "overstay_rev_usd": round(float(ov_rev_total), 2),
            "overnight_overstay_rev_usd": round(float(overnight_ov_rev), 2),
            "gross_rev_usd": round(float(gross_rev), 2),
            "elec_cost_usd": round(float(elec_cost), 2),
            "proc_cost_usd": round(float(proc_cost), 2),
            "fixed_om_usd": round(float(self.fixed_om), 2),
            "total_opex_usd": round(float(total_opex), 2),
            "net_surplus_usd": round(float(net_surplus), 2),
            "ocr": round(float(ocr), 4),
            "peak_idle_hrs": round(float(peak_idle_hrs_total), 1),
            "freed_peak_hrs": round(float(freed_peak_hrs), 1),
            "peak_idle_reduction_pct": round(float(peak_idle_reduction_pct), 2),
            "rinc_mean_idle_min": round(float(rinc_mean_idle), 2),
            "mean_peak_block_before_pct": round(weighted_block_before / total_peak_sessions * 100.0, 2),
            "mean_peak_block_after_pct": round(weighted_block_after / total_peak_sessions * 100.0, 2),
            "welfare_obj_usd": round(float(welfare_obj), 2),
            "site_details": site_details,
        }


def solve_optimal_tariff(sim: TariffSimulator, grace_candidates=(15.0, 20.0, 25.0, 30.0),
                         max_avg_price=0.29, min_idle_red_pct=35.0, min_ocr=1.10, max_rinc_idle=22.0):
    """Solve constrained nonlinear program via SLSQP + discrete grid verification across grace periods."""
    best = None
    for g in grace_candidates:
        def neg_obj(x):
            res = sim.evaluate(x[0], x[1], x[2], 0.0, g, include_rinconada=True)
            return -res["welfare_obj_usd"]

        constraints = [
            # C1a: Peak idle reduction >= 35.0%
            {"type": "ineq", "fun": lambda x, g=g: sim.evaluate(x[0], x[1], x[2], 0.0, g, True)["peak_idle_reduction_pct"] - min_idle_red_pct},
            # C1b: Rinconada mean idle <= 22.0 min
            {"type": "ineq", "fun": lambda x, g=g: max_rinc_idle - sim.evaluate(x[0], x[1], x[2], 0.0, g, True)["rinc_mean_idle_min"]},
            # C2: OCR >= 1.10
            {"type": "ineq", "fun": lambda x, g=g: sim.evaluate(x[0], x[1], x[2], 0.0, g, True)["ocr"] - min_ocr},
            # C3a: Volume-weighted avg energy price <= $0.29/kWh
            {"type": "ineq", "fun": lambda x, g=g: max_avg_price - sim.evaluate(x[0], x[1], x[2], 0.0, g, True)["avg_energy_price"]},
            # C3b: Meaningful TOU spread p_peak - p_off >= $0.06/kWh
            {"type": "ineq", "fun": lambda x: x[0] - x[1] - 0.06},
        ]
        bounds = [(0.24, 0.36), (0.14, 0.24), (2.00, 5.50)]
        for x0 in [(0.31, 0.20, 3.00), (0.30, 0.21, 3.50)]:
            sol = minimize(neg_obj, x0, method="SLSQP", bounds=bounds, constraints=constraints,
                           options={"ftol": 1e-4, "maxiter": 80})
            p_pk = round(float(sol.x[0]), 2)
            p_of = round(float(sol.x[1]), 2)
            phi_pk = round(float(sol.x[2]) * 4.0) / 4.0
            # Check local rounded neighborhood to guarantee exact discrete feasibility
            for dp in (-0.01, 0.0, 0.01):
                for dphi in (-0.25, 0.0, 0.25):
                    cp = round(min(max(p_pk + dp, 0.24), 0.36), 2)
                    cphi = round(min(max(phi_pk + dphi, 2.00), 5.50) * 4.0) / 4.0
                    cand = sim.evaluate(cp, p_of, cphi, 0.0, g, include_rinconada=True)
                    feasible = (
                        cand["peak_idle_reduction_pct"] >= min_idle_red_pct
                        and cand["rinc_mean_idle_min"] <= max_rinc_idle
                        and cand["ocr"] >= min_ocr
                        and cand["avg_energy_price"] <= max_avg_price + 1e-4
                        and (cp - p_of) >= 0.059
                    )
                    if feasible and (best is None or cand["welfare_obj_usd"] > best["welfare_obj_usd"]):
                        best = cand
    return best


def make_figure4(sim: TariffSimulator, opt: dict, benchmarks: list):
    """Figure 4: (A) Pigouvian/Laffer Overstay Fee Curve, (B) 5-Benchmark Comparison."""
    phis = np.linspace(0.0, 6.0, 25)
    idle_reds = []
    ov_revs = []
    for phi in phis:
        r = sim.evaluate(opt["p_peak"], opt["p_off"], float(phi), 0.0, opt["g_peak"], include_rinconada=True)
        idle_reds.append(r["peak_idle_reduction_pct"])
        ov_revs.append(r["overstay_rev_usd"] / 1000.0)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 4.0), gridspec_kw={"width_ratios": [1.1, 1.25]})

    ax1.plot(phis, idle_reds, color="#1f4e79", lw=2.3, marker="o", ms=3.5, label="Peak Idle Port-Hr Reduction (%)")
    ax1.axhline(35.0, color="#7f8c8d", ls=":", lw=1.0, label="C1 Target (>=35% reduction)")
    ax1.axvline(opt["phi_peak"], color="#1e8449", ls="--", lw=1.4, label=f"Optimal phi* = ${opt['phi_peak']:.2f}/hr")
    ax1.set_xlabel("Peak Overstay Penalty Rate ($/hour)")
    ax1.set_ylabel("Peak Idle Port-Hour Reduction (%)", color="#1f4e79")
    ax1.set_title(f"A. Pigouvian Laffer Curve (Grace = {int(opt['g_peak'])} min)")
    ax1.grid(axis="y", alpha=0.25)

    ax1_r = ax1.twinx()
    ax1_r.plot(phis, ov_revs, color="#d35400", lw=2.0, ls="--", marker="s", ms=3.2, label="Overstay Penalty Revenue ($k/yr)")
    ax1_r.spines["top"].set_visible(False)
    ax1_r.set_ylabel("Overstay Penalty Revenue ($ thousands/yr)", color="#d35400")

    l1, lb1 = ax1.get_legend_handles_labels()
    l2, lb2 = ax1_r.get_legend_handles_labels()
    ax1.legend(l1 + l2, lb1 + lb2, loc="lower right", fontsize=7.0, frameon=True, facecolor="white")

    # Panel B: 5-Benchmark grouped bar
    names = [b["short_name"] for b in benchmarks]
    surplus = [b["net_surplus_usd"] / 1000.0 for b in benchmarks]
    idle_r = [b["peak_idle_reduction_pct"] for b in benchmarks]
    x = np.arange(len(names))
    w = 0.36

    bars1 = ax2.bar(x - w / 2, surplus, width=w, color=["#95a5a6", "#5dade2", "#2e86c1", "#e67e22", "#1e8449"],
                    label="Annual Net Operating Surplus ($k)")
    ax2.set_ylabel("Annual Net Operating Surplus ($k/yr)", color="#1b2631")
    ax2.set_xticks(x)
    ax2.set_xticklabels(names, fontsize=7.8)
    ax2.set_title("B. Five-Policy Tariff Benchmark Comparison")
    ax2.grid(axis="y", alpha=0.25)

    ax2_r = ax2.twinx()
    ax2_r.plot(x + w / 2, idle_r, color="#c0392b", lw=2.0, marker="D", ms=5.5, label="Peak Idle Reduction (%)")
    ax2_r.spines["top"].set_visible(False)
    ax2_r.set_ylabel("Peak Idle Port-Hr Reduction (%)", color="#c0392b")
    ax2_r.set_ylim(-5, max(idle_r) + 15)

    for b, val in zip(bars1, surplus):
        ax2.text(b.get_x() + b.get_width() / 2, val + 0.8, f"${val:.1f}k", ha="center", fontsize=7.2, fontweight="bold")

    l3, lb3 = ax2.get_legend_handles_labels()
    l4, lb4 = ax2_r.get_legend_handles_labels()
    ax2.legend(l3 + l4, lb3 + lb4, loc="upper left", fontsize=7.2, frameon=True, facecolor="white")

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig4_tariff_optimization.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    TAB_DIR.mkdir(parents=True, exist_ok=True)

    df19 = pd.read_csv(OUT_DIR / "clean_2019_l2.csv", parse_dates=["start_dt", "end_dt"])
    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    beta_idle = metrics["causal_did"]["behavioral_calibration"]["beta_idle_exp_per_usd_hr"]
    occ_sites = metrics["descriptive"]["minute_grid_2019"]["sites"]

    sim = TariffSimulator(df19, occ_sites, beta_idle=beta_idle)

    # B0: Status Quo 2019
    b0 = sim.evaluate(P0_FLAT, P0_FLAT, PHI0_TREATED, PHI0_TREATED, G0_TREATED, include_rinconada=False)
    b0["policy"] = "B0: Status Quo 2019"
    b0["short_name"] = "B0:\nStatus Quo"

    # B1: Close Rinconada Exemption Only
    b1 = sim.evaluate(P0_FLAT, P0_FLAT, PHI0_TREATED, PHI0_TREATED, G0_TREATED, include_rinconada=True)
    b1["policy"] = "B1: Rinconada Parity Only"
    b1["short_name"] = "B1:\nRinc. Parity"

    # B2: Pure TOU Energy Pricing Only (keep status-quo overstay)
    # Optimize p_peak, p_off subject to avg_price <= 0.28 and spread >= 0.06
    best_b2 = None
    for pp in np.arange(0.26, 0.35, 0.01):
        for po in np.arange(0.15, 0.23, 0.01):
            if pp - po < 0.06:
                continue
            cand = sim.evaluate(round(pp, 2), round(po, 2), PHI0_TREATED, PHI0_TREATED, G0_TREATED, include_rinconada=False)
            if cand["avg_energy_price"] <= 0.29 and (best_b2 is None or cand["welfare_obj_usd"] > best_b2["welfare_obj_usd"]):
                best_b2 = cand
    b2 = best_b2
    b2["policy"] = "B2: Pure TOU Energy Only"
    b2["short_name"] = "B2:\nPure TOU"

    # B3: Pure Peak Overstay Redesign Only (flat $0.23/kWh, phi_off=0, Rinconada included)
    best_b3 = None
    for g in (15.0, 20.0, 25.0, 30.0):
        for phi in np.arange(2.0, 5.25, 0.25):
            cand = sim.evaluate(P0_FLAT, P0_FLAT, float(phi), 0.0, g, include_rinconada=True)
            if cand["peak_idle_reduction_pct"] >= 35.0 and cand["rinc_mean_idle_min"] <= 22.0:
                if best_b3 is None or cand["welfare_obj_usd"] > best_b3["welfare_obj_usd"]:
                    best_b3 = cand
    b3 = best_b3
    b3["policy"] = "B3: Peak Overstay Redesign Only"
    b3["short_name"] = "B3:\nOverstay Only"

    # OPT: Joint Dynamic TOU + Peak Overstay Optimization
    opt = solve_optimal_tariff(sim)
    opt["policy"] = "OPT: Joint Dynamic TOU + Peak Overstay"
    opt["short_name"] = "OPT:\nJoint Dynamic"

    benchmarks = [b0, b1, b2, b3, opt]
    for b in benchmarks:
        b["delta_surplus_vs_b0"] = round(b["net_surplus_usd"] - b0["net_surplus_usd"], 2)
        b["delta_rev_vs_b0"] = round(b["gross_rev_usd"] - b0["gross_rev_usd"], 2)

    # Save tables (excluding nested site_details for clean CSV)
    tab_rows = [{k: v for k, v in b.items() if k != "site_details"} for b in benchmarks]
    pd.DataFrame(tab_rows).to_csv(TAB_DIR / "table_tariff_benchmarks.csv", index=False)
    pd.DataFrame(opt["site_details"]).to_csv(TAB_DIR / "table_site_counterfactual_opt.csv", index=False)

    make_figure4(sim, opt, benchmarks)

    metrics["optimization"] = {
        "parameters": {
            "c_elec_peak": C_ELEC_PEAK,
            "c_elec_off": C_ELEC_OFF,
            "proc_fee_rate": PROC_FEE_RATE,
            "fixed_om_per_port": FIXED_OM_PER_PORT,
            "v_cong_usd_hr": V_CONG_USD_HR,
            "eps_own": EPS_OWN,
            "eps_cross": EPS_CROSS,
            "capture_ratio_2019": round(sim.capture_ratio, 4),
        },
        "benchmarks": tab_rows,
        "optimal_policy": opt,
    }
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    print(
        f"[03_optimise_tariff] B0 Surplus=${b0['net_surplus_usd']:,.0f} (OCR={b0['ocr']:.2f}) | "
        f"OPT (p_pk=${opt['p_peak']:.2f}, p_off=${opt['p_off']:.2f}, phi_pk=${opt['phi_peak']:.2f}/hr, g={opt['g_peak']:.0f}m, phi_off=$0) -> "
        f"Surplus=${opt['net_surplus_usd']:,.0f} (+${opt['delta_surplus_vs_b0']:,.0f}, OCR={opt['ocr']:.2f}), "
        f"Peak Idle -{opt['peak_idle_reduction_pct']:.1f}%, Rinc Idle={opt['rinc_mean_idle_min']:.1f}m"
    )


if __name__ == "__main__":
    main()
