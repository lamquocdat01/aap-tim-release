#!/usr/bin/env python3
r"""C2 (R1.3 / R3.2) -- temporal dependence of per-segment alert rates and
interval methods for the pooled ratio rate R = sum(K_j) / sum(h_j).

Inputs (read-only)
  site 1 (default): scripts/theory_checks/_common.py -> load_insitu() (runs/m1)
      replay counts per checker; deployed_per_segment() for the live intrusion
      alerts (live_alert_index_*.csv). Start time from the file name
      HOM_YYYYMMDD_HHMM (site clock, UTC+7).
  any site (e.g. site 2 after the corpus closes): --segments-csv FILE with
      columns seg,start,hours,<one column per channel>; start = ISO time or
      empty (then parsed from the name with --name-regex).
Outputs
  --out JSON (default analysis/c2_dependence.json) and --seg-out CSV (the
  per-segment table actually analysed, so the run can be repeated without the
  measurement tree).

Parts
  1. ACF of K_j/h_j up to lag 48: (i) in segment (time) order, (ii) on the
     30-min clock grid with gaps left missing (lag 48 = 24 h), (iii) ranks.
     Ljung-Box Q(m), m in {6,12,24,48}, chi-square and permutation p-values.
     Diurnal / day structure: pooled rate per hour of day and per calendar day,
     Kruskal-Wallis by 6-h period and by day, eta^2 of 24 hour bins and of day.
     Effective sample size n_eff = n * gamma(0) / LRV for the rate and for the
     ratio-estimator influence series u_j = K_j - R h_j.
  2. 95 % intervals for R: (a) i.i.d. segment bootstrap, (b) moving and
     circular block bootstrap, b in {2,4,8,16}, (c) day-block bootstrap,
     (d) stationary bootstrap (Politis-Romano 1994) with the Politis-White
     (2004; Patton-Politis-White 2009) automatic mean block length on u_j,
     (e) Newey-West HAC delta-method CI (Bartlett; NW-1994 fixed rule and
     NW-1994 automatic bandwidth; also on the log scale), (f) day-cluster-robust
     CI with the small-G t(G-1) critical value (linear and log scale).
     Bootstrap intervals are percentile intervals, B = --boot.
numpy + scipy only. Fixed seed.
"""
import argparse
import csv
import datetime as dt
import io
import json
import math
import os
import re
import sys

import numpy as np
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_TC = os.path.normpath(os.path.join(HERE, "..", "..", "scripts", "theory_checks"))
SEED = 20261129
SITE1_CHANNELS = [("intrusion_replay", "IntrusionChecker", "replay"),
                  ("intrusion_live", "intrusion", "live"),
                  ("helmet_replay", "HelmetChecker", "replay"),
                  ("fall_replay", "FallChecker", "replay")]
Z975 = 1.959963984540054


# ----------------------------------------------------------------------------- data
def parse_start(seg, regex, tzh):
    m = re.search(regex, seg)
    if not m:
        raise SystemExit("cannot parse start time from %r" % seg)
    d, hm = m.group(1), m.group(2)
    return dt.datetime(int(d[:4]), int(d[4:6]), int(d[6:8]), int(hm[:2]), int(hm[2:4]),
                       tzinfo=dt.timezone(dt.timedelta(hours=tzh)))


def load_site1(tc_dir, meas, live_index, regex, tzh):
    """Site-1 table through _common.py (imported read-only, no bytecode)."""
    sys.dont_write_bytecode = True
    if meas:
        os.environ["AAP_MEAS"] = meas
    sys.path.insert(0, tc_dir)
    try:
        import _common as C
    finally:
        sys.path.pop(0)
    if live_index:
        C.LIVE_INDEX = live_index
    ins = C.load_insitu()
    segs = sorted(ins["hours"], key=lambda s: parse_start(s, regex, tzh))
    dep = C.deployed_per_segment(segs, ins["hours"])
    rows = []
    for s in segs:
        r = {"seg": s, "start": parse_start(s, regex, tzh).isoformat(), "hours": ins["hours"][s]}
        for name, key, src in SITE1_CHANNELS:
            r[name] = int(dep[s].get(key, 0)) if src == "live" else int((ins["per_seg"][s] or {}).get(key, 0))
        rows.append(r)
    prov = C.provenance([os.path.join(C.RUNS_M1, s + ".json") for s in segs[:1]] + [C.LIVE_INDEX])
    src = {"loader": "_common.load_insitu + deployed_per_segment", "meas": C.MEAS,
           "live_index": C.LIVE_INDEX, "provenance_sample": prov}
    return rows, [c[0] for c in SITE1_CHANNELS], src


