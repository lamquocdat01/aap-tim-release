#!/usr/bin/env python3
r"""G4: one episode gap g for C1 and B4, chosen from the site-1 inter-alert gaps.

Decision 29-11 #4: propose a data rule for the episode gap g from site-1 data
(e.g. the break of the inter-alert gap distribution), report live/replay ratios
on the grid g in {30, 60, 120, 300, 600} s, and use the same g in C1 and B4.

Rule (bout-criterion interval, BCI). Within-segment gaps between consecutive
alerts of one stream are a mixture of short within-episode gaps and long
between-episode gaps. Fit the two-process exponential mixture
    f(t) = p lf exp(-lf t) + (1-p) ls exp(-ls t),   lf > ls,
by maximum likelihood (EM; Langton, Collett & Sibly 1995), and take the
criterion that minimises the number of misassigned gaps (Slater & Lester 1982;
Sibly, Nott & Fletcher 1990):
    t_c = ln(p lf / ((1-p) ls)) / (lf - ls).
Cross-checks, not used by the rule: a two-component normal mixture on log10
gaps (Tolkamp & Kyriazakis 1999), its density crossing between the means, and
the KDE antimode of log10 gaps.
Single g: g = the smallest grid value >= max over streams of t_c, and >= twice
the longest per-track dedup cooldown of any stream (2 x 30 s), so that cooldown
repeats never start an episode. Streams: intrusion live, intrusion replay,
helmet replay, fall replay (site 1, the 175 segments of runs/m1).

The rule reads only gap distributions. Live/replay ratios are reported for the
whole grid; the site-1 grid ratios were already known from B4 (disclosed in
PREREG_SITE2_ADDENDUM1). No site-2 data are read.

Episode ratio CI: segment bootstrap (as B4) and the A2' day-cluster ratio
interval on the log scale with t(G-1) (c2_dependence.day_cr).
"""
import collections
import datetime as dt
import io
import json
import math
import os
import random
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import b4_a0_slack as B  # noqa: E402  (readers only)
import numpy as np  # noqa: E402
from scipy import stats  # noqa: E402

GRID = (30, 60, 120, 300, 600)
COOLDOWN_S = 30.0
SEED = 20261129
TZ = dt.timezone(dt.timedelta(hours=7))
OUT = os.path.join(HERE, "g4_episode_gap.json")


def gaps_within(seg_alerts):
    g = []
    for ts in seg_alerts.values():
        t = sorted(ts)
        g += [b - a for a, b in zip(t, t[1:])]
    return np.array(g, dtype=float)


def em_exp2(x, iters=5000, tol=1e-12):
    """ML fit of a 2-exponential mixture by EM. Returns p, lf, ls, loglik."""
    x = np.maximum(x, 1e-3)
    med = np.median(x)
    lf, ls = 1.0 / max(np.mean(x[x <= med]), 1e-3), 1.0 / np.mean(x[x > med])
    p = 0.5
    ll_old = -np.inf
    for _ in range(iters):
        a = p * lf * np.exp(-lf * x)
        b = (1 - p) * ls * np.exp(-ls * x)
        s = a + b
        ll = float(np.sum(np.log(s)))
        w = a / s
        p = float(np.mean(w))
        lf = float(np.sum(w) / np.sum(w * x))
        ls = float(np.sum(1 - w) / np.sum((1 - w) * x))
        if lf < ls:
            lf, ls, p = ls, lf, 1 - p
        if abs(ll - ll_old) < tol * max(1.0, abs(ll)):
            break
        ll_old = ll
    return p, lf, ls, ll


def bci(p, lf, ls):
    return math.log(p * lf / ((1 - p) * ls)) / (lf - ls)


