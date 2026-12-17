#!/usr/bin/env python3
"""Sensitivity of the paired zero-count test to replay->live loss factor k.
Reads c1_paired_zero.json; writes ../src/figures/s_c1_sensitivity.pdf and a CSV table view."""
import json, math, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(os.path.join(HERE, "c1_paired_zero.json")))
ALPHA = d["alpha"]
LEVELS = [("day", "day (primary)", "#00b894", "-"),
          ("segment", "segment", "#f47230", "--"),
          ("episode", "episode (gap %d s)" % d["episode_gap_s"], "#257de0", ":")]
NAMES = {"HelmetChecker": "Helmet", "FallChecker": "Fall"}
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False})
fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.6), sharey=True)
rows = ["channel,level,n_units,k_crit_alpha%s" % str(ALPHA).replace("0.", "")]
ks = [1 + i * 0.02 for i in range(1, 5000) if 1 + i * 0.02 <= 100]
for ax, (ck, r) in zip(axes, d["channels"].items()):
    for lv, lab, col, ls in LEVELS:
        n = r["n_units"][lv]
        y = [v if (v := n * math.log10(1 - 1 / k)) >= -12 else float("nan") for k in ks]
        ax.plot(ks, y, color=col, ls=ls, lw=2, label="%s: n=%d, k*=%.2f" % (lab, n, r["k_crit"][lv]))
        kc = r["k_crit"][lv]
        ax.plot([kc], [math.log10(ALPHA)], "o", ms=6, color=col, mec="white", mew=1.5)
        rows.append("%s,%s,%d,%.3f" % (NAMES[ck], lv, n, kc))
    ax.axhline(math.log10(ALPHA), color="#9c9c9c", lw=0.8)
    ax.text(1.05, math.log10(ALPHA) + 0.25, "α = %g" % ALPHA, ha="left", fontsize=7, color="#555555")
    ax.set_xscale("log")
    ax.set_xlim(1, 100)
    ax.set_ylim(-12, 0.3)
    ax.set_title("%s: replay %d alerts, deployed %d" % (NAMES[ck], r["replay_alerts"], r["deployed_alerts"]), fontsize=8)
    ax.set_xlabel("replay-to-live loss factor k")
    ax.grid(axis="y", color="#e6e6e6", lw=0.6)
    ax.legend(loc="lower right", fontsize=6.5, frameon=False)
axes[0].set_ylabel("log10 level of the deployed zero")
fig.tight_layout()
outdir = os.path.join(HERE, "..", "src", "figures")
fig.savefig(os.path.join(outdir, "s_c1_sensitivity.pdf"))
fig.savefig(os.path.join(HERE, "s_c1_sensitivity.png"), dpi=150)
open(os.path.join(HERE, "c1_sensitivity_table.csv"), "w").write("\n".join(rows) + "\n")
print("\n".join(rows))
