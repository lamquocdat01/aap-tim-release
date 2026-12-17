#!/usr/bin/env python3
r"""A2' rebuild -- every interval that rested on A2, recomputed under A2'.

A2  (current text): the pairs (K_j, h_j) are i.i.d. across the 175 segments.
A2' (accepted 29-11): calendar days are independent; any dependence within a
    day is allowed (diurnal cycle, persistence, clustered alerts).

Estimator (C2 recommendation "dayCR-t-log", not re-derived): the day-cluster-
robust ratio interval for R = sum K / sum h, CR1 scaling G/(G-1), delta method
on log R, critical value t(G-1); G = 7 calendar days at site 1. The 95 %
interval is c2_dependence.day_cr() itself; other levels reuse its s.e. and
c2_dependence.log_ci() with t(G-1) at the other quantile (the call is checked
to reproduce day_cr() bit for bit at 95 %).

What is rebuilt
  (a) Table I replay-rate intervals (IntrusionChecker, HelmetChecker,
      FallChecker); must reproduce C2 section C2.2 row f' (c2_dependence.json).
  (b) Deployed (live) intrusion rate, 95 % and 97.5 % intervals; the intrusion
      FAR upper limits built exactly as p1_table1_rebuild.py builds them
      (rate 97.5 % upper x Wilson 97.5 % upper = "joint >= 95 %" (Bonferroni);
      rate 95 % upper x Wilson 95 % upper = "joint >= 90 %"). Only the rate
      component changes; 0/100 and the Wilson limits are read from
      p1_table1_rebuild.json and re-derived with _common.wilson as a check.
  (c) P6: corpus CI of the fall rate on the data p6_prediction_interval.py uses
      (A1_FALL_BY_SEGMENT.json, key "0.525" = \CntDFivesTheta). The prediction
      interval of the eight-segment draw is design-based and is carried over
      unchanged (argument in the JSON); the stored replicate arrays are re-read
      to confirm the carried values.
  (d) Zero rows (smoke/fire, running): day-level distribution-free statement
      under A2' next to the Poisson episode limit.
  (e) The A2 values, read from theory_numbers.json, generated_counts.json and
      p1/p6 JSON (never typed), for the comparison table.
Coverage of every printed A2' interval is merged from c2_coverage_sim.json
(intrusion and helmet replay, as C2 ran them) and a2p_coverage_sim.json (fall,
fall at 0.525, deployed intrusion, one-sided levels).

Run order: a2p_rebuild.py (writes a2p_site1_segments.csv) -> a2p_coverage_sim.py
-> a2p_rebuild.py again (merges coverage) -> a2p_make_macros.py.
No RNG is used here (every A2' interval is closed form). Read-only inputs;
bytecode writing disabled; nothing is written outside 07_Resubmit3/analysis.
"""
import csv
import datetime as dt
import hashlib
import io
import json
import math
import os
import re
import sys

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402
from scipy import stats  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
R3 = os.path.dirname(HERE)
TIM = os.path.dirname(R3)
TC = os.path.join(TIM, "scripts", "theory_checks")
SRC = os.path.join(R3, "src")
sys.path.insert(0, HERE)
import c2_dependence as D  # noqa: E402

REGEX, TZH = r"_(\d{8})_(\d{4})", 7.0
OUT = os.path.join(HERE, "a2p_rebuild.json")
SEG_CSV = os.path.join(HERE, "a2p_site1_segments.csv")
C2_SEG_CSV = os.path.join(HERE, "c2_site1_segments.csv")
C2_DEP = os.path.join(HERE, "c2_dependence.json")
C2_SIM = os.path.join(HERE, "c2_coverage_sim.json")
A2P_SIM = os.path.join(HERE, "a2p_coverage_sim.json")
P6_THETA = "0.525"
TABLE1 = [("IntrusionChecker", "intrusion_replay"), ("HelmetChecker", "helmet_replay"),
          ("FallChecker", "fall_replay")]
ZERO_ROWS = ["SmokeFireChecker", "RunningChecker"]
SC_ORDER = ["S0_iid", "S1_diurnal_day_white", "S2_diurnal_day_AR1",
            "S3_diurnal_day_ARFIMA_d0.2", "S4_diurnal_day_ARFIMA_d0.4"]
SC_SHORT = dict(zip(SC_ORDER, ["S0", "S1", "S2", "S3", "S4"]))
CHECKS = []


def check(name, ok, detail=None):
    CHECKS.append({"check": name, "ok": bool(ok), "detail": detail})
    if not ok:
        print("CHECK FAILED:", name, detail)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def jload(path):
    return json.load(io.open(path, encoding="utf-8"))


def tex_macros(path):
    """\\newcommand{\\Name}{value} -> {Name: value} (read-only parse of a .tex copy)."""
    bs = chr(92)
    pat = re.compile(re.escape(bs) + r"newcommand\{" + re.escape(bs) + r"([A-Za-z]+)\}\{(.*)\}\s*$")
    out = {}
    for line in io.open(path, encoding="utf-8"):
        m = pat.match(line.strip())
        if m:
            out[m.group(1)] = m.group(2)
    return out


