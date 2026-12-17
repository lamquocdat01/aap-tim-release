#!/usr/bin/env python3
r"""C2 coverage simulation -- which 95 % interval for R = sum K / sum h keeps
nominal coverage when segments are serially dependent?

Clock: slot t on a 30-min grid covering the corpus span; segment j sits in slot t(j),
calendar day d(j), hour of day hod(j). g_t is a unit-variance Gaussian process on the
grid: white (ARFIMA d = 0), AR(1) phi, or ARFIMA(0,d,0) d in {0.2, 0.4} (long memory),
drawn exactly (Cholesky of the Toeplitz covariance). v_d ~ N(0,1) is a day effect.
Two latent log-intensity families, both calibrated to the reference corpus:
  LN  (log-Gaussian, as specified)  eta_j = b0 + f(hod_j) + s_day v_d + s_x g_t
  ZC  (censored log-Gaussian)       z_j = sqrt(1-w) g_t + sqrt(w) v_d,
      eta_j = b0 + f_c(hod_j) + s_e z_j  if z_j > tau(hod_j), else -inf (nobody in view);
      tau(h) = Phi^-1(1 - q(h)), q(h) the reference fraction of non-zero segments in hour h.
  The ZC family reproduces the on/off runs of a household (long all-zero stretches);
  LN must reach the same zero fraction through a very heavy log-normal tail.
Counts: episodes N_j ~ Poisson(h_j exp(eta_j) / m); each episode emits 1 + Geometric
  alerts with mean m (clustered within segment), so E[K_j | eta_j] = h_j exp(eta_j).
Profiles f, f_c: log pooled rate per hour of day (+0.5 pseudo-alert; f_c over non-zero
  segments only), circular [1/4,1/2,1/4] smoothing, centred.
Estimand (primary): theta_A = sum_j h_j E exp(eta_j) / sum_j h_j for the fixed layout
  (closed form; what every segment-resampling interval targets); secondary theta_B = the
  long-run rate with the 24 hours weighted equally.
Calibration: b0 so that theta_A equals the reference rate; the remaining parameters by grid
  search matching the reference zero-segment fraction, lag-1 and lag-4 ACF of K/h, the
  day share eta^2 and the SD of log K/h over non-zero segments (S0: zero fraction and SD).
Scenarios: S0 i.i.d. (no diurnal, no day effect, white g: A2 true), S1 diurnal+day+white,
  S2 diurnal+day+AR(1) (phi calibrated), S3 +ARFIMA d=0.2, S4 +ARFIMA d=0.4.
Methods: (a) iid bootstrap, (b) circular block b in {2,4,8,16}, (c) day block,
  (d) stationary bootstrap with Politis-White mean block, (e) Newey-West HAC delta method
  (fixed rule; automatic bandwidth; automatic on the log scale), (f) day-cluster-robust
  CI with t(G-1) critical value, linear and log scale. Bootstrap intervals are percentile
  intervals, B resamples, fixed SeedSequence.
Layouts: --layouts csv (times/hours of a per-segment CSV, default the site-1 table written
  by c2_dependence.py) and grid (site-2 design: --grid-days 14 --grid-per-day 24
  --grid-seg-hours 0.5 --grid-start-hour 7); the grid runs reuse the site-1 calibration.
  No site-2 data are read.
"""
import argparse
import concurrent.futures as cf
import io
import json
import math
import os
import sys
import time

import numpy as np
from scipy import stats

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import c2_dependence as D  # noqa: E402

SEED = 20261130
METHODS = ["a_iid", "b_cbb_2", "b_cbb_4", "b_cbb_8", "b_cbb_16", "c_day", "d_sb_pw",
           "e_hac_nw_fixed", "e_hac_nw_auto", "e_hac_nw_auto_log", "f_day_cr_t", "f_day_cr_t_log"]
CLUSTER_MEAN = {"intrusion_replay": 4.0, "intrusion_live": 4.0, "helmet_replay": 2.0, "fall_replay": 2.0}
SPECS = [("S0_iid", "white", (0.0,), False), ("S1_diurnal_day_white", "white", (0.0,), True),
         ("S2_diurnal_day_AR1", "ar1", (0.5, 0.7, 0.8, 0.9, 0.95), True),
         ("S3_diurnal_day_ARFIMA_d0.2", "arfima", (0.2,), True),
         ("S4_diurnal_day_ARFIMA_d0.4", "arfima", (0.4,), True)]
STAT_NAMES = ["zero_frac", "acf1", "acf4", "eta2_day", "sd_log_nonzero"]
STAT_SCALE = np.array([0.05, 0.08, 0.10, 0.08, 0.15])


