#!/usr/bin/env python3
r"""C7: site-2 rates, FAR, live/replay ratios and FN share -- rows K1-K4 and K6 of the
ADDENDUM3 sensitivity matrix, and the section-7 split by processing level.
Written 2026-12-06 (decision 06-12 #1a, #2), before CORPUS_CLOSED and before any
site-2 alert, FAR, injection or replay result was read. C1 (row K5) is c6.

Every interval and estimator is an imported, frozen function; nothing is re-derived:
  rate / ratio interval  A2' dayCR-t-log   a2p_rebuild.daycr_log() (= c2_dependence.day_cr at 95 %)
  rate interval A2       i.i.d. segment bootstrap, c2_dependence.idx_iid/ratio_from_idx/pct,
                         B = 10 000, numpy default_rng(SEED_A2 = 20261208)
  Wilson                 _common.wilson (same formula as label_tool_c4.html)
  Wilson exact coverage  a2p_rebuild.wilson_upper_coverage (inf over f <= 0.5)
  exclusions             c5.injection_blocks() (FINAL 4.2), c6.reload_intervals() (ADD3 5)
  replay alerts          c6.find_segments/read_alerts (harness M2 layout)
  episodes               c6.episodes (runs with gaps <= g)

Rows (main specification: g = 300 s, day level, A2', injection minutes out, FINAL 4.1 + ADD3 5,
low-ratio segments kept):
  K1  FAR intrusion = R_intr x f. Main upper = U_r x U_f, U_r = upper end of the two-sided
      97.5 % dayCR-t-log interval of R_intr, U_f = Wilson upper of the stratified false share
      with z = Phi^-1(0.9875) and Kish n_eff (ADD1 iii); joint nominal 97.5 %. Supplement:
      95 % x z = 1.96. f = FP / (TP + FP + DUP) (FINAL 10: no real person in the box);
      UNSURE out of the denominator, bounds with UNSURE all false / all true; SKIP dropped.
      FAR_ep (ADD1 ii) = episode rate (g) x episode-weighted false share (1/m_e weights).
      Joint simulated coverage = sim. coverage of U_r + exact one-sided coverage of U_f - 1
      (--sim; "pending" without it).
  K2  live alert rate per channel (camera 1, ai_events), alerts / valid exposure hours.
  K3  live episode rate per channel (ADD1 ii): maximal runs of alerts with gaps <= g in the
      kept exposure; an episode never bridges excluded time; it belongs to the segment and
      day of its first alert.
  K4  live/replay on the replayed valid segments, identical hours (FINAL 5, ADD1 ii, ADD2 iii):
      alert-level ratio (helmet: descriptive only), episode-level ratio (episodes inside a
      segment on both sides, as b4_a0_slack.py), day level k_hat = share of replay-positive
      days that are live-positive. Decision flag: does the ratio interval contain 1.
  K6  intrusion FN share (FINAL 10, ADD1 i): share of sampled no-alert minutes judged "missed",
      stratified by minutes; way 1: "unknown" counts as missed, way 2: as reported. Wilson with
      Kish n_eff, 95 %.
Columns: main; A2 (K1-K4 intervals); injection minutes kept; FINAL 4.1 only (ADD3 5 off);
low-ratio segments dropped (ratio < 0.60, ADD3 6); g grid (K3, K4); level (K4).

Section 7 (ADD3): processing level of a segment from its ratio_proc_per_frame (ops metric, not
alerts). Rule fixed now: Otsu's threshold on the ratios of the main-set segments (maximum
between-class variance over cuts at midpoints of adjacent distinct values); two levels are
declared only if Ashman's D >= 2 and the smaller class has >= 5 % of the segments; otherwise
"one level" and no split is printed. With two levels, K2 rates, K4 ratios and k_hat are printed
per level next to the pooled ones, and the O1 scene descriptors (--o1) are summarised per level.

FN draw (FINAL 10, run once after CORPUS_CLOSED, then sealed with sha256):
  --draw-fn OUT.csv: stratum = day d (from D0) x 3-h block b; candidates = whole minutes
  [m, m + 60 s) inside the kept exposure of main-set segments with no live intrusion alert;
  5 per stratum (all if fewer), random.Random(20261129 + 100 d + b + 1).sample over the
  sorted candidate list.

Inputs
  --c5 JSON            c5_site2_pipeline.py output on the closed corpus (full mode)
  --logdir D ...       site-2 logs (inject.log, watchdog.log, metrics_minute.csv)
  --dump FILE | --live-csv FILE   live camera-1 alerts: pg_dump (c5.events) or CSV ts,event_type
  --replay DIR         sealed replay output (harness M2)
  --labels CSV --key CSV          TP/FP labels exported by label_tool_c4.html + key_report CSV
  --fn-labels CSV      window_id,stratum,N_h,label  (label: none|reported|reported_dedup|missed|unknown|skip)
  --sim JSON           simulated coverage {"rate_upper_975": [lo, hi], "rate_upper_95": [lo, hi], ...}
  --o1 CSV             o1_scene_stats.csv (Orin; numbers only)
  --segments-csv CSV   site-1 dry run: seg,start,hours,<channel columns> (c2_dependence layout)
  --selftest DIR       synthetic site-2-shaped data, hand-checked answers
"""
import argparse, bisect, csv, datetime as dt, hashlib, io, json, math, os, random, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TIM = os.path.dirname(os.path.dirname(HERE))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(TIM, "scripts", "theory_checks"))
import numpy as np                       # noqa: E402
from scipy import stats                  # noqa: E402
import c2_dependence as D                # noqa: E402
import a2p_rebuild as A                  # noqa: E402
import c5_site2_pipeline as C5           # noqa: E402
import c6_site2_analysis as C6           # noqa: E402
import _common as CM                     # noqa: E402