def em_norm2(y, iters=5000, tol=1e-12):
    """2-component normal mixture on y = log10 gaps. Returns w, m1, s1, m2, s2 (m1 < m2)."""
    q1, q2 = np.quantile(y, [0.25, 0.75])
    w, m1, m2 = 0.5, q1, q2
    s1 = s2 = max(np.std(y) / 2, 0.05)
    ll_old = -np.inf
    for _ in range(iters):
        a = w * stats.norm.pdf(y, m1, s1)
        b = (1 - w) * stats.norm.pdf(y, m2, s2)
        s = a + b + 1e-300
        ll = float(np.sum(np.log(s)))
        r = a / s
        w = float(np.mean(r))
        m1 = float(np.sum(r * y) / np.sum(r))
        m2 = float(np.sum((1 - r) * y) / np.sum(1 - r))
        s1 = max(math.sqrt(float(np.sum(r * (y - m1) ** 2) / np.sum(r))), 0.02)
        s2 = max(math.sqrt(float(np.sum((1 - r) * (y - m2) ** 2) / np.sum(1 - r))), 0.02)
        if abs(ll - ll_old) < tol * max(1.0, abs(ll)):
            break
        ll_old = ll
    if m1 > m2:
        w, m1, s1, m2, s2 = 1 - w, m2, s2, m1, s1
    return w, m1, s1, m2, s2