# ----------------------------------------------------------------------------- estimator
def daycr_log(K, H, day, level):
    """dayCR-t-log at a two-sided level. 95 % = c2_dependence.day_cr() as is."""
    K = np.asarray(K, float)
    H = np.asarray(H, float)
    lin, lg, se, G, t975 = D.day_cr(K, H, day)
    nd = int(day.max()) + 1                      # R exactly as day_cr forms it
    kd = np.bincount(day, weights=K, minlength=nd)
    hd = np.bincount(day, weights=H, minlength=nd)
    ok = hd > 0
    R = kd[ok].sum() / hd[ok].sum()
    same = D.log_ci(R, se, t975) == lg
    tq = float(stats.t.ppf(1 - (1 - level) / 2, G - 1))
    iv = D.log_ci(R, se, tq)
    return {"level": level, "rate": float(R), "interval": [float(iv[0]), float(iv[1])],
            "se": float(se), "se_over_rate": float(se / R) if R > 0 else None, "G": int(G),
            "t_quantile": 1 - (1 - level) / 2, "t_crit": tq,
            "se_iid": float(D.hac_ci(K, H, 0)[1]),
            "day_cr_95_reproduced_bitwise": bool(same)}


def wilson_upper_coverage(n, z, C):
    """Exact one-sided coverage P_f(f <= U(K)), K ~ Bin(n, f), of the Wilson upper
    limit; infimum over f in (0, 1) and over f in (0, 0.10] (evaluated on a fine
    grid plus just above every jump U(k))."""
    U = np.array([C.wilson(k, n, z)[1] for k in range(n + 1)])
    f = np.unique(np.r_[np.linspace(1e-6, 1 - 1e-6, 200001), U[:-1] * (1 + 1e-12) + 1e-15])
    f = f[(f > 0) & (f < 1)]
    kstar = np.searchsorted(U, f, side="left")          # first k with U(k) >= f
    cov = stats.binom.sf(kstar - 1, n, f)
    i = int(np.argmin(cov))
    j = int(np.argmin(np.where(f <= 0.5, cov, 2)))
    k = int(np.argmin(np.where(f <= 0.10, cov, 2)))
    return {"n": n, "z": z, "nominal_one_sided": float(stats.norm.cdf(z)),
            "inf_coverage_all_f": float(cov[i]), "argmin_f": float(f[i]),
            "inf_coverage_f_le_0.5": float(cov[j]), "argmin_f_le_0.5": float(f[j]),
            "inf_coverage_f_le_0.10": float(cov[k]), "argmin_f_le_0.10": float(f[k]),
            "used_for_joint_bound": "inf over f <= 0.5 (a false fraction above one half is not a false-alarm "
                                    "regime; the all-f infimum is attained at f > 0.99)"}


# ----------------------------------------------------------------------------- coverage merge
def mc_band(nominal, reps):
    h = 1.959963984540054 * math.sqrt(nominal * (1 - nominal) / reps)
    return [nominal - h, nominal + h]


def pct_label(nominal):
    s = ("%.2f" % (100 * nominal)).rstrip("0").rstrip(".")
    return s + " %"


def summarize(by, nominal, reps, source, kind, scenarios_note):
    core = [by[s]["coverage"] for s in ("S0", "S1", "S2", "S3")]
    lo, hi = min(core), max(core)
    s4 = by["S4"]["coverage"]
    band = mc_band(nominal, reps)
    phrase = ("nominal %s%s, simulated %.2f–%.2f (ZC S0–S3, site-1 layout, %s reps); "
              "%.2f under long memory (S4, d = 0.4)" % (
                  pct_label(nominal), " (one-sided upper)" if kind.startswith("upper") else "",
                  lo, hi, "{:,}".format(reps).replace(",", " "), s4))
    return {"kind": kind, "nominal": nominal, "source": source, "family": "ZC", "layout": "site-1 csv",
            "estimand": "theta_A (expected rate over the fixed site-1 layout)", "reps": reps,
            "mc_band_at_nominal": band, "by_scenario": by, "range_S0_S3": [lo, hi], "stress_S4": s4,
            "scenarios_note": scenarios_note, "phrase": phrase}


def cov_c2(c2, ch):
    fam = c2["channels"][ch]["families"]["ZC"]
    by, reps = {}, None
    for sc in SC_ORDER:
        r = fam[sc]["layouts"]["csv"]
        m = r["methods"]["f_day_cr_t_log"]
        reps = r["reps"]
        by[SC_SHORT[sc]] = {"coverage": m["coverage_A"], "mc_se": m["mc_se"], "miss_low": m["miss_low_A"],
                            "miss_high": m["miss_high_A"], "coverage_B": m["coverage_B"],
                            "median_rel_width": m["median_rel_width"], "reps": r["reps"],
                            "params": {k: fam[sc]["params"].get(k) for k in ("kind", "par", "s_e", "w")}}
    return summarize(by, 0.95, reps, "c2_coverage_sim.json (seed %s, B = %s)" % (c2["seed"], c2["args"]["boot"]),
                     "two_sided_95", "C2 calibration, f_day_cr_t_log, unchanged")