def load_csv(path, regex, tzh):
    with io.open(path, encoding="utf-8", newline="") as fh:
        rd = csv.DictReader(fh)
        chans = [c for c in rd.fieldnames if c not in ("seg", "start", "hours")]
        rows = []
        for r in rd:
            st = r.get("start") or parse_start(r["seg"], regex, tzh).isoformat()
            row = {"seg": r["seg"], "start": st, "hours": float(r["hours"])}
            for c in chans:
                row[c] = int(float(r[c]))
            rows.append(row)
    rows.sort(key=lambda r: dt.datetime.fromisoformat(r["start"]))
    return rows, chans, {"loader": "csv", "path": os.path.abspath(path)}


def write_seg_csv(path, rows, chans):
    with io.open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["seg", "start", "hours"] + chans)
        for r in rows:
            w.writerow([r["seg"], r["start"], "%.6f" % r["hours"]] + [r[c] for c in chans])


def layout(rows, slot_min=30):
    """Clock structure: slot index on a slot_min grid from the first slot,
    calendar-day index, hour of day."""
    st = [dt.datetime.fromisoformat(r["start"]) for r in rows]
    t0 = st[0].replace(minute=(st[0].minute // slot_min) * slot_min, second=0, microsecond=0)
    slot = np.array([int((s - t0).total_seconds() // (60 * slot_min)) for s in st])
    days = sorted({s.date() for s in st})
    day = np.array([days.index(s.date()) for s in st])
    hod = np.array([s.hour + s.minute / 60.0 for s in st])
    return {"slot": slot, "day": day, "hod": hod, "days": [str(d) for d in days],
            "weekday": [d.strftime("%a") for d in days], "n_slots": int(slot.max()) + 1,
            "t0": t0.isoformat(), "slot_min": slot_min}


# ----------------------------------------------------------------------------- dependence
def acf(x, nlag):
    x = np.asarray(x, float)
    n = len(x)
    xc = x - x.mean()
    g0 = (xc @ xc) / n
    if g0 == 0:
        return np.full(nlag + 1, np.nan)
    return np.array([1.0] + [(xc[:-k] @ xc[k:]) / n / g0 for k in range(1, nlag + 1)])


def acov(x, nlag):
    xc = np.asarray(x, float) - np.mean(x)
    n = len(xc)
    return np.array([(xc[: n - k] @ xc[k:]) / n for k in range(nlag + 1)])


def acf_gapped(vals, slots, n_slots, nlag):
    """ACF on a clock grid with missing slots (amplitude-modulated estimator):
    rho(k) = mean over complete pairs of (x_t - m)(x_t+k - m) / var."""
    g = np.full(n_slots, np.nan)
    g[slots] = vals
    ok = ~np.isnan(g)
    m = np.nanmean(g)
    v = np.nanmean((g - m) ** 2)
    out, npairs = [1.0], [int(ok.sum())]
    for k in range(1, nlag + 1):
        a, b = g[:-k], g[k:]
        both = ~np.isnan(a) & ~np.isnan(b)
        npairs.append(int(both.sum()))
        out.append(float(np.mean((a[both] - m) * (b[both] - m)) / v) if both.sum() >= 5 else None)
    return out, npairs


def ljung_box(r, n, m):
    k = np.arange(1, m + 1)
    return float(n * (n + 2) * np.sum(r[1: m + 1] ** 2 / (n - k)))


def lb_table(x, lags, rng, nperm):
    n = len(x)
    r = acf(x, max(lags))
    res = {}
    perm_q = {m: [] for m in lags}
    for _ in range(nperm):
        rp = acf(rng.permutation(x), max(lags))
        for m in lags:
            perm_q[m].append(ljung_box(rp, n, m))
    for m in lags:
        q = ljung_box(r, n, m)
        pq = np.array(perm_q[m])
        res[str(m)] = {"Q": q, "df": m, "p_chi2": float(stats.chi2.sf(q, m)),
                       "p_perm": float((1 + np.sum(pq >= q)) / (1 + nperm))}
    return res


def flat_top_lag(x):
    """Politis (2003) / Politis-White (2004) empirical rule for the bandwidth:
    smallest m with |rho(m+k)| < c sqrt(log10 n / n) for k = 1..K_n."""
    n = len(x)
    kn = max(5, int(math.ceil(math.sqrt(math.log10(n)))))
    mmax = int(math.ceil(math.sqrt(n))) + kn
    mmax = min(mmax, n - 1)
    r = acf(x, mmax)
    thr = 2.0 * math.sqrt(math.log10(n) / n)
    mhat = None
    for m in range(0, mmax - kn + 1):
        if np.all(np.abs(r[m + 1: m + kn + 1]) < thr):
            mhat = m
            break
    if mhat is None:
        mhat = mmax - kn
    return max(1, 2 * mhat), mmax


def politis_white(x):
    """Optimal (mean) block length for the stationary and circular block
    bootstrap, Politis & White (2004) with the Patton-Politis-White (2009)
    correction. Returns (b_SB, b_CB, M)."""
    x = np.asarray(x, float)
    n = len(x)
    M, mmax = flat_top_lag(x)
    M = min(M, n - 1)
    g = acov(x, M)
    k = np.arange(-M, M + 1)
    t = np.abs(k) / M
    lam = np.where(t <= 0.5, 1.0, np.where(t <= 1.0, 2 * (1 - t), 0.0))
    gk = g[np.abs(k)]
    G = float(np.sum(lam * np.abs(k) * gk))
    g0 = float(np.sum(lam * gk))
    bmax = math.ceil(min(3 * math.sqrt(n), n / 3))
    if g0 <= 0 or G == 0:
        return 1.0, 1.0, M
    b_sb = (2 * G * G / (2 * g0 * g0)) ** (1 / 3) * n ** (1 / 3)
    b_cb = (2 * G * G / ((4 / 3) * g0 * g0)) ** (1 / 3) * n ** (1 / 3)
    return float(min(max(b_sb, 1.0), bmax)), float(min(max(b_cb, 1.0), bmax)), M


def lrv_bartlett(x, L):
    g = acov(x, min(L, len(x) - 1))
    w = 1 - np.arange(1, len(g)) / (L + 1)
    return float(g[0] + 2 * np.sum(w * g[1:]))


def nw_fixed_L(n):
    return int(math.floor(4 * (n / 100.0) ** (2 / 9)))


def nw_auto_L(x):
    """Newey-West (1994) automatic bandwidth, Bartlett kernel, pilot
    n_p = floor(4 (n/100)^(2/9))."""
    n = len(x)
    npil = nw_fixed_L(n)
    g = acov(x, npil)
    s0 = g[0] + 2 * g[1:].sum()
    s1 = 2 * np.sum(np.arange(1, npil + 1) * g[1:])
    if s0 <= 0:
        return npil
    gam = 1.1447 * ((s1 / s0) ** 2) ** (1 / 3)
    return int(min(max(1, math.floor(gam * n ** (1 / 3))), n - 1))


def ess(x):
    x = np.asarray(x, float)
    n = len(x)
    g0 = float(np.var(x))
    out = {}
    if g0 == 0:
        return {"note": "constant series"}
    for lab, L in (("bartlett_nw94_fixed", nw_fixed_L(n)), ("bartlett_nw94_auto", nw_auto_L(x)),
                   ("bartlett_lag48", 48)):
        v = lrv_bartlett(x, L)
        out[lab] = {"L": L, "lrv_over_var": v / g0, "n_eff": n * g0 / v if v > 0 else None}
    # Geyer (1992) initial positive sequence on pair sums
    r = acf(x, n - 2)
    s, k = 0.0, 0
    while 2 * k + 1 < len(r):
        p = r[2 * k] + r[2 * k + 1]
        if p <= 0:
            break
        s += p
        k += 1
    tau = 2 * s - 1
    out["geyer_ips"] = {"tau": tau, "n_eff": n / tau if tau > 0 else None}
    _, _, M = politis_white(x)
    g = acov(x, M)
    kk = np.arange(1, M + 1) / M
    lam = np.where(kk <= 0.5, 1.0, 2 * (1 - kk))
    v = float(g[0] + 2 * np.sum(lam * g[1:]))
    out["flat_top_pw"] = {"M": M, "lrv_over_var": v / g0, "n_eff": n * g0 / v if v > 0 else None}
    return out


# ----------------------------------------------------------------------------- intervals
def idx_iid(rng, n, B):
    return rng.integers(0, n, (B, n))


def idx_block(rng, n, B, b, circular=True):
    nb = int(math.ceil(n / b))
    hi = n if circular else n - b + 1
    starts = rng.integers(0, hi, (B, nb))
    idx = (starts[:, :, None] + np.arange(b)[None, None, :]).reshape(B, nb * b)[:, :n]
    return idx % n


def idx_stationary(rng, n, B, mean_b):
    p = 1.0 / mean_b
    idx = np.empty((B, n), dtype=np.int64)
    cur = rng.integers(0, n, B)
    idx[:, 0] = cur
    new = rng.random((B, n)) < p
    fresh = rng.integers(0, n, (B, n))
    for t in range(1, n):
        cur = np.where(new[:, t], fresh[:, t], (cur + 1) % n)
        idx[:, t] = cur
    return idx


def day_resample(rng, K, H, day, B):
    nd = int(day.max()) + 1
    kd = np.bincount(day, weights=K, minlength=nd)
    hd = np.bincount(day, weights=H, minlength=nd)
    pick = rng.integers(0, nd, (B, nd))
    return kd[pick].sum(1) / hd[pick].sum(1)


def ratio_from_idx(K, H, idx):
    return K[idx].sum(1) / H[idx].sum(1)


def pct(r, q=(0.025, 0.975)):
    a = np.quantile(r, q)
    return [float(a[0]), float(a[1])]


def hac_ci(K, H, L):
    n = len(K)
    R = K.sum() / H.sum()
    u = K - R * H
    v = lrv_bartlett(u, L) if L > 0 else float(np.mean(u * u))
    se = math.sqrt(max(v, 0) * n) / H.sum()
    return [max(0.0, R - Z975 * se), R + Z975 * se], se


def log_ci(R, se, crit):
    """Delta method on log R: [R exp(-c se/R), R exp(c se/R)] (positive, right-skewed)."""
    if R <= 0:
        return [0.0, 0.0]
    s = se / R
    return [R * math.exp(-crit * s), R * math.exp(crit * s)]


def day_cr(K, H, day):
    """Cluster-robust (by calendar day) ratio CI with the small-G t(G-1) critical
    value (CR1 scaling G/(G-1)): linear and log scale."""
    nd = int(day.max()) + 1
    kd = np.bincount(day, weights=K, minlength=nd)
    hd = np.bincount(day, weights=H, minlength=nd)
    ok = hd > 0
    kd, hd = kd[ok], hd[ok]
    G = len(kd)
    R = kd.sum() / hd.sum()
    ud = kd - R * hd
    se = math.sqrt(G / (G - 1) * np.sum(ud * ud)) / hd.sum()
    t = float(stats.t.ppf(0.975, G - 1))
    return [max(0.0, R - t * se), R + t * se], log_ci(R, se, t), se, G, t


def all_intervals(K, H, day, rng, B, blocks=(2, 4, 8, 16), mbb=True):
    n = len(K)
    R = float(K.sum() / H.sum())
    u = K - R * H
    out = {"rate": R}
    out["a_iid"] = pct(ratio_from_idx(K, H, idx_iid(rng, n, B)))
    for b in blocks:
        out["b_cbb_%d" % b] = pct(ratio_from_idx(K, H, idx_block(rng, n, B, b, True)))
        if mbb:
            out["b_mbb_%d" % b] = pct(ratio_from_idx(K, H, idx_block(rng, n, B, b, False)))
    out["c_day"] = pct(day_resample(rng, K, H, day, B))
    b_sb, b_cb, M = politis_white(u)
    out["d_sb_pw"] = pct(ratio_from_idx(K, H, idx_stationary(rng, n, B, b_sb)))
    out["pw_block"] = {"stationary_mean": b_sb, "circular": b_cb, "flat_top_M": M}
    Lf, La = nw_fixed_L(n), nw_auto_L(u)
    out["e_hac_nw_fixed"], se_f = hac_ci(K, H, Lf)
    out["e_hac_nw_auto"], se_a = hac_ci(K, H, La)
    out["e_hac_iid"], se0 = hac_ci(K, H, 0)
    out["e_hac_nw_auto_log"] = log_ci(R, se_a, Z975)
    out["hac_bandwidth"] = {"nw_fixed": Lf, "nw_auto": La,
                            "se_ratio_auto_over_iid": se_a / se0 if se0 > 0 else None}
    lin, lg, se_d, G, t = day_cr(K, H, day)
    out["f_day_cr_t"], out["f_day_cr_t_log"] = lin, lg
    out["day_cr"] = {"G": G, "t_crit": t, "se": se_d, "se_ratio_over_iid": se_d / se0 if se0 > 0 else None}
    return out


# ----------------------------------------------------------------------------- main
def diurnal(K, H, rate, lay):
    hod_bin = np.floor(lay["hod"]).astype(int)
    prof = []
    for h in range(24):
        m = hod_bin == h
        prof.append({"hour": h, "segments": int(m.sum()), "hours": float(H[m].sum()),
                     "rate": float(K[m].sum() / H[m].sum()) if H[m].sum() > 0 else None})
    per_day = []
    for d, name in enumerate(lay["days"]):
        m = lay["day"] == d
        per_day.append({"day": name, "weekday": lay["weekday"][d], "segments": int(m.sum()),
                        "hours": float(H[m].sum()), "alerts": int(K[m].sum()),
                        "rate": float(K[m].sum() / H[m].sum())})
    period = hod_bin // 6

    def kw(groups):
        g = [rate[groups == v] for v in np.unique(groups) if (groups == v).sum() >= 2]
        if len(g) < 2 or np.all(rate == rate[0]):
            return None
        st = stats.kruskal(*g)
        return {"H": float(st.statistic), "p": float(st.pvalue), "groups": len(g)}

    def eta2(groups):
        tot = np.sum((rate - rate.mean()) ** 2)
        if tot == 0:
            return None
        bt = sum((groups == v).sum() * (rate[groups == v].mean() - rate.mean()) ** 2 for v in np.unique(groups))
        return float(bt / tot)

    both = hod_bin * 100 + lay["day"]
    return {"hour_of_day_profile": prof, "per_day": per_day,
            "kruskal_6h_period": kw(period), "kruskal_day": kw(lay["day"]),
            "kruskal_hour24": kw(hod_bin),
            "eta2_hour24": eta2(hod_bin), "eta2_day": eta2(lay["day"]),
            "eta2_6h_period": eta2(period), "eta2_hour_x_day_cells": eta2(both),
            "note": ("only %d calendar days (%s): day-of-week is confounded with day and "
                     "cannot be estimated separately" % (len(lay["days"]), ",".join(lay["weekday"])))}


def run(rows, chans, src, args):
    rng = np.random.default_rng(args.seed)
    lay = layout(rows, args.slot_min)
    H = np.array([r["hours"] for r in rows])
    keep = H >= args.min_hours
    out = {"check": "C2 dependence + interval methods", "seed": args.seed, "boot": args.boot,
           "numpy": np.__version__, "source": src, "segments": len(rows), "hours": float(H.sum()),
           "days": lay["days"], "weekdays": lay["weekday"],
           "segments_per_day": np.bincount(lay["day"]).tolist(),
           "clock_grid": {"t0": lay["t0"], "slot_min": lay["slot_min"], "n_slots": lay["n_slots"],
                          "observed_slots": int(len(np.unique(lay["slot"])))},
           "acf_note": ("sequence ACF uses all segments in time order (gaps ignored); clock ACF "
                        "aggregates segments into %d-min slots (sum K / sum h), leaves unobserved "
                        "slots missing and uses complete pairs; lag 48 = 24 h only on the clock "
                        "grid. Rates of segments shorter than %.3f h are excluded from the ACFs "
                        "but every segment enters the intervals." % (lay["slot_min"], args.min_hours)),
           "channels": {}}
    for ch in chans:
        K = np.array([r[ch] for r in rows], float)
        rate_all = K / H
        rate = rate_all[keep]
        n = len(rate)
        res = {"alerts": int(K.sum()), "rate": float(K.sum() / H.sum()),
               "zero_segments": int(np.sum(K == 0)), "segments_used_for_acf": int(n)}
        if K.sum() == 0:
            res["note"] = "no alerts: dependence undefined; Poisson zero-count bound applies"
            out["channels"][ch] = res
            continue
        r_seq = acf(rate, args.nlag)
        res["acf_sequence"] = [float(v) for v in r_seq]
        res["acf_sequence_ranks"] = [float(v) for v in acf(stats.rankdata(rate), args.nlag)]
        res["bartlett_white_noise_band95"] = Z975 / math.sqrt(n)
        # clock-grid series
        sl = lay["slot"][keep]
        us = np.unique(sl)
        ks = np.array([K[keep][sl == s].sum() for s in us])
        hs = np.array([H[keep][sl == s].sum() for s in us])
        ac, npairs = acf_gapped(ks / hs, us, lay["n_slots"], args.nlag)
        res["acf_clock"] = ac
        res["acf_clock_pairs"] = npairs
        res["ljung_box_sequence"] = lb_table(rate, [6, 12, 24, 48], rng, args.nperm)
        res["ljung_box_sequence_ranks"] = lb_table(stats.rankdata(rate), [6, 12, 24, 48], rng, args.nperm)
        res["acf_summary"] = {"lag1": float(r_seq[1]), "lag2": float(r_seq[2]), "lag4": float(r_seq[4]),
                              "lag8": float(r_seq[8]), "lag16": float(r_seq[16]),
                              "lag48_sequence": float(r_seq[48]),
                              "lag48_clock_24h": ac[48], "pairs_at_24h": npairs[48],
                              "first_lag_inside_band": int(next((k for k in range(1, args.nlag + 1)
                                                                 if abs(r_seq[k]) < Z975 / math.sqrt(n)), -1))}
        R = K.sum() / H.sum()
        u = K - R * H
        res["ess_rate"] = ess(rate)
        res["ess_influence_u"] = ess(u)
        res["structure"] = diurnal(K[keep], H[keep], rate, {k: (v[keep] if isinstance(v, np.ndarray) else v)
                                                              for k, v in lay.items()})
        res["intervals95"] = all_intervals(K, H, lay["day"], rng, args.boot)
        out["channels"][ch] = res
        iv = res["intervals95"]
        print("%-17s K=%5d  R=%8.4f /h  rho1=%.3f  LB(24) p=%.2g  n_eff(u,NWauto)=%.1f  b_SB=%.1f" % (
            ch, K.sum(), R, r_seq[1], res["ljung_box_sequence"]["24"]["p_perm"],
            res["ess_influence_u"]["bartlett_nw94_auto"]["n_eff"] or float("nan"),
            iv["pw_block"]["stationary_mean"]))
        for k in ("a_iid", "b_cbb_2", "b_cbb_4", "b_cbb_8", "b_cbb_16", "c_day", "d_sb_pw",
                  "e_hac_nw_fixed", "e_hac_nw_auto", "e_hac_nw_auto_log", "f_day_cr_t", "f_day_cr_t_log"):
            print("    %-15s [%9.4f, %9.4f]" % (k, iv[k][0], iv[k][1]))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--segments-csv", help="generic per-segment table (site 2); overrides site-1 loader")
    ap.add_argument("--theory-checks", default=DEFAULT_TC, help="dir holding _common.py (site 1)")
    ap.add_argument("--meas", help="measurement tree (sets AAP_MEAS for _common.py)")
    ap.add_argument("--live-index", help="live alert index CSV (default: _common.LIVE_INDEX)")
    ap.add_argument("--name-regex", default=r"_(\d{8})_(\d{4})")
    ap.add_argument("--tz-hours", type=float, default=7.0)
    ap.add_argument("--slot-min", type=int, default=30)
    ap.add_argument("--min-hours", type=float, default=0.1)
    ap.add_argument("--nlag", type=int, default=48)
    ap.add_argument("--boot", type=int, default=9999)
    ap.add_argument("--nperm", type=int, default=4999)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out", default=os.path.join(HERE, "c2_dependence.json"))
    ap.add_argument("--seg-out", default=os.path.join(HERE, "c2_site1_segments.csv"))
    args = ap.parse_args(argv)
    if args.segments_csv:
        rows, chans, src = load_csv(args.segments_csv, args.name_regex, args.tz_hours)
    else:
        rows, chans, src = load_site1(args.theory_checks, args.meas, args.live_index,
                                      args.name_regex, args.tz_hours)
    if args.seg_out:
        write_seg_csv(args.seg_out, rows, chans)
    out = run(rows, chans, src, args)
    out["args"] = {k: v for k, v in vars(args).items()}
    with io.open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    print("wrote", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
