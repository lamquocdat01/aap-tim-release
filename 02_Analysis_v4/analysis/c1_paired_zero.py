#!/usr/bin/env python3
r"""C1 (R1.4, R3.5): paired zero-count test without a Poisson model.  Round-1 fixes 29-11.

The deployed window is replayed at the shipped operating point theta0 on the
SAME recorded segments. A deployed zero for channel c is then compared with
the replay record of the identical input, so no alert RATE has to be
estimated: the test conditions on the replay record and needs only

  B_k(level): at the chosen aggregation level (day / segment / episode), each
  unit that carries at least one replay alert shows at least one live alert
  of a Z2(theta0) instance with probability >= 1/k, independently across units.

What a zero rejects is the CONJUNCTION Z2(theta0) & B_k(level). A common-mode
live-replay difference (every unit loses together) is not covered by k at any
level; only known positives through the live instance exclude it.

Changes after proof check round 1 (C1_PROOFCHECK_R1_20261129.md):
  * alpha = 0.025 one-sided (the lower tail of the paper's two-sided 95 %
    convention, as in the zero-count limit -ln(alpha/2)/T); the 0.05 values are
    kept in the JSON for reference only;
  * primary level = DAY (the only level inside A2'); segment and episode are
    sensitivity levels that need B_k at the finer level as an extra assumption;
  * episode gap g = 300 s from the G4 rule (g4_episode_gap.json), grid kept;
  * part (c) (window not replayed) is evaluated at the day level, i.i.d. days;
    the old segment-level version (A2, rejected by C2) is kept for reference;
  * measured loss factor of the one channel that ran live at site 1
    (intrusion): replay-positive units that are also live-positive.

Level p(k) = (1 - 1/k)^n, n = number of replay-positive units. Critical
k*(alpha) = 1 / (1 - alpha^(1/n)).

Usage:  python c1_paired_zero.py [--runs DIR] [--out JSON]
"""
import argparse, collections, csv, io, json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TIM = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(TIM, "scripts", "theory_checks"))
import _common as C  # noqa: E402

ALPHA = 0.025          # one-sided; = alpha/2 of the paper's two-sided 95 %
ALPHA_REF = 0.05       # round-0 convention, reference only
K_GRID = [1, 1.05, 1.1, 1.25, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50, 75, 100, 150, 200]
GRID_G = [30, 60, 120, 300, 600]
M_EXCL = 5             # round 2: tracks with index < M_EXCL may have been in view at the first frame
M_LIST = [1, 2, 3, M_EXCL]


def clopper_pearson_lower(x, n, a):
    """Exact one-sided lower limit for a binomial proportion (bisection)."""
    if x == 0:
        return 0.0
    def tail(p):  # P(X >= x | n, p)
        return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(x, n + 1))
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if tail(mid) > a:
            hi = mid
        else:
            lo = mid
    return lo


def episodes(times, gap):
    n, last = 0, None
    for x in sorted(times):
        if last is None or x - last > gap:
            n += 1
        last = x
    return n


def k_crit(n, a=ALPHA):
    return float("inf") if n == 0 else 1.0 / (1.0 - a ** (1.0 / n))


def log10p(k, n):
    return float("-inf") if k <= 1 else n * math.log10(1.0 - 1.0 / k)