def cov_a2p(sim, ch, key, nominal):
    if sim is None or ch not in sim["channels"]:
        return {"status": "pending: run a2p_coverage_sim.py, then a2p_rebuild.py again"}
    scs = sim["channels"][ch]["scenarios"]
    by, reps = {}, None
    for sc in SC_ORDER:
        r = scs[sc]
        c = r["coverage"][key]
        reps = r["reps"]
        by[SC_SHORT[sc]] = dict(c, reps=r["reps"], params={k: r["params"].get(k) for k in ("kind", "par", "s_e", "w")})
    return summarize(by, nominal, reps, "a2p_coverage_sim.json (seed %s)" % sim["seed"], key,
                     sim["channels"][ch].get("calibration_note", ""))


# ----------------------------------------------------------------------------- main
def main():
    stamp = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    rows, chans, src = D.load_site1(TC, None, None, REGEX, TZH)
    C = sys.modules["_common"]
    lay = D.layout(rows, 30)
    H = np.array([r["hours"] for r in rows])
    day = lay["day"]
    G = int(day.max()) + 1
    p1 = jload(os.path.join(TC, "p1_table1_rebuild.json"))
    p6 = jload(os.path.join(TC, "p6_prediction_interval.json"))
    p6s = jload(os.path.join(TC, "p6_stratified.json"))
    tn = jload(os.path.join(TC, "theory_numbers.json"))["macros"]
    cnt = C.counts()
    src_cnt = tex_macros(os.path.join(SRC, "generated_counts.tex"))
    src_thn = tex_macros(os.path.join(SRC, "theory_numbers.tex"))
    c2dep = jload(C2_DEP)
    c2sim = jload(C2_SIM)
    a2psim = jload(A2P_SIM) if os.path.exists(A2P_SIM) else None

    # ---- data checks against the alpha pipeline
    check("segments = 175 = p1", len(rows) == p1["segments"] == 175, len(rows))
    check("hours = p1 hours (1e-9)", abs(H.sum() - p1["hours"]) < 1e-9, [float(H.sum()), p1["hours"]])
    check("G = 7 calendar days, every day observed", G == 7 and np.all(np.bincount(day) > 0),
          np.bincount(day).tolist())
    for ck, ch in TABLE1:
        k = sum(r[ch] for r in rows)
        check("%s alerts = p1" % ck, k == p1["table"][ck]["alerts"], [k, p1["table"][ck]["alerts"]])
    kdep = sum(r["intrusion_live"] for r in rows)
    check("deployed intrusion alerts = p1 = generated_counts", kdep == p1["intrusion_far"]["deployed_basis"]["deployed_alerts"]
          == cnt["far_deployed_intrusionchecker_alerts"], kdep)
    ins = C.load_insitu()
    for ck in ZERO_ROWS:
        k = sum((ins["per_seg"][s] or {}).get(ck, 0) for s in ins["order"])
        check("%s: measured and 0 replay alerts" % ck, k == 0 and ck in ins["measured"], k)
    for k in ("IntrusionDepFarHiJoint", "IntrusionDepFarHiNinety", "PsixCILo", "PsixCIHi",
              "PsixStratPILo", "PsixStratPIHi", "ZeroLimitEpisode"):
        check("src/theory_numbers.tex ThN%s = theory_numbers.json" % k, src_thn.get("ThN" + k) == tn[k], [src_thn.get("ThN" + k), tn[k]])

    # ---- calibration table for a2p_coverage_sim.py (c2 columns + fall at 0.525)
    a1 = jload(C.A1_FALL)["segments"]
    seg_names = [r["seg"] for r in rows]
    check("A1_FALL segments = site-1 segments", set(a1) == set(seg_names), len(a1))
    check("A1_FALL '0.45' = Table I FallChecker per segment",
          all(a1[r["seg"]]["alerts"]["0.45"] == r["fall_replay"] for r in rows))
    rows2 = [dict(r, fall_replay_t0525=int(a1[r["seg"]]["alerts"][P6_THETA])) for r in rows]
    chans2 = chans + ["fall_replay_t0525"]
    D.write_seg_csv(SEG_CSV, rows2, chans2)
    with io.open(SEG_CSV, encoding="utf-8") as fa, io.open(C2_SEG_CSV, encoding="utf-8") as fb:
        a = [l.rstrip("\n").split(",")[:7] for l in fa]
        b = [l.rstrip("\n").split(",") for l in fb]
    check("a2p_site1_segments.csv first 7 columns = c2_site1_segments.csv", a == b)

    out = {"check": "A2' rebuild", "generated": stamp, "python": sys.version.split()[0],
           "numpy": np.__version__, "scipy": __import__("scipy").__version__,
           "assumptions": {
               "A2": "pairs (K_j, h_j) i.i.d. across segments, arbitrary dependence inside a segment",
               "A2prime": "calendar days independent; arbitrary dependence within a day"},
           "estimator": {"name": "dayCR-t-log",
                         "definition": ("R = sum K / sum h; u_d = K_d - R h_d per calendar day; "
                                        "se = sqrt(G/(G-1) sum u_d^2) / sum h; interval R exp(-/+ t se/R), "
                                        "t = t_{G-1} quantile at 1 - (1 - level)/2"),
                         "code": "c2_dependence.day_cr (95 %) and c2_dependence.log_ci (other levels)",
                         "G": G, "t_crit_95": float(stats.t.ppf(0.975, G - 1)),
                         "t_crit_97_5": float(stats.t.ppf(0.9875, G - 1)), "rng": "none (closed form)"},
           "data": {"segments": len(rows), "hours": float(H.sum()), "days": lay["days"],
                    "weekdays": lay["weekday"], "segments_per_day": np.bincount(day).tolist(),
                    "hours_per_day": np.bincount(day, weights=H).round(4).tolist(),
                    "day_rule": "calendar day of the segment start, site clock UTC+7 (c2_dependence.layout)",
                    "loader": src["loader"],
                    "inputs_sha256": {os.path.relpath(p, TIM).replace(os.sep, "/"): sha256(p) for p in (
                        C.COUNTS, C.A1_FALL, C.LIVE_INDEX, os.path.join(TC, "p1_table1_rebuild.json"),
                        os.path.join(TC, "p6_prediction_interval.json"), os.path.join(TC, "p6_stratified.json"),
                        os.path.join(TC, "theory_numbers.json"), C2_DEP, C2_SIM)},
                    "calibration_csv": {"path": os.path.basename(SEG_CSV), "sha256": sha256(SEG_CSV),
                                        "columns": ["seg", "start", "hours"] + chans2}},
           "seeds": {"a2p_rebuild": "none (closed form)",
                     "A2_values": {"Table I": "random.Random(20260905), 10 000 reps (p1 / count_everything)",
                                   "deployed rate + FAR": "random.Random(20260905), 10 000 reps (p1)",
                                   "P6": "numpy default_rng(20260911), 20 000 reps (p6)"},
                     "coverage_c2": c2sim["seed"],
                     "coverage_a2p": a2psim["seed"] if a2psim else None}}

    # ---- (a) Table I
    t1 = {}
    for ck, ch in TABLE1:
        key = ck.lower()
        K = np.array([r[ch] for r in rows], float)
        e = daycr_log(K, H, day, 0.95)
        f_prime = c2dep["channels"][ch]["intervals95"]["f_day_cr_t_log"]
        check("%s reproduces C2 f' (1e-9)" % ck, max(abs(e["interval"][i] - f_prime[i]) for i in (0, 1)) < 1e-9,
              [e["interval"], f_prime])
        check("%s day_cr bitwise at 95 %%" % ck, e["day_cr_95_reproduced_bitwise"])
        old_full = p1["table"][ck]["interval"]
        mname = ck[0] + ck[1:].lower()          # IntrusionChecker -> Intrusionchecker
        old_print = [src_cnt["CntFar%sPooledCiLo" % mname], src_cnt["CntFar%sPooledCiHi" % mname]]
        old_json = [cnt["far_%s_pooled_ci_lo" % key], cnt["far_%s_pooled_ci_hi" % key]]
        check("%s A2 interval: src/generated_counts.tex = generated_counts.json = p1 (4 dp)" % ck,
              [float(x) for x in old_print] == [float(x) for x in old_json]
              and all("%.4f" % old_full[i] == "%.4f" % float(old_json[i]) for i in (0, 1)),
              [old_print, old_json, old_full])
        e.update({"channel": ck, "alerts": int(K.sum()),
                  "A2": {"interval": old_full, "printed": old_print,
                         "macros": ["CntFar%sPooledCiLo" % mname, "CntFar%sPooledCiHi" % mname],
                         "method": "i.i.d. segment block bootstrap, random.Random(20260905), 10 000 reps"},
                  "width_ratio": (e["interval"][1] - e["interval"][0]) / (old_full[1] - old_full[0]),
                  "c2_f_prime": f_prime})
        t1[ck] = e
    out["table1"] = t1

    # ---- (b) deployed intrusion rate and FAR
    Kd = np.array([r["intrusion_live"] for r in rows], float)
    d95 = daycr_log(Kd, H, day, 0.95)
    d975 = daycr_log(Kd, H, day, 0.975)
    fprime_live = c2dep["channels"]["intrusion_live"]["intervals95"]["f_day_cr_t_log"]
    check("deployed 95 % reproduces C2 f' intrusion live (1e-9)",
          max(abs(d95["interval"][i] - fprime_live[i]) for i in (0, 1)) < 1e-9, [d95["interval"], fprime_live])
    pf = p1["intrusion_far"]
    db = pf["deployed_basis"]
    n_lab, k_fp = pf["fp_labelled"], pf["fp_count"]
    w95, w975 = pf["fp_wilson95"], pf["fp_wilson97_5"]
    z975 = float(stats.norm.ppf(0.9875))
    check("0/100 labels: p1 = generated_counts", k_fp == round(float(cnt["intrusion_fp_fraction"]) * n_lab) == 0
          and n_lab == int(tn["IntrusionFpLabelled"]) == 100, [k_fp, n_lab])
    check("Wilson 95 % upper: p1 = _common.wilson = generated_counts (4 dp)",
          abs(C.wilson(k_fp, n_lab)[1] - w95[1]) < 1e-15 and "%.4f" % w95[1] == cnt["intrusion_fp_fraction_ci_hi"],
          [w95[1], cnt["intrusion_fp_fraction_ci_hi"]])
    check("Wilson 97.5 % upper: p1 = _common.wilson(z = Phi^-1(0.9875))",
          abs(C.wilson(k_fp, n_lab, z=2.241402727604947)[1] - w975[1]) < 1e-15 and abs(z975 - 2.241402727604947) < 1e-12,
          [w975[1], z975])
    far_joint = d975["interval"][1] * w975[1]
    far_ninety = d95["interval"][1] * w95[1]
    check("A2 FAR values: p1 -> theory_numbers (4 dp)", "%.4f" % db["far_upper_joint95_bonferroni"] == tn["IntrusionDepFarHiJoint"]
          and "%.4f" % db["far_upper_product_of_95"] == tn["IntrusionDepFarHiNinety"],
          [tn["IntrusionDepFarHiJoint"], tn["IntrusionDepFarHiNinety"]])
    wc95 = wilson_upper_coverage(n_lab, 1.959963984540054, C)
    wc975 = wilson_upper_coverage(n_lab, 2.241402727604947, C)
    out["deployed_intrusion"] = {
        "alerts": int(Kd.sum()), "rate": d95["rate"], "ci95": d95, "ci97_5": d975,
        "A2": {"ci95": db["deployed_rate_ci95"], "ci97_5": db["deployed_rate_ci97_5"],
               "method": "i.i.d. segment block bootstrap, random.Random(20260905), 10 000 reps (p1_table1_rebuild.json)"},
        "width_ratio_95": (d95["interval"][1] - d95["interval"][0]) / (db["deployed_rate_ci95"][1] - db["deployed_rate_ci95"][0]),
        "width_ratio_97_5": (d975["interval"][1] - d975["interval"][0]) / (db["deployed_rate_ci97_5"][1] - db["deployed_rate_ci97_5"][0]),
        "upper_ratio_95": d95["interval"][1] / db["deployed_rate_ci95"][1],
        "upper_ratio_97_5": d975["interval"][1] / db["deployed_rate_ci97_5"][1]}
    out["far"] = {
        "construction": "p1_table1_rebuild.py, rate component replaced by dayCR-t-log",
        "labels": {"labelled": n_lab, "false": k_fp, "source": "p1_table1_rebuild.json (checked against generated_counts.json and _common.wilson)",
                   "wilson95_upper": w95[1], "wilson97_5_upper": w975[1],
                   "wilson_exact_one_sided_coverage_95": wc95, "wilson_exact_one_sided_coverage_97_5": wc975,
                   "assumption": "A3 (labels a simple random sample of deployed alerts); untouched by A2'"},
        "point": 0.0,
        "upper_joint95_bonferroni": far_joint,
        "upper_product_of_95": far_ninety,
        "rate_component": {"joint": d975["interval"][1], "ninety": d95["interval"][1]},
        "A2": {"upper_joint95_bonferroni": db["far_upper_joint95_bonferroni"],
               "upper_product_of_95": db["far_upper_product_of_95"],
               "printed": {"IntrusionDepFarHiJoint": tn["IntrusionDepFarHiJoint"],
                           "IntrusionDepFarHiNinety": tn["IntrusionDepFarHiNinety"]}},
        "ratio_joint": far_joint / db["far_upper_joint95_bonferroni"],
        "ratio_ninety": far_ninety / db["far_upper_product_of_95"],
        "level_accounting": (
            "p1 labels the 97.5 % x 97.5 % product 'joint >= 95 %' and the 95 % x 95 % product 'joint >= 90 %' "
            "(union bound over two-sided misses). Only an upper miss of either factor can make "
            "r f > U_r U_f, and each factor's upper limit is one-sided 98.75 % (resp. 97.5 %), so the union "
            "bound gives one-sided joint >= 97.5 % (resp. >= 95 %). Labels kept as p1 has them; flagged for the author.")}

    # ---- (c) P6
    names = list(a1)
    Hp = np.array([a1[s]["hours"] for s in names])
    Kp = np.array([a1[s]["alerts"][P6_THETA] for s in names], float)
    dmap = {r["seg"]: int(d) for r, d in zip(rows, day)}
    dayp = np.array([dmap[s] for s in names])
    check("P6 data = p6_prediction_interval.json (alerts, hours, rate)",
          int(Kp.sum()) == p6["corpus_alerts"] and abs(Hp.sum() - p6["corpus_hours"]) < 1e-12
          and abs(Kp.sum() / Hp.sum() - p6["corpus_rate"]) < 1e-15, [int(Kp.sum()), float(Hp.sum())])
    check("P6 theta key = \\CntDFivesTheta", src_cnt.get("CntDFivesTheta") == P6_THETA, src_cnt.get("CntDFivesTheta"))
    p6ci = daycr_log(Kp, Hp, dayp, 0.95)
    J, n8 = len(names), 8
    vf_iid = math.sqrt(J / n8 - 1)
    vf_a2p = vf_iid * p6ci["se_iid"] / p6ci["se"]
    check("VarFactor sqrt(J/n-1) = theory_numbers PsixVarFactor", "%.2f" % vf_iid == tn["PsixVarFactor"], vf_iid)
    rs = np.load(os.path.join(TC, "p6_rates_stratified.npy"), allow_pickle=False)
    rsim = np.load(os.path.join(TC, "p6_rates_simple.npy"), allow_pickle=False)
    q_s = np.quantile(rs, [0.025, 0.975]).tolist()
    q_r = np.quantile(rsim, [0.025, 0.975]).tolist()
    cond = p6s["universes"]["conditional"]
    check("stored stratified replicates reproduce PI [0, 1.892]", np.allclose(q_s, cond["pi95"], rtol=0, atol=1e-12)
          and abs(float((rs >= p6s["observed"]).mean()) * 100 - cond["p_rate_ge_observed_pct"]) < 1e-9, q_s)
    check("stored SRS replicates reproduce PI [0, 2.281]", np.allclose(q_r, p6["pi95_8seg"], rtol=0, atol=1e-12), q_r)
    upper_vs_obs = "below" if p6ci["interval"][1] < p6["observed_d5s_oos"] else "at or above"
    out["p6"] = {
        "theta": float(P6_THETA),
        "theta_note": ("the P6 corpus rate 0.5240 /h is the fall replay at theta = 0.525 (\\CntDFivesTheta, key "
                       "'0.525' of A1_FALL_BY_SEGMENT.json, the key p6_prediction_interval.py reads); Table I's fall row "
                       "is theta = 0.45 (1.0838 /h)"),
        "data": "A1_FALL_BY_SEGMENT.json, %d segments, %d alerts, %.4f h" % (J, int(Kp.sum()), Hp.sum()),
        "corpus_rate": p6ci["rate"], "ci95": p6ci,
        "A2": {"ci95": p6["corpus_ci95"], "printed": [tn["PsixCILo"], tn["PsixCIHi"]],
               "macros": ["ThNPsixCILo", "ThNPsixCIHi"],
               "method": "i.i.d. segment bootstrap, numpy default_rng(20260911), first call rng.integers(0,175,(20000,175))"},
        "width_ratio": (p6ci["interval"][1] - p6ci["interval"][0]) / (p6["corpus_ci95"][1] - p6["corpus_ci95"][0]),
        "a2p_upper_vs_observed": "%s the observed verification rate %.4f" % (upper_vs_obs, p6["observed_d5s_oos"]),
        "prediction_interval": {
            "changed_by_A2prime": False,
            "argument": (
                "The PI is design-based: conditional on the 175 corpus values (h_j, K_j), the law of the "
                "eight-segment rate R_8 is fixed by the registered randomisation alone (simple random sampling or the "
                "registered stratified draw, executed by a seeded program), and the Monte Carlo replicates draw "
                "from that randomisation, not from a model of the corpus. A2 and A2' are superpopulation statements "
                "about how the corpus values were generated; neither enters the conditional law of R_8. Dependence "
                "between segments (within or across days) changes what the corpus is evidence for about the "
                "long-run rate, i.e. the CI, but not which subsets of the fixed corpus the design can return. The "
                "unconditional universe redraws the sweep sample too and is still a randomisation over the fixed "
                "corpus. What A2' does change is the first-order comparison sqrt(J/n - 1): that factor is the ratio "
                "of the design s.d. of R_8 to the i.i.d. s.e. of the corpus rate; against the A2' s.e. it becomes "
                "sqrt(J/n - 1) x se_iid / se_dayCR."),
            "carried_over": {
                "stratified_conditional": {"pi95": cond["pi95"], "p_ge_observed_pct": cond["p_rate_ge_observed_pct"],
                                           "p_zero_pct": cond["p_rate_zero_pct"], "observed_in_PI": cond["observed_in_PI"],
                                           "macros": ["ThNPsixStratPILo", "ThNPsixStratPIHi", "ThNPsixStratPge",
                                                      "ThNPsixStratPzero", "ThNPsixStratInOut"]},
                "stratified_unconditional": p6s["universes"]["unconditional"],
                "simple_random_sample": {"pi95": p6["pi95_8seg"], "p_ge_observed_pct": p6["p_rate_ge_observed_pct"],
                                         "p_zero_pct": p6["p_rate_zero_pct"]},
                "recheck": "quantiles of the stored replicate arrays p6_rates_stratified.npy / p6_rates_simple.npy (read-only)"}},
        "var_factor": {"iid": vf_iid, "A2prime": vf_a2p, "se_iid": p6ci["se_iid"], "se_dayCR": p6ci["se"],
                       "se_ratio_dayCR_over_iid": p6ci["se"] / p6ci["se_iid"],
                       "note": "first-order PI-to-CI width factor; the PI itself is unchanged"}}

    # ---- (d) zero rows
    T = float(H.sum())
    hd = np.bincount(day, weights=H)
    q2 = 1 - 0.025 ** (1 / G)
    q1 = 1 - 0.05 ** (1 / G)
    out["zero_rows"] = {
        "channels": ZERO_ROWS, "replay_alerts": 0, "days": G, "hours": T, "hours_per_day": hd.round(4).tolist(),
        "current": {"episode_limit": C.POISSON_2S_95_ZERO / T, "printed": tn["ZeroLimitEpisode"],
                    "assumption": "alert episodes Poisson with a deterministic (possibly diurnal) intensity; P(K = 0) = exp(-nu T)"},
        "day_level": {
            "statement": ("Under A2' let X_d = 1{>= 1 alert on day d}, independent with P(X_d = 1) = q_d. All G days "
                          "zero has probability prod(1 - q_d). Values with prod(1 - q_d) < 0.025 are rejected, so "
                          "the geometric-mean daily no-alert probability (prod(1 - q_d))^(1/G) >= 0.025^(1/G) and, "
                          "for equal q, q <= 1 - 0.025^(1/G). Equivalently min_d q_d <= that value; a single day may "
                          "have q_d up to 0.975."),
            "q_upper_two_sided_95": q2, "q_upper_one_sided_95": q1,
            "no_rate_bound": ("A2' alone bounds no mean rate: a Cox (doubly stochastic) day model with nu_d = 0 "
                              "w.p. 1 - p and nu_d = M w.p. p, p <= %.4f, gives P(all zero) >= 0.025 while "
                              "E nu = p M is unbounded in M." % q2),
            "equivalence": ("with equal day exposure T/G the Poisson episode limit implies the same per-day bound: "
                            "1 - exp(-nu_U T/G) = 1 - 0.025^(1/G); A2' removes only the translation into an hourly rate"),
            "day_exposure_note": "site-1 day exposures are unequal (%s h), so equal q is not natural" % ", ".join("%.2f" % x for x in hd)},
        "recommendation": ("keep the Table I entry (episode-rate limit, Poisson episodes), labelled as conditional on the "
                           "episode model; add one supplement sentence that A2' alone gives only the day-level "
                           "statement (q <= %.2f) and no rate bound; do not print it in Table I" % q2)}

    # ---- coverage
    cov = {
        "IntrusionReplay": cov_c2(c2sim, "intrusion_replay"),
        "HelmetReplay": cov_c2(c2sim, "helmet_replay"),
        "FallReplay": cov_a2p(a2psim, "fall_replay", "two_sided_95", 0.95),
        "IntrusionDep95": cov_a2p(a2psim, "intrusion_live", "two_sided_95", 0.95),
        "IntrusionDepUpper95": cov_a2p(a2psim, "intrusion_live", "upper_975", 0.975),
        "IntrusionDep975": cov_a2p(a2psim, "intrusion_live", "two_sided_975", 0.975),
        "IntrusionDepUpper975": cov_a2p(a2psim, "intrusion_live", "upper_9875", 0.9875),
        "PsixCI": cov_a2p(a2psim, "fall_replay_t0525", "two_sided_95", 0.95),
    }
    # coverage of the A2 interval itself (i.i.d. segment bootstrap, C2 method a_iid), for the comparison sentence
    iid = {}
    for ch in ("intrusion_replay", "helmet_replay"):
        fam = c2sim["channels"][ch]["families"]["ZC"]
        iid[ch] = {SC_SHORT[sc]: {meth: fam[sc]["layouts"]["csv"]["methods"][meth]["coverage_A"]
                                  for meth in ("a_iid", "f_day_cr_t_log")} for sc in SC_ORDER}

    def rng_of(meth, scs):
        v = [iid[ch][s][meth] for ch in iid for s in scs]
        return [min(v), max(v)]
    out["coverage_A2_iid_bootstrap"] = {
        "source": ("c2_coverage_sim.json, ZC family, site-1 layout, method a_iid (i.i.d. segment percentile bootstrap, "
                   "B = 499; the printed A2 intervals use the same resampling with random.Random and 10 000 reps)"),
        "channels": "intrusion replay, helmet replay (the channels C2 simulated with every method)",
        "by_channel": iid, "iid_S0_S3": rng_of("a_iid", ["S0", "S1", "S2", "S3"]),
        "iid_S1_S3": rng_of("a_iid", ["S1", "S2", "S3"]), "iid_S4": rng_of("a_iid", ["S4"]),
        "daycr_S1_S3_same_channels": rng_of("f_day_cr_t_log", ["S1", "S2", "S3"])}
    if a2psim is not None:
        check("a2p_coverage_sim used this calibration CSV (sha256)",
              a2psim.get("calib_csv_sha256") == out["data"]["calibration_csv"]["sha256"],
              [a2psim.get("calib_csv_sha256"), out["data"]["calibration_csv"]["sha256"]])
        for v in a2psim.get("validation", {}).values():
            check("a2p sim reproduces C2 coverage for %s %s" % (v["channel"], v["scenario"]), v["agree"], v)
        joint = {}
        for nm, wc, key in (("joint95", wc975, "IntrusionDepUpper975"), ("ninety", wc95, "IntrusionDepUpper95")):
            by = cov[key]["by_scenario"]
            lb = {s: by[s]["coverage"] + wc["inf_coverage_f_le_0.5"] - 1 for s in by}
            joint[nm] = {"rate_upper_coverage": cov[key]["range_S0_S3"], "rate_upper_stress_S4": cov[key]["stress_S4"],
                         "wilson_inf_coverage_f_le_0.5": wc["inf_coverage_f_le_0.5"],
                         "bonferroni_lower_bound_by_scenario": lb,
                         "bonferroni_lower_bound_S0_S3": min(lb[s] for s in ("S0", "S1", "S2", "S3")),
                         "bonferroni_lower_bound_S4": lb["S4"],
                         "nominal_label_p1": "joint >= 95 %" if nm == "joint95" else "joint >= 90 %"}
        out["far"]["coverage"] = joint
    out["coverage"] = cov

    # ---- comparison rows (for a2p_compare_table.tex)
    def row(q, a2, a2p, ratio, ck, note=""):
        return {"quantity": q, "A2": a2, "A2prime": a2p, "width_ratio": ratio, "coverage_key": ck, "note": note}
    cmp_rows = []
    for ck, lab in (("IntrusionChecker", "Intrusion replay rate, Table~I"), ("HelmetChecker", "Helmet replay rate, Table~I"),
                    ("FallChecker", "Fall replay rate, Table~I")):
        e = t1[ck]
        cmp_rows.append(row(lab, e["A2"]["interval"], e["interval"], e["width_ratio"], ck.replace("Checker", "Replay")))
    dd = out["deployed_intrusion"]
    cmp_rows.append(row("Deployed intrusion rate, 95 %", dd["A2"]["ci95"], dd["ci95"]["interval"], dd["width_ratio_95"], "IntrusionDep95"))
    cmp_rows.append(row("Deployed intrusion rate, 97.5 %", dd["A2"]["ci97_5"], dd["ci97_5"]["interval"], dd["width_ratio_97_5"], "IntrusionDep975"))
    ff = out["far"]
    cmp_rows.append(row("Intrusion FAR upper, 97.5 x 97.5 (joint >= 95 %)", [0.0, ff["A2"]["upper_joint95_bonferroni"]],
                        [0.0, ff["upper_joint95_bonferroni"]], ff["ratio_joint"], "IntrusionDepUpper975", "upper limit ratio"))
    cmp_rows.append(row("Intrusion FAR upper, 95 x 95 (joint >= 90 %)", [0.0, ff["A2"]["upper_product_of_95"]],
                        [0.0, ff["upper_product_of_95"]], ff["ratio_ninety"], "IntrusionDepUpper95", "upper limit ratio"))
    pp = out["p6"]
    cmp_rows.append(row("P6 corpus fall rate, theta = 0.525", pp["A2"]["ci95"], pp["ci95"]["interval"], pp["width_ratio"], "PsixCI"))
    cmp_rows.append(row("P6 prediction interval (registered draw)", cond["pi95"], cond["pi95"], 1.0, None, "design-based, unchanged"))
    zr = out["zero_rows"]
    cmp_rows.append(row("Smoke/fire, running (0 alerts)", [0.0, zr["current"]["episode_limit"]],
                        [0.0, zr["current"]["episode_limit"]], 1.0, None, "episode limit unchanged; day level q <= %.2f" % q2))
    out["comparison"] = cmp_rows
    out["checks"] = CHECKS
    out["verdict"] = "OK" if all(c["ok"] for c in CHECKS) else "CHECK FAILED"
    out["coverage_status"] = "complete" if a2psim is not None else "pending a2p_coverage_sim.py"
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)

    # ---- console
    print("A2' rebuild (%s): %d checks, %d failed; coverage %s" % (
        out["verdict"], len(CHECKS), sum(not c["ok"] for c in CHECKS), out["coverage_status"]))
    for ck in t1:
        e = t1[ck]
        print("  %-17s A2 [%.4f, %.4f]  A2' [%.4f, %.4f]  x%.2f" % (ck, *e["A2"]["interval"], *e["interval"], e["width_ratio"]))
    print("  deployed rate     A2 95 [%.4f, %.4f] 97.5 [%.4f, %.4f]" % (*dd["A2"]["ci95"], *dd["A2"]["ci97_5"]))
    print("                    A2' 95 [%.4f, %.4f] 97.5 [%.4f, %.4f] (t %.4f / %.4f)" % (
        *dd["ci95"]["interval"], *dd["ci97_5"]["interval"], dd["ci95"]["t_crit"], dd["ci97_5"]["t_crit"]))
    print("  FAR upper joint   A2 %.4f -> A2' %.4f ; ninety A2 %.4f -> A2' %.4f" % (
        ff["A2"]["upper_joint95_bonferroni"], ff["upper_joint95_bonferroni"], ff["A2"]["upper_product_of_95"], ff["upper_product_of_95"]))
    print("  Wilson exact one-sided inf coverage (f <= 0.5 / all f): 95 %% upper %.4f / %.4f, 97.5 %% upper %.4f / %.4f" % (
        wc95["inf_coverage_f_le_0.5"], wc95["inf_coverage_all_f"], wc975["inf_coverage_f_le_0.5"], wc975["inf_coverage_all_f"]))
    print("  P6 CI             A2 [%.4f, %.4f]  A2' [%.4f, %.4f]  x%.2f ; var factor %.2f -> %.2f; PI unchanged %s" % (
        *pp["A2"]["ci95"], *pp["ci95"]["interval"], pp["width_ratio"], vf_iid, vf_a2p, cond["pi95"]))
    print("  zero rows         episode limit %.4f /h kept; day-level q <= %.4f (two-sided), %.4f (one-sided)" % (
        zr["current"]["episode_limit"], q2, q1))
    for k, v in cov.items():
        print("  coverage %-20s %s" % (k, v.get("phrase", v.get("status"))))
    print("wrote", OUT, "and", SEG_CSV)
    return 0 if out["verdict"] == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