TZ = dt.timezone(dt.timedelta(hours=7))
G_MAIN, G_GRID = C6.G_MAIN, C6.G_GRID
LOW_RATIO = C6.LOW_RATIO
SEED_A2, B_A2 = 20261208, 10000
Z95, Z9875 = 1.959963984540054, 2.241402727604947
D0 = dt.datetime(2026, 11, 29, 12, 0, tzinfo=TZ)
FRAME_START_H, BLOCK_H, FN_PER_STRATUM, SEED_BASE = 12, 3, 5, 20261129
# live event_type -> replay checker (FINAL 1: live channels intrusion, helmet, smoke_fire, fall)
EVENT_MAP = {"intrusion": "IntrusionChecker", "no_helmet": "HelmetChecker", "fall_detected": "FallChecker",
             "smoke": "SmokeFireChecker", "fire": "SmokeFireChecker", "smoke_fire": "SmokeFireChecker"}
CHANNELS = ["IntrusionChecker", "HelmetChecker", "FallChecker", "SmokeFireChecker"]
TP_JUDGED = ("TP", "FP", "DUP")


# ------------------------------------------------------------------ small helpers
def iso(x):
    return dt.datetime.fromtimestamp(x, TZ).isoformat()


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def overlap(a0, a1, ivs):
    return sum(max(0.0, min(a1, y) - max(a0, x)) for x, y in ivs)


def inside(t, ivs):
    return any(x <= t < y for x, y in ivs)


def wilson_upper(p, neff, z):
    return CM.wilson(p * neff, neff, z)[1] if neff > 0 else float("nan")


# ------------------------------------------------------------------ segment table
def segment_table(c5, rel, low_thr=LOW_RATIO):
    """One row per segment that is valid under FINAL 4.1 (c5). t1 = t0 + exposure + injection
    seconds (c5 exposure is the valid duration minus injection seconds)."""
    rows = []
    for s in c5["segments"]:
        if not s["valid"]:
            continue
        name = s["file"].replace(".mp4", "")
        t0, d = C6.seg_start(name)
        t1 = t0 + float(s["exposure_s"]) + float(s["injection_excluded_s"])
        r = s.get("ratio_proc_per_frame")
        r = float(r) if r not in (None, "") else None
        sec5 = bool(rel) and any(t0 <= b and a <= t0 + C6.SLOT_S for a, b in rel)
        rows.append({"seg": name, "t0": t0, "t1": t1, "day": d, "ratio": r, "sec5_out": sec5,
                     "low": r is not None and r < low_thr})
    return sorted(rows, key=lambda x: x["t0"])


def variant_rows(segs, sec5=True, drop_low=False, level=None):
    return [s for s in segs if not (sec5 and s["sec5_out"]) and not (drop_low and s["low"])
            and (level is None or s.get("level") == level)]


def day_index(rows):
    days = sorted(set(r["day"] for r in rows))
    ix = {d: i for i, d in enumerate(days)}
    return np.array([ix[r["day"]] for r in rows], dtype=np.int64), days


def kept_intervals(rows, inj, use_inj=True):
    """Kept exposure as disjoint intervals: segment spans minus injection intervals."""
    out = []
    for r in rows:
        cur = [(r["t0"], r["t1"])]
        if use_inj:
            for a, b in inj:
                nxt = []
                for x, y in cur:
                    if b <= x or a >= y:
                        nxt.append((x, y))
                    else:
                        if x < a:
                            nxt.append((x, a))
                        if b < y:
                            nxt.append((b, y))
                cur = nxt
        out.extend(cur)
    return sorted(out)


# ------------------------------------------------------------------ rates and intervals
def rate_cells(K, H, day, a2=True):
    K = np.asarray(K, float); H = np.asarray(H, float)
    if H.sum() <= 0:
        return {"alerts": 0, "hours": 0.0, "rate": None}
    G = len(set(day.tolist()))
    out = {"alerts": float(K.sum()), "hours": float(H.sum()), "rate": float(K.sum() / H.sum()), "G": G}
    if G >= 2 and K.sum() > 0:
        c95 = A.daycr_log(K, H, day, 0.95); c975 = A.daycr_log(K, H, day, 0.975)
        out["A2p_95"] = c95["interval"]; out["A2p_975"] = c975["interval"]
        out["se"] = c95["se"]; out["day_cr_95_reproduced_bitwise"] = c95["day_cr_95_reproduced_bitwise"]
    else:
        out["A2p_95"] = out["A2p_975"] = None
        out["note"] = "G < 2 or zero count: dayCR interval not defined"
    if a2 and K.sum() > 0:
        rng = np.random.default_rng(SEED_A2)
        r = D.ratio_from_idx(K, H, D.idx_iid(rng, len(K), B_A2))
        out["A2_95"] = D.pct(r)
        out["A2_975"] = D.pct(r, (0.0125, 0.9875))
    return out


def live_by_channel(live, rows, inj, use_inj=True):
    """{checker: [alert epoch in kept exposure]} and per-segment counts."""
    spans = [(r["t0"], r["t1"]) for r in rows]
    starts = [a for a, _ in spans]
    seg_of, per = {}, {ck: [] for ck in CHANNELS}
    for t, typ in live:
        ck = EVENT_MAP.get(typ)
        if ck is None:
            continue
        i = bisect.bisect_right(starts, t) - 1
        if i < 0 or not (spans[i][0] <= t < spans[i][1]):
            continue
        if use_inj and inside(t, inj):
            continue
        per[ck].append(t); seg_of[t] = i
    return {ck: sorted(v) for ck, v in per.items()}


def counts_per_seg(times, rows):
    starts = [r["t0"] for r in rows]
    K = np.zeros(len(rows))
    for t in times:
        K[bisect.bisect_right(starts, t) - 1] += 1
    return K


def episode_firsts(times, kept, g):
    """ADD1 (ii): first-alert times of maximal runs with gaps <= g that never bridge excluded time."""
    firsts, last = [], None
    for t in sorted(times):
        if last is not None and t - last <= g and overlap(last, t, kept) >= (t - last) - 1e-6:
            last = t
            continue
        firsts.append(t); last = t
    return firsts


def hours_of(rows, inj, use_inj=True):
    return np.array([(r["t1"] - r["t0"] - (overlap(r["t0"], r["t1"], inj) if use_inj else 0.0)) / 3600 for r in rows])


