#!/usr/bin/env python3
r"""C3 (R3.6) -- site-event sample size when events arrive in clusters.

Base numbers: p4_sample_size.json (Table III, p4_events.tex): N0 for a 95 % Wilson
half-width w at proportion p, and N0 for zero-miss certification COV >= 1 - eps
(exact two-sided 95 %, alpha = 0.025).

Design effect (Kish 1965, ch. on cluster sampling; Donner & Klar 2000):
    DE = 1 + (mbar - 1) * ICC,     N = ceil(N0 * DE),     clusters = ceil(N / mbar)
mbar = mean events per cluster (day, episode, person), ICC = intra-cluster
correlation of the detected/missed indicator. N / DE is the effective sample size.

Zero-miss rows, exact alternative (not a design-effect approximation): the miss
probability of a cluster is Beta(a, b) with mean eps and ICC rho
(a = eps (1-rho)/rho, b = (1-eps)(1-rho)/rho), so a cluster of m events shows no
miss with probability P0(m) = B(a, b+m) / B(a, b); certification at level alpha
needs c clusters with P0(m)^c <= alpha, i.e. c = ceil(ln alpha / ln P0(m)),
N = c m. rho = 0 gives P0 = (1-eps)^m and recovers N0 (up to rounding to whole
clusters). Standard library only.

Usage: python c3_design_effect.py [--p4 PATH] [--icc ...] [--mbar ...] [--out-json] [--out-tex]
"""
import argparse
import io
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
P4 = os.path.normpath(os.path.join(HERE, "..", "..", "scripts", "theory_checks", "p4_sample_size.json"))
W_ROWS = (0.10, 0.20, 0.30)          # the rows printed in Table III
P_COLS = (0.5, 0.8, 0.9)
EPS_ROWS = (0.05, 0.10, 0.20)
ALPHA = 0.025


def de(mbar, icc):
    return 1.0 + (mbar - 1.0) * icc


def inflate(n0, mbar, icc):
    n = math.ceil(n0 * de(mbar, icc) - 1e-9)
    return n, math.ceil(n / mbar - 1e-9)


def lbeta(a, b):
    return math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)


def p0_cluster(eps, rho, m):
    if rho == 0:
        return (1 - eps) ** m
    a = eps * (1 - rho) / rho
    b = (1 - eps) * (1 - rho) / rho
    return math.exp(lbeta(a, b + m) - lbeta(a, b))