def out_of_replay(x, J, a, a1):
    """Part (c): J i.i.d. units, x replay-positive; test level a1 + (1 - piL/k)^J.
    Returns piL and the largest k with level <= a (None if even k = 1 fails)."""
    piL = clopper_pearson_lower(x, J, a1)
    rest = a - a1
    kx = piL / (1 - rest ** (1.0 / J)) if piL > 0 else 0.0
    return {"J_W": J, "alpha1": a1, "x": x, "pi_hat": x / J, "pi_L": piL,
            "level_at_k1": a1 + (1 - piL) ** J,
            "k_crit": kx if kx >= 1 else None, "rejects_at_k1": a1 + (1 - piL) ** J <= a}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default=C.RUNS_M1)
    ap.add_argument("--channels", nargs="+", default=["HelmetChecker", "FallChecker"])
    ap.add_argument("--g4", default=os.path.join(HERE, "g4_episode_gap.json"))
    ap.add_argument("--out", default=os.path.join(HERE, "c1_paired_zero.json"))
    a = ap.parse_args()

    g4 = json.load(io.open(a.g4, encoding="utf-8"))
    G_STAR = float(g4["g_star_s"])
    ins = C.load_insitu()
    order = ins["order"]
    hours = ins["hours"]
    T = sum(hours[s] for s in order)
    cnt = C.counts()
    times = {s: collections.defaultdict(list) for s in order}
    # round-2 point 4: the same alerts restricted to tracks that FIRST APPEAR after the
    # unit starts. M1 did not record per-track first-seen times; the replay tracker's ID
    # counter restarts in every segment (ppe_0 alerts in 51 segments), so a track that
    # was present at the segment start carries one of the lowest IDs. Proxy: drop the
    # alerts of tracks with index < M (M = number of objects that can be in view at the
    # first frame); reported for M = 1 and M = M_EXCL, and the counts are flat in M.
    new_tr = {M: {s: collections.defaultdict(list) for s in order} for M in M_LIST}
    t0_seg = {s: collections.defaultdict(list) for s in order}   # KI-alpha4: alerts of track index 0
    for s in order:
        p = os.path.join(a.runs, s + ".csv")
        if os.path.exists(p):
            with io.open(p, encoding="utf-8", newline="") as fh:
                for r in csv.DictReader(fh):
                    times[s][r["checker"]].append(float(r["t_alert"]))
                    idx = r["track_id"].rsplit("_", 1)[-1]
                    idx = int(idx) if idx.isdigit() else -1
                    if idx == 0:
                        t0_seg[s][r["checker"]].append(float(r["t_alert"]))
                    for M in M_LIST:
                        if idx >= M:
                            new_tr[M][s][r["checker"]].append(float(r["t_alert"]))
    day = {s: s.split("_")[1] for s in order}
    n_days = len(set(day.values()))
    out = {"check": "C1 paired zero-count test (no Poisson), round-1 fixes", "alpha": ALPHA,
           "alpha_convention": "one-sided 0.025 = lower tail of the two-sided 95 % used elsewhere",
           "primary_level": "day", "episode_gap_s": G_STAR, "episode_gap_source": "g4_episode_gap.json g_star_s",
           "segments": len(order), "hours": T, "days": n_days,
           "runs_dir": os.path.relpath(a.runs, os.path.dirname(C.MEAS)).replace(os.sep, "/"),
           "channels": {}}
    for ck in a.channels:
        key = ck.lower()
        dep = cnt.get("far_deployed_%s_alerts" % key)
        alerts = sum(len(times[s][ck]) for s in order)
        seg_pos = [s for s in order if times[s][ck]]
        days_pos = sorted(set(day[s] for s in seg_pos))
        epi = {str(int(g)): sum(episodes(times[s][ck], g) for s in order) for g in GRID_G}
        n_lv = {"day": len(days_pos), "segment": len(seg_pos),
                "episode": epi[str(int(G_STAR))], "alert": alerts}
        res = {"deployed_alerts": dep, "replay_alerts": alerts,
               "episodes_by_gap_s": epi, "segments_positive": len(seg_pos),
               "days_positive": len(days_pos), "days_positive_list": days_pos,
               "n_units": n_lv,
               "k_crit": {lv: k_crit(n) for lv, n in n_lv.items()},
               "k_crit_alpha05_reference": {lv: k_crit(n, ALPHA_REF) for lv, n in n_lv.items()},
               "k_crit_episode_grid": {g: k_crit(n) for g, n in epi.items()},
               "log10_p": {lv: {str(k): log10p(k, n) for k in K_GRID} for lv, n in n_lv.items()},
               "poisson_old_log10": -float(cnt["far_%s_pooled_ci_lo" % key]) * T / math.log(10),
               "poisson_old_margin": float(cnt["far_%s_pooled_ci_lo" % key]) * T / -math.log(ALPHA)}
        # round-2 point 4: units positive through a track that first appears after the unit
        # starts (proxy: track index >= M); a subset of U+, so (a)-(c) stay valid
        nt = {}
        for M in M_LIST:
            tm = new_tr[M]
            sp = [s for s in order if tm[s][ck]]
            n_new = {"day": len(set(day[s] for s in sp)), "segment": len(sp),
                     "episode": sum(episodes(tm[s][ck], G_STAR) for s in order),
                     "alert": sum(len(tm[s][ck]) for s in order)}
            nt[str(M)] = {"n_units": n_new, "k_crit": {lv: k_crit(n) for lv, n in n_new.items()}}
        res["new_tracks_only"] = nt
        res["track0_alerts"] = sum(len(times[s][ck]) for s in order) - nt["1"]["n_units"]["alert"]
        s0 = [s for s in order if t0_seg[s][ck]]
        if s0:
            res["track0_profile"] = {
                "alerts_index0": sum(len(t0_seg[s][ck]) for s in s0),
                "segments": len(s0), "days": len(set(day[s] for s in s0)),
                "per_segment_median": float(np.median([len(t0_seg[s][ck]) for s in s0])),
                "per_segment_max": max(len(t0_seg[s][ck]) for s in s0),
                "first_alert_s_median": float(np.median([min(t0_seg[s][ck]) for s in s0])),
                "span_s_median": float(np.median([max(t0_seg[s][ck]) - min(t0_seg[s][ck]) for s in s0])),
                "span_s_max": float(max(max(t0_seg[s][ck]) - min(t0_seg[s][ck]) for s in s0))}
        # (c) window not replayed: day level, i.i.d. days (A2' + identical distribution)
        res["out_of_replay_day"] = out_of_replay(len(days_pos), n_days, ALPHA, ALPHA / 2)
        # reference only: segment level under A2 (rejected by C2)
        res["out_of_replay_segment_A2_reference"] = out_of_replay(len(seg_pos), len(order), ALPHA, ALPHA / 2)
        out["channels"][ck] = res

    # measured loss factor on intrusion (ran live at site 1); counts from G4
    kh = {}
    for lv, d in g4["k_hat_intrusion"].items():
        x, n = d["also_live_positive"], d["replay_positive"]
        lo = clopper_pearson_lower(x, n, ALPHA)
        kh[lv] = {"replay_positive": n, "also_live_positive": x, "k_hat": n / x if x else None,
                  "frac_lower": lo, "k_upper": (1 / lo) if lo else None}
    ep = g4["grid"][str(int(G_STAR))]
    n_ep = ep["intrusion_replay_episodes"]
    x_ep = round(ep["replay_episodes_with_live_alert_frac"] * n_ep)
    lo = clopper_pearson_lower(x_ep, n_ep, ALPHA)
    kh["episode"] = {"replay_positive": n_ep, "also_live_positive": x_ep, "k_hat": n_ep / x_ep,
                     "frac_lower": lo, "k_upper": 1 / lo, "attribution_delta_s": ep["attribution_delta_s"]}
    # round-2 point 3 (ii) / minor 10: with x = n the exact bound is on the GEOMETRIC mean of
    # Pr(A_u | R) under independence alone: prod p_u = GM^n >= alpha  =>  k <= alpha^(-1/n).
    # x < n (finer g) needs a common probability; those cells are flagged.
    grid = {}
    for gg, ep_g in g4["grid"].items():
        n_g = ep_g["intrusion_replay_episodes"]
        x_g = round(ep_g["replay_episodes_with_live_alert_frac"] * n_g)
        lo_g = clopper_pearson_lower(x_g, n_g, ALPHA)
        grid[gg] = {"replay_positive": n_g, "also_live_positive": x_g, "k_upper": 1 / lo_g,
                    "needs_common_probability": x_g < n_g}
    kh["episode_grid"] = grid
    for lv in ("day", "segment", "episode"):
        if kh[lv]["also_live_positive"] == kh[lv]["replay_positive"]:
            kh[lv]["k_upper_gm"] = ALPHA ** (-1.0 / kh[lv]["replay_positive"])
    out["k_hat_intrusion"] = kh
    out["provenance"] = C.provenance([C.COUNTS, C.MANIFEST]) if os.path.exists(C.MANIFEST) else C.provenance([C.COUNTS])
    with io.open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1)
    for ck, r in out["channels"].items():
        print(ck, "deployed", r["deployed_alerts"], "| replay alerts", r["replay_alerts"],
              "| episodes", r["episodes_by_gap_s"], "| seg+", r["segments_positive"], "| days+", r["days_positive"])
        print("   n:", r["n_units"], " k* (alpha .025):", {lv: round(v, 2) for lv, v in r["k_crit"].items()})
        print("   k* episode grid:", {g: round(v, 1) for g, v in r["k_crit_episode_grid"].items()})
        print("   (c) day:", {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r["out_of_replay_day"].items()})
        print("   (c) seg A2 ref: k*", r["out_of_replay_segment_A2_reference"]["k_crit"],
              "| old Poisson margin %.1f" % r["poisson_old_margin"])
    print("k_hat intrusion:", json.dumps(kh))


if __name__ == "__main__":
    main()