# ------------------------------------------------------------------ labels
def strat_prop(items, is_false, judged):
    """Port of label_tool_c4.html stratProp(): items = [(stratum, N_h, label)]. Stratified mean,
    Cochran variance with FPC, Kish n_eff = p(1-p)/V capped at m."""
    S = {}
    for k, N, l in items:
        s = S.setdefault(k, {"N": float(N), "m": 0, "x": 0})
        if l in judged:
            s["m"] += 1; s["x"] += is_false(l)
    Nall = sum(s["N"] for s in S.values()); Nused = sum(s["N"] for s in S.values() if s["m"] > 0)
    p = V = 0.0; M = 0
    for s in S.values():
        if not s["m"]:
            continue
        W = s["N"] / Nused; ph = s["x"] / s["m"]; M += s["m"]; p += W * ph
        if s["m"] > 1:
            V += W * W * (1 - s["m"] / s["N"]) * ph * (1 - ph) / (s["m"] - 1)
    neff = min(p * (1 - p) / V, M) if (0 < p < 1 and V > 0) else M
    return {"p": p, "neff": neff, "m": M, "empty_strata": sum(1 for s in S.values() if not s["m"]),
            "covered_share": (Nused / Nall) if Nall else None,
            "wilson95": list(CM.wilson(p * neff, neff, Z95)) if neff > 0 else None,
            "wilson9875": list(CM.wilson(p * neff, neff, Z9875)) if neff > 0 else None}


def strat_episode(items, is_false, judged):
    """Port of label_tool_c4.html stratEpisode(): items = [(stratum, N_h, label, m_e)]."""
    S = {}
    for k, N, l, me in items:
        s = S.setdefault(k, {"N": float(N), "rows": []})
        if l in judged:
            s["rows"].append((is_false(l) / me, 1.0 / me))
    Y = U = 0.0; M = 0
    for s in S.values():
        m = len(s["rows"])
        if not m:
            continue
        M += m; Y += s["N"] * sum(r[0] for r in s["rows"]) / m; U += s["N"] * sum(r[1] for r in s["rows"]) / m
    R = Y / U if U > 0 else float("nan")
    V = 0.0
    for s in S.values():
        m = len(s["rows"])
        if m < 2:
            continue
        d = [y - R * u for y, u in s["rows"]]; db = sum(d) / m
        V += s["N"] ** 2 * (1 - m / s["N"]) * sum((x - db) ** 2 for x in d) / (m - 1) / m
    V = V / (U * U) if U > 0 else float("nan")
    neff = min(R * (1 - R) / V, M) if (0 < R < 1 and V > 0) else M
    return {"p": R, "neff": neff, "m": M,
            "wilson95": list(CM.wilson(R * neff, neff, Z95)) if neff > 0 else None,
            "wilson9875": list(CM.wilson(R * neff, neff, Z9875)) if neff > 0 else None}