def norm_cross(w, m1, s1, m2, s2):
    """Point in (m1, m2) where w N(m1,s1) = (1-w) N(m2,s2), by bisection."""
    f = lambda y: w * stats.norm.pdf(y, m1, s1) - (1 - w) * stats.norm.pdf(y, m2, s2)
    lo, hi = m1, m2
    if f(lo) * f(hi) > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(lo) * f(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def kde_antimode(y, lo=-0.5, hi=4.5):
    """Deepest density minimum between the two highest local maxima of a
    Gaussian KDE (Scott bandwidth) of log10 gaps; None if unimodal."""
    kd = stats.gaussian_kde(y)
    xs = np.linspace(lo, hi, 1001)
    d = kd(xs)
    mx = [i for i in range(1, len(d) - 1) if d[i] >= d[i - 1] and d[i] > d[i + 1]]
    if len(mx) < 2:
        return None
    top = sorted(sorted(mx, key=lambda i: -d[i])[:2])
    a, b = top
    j = a + int(np.argmin(d[a:b + 1]))
    return {"antimode_s": float(10 ** xs[j]), "modes_s": [float(10 ** xs[a]), float(10 ** xs[b])]}


def episodes_list(ts, g):
    """[(start, end)] runs with inter-alert gaps <= g."""
    out = []
    for t in sorted(ts):
        if out and t - out[-1][1] <= g:
            out[-1][1] = t
        else:
            out.append([t, t])
    return out


def day_cr_ratio(num, den, day):
    """A2' interval for sum(num)/sum(den): day clusters, CR1, t(G-1), log scale."""
    nd = int(day.max()) + 1
    kd = np.bincount(day, weights=num, minlength=nd)
    hd = np.bincount(day, weights=den, minlength=nd)
    ok = hd > 0
    kd, hd = kd[ok], hd[ok]
    G = len(kd)
    R = kd.sum() / hd.sum()
    u = kd - R * hd
    se = math.sqrt(G / (G - 1) * float(np.sum(u * u))) / hd.sum()
    t = float(stats.t.ppf(0.975, G - 1))
    return [R * math.exp(-t * se / R), R * math.exp(t * se / R)], G


def seg_boot(order, num, den, rng, n=4000):
    out = []
    for _ in range(n):
        smp = [order[rng.randrange(len(order))] for _ in order]
        b = sum(den[s] for s in smp)
        if b:
            out.append(sum(num[s] for s in smp) / b)
    out.sort()
    return [out[int(0.025 * len(out))], out[int(0.975 * len(out)) - 1]]


def main():
    meas = B.DEFAULT_MEAS
    runs = os.path.join(meas, "runs", "m1")
    live_p = os.path.join(meas, "analysis", "live_alert_index_20260902.csv")
    regex = r"^HOM_(\d{8})_(\d{4})$"
    streams, cool = {}, {}
    for name, ck in (("intrusion_replay", "IntrusionChecker"), ("helmet_replay", "HelmetChecker"),
                     ("fall_replay", "FallChecker")):
        segs = B.load_replay(runs, ck, regex, TZ)
        streams[name] = {k: [t for t, _ in v["alerts"]] for k, v in segs.items()}
        cool[name] = sorted({v["echo"]["cooldown_s"] for v in segs.values()}, key=str)
        if name == "intrusion_replay":
            base = segs
    rows, _, _ = B.load_live(live_p, "ts_site", "track_id", "event_type", "intrusion")
    L, win = B.map_live(rows, base)
    streams["intrusion_live"] = {k: [t for t, _ in v] for k, v in L.items()}
    order = sorted(base)
    day_of = {}
    days = sorted({base[k]["t0"].date() for k in order})
    for k in order:
        day_of[k] = days.index(base[k]["t0"].date())
    day = np.array([day_of[k] for k in order])

    # ---- gap distributions and criteria per stream
    crit = {}
    for name in ("intrusion_live", "intrusion_replay", "helmet_replay", "fall_replay"):
        x = gaps_within(streams[name])
        p, lf, ls, ll = em_exp2(x)
        tc = bci(p, lf, ls)
        y = np.log10(np.maximum(x, 0.5))
        w, m1, s1, m2, s2 = em_norm2(y)
        yc = norm_cross(w, m1, s1, m2, s2)
        qs = np.quantile(x, [0.1, 0.25, 0.5, 0.75, 0.9])
        crit[name] = {
            "alerts": int(sum(len(v) for v in streams[name].values())),
            "gaps": int(len(x)),
            "gap_quantiles_s": {"p10": float(qs[0]), "p25": float(qs[1]), "p50": float(qs[2]),
                                "p75": float(qs[3]), "p90": float(qs[4])},
            "frac_gaps_le": {str(g): float(np.mean(x <= g)) for g in (1, 5, 10, 30, 31, 60, 120, 300, 600, 1800)},
            "exp_mixture": {"p_fast": p, "mean_fast_s": 1 / lf, "mean_slow_s": 1 / ls, "loglik": ll},
            "bci_s": tc,
            "lognormal_mixture": {"w_short": w, "mu_short_log10": m1, "sd_short": s1,
                                  "mu_long_log10": m2, "sd_long": s2,
                                  "crossing_s": (10 ** yc) if yc is not None else None},
            "kde_antimode_s": kde_antimode(y),
            "replay_cooldown_echo_s": cool.get(name),
        }

    tmax = max(c["bci_s"] for c in crit.values())
    floor = 2 * COOLDOWN_S
    need = max(tmax, floor)
    g_star = next((g for g in GRID if g >= need), None)

    # ---- live/replay episode ratios on the grid (intrusion), C1 n_ep (helmet, fall)
    rng = random.Random(SEED)
    grid = {}
    for g in GRID:
        el = {k: len(episodes_list(streams["intrusion_live"].get(k, []), g)) for k in order}
        er = {k: len(episodes_list(streams["intrusion_replay"].get(k, []), g)) for k in order}
        NL, NR = sum(el.values()), sum(er.values())
        dcr, G = day_cr_ratio(np.array([el[k] for k in order], float),
                              np.array([er[k] for k in order], float), day)
        # match rate: replay episodes with a live alert within [a - d, b + d], d < g/2
        d = min(10.0, g / 2 - 1)
        hit = tot = 0
        for k in order:
            lv = sorted(streams["intrusion_live"].get(k, []))
            for a, b in episodes_list(streams["intrusion_replay"].get(k, []), g):
                tot += 1
                i = np.searchsorted(lv, a - d)
                if i < len(lv) and lv[i] <= b + d:
                    hit += 1
        ep_h = {k: len(episodes_list(streams["helmet_replay"].get(k, []), g)) for k in order}
        ep_f = {k: len(episodes_list(streams["fall_replay"].get(k, []), g)) for k in order}
        grid[str(g)] = {
            "intrusion_live_episodes": NL, "intrusion_replay_episodes": NR,
            "ratio_live_over_replay": NL / NR if NR else None,
            "ci95_segment_bootstrap": seg_boot(order, el, er, rng),
            "ci_dayCR_t_log": dcr, "G_days": G,
            "replay_episodes_with_live_alert_frac": hit / tot if tot else None,
            "attribution_delta_s": d,
            "helmet_replay_episodes": sum(ep_h.values()),
            "fall_replay_episodes": sum(ep_f.values()),
            "is_cooldown_artefact": g <= COOLDOWN_S + 1,
        }

    # ---- measured loss factor k at site 1 on the one channel that ran live
    # (intrusion): fraction of replay-positive units that are live-positive.
    def pos_units(stream, level):
        u = set()
        for k in order:
            if streams[stream].get(k):
                u.add(k if level == "segment" else day_of[k])
        return u
    k_hat = {}
    for level in ("segment", "day"):
        rp, lp = pos_units("intrusion_replay", level), pos_units("intrusion_live", level)
        both = len(rp & lp)
        k_hat[level] = {"replay_positive": len(rp), "also_live_positive": both,
                        "frac": both / len(rp) if rp else None,
                        "k_hat": len(rp) / both if both else None,
                        # exact one-sided 95 % lower limit of Pr(A_u) -> upper limit of k
                        "frac_lower95_cp": (float(stats.beta.ppf(0.05, both, len(rp) - both + 1))
                                            if both else 0.0)}
        k_hat[level]["k_upper95"] = (1 / k_hat[level]["frac_lower95_cp"]
                                     if k_hat[level]["frac_lower95_cp"] else None)
    for g in GRID:
        r = grid[str(g)]
        f = r["replay_episodes_with_live_alert_frac"]
        n = r["intrusion_replay_episodes"]
        hits = round(f * n)
        lo = float(stats.beta.ppf(0.05, hits, n - hits + 1)) if hits else 0.0
        r["k_hat_episode"] = (1 / f) if f else None
        r["k_upper95_episode"] = (1 / lo) if lo else None

    out = {
        "check": "G4 episode gap rule (site 1)", "date": "2026-11-29",
        "k_hat_intrusion": k_hat,
        "rule": ("g = smallest of %s that is >= max over streams of the exponential-mixture "
                 "bout criterion t_c (Slater & Lester 1982; Sibly et al. 1990; ML fit, Langton et al. 1995) "
                 "and >= 2 x %g s cooldown" % (list(GRID), COOLDOWN_S)),
        "streams": crit, "max_bci_s": tmax, "cooldown_floor_s": floor, "g_star_s": g_star,
        "grid": grid, "segments": len(order), "days": [str(x) for x in days],
        "live_window": win, "seed": SEED,
        "inputs": {"runs": runs, "live_index": live_p,
                   "live_index_sha256": B.sha256(live_p)},
    }
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=str)
    for n, c in crit.items():
        print("%-17s alerts %5d gaps %5d  BCI %8.1f s  lognorm-cross %s  KDE-antimode %s  p_fast %.3f  means %.1f / %.0f s"
              % (n, c["alerts"], c["gaps"], c["bci_s"],
                 "%.1f" % c["lognormal_mixture"]["crossing_s"] if c["lognormal_mixture"]["crossing_s"] else "-",
                 "%.1f (modes %.1f/%.0f)" % (c["kde_antimode_s"]["antimode_s"], *c["kde_antimode_s"]["modes_s"]) if c["kde_antimode_s"] else "-",
                 c["exp_mixture"]["p_fast"], c["exp_mixture"]["mean_fast_s"], c["exp_mixture"]["mean_slow_s"]))
    print("max BCI %.1f s, floor %.0f s -> g* = %s s" % (tmax, floor, g_star))
    for g, r in grid.items():
        print("g=%4s  live %5d replay %5d  ratio %.3f  segboot [%.3f, %.3f]  dayCR [%.3f, %.3f]  match %.3f  helmet_ep %d fall_ep %d"
              % (g, r["intrusion_live_episodes"], r["intrusion_replay_episodes"], r["ratio_live_over_replay"],
                 r["ci95_segment_bootstrap"][0], r["ci95_segment_bootstrap"][1],
                 r["ci_dayCR_t_log"][0], r["ci_dayCR_t_log"][1],
                 r["replay_episodes_with_live_alert_frac"], r["helmet_replay_episodes"], r["fall_replay_episodes"]))
        print("        k_hat_episode %.3f  k_upper95 %s" % (r["k_hat_episode"], r["k_upper95_episode"]))
    print("k_hat intrusion:", json.dumps(k_hat))


if __name__ == "__main__":
    main()
