#!/usr/bin/env python3
r"""O1 (decision 06-12 #4): does scene activity explain the two processing levels?
Ops statistics only. Inputs: o1_scene_stats.csv (Orin, numbers per segment: bitrate_kbps,
e_mse, e_mad, motion_frac) and the c5 --ops-only JSON (valid segments, ratio_proc_per_frame).
No detection, alert or replay output is read.

Criterion fixed before the statistics were read (2026-12-06):
  "clear association" for a descriptor  <=>  |Spearman rho(ratio, descriptor)| >= 0.5 with a
  two-sided permutation p < 0.01 (10 000 permutations, seed 20261209), OR the AUC of the
  descriptor for the level label (ratio < 0.60, ADD3 section 6) is >= 0.80 or <= 0.20.
  The primary descriptors are bitrate_kbps and e_mse; e_mad and motion_frac are printed only.
Confound check (printed, not part of the criterion): the same rho inside the 18:00-24:00
segments only, and the rho of each descriptor with the hour of day.
"""
import argparse, csv, io, json, math, random, sys
import numpy as np
from scipy import stats

SEED, NPERM, LOW = 20261209, 10000, 0.60
DESC = ["bitrate_kbps", "e_mse", "e_mad", "motion_frac"]
PRIMARY = ["bitrate_kbps", "e_mse"]


def perm_p(x, y, rng):
    r0 = abs(stats.spearmanr(x, y)[0])
    y = np.array(y, float); n = 0
    for _ in range(NPERM):
        rng.shuffle(y)
        n += abs(stats.spearmanr(x, y)[0]) >= r0 - 1e-12
    return (n + 1) / (NPERM + 1)


def auc(score, label):
    pos = [s for s, l in zip(score, label) if l]; neg = [s for s, l in zip(score, label) if not l]
    if not pos or not neg:
        return None
    u = stats.mannwhitneyu(pos, neg, alternative="two-sided")[0]
    return float(u / (len(pos) * len(neg)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--o1", required=True); ap.add_argument("--c5", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    c5 = json.load(io.open(a.c5, encoding="utf-8"))
    rat = {s["file"]: float(s["ratio_proc_per_frame"]) for s in c5["segments"] if s["valid"] and s.get("ratio_proc_per_frame") not in (None, "")}
    o1 = {r["file"]: r for r in csv.DictReader(io.open(a.o1, encoding="utf-8")) if r.get("e_mse") and r["rc"] == "0"}
    segs = sorted(set(rat) & set(o1))
    hour = [int(s[12:14]) for s in segs]
    y = [rat[s] for s in segs]; lab = [v < LOW for v in y]
    rng = np.random.default_rng(SEED)
    res = {"n_segments": len(segs), "n_low": sum(lab), "valid_without_stats": sorted(set(rat) - set(o1)),
           "criterion": "|rho| >= 0.5 and perm p < 0.01, or AUC >= 0.80 / <= 0.20 (primary: bitrate_kbps, e_mse)",
           "descriptors": {}}
    for d in DESC:
        x = [float(o1[s][d]) for s in segs]
        rho = float(stats.spearmanr(x, y)[0]); p = perm_p(x, y, rng); A = auc(x, lab)
        ev = [i for i, h in enumerate(hour) if h >= 18]
        rho_ev = float(stats.spearmanr([x[i] for i in ev], [y[i] for i in ev])[0]) if len(ev) > 3 else None
        rho_h = float(stats.spearmanr(x, hour)[0])
        med = {"low": float(np.median([v for v, l in zip(x, lab) if l])) if any(lab) else None,
               "high": float(np.median([v for v, l in zip(x, lab) if not l]))}
        clear = (abs(rho) >= 0.5 and p < 0.01) or (A is not None and (A >= 0.8 or A <= 0.2))
        res["descriptors"][d] = {"primary": d in PRIMARY, "spearman_rho_vs_ratio": rho, "perm_p": p, "auc_low_label": A,
                                 "median_by_level": med, "rho_18_24_only": rho_ev, "rho_vs_hour": rho_h,
                                 "clear": bool(clear)}
    res["clear_any_primary"] = any(res["descriptors"][d]["clear"] for d in PRIMARY)
    io.open(a.out, "w", encoding="utf-8", newline="\n").write(json.dumps(res, indent=1))
    print("n %d (low %d)" % (len(segs), sum(lab)))
    for d, r in res["descriptors"].items():
        print("%-13s rho %+.3f p %.4f AUC %s  median low/high %s / %s  rho(18-24) %s  rho(hour) %+.3f  clear %s" % (
            d, r["spearman_rho_vs_ratio"], r["perm_p"], "%.3f" % r["auc_low_label"] if r["auc_low_label"] is not None else "-",
            "%.3g" % r["median_by_level"]["low"] if r["median_by_level"]["low"] is not None else "-", "%.3g" % r["median_by_level"]["high"],
            "%+.3f" % r["rho_18_24_only"] if r["rho_18_24_only"] is not None else "-", r["rho_vs_hour"], r["clear"]))
    print("clear association (primary):", res["clear_any_primary"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