def exact_zero_miss(eps, rho, m, alpha=ALPHA):
    """Clusters of m events (m may be non-integer only for rho = 0)."""
    p0 = p0_cluster(eps, rho, m)
    c = math.ceil(math.log(alpha) / math.log(p0) - 1e-12)
    return c * m, c, p0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--p4", default=P4)
    ap.add_argument("--icc", nargs="+", type=float, default=[0.0, 0.05, 0.1, 0.2, 0.5])
    ap.add_argument("--mbar", nargs="+", type=float, default=[2, 5, 10])
    ap.add_argument("--out-json", default=os.path.join(HERE, "c3_design_effect.json"))
    ap.add_argument("--out-tex", default=os.path.join(HERE, "c3_design_effect_table.tex"))
    args = ap.parse_args(argv)
    p4 = json.load(io.open(args.p4, encoding="utf-8"))
    prec = {round(r["w"], 2): r for r in p4["precision"]}
    cert = {round(r["eps"], 2): r for r in p4["certification"]}

    rows = []
    for w in W_ROWS:
        for p in P_COLS:
            n0 = prec[w]["wilson_p%.1f" % p]
            rows.append({"target": "wilson", "w": w, "p": p, "N0": n0})
    for e in EPS_ROWS:
        rows.append({"target": "zero_miss", "eps": e, "N0": cert[e]["exact_two_sided95"]})
    for r in rows:
        r["grid"] = {}
        for m in args.mbar:
            for icc in args.icc:
                n, c = inflate(r["N0"], m, icc)
                cell = {"DE": de(m, icc), "N": n, "clusters": c, "N_eff_check": n / de(m, icc)}
                if r["target"] == "zero_miss" and float(m).is_integer():
                    ne, ce, p0 = exact_zero_miss(r["eps"], icc, int(m))
                    cell.update({"exact_betabin_N": ne, "exact_betabin_clusters": ce,
                                 "exact_P0_per_cluster": p0})
                r["grid"]["m%g_icc%g" % (m, icc)] = cell
    out = {"check": "C3 design effect", "source_p4": os.path.abspath(args.p4),
           "formula": "DE = 1 + (mbar - 1) ICC; N = ceil(N0 DE); clusters = ceil(N / mbar)",
           "alpha_zero_miss": ALPHA, "icc_grid": args.icc, "mbar_grid": args.mbar, "rows": rows,
           "references": {
               "kish1965": "L. Kish, Survey Sampling. New York: Wiley, 1965 (ISBN 0-471-48900-X; "
                           "Wiley Classics reprint 1995, ISBN 978-0-471-10949-5). Cluster-sampling design effect deff = 1 + roh (b - 1) (chapter/page to be checked against the print copy).",
               "donner_klar2000": "A. Donner and N. Klar, Design and Analysis of Cluster Randomization "
                                  "Trials in Health Research. London: Arnold, 2000 (ISBN 0-340-69153-0). "
                                  "Variance inflation factor 1 + (m - 1) rho for cluster sample sizes.",
               "betabin": "Beta-binomial zero-miss bound: derived here from P0 = B(a, b+m)/B(a, b)."},
           "notes": [
               "ICC is that of the miss indicator within a cluster; ICC = 0 reproduces Table III.",
               "For zero-miss certification the design-effect inflation is an approximation; "
               "the exact beta-binomial column is the number to use when ICC is assumed.",
               "Clusters are what must be sampled independently: with ICC = 1 only clusters count."]}
    with io.open(args.out_json, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1)

    # ---- LaTeX snippet (plain numbers)
    BS = chr(92)
    L = []
    L.append("% generated by 07_Resubmit3/analysis/c3_design_effect.py from p4_sample_size.json -- do not edit")
    L.append(BS + "begin{tabular}{@{}llrrrrr@{}}")
    L.append(BS + "toprule")
    L.append("Target & $" + BS + "bar m$ & " + " & ".join("ICC$=%g$" % i for i in args.icc) + " " + BS + BS)
    L.append(BS + "midrule")
    first = True
    for r in rows:
        if r["target"] == "wilson" and r["p"] != 0.5:
            continue
        if r["target"] == "zero_miss" and first:
            L.append(BS + "midrule")
            first = False
        lab = ("$w=%.2f$, $p=0.5$" % r["w"]) if r["target"] == "wilson" else ("0 miss, $" + BS + "varepsilon=%.2f$" % r["eps"])
        for i, m in enumerate(args.mbar):
            cells = []
            for icc in args.icc:
                c = r["grid"]["m%g_icc%g" % (m, icc)]
                cells.append("%d/%d" % (c["N"], c["clusters"]))
            L.append("%s & %g & %s %s" % (lab if i == 0 else "", m, " & ".join(cells), BS + BS))
    L.append(BS + "midrule")
    L.append(BS + "multicolumn{7}{@{}l}{Zero misses, exact beta-binomial (" + BS + "S" + BS + "ref{sec:c3}): $N$/clusters} " + BS + BS)
    for r in rows:
        if r["target"] != "zero_miss":
            continue
        for i, m in enumerate(args.mbar):
            if not float(m).is_integer():
                continue
            cells = ["%d/%d" % (r["grid"]["m%g_icc%g" % (m, icc)]["exact_betabin_N"],
                               r["grid"]["m%g_icc%g" % (m, icc)]["exact_betabin_clusters"]) for icc in args.icc]
            lab = "0 miss, $" + BS + "varepsilon=%.2f$" % r["eps"]
            L.append("%s & %g & %s %s" % (lab if i == 0 else "", m, " & ".join(cells), BS + BS))
    L.append(BS + "bottomrule")
    L.append(BS + "end{tabular}")
    txt = "\n".join(L) + "\n"
    txt = txt.replace(" (" + BS + "S" + BS + "ref{sec:c3})", "")
    with io.open(args.out_tex, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(txt)
    bad = [ch for ch in txt if ord(ch) < 32 and ch not in "\n"]
    print("C3: wrote %s and %s (control chars: %d)" % (args.out_json, args.out_tex, len(bad)))
    for r in rows:
        if r["target"] == "wilson" and r["p"] != 0.5:
            continue
        lab = ("w=%.2f p=.5" % r["w"]) if r["target"] == "wilson" else ("eps=%.2f 0miss" % r["eps"])
        print(" %-14s N0=%3d | " % (lab, r["N0"]) + " | ".join(
            "m%g: " % m + " ".join("%d/%d" % (r["grid"]["m%g_icc%g" % (m, i)]["N"], r["grid"]["m%g_icc%g" % (m, i)]["clusters"])
                                   for i in args.icc) for m in args.mbar))
        if r["target"] == "zero_miss":
            print("   exact beta-bin: " + " | ".join(
                "m%g: " % m + " ".join("%d/%d" % (r["grid"]["m%g_icc%g" % (m, i)]["exact_betabin_N"],
                                                  r["grid"]["m%g_icc%g" % (m, i)]["exact_betabin_clusters"]) for i in args.icc)
                for m in args.mbar))
    return 0


if __name__ == "__main__":
    sys.exit(main())