# ----------------------------------------------------------------------------- layout
def layout_from_csv(path, slot_min):
    rows, chans, _ = D.load_csv(path, r"_(\d{8})_(\d{4})", 7.0)
    lay = D.layout(rows, slot_min)
    lay["hours"] = np.array([r["hours"] for r in rows])
    return lay, rows, chans


def layout_grid(days, per_day, seg_h, start_hour, slot_min):
    spd = int(round(24 * 60 / slot_min))
    s0 = int(round(start_hour * 60 / slot_min))
    slot = np.array([d * spd + s0 + i for d in range(days) for i in range(per_day)])
    hod = np.array([((s0 + i) * slot_min / 60.0) % 24 for d in range(days) for i in range(per_day)])
    day = np.array([d + ((s0 + i) * slot_min) // (24 * 60) for d in range(days) for i in range(per_day)])
    return {"slot": slot - slot.min(), "day": day, "hod": hod, "n_slots": int(slot.max() - slot.min()) + 1,
            "hours": np.full(len(slot), seg_h), "days": [str(d) for d in range(int(day.max()) + 1)],
            "slot_min": slot_min}


def _smooth24(f):
    return 0.25 * np.roll(f, 1) + 0.5 * f + 0.25 * np.roll(f, -1)


def _fill24(f):
    ok = ~np.isnan(f)
    if (~ok).any():
        xs = np.arange(24)
        f[~ok] = np.interp(xs[~ok], np.r_[xs[ok] - 24, xs[ok], xs[ok] + 24], np.r_[f[ok], f[ok], f[ok]])
    return f


def profiles(K, H, hod):
    """f (all segments), f_c (non-zero segments), q (non-zero fraction) per hour."""
    hb = np.floor(hod).astype(int) % 24
    kh = np.bincount(hb, weights=K, minlength=24)
    hh = np.bincount(hb, weights=H, minlength=24)
    nz = K > 0
    hnz = np.bincount(hb, weights=H * nz, minlength=24)
    cnt = np.bincount(hb, minlength=24)
    cnz = np.bincount(hb, weights=nz.astype(float), minlength=24)
    f = np.where(hh > 0, np.log((kh + 0.5) / np.where(hh > 0, hh, 1)), np.nan)
    fc = np.where(hnz > 0, np.log((kh + 0.5) / np.where(hnz > 0, hnz, 1)), np.nan)
    q = np.where(cnt > 0, cnz / np.where(cnt > 0, cnt, 1), np.nan)
    f, fc, q = (_smooth24(_fill24(a)) for a in (f, fc, q))
    return f - f.mean(), fc - fc.mean(), np.clip(q, 0.02, 0.98), float(nz.mean())


# ----------------------------------------------------------------------------- model
def latent_corr(kind, par, n):
    k = np.arange(n, dtype=float)
    if kind == "white":
        return (k == 0).astype(float)
    if kind == "ar1":
        return par ** k
    if kind == "arfima":
        r = np.ones(n)
        for i in range(1, n):
            r[i] = r[i - 1] * (i - 1 + par) / (i - par)
        return r
    raise ValueError(kind)


def chol_factor(kind, par, n):
    r = latent_corr(kind, par, n)
    S = r[np.abs(np.arange(n)[:, None] - np.arange(n)[None, :])]
    return np.linalg.cholesky(S + 1e-10 * np.eye(n))


def seg_terms(sc, lay, prof):
    """Per-segment deterministic terms of a scenario on a layout."""
    hb = np.floor(lay["hod"]).astype(int) % 24
    f, fc, q, qall = prof
    if sc["family"] == "LN":
        fs = f[hb] if sc["diurnal"] else np.zeros(len(hb))
        return {"f": fs, "f24": f if sc["diurnal"] else np.zeros(24)}
    qq = q if sc["diurnal"] else np.full(24, qall)
    fcc = fc if sc["diurnal"] else np.zeros(24)
    tau24 = stats.norm.ppf(1 - qq)
    return {"f": fcc[hb], "tau": tau24[hb], "f24": fcc, "tau24": tau24}


def mean_factor(sc, t, f_key="f", tau_key="tau"):
    """E exp(eta - b0) per segment (or per hour with *24 keys), closed form."""
    if sc["family"] == "LN":
        return np.exp(t[f_key] + 0.5 * (sc["s_x"] ** 2 + sc["s_day"] ** 2))
    s = sc["s_e"]
    return np.exp(t[f_key] + 0.5 * s * s) * stats.norm.cdf(s - t[tau_key])


def set_b0(sc, lay, t, target):
    H = lay["hours"]
    sc["b0"] = math.log(target) - math.log(np.sum(H * mean_factor(sc, t)) / H.sum())
    sc["thA"] = target
    sc["thB"] = float(np.mean(np.exp(sc["b0"]) * mean_factor(sc, t, "f24", "tau24")))
    return sc


def simulate(rng, lay, sc, t, Lc, m, nrep):
    n_slots = lay["n_slots"]
    nd = int(lay["day"].max()) + 1
    g = (Lc @ rng.standard_normal((n_slots, nrep))).T[:, lay["slot"]]
    v = rng.standard_normal((nrep, nd))[:, lay["day"]]
    if sc["family"] == "LN":
        eta = sc["b0"] + t["f"][None, :] + sc["s_day"] * v + sc["s_x"] * g
        mu = lay["hours"][None, :] * np.exp(eta) / m
    else:
        w = sc["w"]
        z = math.sqrt(1 - w) * g + math.sqrt(w) * v
        eta = sc["b0"] + t["f"][None, :] + sc["s_e"] * z
        mu = np.where(z > t["tau"][None, :], lay["hours"][None, :] * np.exp(eta) / m, 0.0)
    N = rng.poisson(np.minimum(mu, 1e7))
    if m > 1:
        extra = rng.negative_binomial(np.maximum(N, 1), 1.0 / m)
        N = N + np.where(N > 0, extra, 0)
    return N.astype(float)


# ----------------------------------------------------------------------------- statistics
def corpus_stats(K, H, day, min_hours):
    keep = H >= min_hours
    rate = K[keep] / H[keep]
    zf = float(np.mean(K == 0))
    nzr = rate[rate > 0]
    sdl = float(np.std(np.log(nzr))) if len(nzr) > 1 else 0.0
    if np.all(rate == rate[0]):
        return [zf, 0.0, 0.0, 0.0, sdl]
    r = D.acf(rate, 4)
    dd = day[keep]
    mu = rate.mean()
    tot = np.sum((rate - mu) ** 2)
    nd = int(dd.max()) + 1
    s = np.bincount(dd, weights=rate, minlength=nd)
    c = np.bincount(dd, minlength=nd)
    ok = c > 0
    bt = np.sum(c[ok] * (s[ok] / c[ok] - mu) ** 2)
    return [zf, float(r[1]), float(r[4]), float(bt / tot), sdl]


def calibrate(rng, lay, prof, target, ref, m, family, name, kind, grid_par, struct, nsim, min_hours):
    best = None
    if family == "LN":
        grid2 = [{"s_x": a, "s_day": b} for a in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5)
                 for b in ((0.0, 0.5, 1.0, 1.5) if struct else (0.0,))]
    else:
        grid2 = [{"s_e": a, "w": b} for a in (0.25, 0.5, 0.75, 1.0, 1.25, 1.5)
                 for b in ((0.0, 0.2, 0.4, 0.6) if struct else (0.0,))]
    wts = np.ones(5) if struct else np.array([1, 0, 0, 0, 1.0])
    for par in grid_par:
        Lc = chol_factor(kind, par, lay["n_slots"])
        for g2 in grid2:
            sc = dict(g2, family=family, name=name, kind=kind, par=par, diurnal=struct)
            t = seg_terms(sc, lay, prof)
            set_b0(sc, lay, t, target)
            K = simulate(rng, lay, sc, t, Lc, m, nsim)
            st = np.array([corpus_stats(k, lay["hours"], lay["day"], min_hours) for k in K]).mean(0)
            dist = float(np.sum(wts * ((st - np.array(ref)) / STAT_SCALE) ** 2))
            if best is None or dist < best[0]:
                best = (dist, sc, st)
    sc = best[1]
    sc["calibration"] = {"distance": best[0], "sim_stats": dict(zip(STAT_NAMES, best[2].tolist())),
                         "ref_stats": dict(zip(STAT_NAMES, ref)), "sims_per_point": nsim}
    return sc


# ----------------------------------------------------------------------------- coverage
def intervals_fast(K, H, day, rng, B):
    n = len(K)
    R = K.sum() / H.sum()
    u = K - R * H
    live = bool(np.any(u != 0))
    out = {"a_iid": D.pct(D.ratio_from_idx(K, H, D.idx_iid(rng, n, B)))}
    for b in (2, 4, 8, 16):
        out["b_cbb_%d" % b] = D.pct(D.ratio_from_idx(K, H, D.idx_block(rng, n, B, b, True)))
    out["c_day"] = D.pct(D.day_resample(rng, K, H, day, B))
    b_sb = D.politis_white(u)[0] if live else 1.0
    out["d_sb_pw"] = D.pct(D.ratio_from_idx(K, H, D.idx_stationary(rng, n, B, b_sb)))
    out["e_hac_nw_fixed"], _ = D.hac_ci(K, H, D.nw_fixed_L(n))
    out["e_hac_nw_auto"], se_a = D.hac_ci(K, H, D.nw_auto_L(u) if live else 1)
    out["e_hac_nw_auto_log"] = D.log_ci(R, se_a, D.Z975)
    lin, lg, _, _, _ = D.day_cr(K, H, day)
    out["f_day_cr_t"], out["f_day_cr_t_log"] = lin, lg
    return out, b_sb


def worker(task):
    lay, prof, sc, m, nrep, B, seed = task
    rng = np.random.default_rng(seed)
    t = seg_terms(sc, lay, prof)
    Lc = chol_factor(sc["kind"], sc["par"], lay["n_slots"])
    K = simulate(rng, lay, sc, t, Lc, m, nrep)
    res = {mt: np.zeros((nrep, 4)) for mt in METHODS}   # cover_A, cover_B, miss_low, rel_width
    blocks, zero = [], 0
    for i, k in enumerate(K):
        zero += int(k.sum() == 0)
        iv, b_sb = intervals_fast(k, lay["hours"], lay["day"], rng, B)
        blocks.append(b_sb)
        for mt in METHODS:
            lo, hi = iv[mt]
            res[mt][i] = (lo <= sc["thA"] <= hi, lo <= sc["thB"] <= hi, sc["thA"] < lo, (hi - lo) / sc["thA"])
    return res, blocks, zero


def run_scenario(ex, lay, prof, sc, m, reps, B, chunk, ss):
    chunks = [chunk] * (reps // chunk) + ([reps % chunk] if reps % chunk else [])
    seeds = ss.spawn(len(chunks))
    scc = {k: v for k, v in sc.items() if k != "calibration"}
    tasks = [(lay, prof, scc, m, c, B, s) for c, s in zip(chunks, seeds)]
    allr = {mt: [] for mt in METHODS}
    blocks, zero = [], 0
    for res, bl, z in ex.map(worker, tasks):
        blocks += bl
        zero += z
        for mt in METHODS:
            allr[mt].append(res[mt])
    N = reps
    mc = 1.959963984540054 * math.sqrt(0.95 * 0.05 / N)
    summ = {}
    for mt in METHODS:
        a = np.vstack(allr[mt])
        cA = float(a[:, 0].mean())
        summ[mt] = {"coverage_A": cA, "coverage_B": float(a[:, 1].mean()),
                    "miss_low_A": float(a[:, 2].mean()), "miss_high_A": float(1 - cA - a[:, 2].mean()),
                    "mc_se": math.sqrt(cA * (1 - cA) / N), "within_mc_of_95": bool(abs(cA - 0.95) <= mc),
                    "median_rel_width": float(np.median(a[:, 3]))}
    return {"reps": N, "boot": B, "mc_band_95": [0.95 - mc, 0.95 + mc], "all_zero_corpora": zero,
            "sb_mean_block_median": float(np.median(blocks)), "methods": summ}


def main(argv=None):
    ap = argparse.ArgumentParser(description="C2 coverage simulation")
    ap.add_argument("--calib-csv", default=os.path.join(HERE, "c2_site1_segments.csv"),
                    help="reference per-segment table for calibration (written by c2_dependence.py)")
    ap.add_argument("--channels", nargs="+", default=["intrusion_replay", "helmet_replay"])
    ap.add_argument("--families", nargs="+", default=["ZC", "LN"], choices=["ZC", "LN"])
    ap.add_argument("--layouts", nargs="+", default=["csv", "grid"], choices=["csv", "grid"])
    ap.add_argument("--layout-csv", help="segment layout for 'csv' (default = --calib-csv)")
    ap.add_argument("--grid-days", type=int, default=14)
    ap.add_argument("--grid-per-day", type=int, default=24)
    ap.add_argument("--grid-seg-hours", type=float, default=0.5)
    ap.add_argument("--grid-start-hour", type=float, default=7.0)
    ap.add_argument("--grid-scenarios", nargs="+", default=["S0_iid", "S2_diurnal_day_AR1", "S4_diurnal_day_ARFIMA_d0.4"])
    ap.add_argument("--slot-min", type=int, default=30)
    ap.add_argument("--min-hours", type=float, default=0.1)
    ap.add_argument("--reps", type=int, default=1500)
    ap.add_argument("--reps-grid", type=int, default=1000)
    ap.add_argument("--chunk", type=int, default=125)
    ap.add_argument("--boot", type=int, default=499)
    ap.add_argument("--calib-sims", type=int, default=100)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out", default=os.path.join(HERE, "c2_coverage_sim.json"))
    args = ap.parse_args(argv)
    t_start = time.time()
    lay_ref, rows, _ = layout_from_csv(args.calib_csv, args.slot_min)
    lay_csv = lay_ref if not args.layout_csv else layout_from_csv(args.layout_csv, args.slot_min)[0]
    lay_grid = layout_grid(args.grid_days, args.grid_per_day, args.grid_seg_hours, args.grid_start_hour, args.slot_min)
    root = np.random.SeedSequence(args.seed)
    out = {"check": "C2 coverage simulation", "seed": args.seed, "numpy": np.__version__,
           "calib_csv": os.path.abspath(args.calib_csv), "cluster_mean": CLUSTER_MEAN, "methods": METHODS,
           "model": __doc__.strip(), "layouts": {
               "csv": {"segments": int(len(lay_csv["hours"])), "days": len(lay_csv["days"]),
                       "hours": float(lay_csv["hours"].sum()), "n_slots": lay_csv["n_slots"]},
               "grid": {"segments": int(len(lay_grid["hours"])), "days": len(lay_grid["days"]),
                        "hours": float(lay_grid["hours"].sum()), "n_slots": lay_grid["n_slots"],
                        "design": "%d days x %d segments x %.2f h from %.1f h" % (
                            args.grid_days, args.grid_per_day, args.grid_seg_hours, args.grid_start_hour)}},
           "channels": {}}
    with cf.ProcessPoolExecutor(max_workers=args.workers) as ex:
        for ci, ch in enumerate(args.channels):
            K = np.array([r[ch] for r in rows], float)
            H = lay_ref["hours"]
            target = float(K.sum() / H.sum())
            prof = profiles(K, H, lay_ref["hod"])
            ref = corpus_stats(K, H, lay_ref["day"], args.min_hours)
            m = CLUSTER_MEAN.get(ch, 2.0)
            print("channel %s: R=%.4f ref %s" % (ch, target, dict(zip(STAT_NAMES, np.round(ref, 3)))), flush=True)
            och = {"reference_rate": target, "reference_stats": dict(zip(STAT_NAMES, ref)), "cluster_mean": m,
                   "profiles": {"f_log": prof[0].tolist(), "f_c_log": prof[1].tolist(), "q_nonzero": prof[2].tolist()},
                   "families": {}}
            for fi, fam in enumerate(args.families):
                ss = root.spawn(1)[0]
                rng_cal = np.random.default_rng(ss.spawn(1)[0])
                ofam = {}
                for name, kind, grid, struct in SPECS:
                    t0 = time.time()
                    sc = calibrate(rng_cal, lay_ref, prof, target, ref, m, fam, name, kind, grid, struct,
                                   args.calib_sims, args.min_hours)
                    cal = sc["calibration"]
                    ent = {"params": {k: v for k, v in sc.items() if k not in ("calibration",)},
                           "calibration": cal, "layouts": {}}
                    for lname, lay, reps in (("csv", lay_csv, args.reps), ("grid", lay_grid, args.reps_grid)):
                        if lname not in args.layouts or (lname == "grid" and name not in args.grid_scenarios):
                            continue
                        scl = dict(sc)
                        set_b0(scl, lay, seg_terms(scl, lay, prof), target)
                        r = run_scenario(ex, lay, prof, scl, m, reps, args.boot, args.chunk, ss.spawn(1)[0])
                        r["b0"], r["thA"], r["thB"] = scl["b0"], scl["thA"], scl["thB"]
                        ent["layouts"][lname] = r
                        print("  %s %-27s %-4s %4.0fs " % (fam, name, lname, time.time() - t0) + " ".join(
                            "%s=%.3f" % (mt.split("_", 1)[1], r["methods"][mt]["coverage_A"]) for mt in METHODS),
                            flush=True)
                    print("     calib %s sim=%s" % ({k: v for k, v in ent["params"].items() if k in ("par", "s_x", "s_day", "s_e", "w")},
                                                    {k: round(v, 3) for k, v in cal["sim_stats"].items()}), flush=True)
                    ofam[name] = ent
                och["families"][fam] = ofam
            out["channels"][ch] = och
    out["runtime_s"] = time.time() - t_start
    out["args"] = vars(args)
    with io.open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False, default=float)
    print("wrote %s (%.0f s)" % (args.out, out["runtime_s"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