def read_labels(labels_csv, key_csv):
    key = {}
    with io.open(key_csv, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            key[r["blind_id"]] = (r["stratum"], float(r["N_h"]), max(1.0, float(r.get("episode_size") or 1)))
    out = []
    with io.open(labels_csv, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["blind_id"] in key:
                k = key[r["blind_id"]]
                out.append((k[0], k[1], (r.get("label") or "").strip(), k[2]))
    return out


def false_share(lab):
    it = [(k, N, l) for k, N, l, _ in lab]
    isfp = lambda l: 1 if l == "FP" else 0
    return {"f_tech_main": strat_prop(it, isfp, TP_JUDGED),
            "f_tech_unsure_false": strat_prop(it, lambda l: 1 if l in ("FP", "UNSURE") else 0, TP_JUDGED + ("UNSURE",)),
            "f_tech_unsure_true": strat_prop(it, isfp, TP_JUDGED + ("UNSURE",)),
            "f_event": strat_prop(it, lambda l: 1 if l in ("FP", "DUP") else 0, TP_JUDGED),
            "f_episode": strat_episode(lab, isfp, TP_JUDGED),
            "labels": {l: sum(1 for x in lab if x[2] == l) for l in sorted(set(x[2] for x in lab))}}


def fn_share(fn_csv):
    it = []
    with io.open(fn_csv, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            it.append((r["stratum"], float(r["N_h"]), r["label"].strip()))
    judged = ("none", "reported", "reported_dedup", "missed", "unknown")
    return {"way1_unknown_missed": strat_prop(it, lambda l: 1 if l in ("missed", "unknown") else 0, judged),
            "way2_unknown_reported": strat_prop(it, lambda l: 1 if l == "missed" else 0, judged),
            "labels": {l: sum(1 for x in it if x[2] == l) for l in sorted(set(x[2] for x in it))}}


# ------------------------------------------------------------------ section 7 level rule
def otsu_levels(ratios):
    x = sorted(r for r in ratios if r is not None)
    n = len(x)
    if n < 4:
        return {"two_levels": False, "reason": "fewer than 4 segments", "n": n}
    best = None
    for i in range(1, n):
        if x[i] == x[i - 1]:
            continue
        a, b = x[:i], x[i:]
        w0, w1 = len(a) / n, len(b) / n
        m0, m1 = sum(a) / len(a), sum(b) / len(b)
        bv = w0 * w1 * (m0 - m1) ** 2
        if best is None or bv > best[0]:
            best = (bv, (x[i - 1] + x[i]) / 2, a, b)
    if best is None:
        return {"two_levels": False, "reason": "all ratios equal", "n": n}
    _, thr, a, b = best
    va = float(np.var(a, ddof=1)) if len(a) > 1 else 0.0
    vb = float(np.var(b, ddof=1)) if len(b) > 1 else 0.0
    dA = math.sqrt(2) * abs(np.mean(a) - np.mean(b)) / math.sqrt(va + vb) if va + vb > 0 else float("inf")
    small = min(len(a), len(b)) / n
    two = dA >= 2 and small >= 0.05
    return {"two_levels": two, "threshold": thr, "ashman_D": dA, "smaller_class_share": small,
            "n_low": len(a), "n_high": len(b), "mean_low": float(np.mean(a)), "mean_high": float(np.mean(b)),
            "reason": None if two else "Ashman D < 2 or smaller class < 5 %"}


# ------------------------------------------------------------------ the analysis
def k2_k3(rows, live, inj, use_inj=True, g_list=(G_MAIN,), a2=True):
    day, _ = day_index(rows)
    H = hours_of(rows, inj, use_inj)
    per = live_by_channel(live, rows, inj, use_inj)
    kept = kept_intervals(rows, inj, use_inj)
    res = {}
    for ck in CHANNELS:
        r = {"alert": rate_cells(counts_per_seg(per[ck], rows), H, day, a2)}
        for g in g_list:
            r["episode_g%d" % g] = rate_cells(counts_per_seg(episode_firsts(per[ck], kept, g), rows), H, day, a2)
        res[ck] = r
    return res, per


def k4(rows, live, replay, inj, use_inj=True, g_list=(G_MAIN,)):
    """Replayed valid segments only; identical hours; alerts in injection minutes dropped on both sides."""
    rr = [r for r in rows if r["seg"] in replay]
    if not rr:
        return {"note": "no replayed segment in this set"}
    day, days = day_index(rr)
    per = live_by_channel(live, rr, inj, use_inj)
    out = {"segments": len(rr), "days": len(days)}
    for ck in CHANNELS:
        L_t = {r["seg"]: [] for r in rr}
        starts = [r["t0"] for r in rr]
        for t in per[ck]:
            L_t[rr[bisect.bisect_right(starts, t) - 1]["seg"]].append(t - rr[bisect.bisect_right(starts, t) - 1]["t0"])
        R_t = {r["seg"]: [t for c, t, _ in replay[r["seg"]] if c == ck
                          and not (use_inj and inside(r["t0"] + t, inj)) and t < r["t1"] - r["t0"]] for r in rr}
        cell = {}
        L = np.array([len(L_t[r["seg"]]) for r in rr], float); R = np.array([len(R_t[r["seg"]]) for r in rr], float)
        cell["alert"] = ratio_cell(L, R, day, ck == "HelmetChecker")
        for g in g_list:
            Le = np.array([len(C6.episodes(L_t[r["seg"]], g)) for r in rr], float)
            Re = np.array([len(C6.episodes(R_t[r["seg"]], g)) for r in rr], float)
            cell["episode_g%d" % g] = ratio_cell(Le, Re, day, False)
        dpos_r = {r["day"] for r in rr if R_t[r["seg"]]}
        dpos_l = {r["day"] for r in rr if L_t[r["seg"]]}
        cell["day_k_hat"] = {"replay_pos_days": len(dpos_r), "both_pos_days": len(dpos_r & dpos_l),
                             "k_hat": (len(dpos_r & dpos_l) / len(dpos_r)) if dpos_r else None}
        out[ck] = cell
    return out


def ratio_cell(L, R, day, descriptive):
    out = {"live": float(L.sum()), "replay": float(R.sum()),
           "ratio": float(L.sum() / R.sum()) if R.sum() > 0 else None}
    g_eff = len(set(day[R > 0].tolist()))          # day_cr drops days with zero denominator
    out["G"] = g_eff
    if R.sum() > 0 and L.sum() > 0 and g_eff >= 2:
        iv = A.daycr_log(L, R, day, 0.95)["interval"]
        out["A2p_95"] = iv; out["contains_1"] = iv[0] <= 1 <= iv[1]
        rng = np.random.default_rng(SEED_A2)
        with np.errstate(invalid="ignore", divide="ignore"):
            rb = D.ratio_from_idx(L, R, D.idx_iid(rng, len(L), B_A2))
        out["A2_95"] = D.pct(rb[np.isfinite(rb)])
        out["A2_draws_with_zero_replay"] = int((~np.isfinite(rb)).sum())
    elif R.sum() > 0:
        out["note_interval"] = "fewer than 2 days with replay alerts or zero live: interval not defined"
    if descriptive:
        out["note"] = ("helmet alert-level ratio: descriptive only; it mixes replay->live loss with the "
                       "dedup difference and is not read as a loss factor (ADD2 iii)")
    return out


def k1(k2main, k3main, fs, sim):
    R = k2main["IntrusionChecker"]["alert"]
    f = fs["f_tech_main"]
    if R.get("A2p_975") is None:
        return {"note": "rate interval not defined"}
    cov975 = A.wilson_upper_coverage(int(round(f["neff"])), Z9875, CM) if f["neff"] >= 1 else None
    cov95 = A.wilson_upper_coverage(int(round(f["neff"])), Z95, CM) if f["neff"] >= 1 else None
    out = {"rate": R["rate"], "f": f["p"], "point": R["rate"] * f["p"],
           "main_upper": R["A2p_975"][1] * f["wilson9875"][1],
           "main_label": "joint nominal 97.5 % (union bound of two one-sided 98.75 % limits)",
           "supp_upper": R["A2p_95"][1] * f["wilson95"][1], "supp_label": "joint nominal 95 % (supplement)",
           "U_r_975": R["A2p_975"][1], "U_f_9875": f["wilson9875"][1], "U_r_95": R["A2p_95"][1], "U_f_95": f["wilson95"][1],
           "unsure_bounds_main_upper": [R["A2p_975"][1] * fs["f_tech_unsure_true"]["wilson9875"][1],
                                        R["A2p_975"][1] * fs["f_tech_unsure_false"]["wilson9875"][1]],
           "wilson_exact_cov_9875": cov975 and cov975["inf_coverage_f_le_0.5"],
           "wilson_exact_cov_95": cov95 and cov95["inf_coverage_f_le_0.5"]}
    if sim and "rate_upper_975" in sim and cov975:
        out["joint_sim_coverage_main"] = [sim["rate_upper_975"][0] + out["wilson_exact_cov_9875"] - 1,
                                          sim["rate_upper_975"][1] + out["wilson_exact_cov_9875"] - 1]
    else:
        out["joint_sim_coverage_main"] = "pending (coverage simulation on the site-2 day layout, after close)"
    if sim and "rate_upper_95" in sim and cov95:
        out["joint_sim_coverage_supp"] = [sim["rate_upper_95"][0] + out["wilson_exact_cov_95"] - 1,
                                          sim["rate_upper_95"][1] + out["wilson_exact_cov_95"] - 1]
    Ep = k3main["IntrusionChecker"].get("episode_g%d" % G_MAIN, {})
    fe = fs["f_episode"]
    if Ep.get("rate") is not None and fe["neff"] > 0:
        out["far_ep"] = {"episode_rate": Ep["rate"], "f_ep": fe["p"], "point": Ep["rate"] * fe["p"],
                         "upper_main": (Ep["A2p_975"][1] * fe["wilson9875"][1]) if Ep.get("A2p_975") else None}
    return out


def analyse(c5, logdirs, live, replay, lab, fn, sim, o1):
    inj = [b["excl"] for b in C5.injection_blocks(logdirs)] if logdirs else []
    rel = C6.reload_intervals(logdirs) if logdirs else []
    segs = segment_table(c5, rel)
    main_rows = variant_rows(segs)
    lv = otsu_levels([r["ratio"] for r in main_rows])
    for r in segs:
        r["level"] = (None if not lv["two_levels"] or r["ratio"] is None
                      else ("low" if r["ratio"] < lv["threshold"] else "high"))
    fs = false_share(lab) if lab else None
    var = {"main": dict(rows=main_rows, use_inj=True),
           "injection_minutes_kept": dict(rows=main_rows, use_inj=False),
           "final41_only": dict(rows=variant_rows(segs, sec5=False), use_inj=True),
           "low_ratio_dropped": dict(rows=variant_rows(segs, drop_low=True), use_inj=True)}
    out = {"segments_valid_final41": len(segs), "segments_main": len(main_rows),
           "section5_excluded": [r["seg"] for r in segs if r["sec5_out"]],
           "low_ratio_segments": [r["seg"] for r in segs if r["low"]],
           "injection_intervals": len(inj), "section7_levels": lv, "matrix": {}}
    for name, v in var.items():
        g_list = G_GRID if name == "main" else (G_MAIN,)
        k23, _ = k2_k3(v["rows"], live, inj, v["use_inj"], g_list)
        cell = {"K2": {ck: x["alert"] for ck, x in k23.items()},
                "K3": {ck: {k: y for k, y in x.items() if k.startswith("episode")} for ck, x in k23.items()}}
        if replay is not None:
            cell["K4"] = k4(v["rows"], live, replay, inj, v["use_inj"], g_list)
        if fs:
            cell["K1"] = k1(k23, k23, fs, sim)
        out["matrix"][name] = cell
    if fs:
        out["false_share"] = fs
    if fn:
        out["matrix"]["main"]["K6"] = fn_share(fn)
    if lv["two_levels"]:
        out["section7"] = {}
        for L in ("low", "high"):
            rows = variant_rows(segs, level=L)
            k23, _ = k2_k3(rows, live, inj, True, (G_MAIN,))
            cell = {"segments": len(rows), "days": len(set(r["day"] for r in rows)),
                    "K2": {ck: x["alert"] for ck, x in k23.items()}}
            if replay is not None:
                cell["K4"] = k4(rows, live, replay, inj, True, (G_MAIN,))
            if o1:
                vals = [o1[r["seg"]] for r in rows if r["seg"] in o1]
                cell["o1_descriptors"] = {k: (float(np.median([x[k] for x in vals])) if vals else None)
                                          for k in ("bitrate_kbps", "e_mse")} | {"n": len(vals)}
            out["section7"][L] = cell
    else:
        out["section7"] = "one level (rule not met): no split printed"
    return out


# ------------------------------------------------------------------ FN draw
def draw_fn(c5, logdirs, live, out_csv):
    inj = [b["excl"] for b in C5.injection_blocks(logdirs)]
    rel = C6.reload_intervals(logdirs)
    rows = variant_rows(segment_table(c5, rel))
    kept = kept_intervals(rows, inj)
    intr = sorted(t for t, typ in live if EVENT_MAP.get(typ) == "IntrusionChecker")
    strata = {}
    for a, b in kept:
        m = math.ceil(a / 60) * 60
        while m + 60 <= b:
            i = bisect.bisect_left(intr, m)
            if not (i < len(intr) and intr[i] < m + 60):
                lt = dt.datetime.fromtimestamp(m, TZ)
                d = (lt.date() - D0.date()).days + 1
                blk = (lt.hour - FRAME_START_H) // BLOCK_H + 1
                strata.setdefault((d, blk), []).append(m)
            m += 60
    out = []
    for (d, blk), cand in sorted(strata.items()):
        cand = sorted(cand)
        pick = random.Random(SEED_BASE + 100 * d + blk + 1).sample(cand, min(FN_PER_STRATUM, len(cand)))
        for m in pick:
            out.append({"stratum": "d%02d|b%d" % (d, blk), "N_h": len(cand), "start_local": iso(m)})
    with io.open(out_csv, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, ["window_id", "stratum", "N_h", "start_local"])
        w.writeheader()
        for i, r in enumerate(out):
            w.writerow(dict(window_id="fn_%04d" % (i + 1), **r))
    io.open(out_csv + ".sha256", "w", encoding="utf-8", newline="\n").write("%s *%s\n" % (sha256(out_csv), os.path.basename(out_csv)))
    print("FN windows %d in %d strata -> %s" % (len(out), len(strata), out_csv))
    return out


# ------------------------------------------------------------------ inputs
def read_live(dump, live_csv):
    if dump:
        return C5.events(dump)
    out = []
    with io.open(live_csv, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            t = r["ts"]
            out.append((float(t) if re.fullmatch(r"[0-9.]+", t) else dt.datetime.fromisoformat(t).timestamp(), r["event_type"]))
    return out


def read_replay(rdir):
    return {b: C6.read_alerts(p["alerts"]) for b, p in C6.find_segments(rdir).items()}


def read_o1(p):
    out = {}
    with io.open(p, encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            if r.get("e_mse"):
                out[r["file"].replace(".mp4", "")] = {"bitrate_kbps": float(r["bitrate_kbps"]), "e_mse": float(r["e_mse"])}
    return out


def site1_rows(path):
    """Dry run on a c2_dependence-layout table (site 1): rates and the FAR product only."""
    rows = list(csv.DictReader(io.open(path, encoding="utf-8")))
    day = {}
    for r in rows:
        day.setdefault(r["start"][:10], len(day))
    return rows, np.array([day[r["start"][:10]] for r in rows], dtype=np.int64)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--c5"); ap.add_argument("--logdir", nargs="*", default=[])
    ap.add_argument("--dump"); ap.add_argument("--live-csv"); ap.add_argument("--replay")
    ap.add_argument("--labels"); ap.add_argument("--key"); ap.add_argument("--fn-labels")
    ap.add_argument("--sim"); ap.add_argument("--o1"); ap.add_argument("--out")
    ap.add_argument("--draw-fn"); ap.add_argument("--segments-csv"); ap.add_argument("--fp-fixed", nargs=2, type=int)
    ap.add_argument("--selftest")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest(a.selftest)
    if a.segments_csv:
        site1_dry(a); return 0
    c5 = json.load(io.open(a.c5, encoding="utf-8"))
    live = read_live(a.dump, a.live_csv)
    if a.draw_fn:
        draw_fn(c5, a.logdir, live, a.draw_fn); return 0
    replay = read_replay(a.replay) if a.replay else None
    lab = read_labels(a.labels, a.key) if a.labels else None
    sim = json.load(io.open(a.sim, encoding="utf-8")) if a.sim else None
    o1 = read_o1(a.o1) if a.o1 else None
    res = analyse(c5, a.logdir, live, replay, lab, a.fn_labels, sim, o1)
    res = {"check": "C7 site-2 K1-K4, K6 and ADD3 section 7", "seed_A2": SEED_A2, "B_A2": B_A2,
           "g_main_s": G_MAIN, "g_grid_s": G_GRID, "low_ratio_threshold": LOW_RATIO,
           "inputs": {k: getattr(a, k) for k in ("c5", "logdir", "dump", "live_csv", "replay", "labels", "key", "fn_labels", "sim", "o1")},
           **res}
    io.open(a.out, "w", encoding="utf-8", newline="\n").write(json.dumps(res, indent=1, default=str))
    print("written", a.out)
    return 0


def site1_dry(a):
    """Site-1 dry run: the deployed intrusion rate intervals and the FAR products of
    a2p_rebuild.json must be reproduced from a2p_site1_segments.csv and 0/100 labels."""
    rows, day = site1_rows(a.segments_csv)
    H = np.array([float(r["hours"]) for r in rows])
    out = {}
    for col in [c for c in rows[0] if c not in ("seg", "start", "hours")]:
        out[col] = rate_cells(np.array([float(r[col]) for r in rows]), H, day, a2=False)
    if a.fp_fixed:
        k, n = a.fp_fixed
        lab = [("all", n, "FP" if i < k else "TP", 1.0) for i in range(n)]
        fs = false_share(lab)
        k2 = {"IntrusionChecker": {"alert": out["intrusion_live"]}}
        k3 = {"IntrusionChecker": {}}
        out["K1"] = k1(k2, k3, fs, None)
    if a.out:
        io.open(a.out, "w", encoding="utf-8", newline="\n").write(json.dumps(out, indent=1, default=str))
    return out


# ------------------------------------------------------------------ self test
def selftest(d):
    """3 days x 2 segments (12:00, 12:30) + replay of all 6, one injection block, one restart
    (section 5), one low-ratio segment. Hand-computed expectations below."""
    os.makedirs(d, exist_ok=True)
    rep = os.path.join(d, "replay"); logs = os.path.join(d, "logs")
    os.makedirs(rep, exist_ok=True); os.makedirs(logs, exist_ok=True)
    T = lambda s: dt.datetime.fromisoformat(s).timestamp()
    segs = ["H2_20261129_1200", "H2_20261129_1230", "H2_20261130_1200", "H2_20261130_1230",
            "H2_20261201_1200", "H2_20261201_1230"]
    ratio = {"H2_20261129_1230": 0.50, "H2_20261130_1230": 0.52}
    # injection block 11-30 12:05:01 - 12:11:22 -> excluded [12:04, 12:13) = 540 s of seg 1130_1200
    io.open(os.path.join(logs, "inject.log"), "w", encoding="utf-8").write(
        "[2026-11-30T12:05:01+07:00] BLOCK START\n[2026-11-30T12:11:22+07:00] BLOCK END\n")
    # restart 12-01 12:40 -> reload interval to 12:42:10 -> seg 1201_1230 out under section 5
    io.open(os.path.join(logs, "watchdog.log"), "w", encoding="utf-8").write("[2026-12-01T12:40:00+07:00] RESTART aicamera_ai_engine (x)\n")
    with io.open(os.path.join(logs, "metrics_minute.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["ts", "epoch", "health_ok", "connected", "src_fps", "frame_count", "rx_win_Bps", "d_frame_count", "stalled", "note"])
        w.writerow(["2026-12-01T12:42:10+07:00", 0, 1, 1, 15, 1, 0, 300, 0, ""])
    c5 = {"segments": []}
    for s in segs:
        inj_s = 540.0 if s == "H2_20261130_1200" else 0.0
        c5["segments"].append({"file": s + ".mp4", "valid": True, "exposure_s": 1800.0 - inj_s,
                               "injection_excluded_s": inj_s, "ratio_proc_per_frame": ratio.get(s, 0.77)})
    # live alerts (local times)
    live = [("2026-11-29T12:01:00", "intrusion"), ("2026-11-29T12:03:00", "intrusion"),   # 1 episode (gap 120)
            ("2026-11-29T12:20:00", "intrusion"),                                        # new episode (gap 1020)
            ("2026-11-29T12:31:00", "intrusion"),                                        # seg 1230; gap 660 > 300 -> new
            ("2026-11-30T12:06:00", "intrusion"),                                        # in injection -> dropped
            ("2026-11-30T12:14:00", "intrusion"), ("2026-11-30T12:16:00", "no_helmet"),
            ("2026-12-01T12:10:00", "intrusion"), ("2026-12-01T12:29:00", "intrusion"),
            ("2026-12-01T12:31:00", "intrusion"),                                        # seg 1201_1230 (section 5 out); gap 120 bridges into it
            ("2026-11-29T12:10:00", "unknown_type")]
    live = [(T(t + "+07:00"), e) for t, e in live]
    with io.open(os.path.join(d, "live.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["ts", "event_type"])
        for t, e in live:
            w.writerow([iso(t), e])
    # replay alerts (segment-relative seconds)
    R = {"H2_20261129_1200": [("IntrusionChecker", 60.0), ("IntrusionChecker", 90.0), ("IntrusionChecker", 1200.0)],
         "H2_20261129_1230": [("IntrusionChecker", 60.0)],
         "H2_20261130_1200": [("IntrusionChecker", 400.0), ("IntrusionChecker", 840.0), ("HelmetChecker", 960.0)],
         "H2_20261130_1230": [],
         "H2_20261201_1200": [("IntrusionChecker", 600.0), ("IntrusionChecker", 1700.0), ("HelmetChecker", 100.0)],
         "H2_20261201_1230": [("IntrusionChecker", 60.0)]}
    for s, al in R.items():
        with io.open(os.path.join(rep, s + ".csv"), "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh); w.writerow(["run_id", "video_id", "checker", "t_alert", "confidence", "frame_idx", "track_id", "event_type"])
            for ck, t in al:
                w.writerow(["x", s, ck, t, "", 0, "id1", "v"])
    # labels: 2 strata
    key = [("s1", "A", 100, 2), ("s2", "A", 100, 2), ("s3", "A", 100, 1), ("s4", "A", 100, 1),
           ("s5", "B", 50, 1), ("s6", "B", 50, 1)]
    labs = {"s1": "FP", "s2": "TP", "s3": "TP", "s4": "UNSURE", "s5": "FP", "s6": "SKIP"}
    with io.open(os.path.join(d, "key.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["blind_id", "stratum", "N_h", "n_h", "episode_size", "episode_first", "g_s"])
        for b, k, N, me in key:
            w.writerow([b, k, N, 0, me, 0, 300])
    with io.open(os.path.join(d, "labels.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["blind_id", "label"])
        for b, l in labs.items():
            w.writerow([b, l])
    with io.open(os.path.join(d, "fn.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["window_id", "stratum", "N_h", "label"])
        for i, (k, N, l) in enumerate([("A", 300, "none"), ("A", 300, "missed"), ("A", 300, "unknown"), ("A", 300, "none"),
                                       ("B", 100, "reported_dedup"), ("B", 100, "none"), ("B", 100, "skip")]):
            w.writerow(["fn_%d" % i, k, N, l])
    json.dump(c5, io.open(os.path.join(d, "c5.json"), "w", encoding="utf-8"))
    out = os.path.join(d, "c7_selftest.json")
    main(["--c5", os.path.join(d, "c5.json"), "--logdir", logs, "--live-csv", os.path.join(d, "live.csv"),
          "--replay", rep, "--labels", os.path.join(d, "labels.csv"), "--key", os.path.join(d, "key.csv"),
          "--fn-labels", os.path.join(d, "fn.csv"), "--out", out])
    r = json.load(io.open(out, encoding="utf-8"))
    M = r["matrix"]; m = M["main"]
    hrs_main = (5 * 1800 - 540) / 3600     # 5 segments (1201_1230 out), minus 540 s injection
    # FP share: stratum A (N_h 100) judged {FP, TP, TP} -> 1/3 (UNSURE out), stratum B (N_h 50) {FP} -> 1
    pA, pB = 1 / 3, 1.0
    p = (100 * pA + 50 * pB) / 150
    VA = (100 / 150) ** 2 * (1 - 3 / 100) * pA * (1 - pA) / 2
    neff = min(p * (1 - p) / VA, 4)
    # episode share: A judged s1 (FP, me 2), s2 (TP, me 2), s3 (TP, me 1); B s5 (FP, me 1)
    YA = 100 * (0.5 + 0 + 0) / 3; UA = 100 * (0.5 + 0.5 + 1) / 3; YB = 50 * 1.0; UB = 50 * 1.0
    pep = (YA + YB) / (UA + UB)
    # FN: way1 A (N_h 300) {none, missed, unknown, none} -> 2/4, B (N_h 100) {reported_dedup, none} -> 0
    fn1 = 300 / 400 * 0.5; fn2 = 300 / 400 * 0.25
    sec7 = r["section7"]
    exp = [
        ("section 5 excluded", r["section5_excluded"], ["H2_20261201_1230"]),
        ("segments main", r["segments_main"], 5),
        # intrusion live kept (main): 29/12:01, 12:03, 12:20, 12:31, 30/12:14, 01/12:10, 12:29 -> 7
        ("K2 intr alerts", m["K2"]["IntrusionChecker"]["alerts"], 7.0),
        ("K2 intr hours", round(m["K2"]["IntrusionChecker"]["hours"], 6), round(hrs_main, 6)),
        ("K2 intr rate", round(m["K2"]["IntrusionChecker"]["rate"], 6), round(7 / hrs_main, 6)),
        ("K2 helmet alerts", m["K2"]["HelmetChecker"]["alerts"], 1.0),
        # episodes g300: 29: {12:01,12:03}, {12:20}, {12:31}; 30: {12:14}; 01: {12:10}, {12:29} -> 6
        ("K3 intr episodes g300", m["K3"]["IntrusionChecker"]["episode_g300"]["alerts"], 6.0),
        # g600: 12:20 -> 12:31 gap 660 > 600 still new -> 6; 01: 12:10 -> 12:29 gap 1140 -> 2 -> 6 total
        ("K3 intr episodes g600", m["K3"]["IntrusionChecker"]["episode_g600"]["alerts"], 6.0),
        # g30: every alert its own episode except none (12:01->12:03 is 120 s) -> 7
        ("K3 intr episodes g30", m["K3"]["IntrusionChecker"]["episode_g30"]["alerts"], 7.0),
        # injection kept: +1 alert (30/12:06); hours + 540 s
        ("K2 intr inj kept", M["injection_minutes_kept"]["K2"]["IntrusionChecker"]["alerts"], 8.0),
        # 30/12:06 comes back; 12:06 -> 12:14 gap 480 > 300, so a new episode: 7
        ("K3 intr inj kept g300", M["injection_minutes_kept"]["K3"]["IntrusionChecker"]["episode_g300"]["alerts"], 7.0),
        # FINAL 4.1 only: seg 1201_1230 back: +1 alert (12:31); 12:29 -> 12:31 gap 120 within kept time -> same episode
        ("K2 intr FINAL-only", M["final41_only"]["K2"]["IntrusionChecker"]["alerts"], 8.0),
        ("K3 intr FINAL-only g300", M["final41_only"]["K3"]["IntrusionChecker"]["episode_g300"]["alerts"], 6.0),
        # low dropped: 1129_1230 (12:31) and 1130_1230 out -> 6 alerts
        ("K2 intr low dropped", M["low_ratio_dropped"]["K2"]["IntrusionChecker"]["alerts"], 6.0),
        # K4 main, intrusion: live per seg 29a 3, 29b 1, 30a 1, 30b 0, 01a 2 = 7; replay 3,1,(400 in inj [240,780) -> out) 1, 0, 2 = 7
        ("K4 intr live", m["K4"]["IntrusionChecker"]["alert"]["live"], 7.0),
        ("K4 intr replay", m["K4"]["IntrusionChecker"]["alert"]["replay"], 7.0),
        # episodes g300 per seg: live 29a 2, 29b 1, 30a 1, 01a 2 = 6; replay 29a {60,90},{1200} 2, 29b 1, 30a 1, 01a 2 = 6
        ("K4 intr ep live", m["K4"]["IntrusionChecker"]["episode_g300"]["live"], 6.0),
        ("K4 intr ep replay", m["K4"]["IntrusionChecker"]["episode_g300"]["replay"], 6.0),
        # helmet: replay-positive days 30 (960 s), 01 (100 s) -> 2; live-positive day 30 -> k_hat 1/2
        ("K4 helmet k_hat", m["K4"]["HelmetChecker"]["day_k_hat"], {"replay_pos_days": 2, "both_pos_days": 1, "k_hat": 0.5}),
        ("K1 f", round(r["false_share"]["f_tech_main"]["p"], 10), round(p, 10)),
        ("K1 neff", round(r["false_share"]["f_tech_main"]["neff"], 8), round(neff, 8)),
        ("K1 U_f 98.75", round(m["K1"]["U_f_9875"], 10), round(CM.wilson(p * neff, neff, Z9875)[1], 10)),
        ("K1 product", round(m["K1"]["main_upper"], 8), round(m["K1"]["U_r_975"] * m["K1"]["U_f_9875"], 8)),
        ("K1 UNSURE->false share", round(r["false_share"]["f_tech_unsure_false"]["p"], 10), round((100 * 2 / 4 + 50) / 150, 10)),
        ("K1 f_event (DUP none)", round(r["false_share"]["f_event"]["p"], 10), round(p, 10)),
        ("K1 f_episode", round(r["false_share"]["f_episode"]["p"], 10), round(pep, 10)),
        ("K6 way1", round(m["K6"]["way1_unknown_missed"]["p"], 10), round(fn1, 10)),
        ("K6 way2", round(m["K6"]["way2_unknown_reported"]["p"], 10), round(fn2, 10)),
        # section 7: main ratios 0.77 x3, 0.50, 0.52 -> Otsu cut (0.52+0.77)/2; D large; smaller class 2/5
        ("sec7 two levels", (sec7 if isinstance(sec7, str) else sorted(sec7)), ["high", "low"]),
        ("sec7 threshold", round(r["section7_levels"]["threshold"], 6), 0.645),
        ("sec7 low segs", sec7["low"]["segments"] if isinstance(sec7, dict) else None, 2),
        ("sec7 low K2 intr", sec7["low"]["K2"]["IntrusionChecker"]["alerts"] if isinstance(sec7, dict) else None, 1.0),
        ("A2' 95 = day_cr bitwise", m["K2"]["IntrusionChecker"]["day_cr_95_reproduced_bitwise"], True),
    ]
    bad = [(nm, g_, w_) for nm, g_, w_ in exp if g_ != w_]
    for nm, g_, w_ in exp:
        print("%-34s %s" % (nm, "OK" if g_ == w_ else "FAIL got %s want %s" % (g_, w_)))
    # FN draw on the same data: strata d01|b1, d02|b1, d03|b1
    fnp = os.path.join(d, "fn_draw.csv")
    draw_fn(c5, [logs], live, fnp)
    rows = list(csv.DictReader(io.open(fnp, encoding="utf-8")))
    # d01: 60 minutes kept, intrusion minutes 12:01, 12:03, 12:20, 12:31 -> 56 candidates
    # d02: 51 kept minutes (12:00-12:04 and 12:13-13:00), intrusion 12:14 -> 50 (12:06 alert lies in excluded time)
    # d03: only seg 1200 (1230 out by section 5): 30 minutes, intrusion 12:10, 12:29 -> 28
    nh = {x["stratum"]: int(x["N_h"]) for x in rows}
    fexp = [("FN strata N_h", nh, {"d01|b1": 56, "d02|b1": 50, "d03|b1": 28}), ("FN windows", len(rows), 15),
            ("FN no window in injection", any("2026-11-30T12:0" in x["start_local"] and x["start_local"][14:16] in ("04", "05", "06", "07", "08", "09")
                                              for x in rows), False),
            ("FN draw reproducible", [x["start_local"] for x in rows] == [x["start_local"] for x in draw_fn(c5, [logs], live, fnp)], True)]
    for nm, g_, w_ in fexp:
        print("%-34s %s" % (nm, "OK" if g_ == w_ else "FAIL got %s want %s" % (g_, w_)))
    bad += [(nm, g_, w_) for nm, g_, w_ in fexp if g_ != w_]
    n_all = len(exp) + len(fexp)
    print("C7 SELFTEST", "PASS (%d/%d)" % (n_all, n_all) if not bad else "FAIL (%d of %d)" % (len(bad), n_all))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
