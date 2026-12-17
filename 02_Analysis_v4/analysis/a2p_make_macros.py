#!/usr/bin/env python3
r"""Write ../theory/a2p_numbers.tex (\ThNAtwoP<Name> macros) and
a2p_compare_table.tex (booktabs tabular, no caption/label) from a2p_rebuild.json.
Nothing is typed: every number comes from the JSON. Refuses if the rebuild
verdict is not OK or coverage is still pending.
Formats as theory_numbers.tex: rates 4 dp, except the P6 CI (3 dp, like the
\ThNPsixCI macros it replaces); coverage 3 dp, coverage ranges 2 dp.
"""
import datetime
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "a2p_rebuild.json")
TEX = os.path.normpath(os.path.join(HERE, "..", "theory", "a2p_numbers.tex"))
TAB = os.path.join(HERE, "a2p_compare_table.tex")
BS = chr(92)


def f4(x):
    return "%.4f" % x


def f3(x):
    return "%.3f" % x


def f2(x):
    return "%.2f" % x


def rng2(a, b):
    return "%.2f--%.2f" % (a, b)


def thousands(n):
    return "{:,}".format(n).replace(",", "{,}")


def main():
    d = json.load(io.open(SRC, encoding="utf-8"))
    if d["verdict"] != "OK" or d["coverage_status"] != "complete":
        raise SystemExit("REFUSING: a2p_rebuild verdict %s, coverage %s" % (d["verdict"], d["coverage_status"]))
    t1, dep, far, p6, zr, cov = d["table1"], d["deployed_intrusion"], d["far"], d["p6"], d["zero_rows"], d["coverage"]
    M = []          # (name, value, comment)

    def m(name, val, note=""):
        if not re.fullmatch(r"[A-Za-z]+", name):
            raise SystemExit("macro name must be letters only: %r" % name)
        M.append((name, val, note))

    # Table I (replay), 95 %
    for ck, nm, old in (("IntrusionChecker", "IntrusionReplay", "CntFarIntrusioncheckerPooledCi"),
                        ("HelmetChecker", "HelmetReplay", "CntFarHelmetcheckerPooledCi"),
                        ("FallChecker", "FallReplay", "CntFarFallcheckerPooledCi")):
        m(nm + "Lo", f4(t1[ck]["interval"][0]), "replaces " + BS + old + "Lo")
        m(nm + "Hi", f4(t1[ck]["interval"][1]), "replaces " + BS + old + "Hi")
        m(nm + "WidthRatio", f2(t1[ck]["width_ratio"]), "A2'/A2 width")
    est = d["estimator"]
    m("Days", str(est["G"]), "G, calendar days at site 1")
    m("TCrit", f3(est["t_crit_95"]), "t_{G-1} at 0.975")
    m("TCritBonf", f3(est["t_crit_97_5"]), "t_{G-1} at 0.9875")
    # deployed intrusion rate and FAR
    m("IntrusionDepLo", f4(dep["ci95"]["interval"][0]), "deployed rate, 95 %")
    m("IntrusionDepHi", f4(dep["ci95"]["interval"][1]), "deployed rate, 95 %")
    m("IntrusionDepBonfLo", f4(dep["ci97_5"]["interval"][0]), "deployed rate, 97.5 %")
    m("IntrusionDepBonfHi", f4(dep["ci97_5"]["interval"][1]), "deployed rate, 97.5 % (rate factor of the joint FAR bound)")
    m("IntrusionDepFarHiJoint", f4(far["upper_joint95_bonferroni"]), "replaces " + BS + "ThNIntrusionDepFarHiJoint")
    m("IntrusionDepFarHiNinety", f4(far["upper_product_of_95"]), "replaces " + BS + "ThNIntrusionDepFarHiNinety")
    m("IntrusionDepFarRatioJoint", f2(far["ratio_joint"]), "A2'/A2 joint upper limit")
    # P6
    m("PsixCILo", f3(p6["ci95"]["interval"][0]), "replaces " + BS + "ThNPsixCILo (3 dp as the original)")
    m("PsixCIHi", f3(p6["ci95"]["interval"][1]), "replaces " + BS + "ThNPsixCIHi (3 dp as the original)")
    m("PsixVarFactor", f2(p6["var_factor"]["A2prime"]),
      "sqrt(J/n-1) x se_iid/se_dayCR; replaces " + BS + "ThNPsixVarFactor if the CI is the A2' one")
    m("PsixSeRatio", f2(p6["var_factor"]["se_ratio_dayCR_over_iid"]), "se_dayCR / se_iid, fall theta 0.525")
    # zero rows (optional supplement sentence)
    m("ZeroDayQHi", f2(zr["day_level"]["q_upper_two_sided_95"]), "1 - 0.025^(1/G): day-level, A2' alone")
    m("ZeroDayQHiOneSided", f2(zr["day_level"]["q_upper_one_sided_95"]), "1 - 0.05^(1/G)")

    # coverage
    def covm(nm, key, note):
        c = cov[key]
        m("Cov" + nm + "Lo", f3(c["range_S0_S3"][0]), note + "; min over ZC S0-S3")
        m("Cov" + nm + "Hi", f3(c["range_S0_S3"][1]), note + "; max over ZC S0-S3")
        m("Cov" + nm + "Stress", f3(c["stress_S4"]), note + "; ZC S4 (ARFIMA d = 0.4)")
        m("Cov" + nm + "Range", rng2(*c["range_S0_S3"]), note + "; S0-S3, 2 dp")

    covm("IntrusionReplay", "IntrusionReplay", "two-sided 95 %, c2_coverage_sim.json")
    covm("HelmetReplay", "HelmetReplay", "two-sided 95 %, c2_coverage_sim.json")
    covm("FallReplay", "FallReplay", "two-sided 95 %, a2p_coverage_sim.json")
    covm("IntrusionDep", "IntrusionDep95", "deployed rate, two-sided 95 %")
    covm("IntrusionDepUpper", "IntrusionDepUpper95", "deployed rate, one-sided upper, nominal 97.5 %")
    covm("IntrusionDepUpperBonf", "IntrusionDepUpper975", "deployed rate, one-sided upper, nominal 98.75 %")
    covm("PsixCI", "PsixCI", "P6 corpus CI, two-sided 95 %")
    lo1 = min(cov[k]["range_S0_S3"][0] for k in ("IntrusionReplay", "HelmetReplay", "FallReplay"))
    hi1 = max(cov[k]["range_S0_S3"][1] for k in ("IntrusionReplay", "HelmetReplay", "FallReplay"))
    st1 = min(cov[k]["stress_S4"] for k in ("IntrusionReplay", "HelmetReplay", "FallReplay"))
    m("CovTableOneLo", f3(lo1), "Table I replay intervals, min over channels and S0-S3")
    m("CovTableOneHi", f3(hi1), "Table I replay intervals, max over channels and S0-S3")
    m("CovTableOneRange", rng2(lo1, hi1), "Table I, 2 dp")
    m("CovTableOneStress", f3(st1), "Table I, min over channels at S4")
    two = ("IntrusionReplay", "HelmetReplay", "FallReplay", "IntrusionDep95", "PsixCI")
    loa, hia = min(cov[k]["range_S0_S3"][0] for k in two), max(cov[k]["range_S0_S3"][1] for k in two)
    m("CovAllLo", f3(loa), "every two-sided 95 % A2' interval, S0-S3")
    m("CovAllHi", f3(hia), "every two-sided 95 % A2' interval, S0-S3")
    m("CovAllRange", rng2(loa, hia), "every two-sided 95 % A2' interval, S0-S3, 2 dp")
    fj, fn = far["coverage"]["joint95"], far["coverage"]["ninety"]
    m("CovFarJointLo", f3(fj["bonferroni_lower_bound_S0_S3"]), "joint FAR bound: min_S0-S3 cov(rate 98.75 % upper) + inf Wilson cov - 1")
    m("CovFarJointStress", f3(fj["bonferroni_lower_bound_S4"]), "same at S4")
    m("CovFarNinetyLo", f3(fn["bonferroni_lower_bound_S0_S3"]), "95 x 95 FAR bound, same construction")
    m("CovFarNinetyStress", f3(fn["bonferroni_lower_bound_S4"]), "same at S4")
    m("WilsonCovInf", f3(far["labels"]["wilson_exact_one_sided_coverage_97_5"]["inf_coverage_f_le_0.5"]),
      "exact one-sided coverage of the Wilson 97.5 % upper (n = 100), inf over f <= 0.5")
    m("WilsonCovInfNinetyFive", f3(far["labels"]["wilson_exact_one_sided_coverage_95"]["inf_coverage_f_le_0.5"]),
      "same for the Wilson 95 % upper")
    ci = d["coverage_A2_iid_bootstrap"]
    m("CovIidRange", rng2(*ci["iid_S0_S3"]), "A2 i.i.d. segment bootstrap (C2 a_iid), intrusion+helmet, S0-S3")
    m("CovIidDepRange", rng2(*ci["iid_S1_S3"]), "A2 i.i.d. segment bootstrap, intrusion+helmet, dependent S1-S3")
    m("CovDayDepRange", rng2(*ci["daycr_S1_S3_same_channels"]), "A2' dayCR-t-log, same channels and scenarios S1-S3")
    rc2 = cov["IntrusionReplay"]["reps"]
    rnew = cov["FallReplay"]["reps"]
    m("CovRepsCtwo", thousands(rc2), "replications per scenario, C2")
    m("CovRepsNew", thousands(rnew), "replications per scenario, a2p sim")
    m("CovMCHalfCtwo", f3(cov["IntrusionReplay"]["mc_band_at_nominal"][1] - 0.95), "MC half-band at 95 %, C2 reps")
    m("CovMCHalfNew", f3(cov["FallReplay"]["mc_band_at_nominal"][1] - 0.95), "MC half-band at 95 %, a2p reps")
    m("SimSeed", str(d["seeds"]["coverage_a2p"]), "SeedSequence root, a2p_coverage_sim.py")
    m("SimSeedCtwo", str(d["seeds"]["coverage_c2"]), "SeedSequence root, c2_coverage_sim.py")

    stamp = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    L = ["% a2p_numbers.tex -- generated by 07_Resubmit3/analysis/a2p_make_macros.py from a2p_rebuild.json, " + stamp,
         "%% Do not edit. A2' (calendar days independent) interval rebuild: dayCR-t-log, t_{G-1}, G = %d." % est["G"],
         "% Coverage ranges are simulated (ZC family, site-1 layout, scenarios S0-S3; S4 = long-memory stress)."]
    for name, val, note in sorted(M):
        L.append(BS + "newcommand{" + BS + "ThNAtwoP" + name + "}{" + val + "}" + ("  % " + note if note else ""))
    os.makedirs(os.path.dirname(TEX), exist_ok=True)
    io.open(TEX, "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")

    # comparison table
    def iv(a, fmt="%.4f"):
        return "$[" + fmt % a[0] + ", " + fmt % a[1] + "]$"

    def up(x, fmt="%.4f"):
        return "$" + BS + "le " + fmt % x + "$"

    def cs(key):
        c = cov[key]
        return rng2(*c["range_S0_S3"]) + " (" + f2(c["stress_S4"]) + ")"

    def ge(lo, s4):
        return "$" + BS + "ge" + f2(lo) + "$ ($" + BS + "ge" + f2(s4) + "$)$^{b}$"

    PCT = BS + ",\\%"
    rc2_s, rnew_s = thousands(rc2), thousands(rnew)
    pc =p6["prediction_interval"]["carried_over"]["stratified_conditional"]["pi95"]
    rows = [
        ("Intrusion replay, rate table", iv(t1["IntrusionChecker"]["A2"]["interval"]), iv(t1["IntrusionChecker"]["interval"]),
         f2(t1["IntrusionChecker"]["width_ratio"]), cs("IntrusionReplay")),
        ("Helmet replay, rate table", iv(t1["HelmetChecker"]["A2"]["interval"]), iv(t1["HelmetChecker"]["interval"]),
         f2(t1["HelmetChecker"]["width_ratio"]), cs("HelmetReplay")),
        ("Fall replay, rate table", iv(t1["FallChecker"]["A2"]["interval"]), iv(t1["FallChecker"]["interval"]),
         f2(t1["FallChecker"]["width_ratio"]), cs("FallReplay")),
        ("Deployed intrusion, 95" + PCT, iv(dep["A2"]["ci95"]), iv(dep["ci95"]["interval"]),
         f2(dep["width_ratio_95"]), cs("IntrusionDep95")),
        ("Deployed intrusion, 97.5" + PCT, iv(dep["A2"]["ci97_5"]), iv(dep["ci97_5"]["interval"]),
         f2(dep["width_ratio_97_5"]), cs("IntrusionDep975") + "; upper$^{c}$ " + cs("IntrusionDepUpper975")),
        ("Intrusion FAR, 97.5" + PCT + "$" + BS + "times$97.5" + PCT, up(far["A2"]["upper_joint95_bonferroni"]),
         up(far["upper_joint95_bonferroni"]), f2(far["ratio_joint"]) + "$^{a}$",
         ge(fj["bonferroni_lower_bound_S0_S3"], fj["bonferroni_lower_bound_S4"])),
        ("Intrusion FAR, 95" + PCT + "$" + BS + "times$95" + PCT, up(far["A2"]["upper_product_of_95"]),
         up(far["upper_product_of_95"]), f2(far["ratio_ninety"]) + "$^{a}$",
         ge(fn["bonferroni_lower_bound_S0_S3"], fn["bonferroni_lower_bound_S4"])),
        ("Fall, $" + BS + "theta=" + ("%.3f" % p6["theta"]) + "$, corpus (P6)", iv(p6["A2"]["ci95"], "%.3f"),
         iv(p6["ci95"]["interval"], "%.3f"), f2(p6["width_ratio"]), cs("PsixCI")),
        ("Eight-segment PI (P6)", iv(pc, "%.3f"), "unchanged", "1.00", "design-based"),
        ("Smoke/fire, running", up(zr["current"]["episode_limit"]) + " ep.", "unchanged", "1.00", "Poisson episodes"),
    ]
    note = ("Rates in h$^{-1}$; A2: i.i.d." + BS + " segment bootstrap; A2$'$: day-cluster ratio interval, log scale, "
            "$t_{" + str(est["G"] - 1) + "}$. Coverage: simulated, min--max over scenarios S0--S3 calibrated to site~1 "
            "(" + rnew_s + " replications per scenario; " + rc2_s + " for intrusion and helmet replay), in parentheses "
            "under long memory (S4, $d=0.4$). $^{a}$Ratio of upper limits. $^{b}$Proposition~1(c) at $" + BS + "alpha=0.025$ "
            "(first row; one-sided 98.75" + PCT + " limits, nominal joint 97.5" + PCT + ", printed in the main text) and "
            "$" + BS + "alpha=0.05$ (second row; one-sided 97.5" + PCT + " limits, nominal joint 95" + PCT + "); simulated "
            "joint coverage by the union bound: simulated coverage of the rate upper limit plus the exact coverage of "
            "the Wilson limit (infimum over $f" + BS + "le0.5$) minus one. $^{c}$One-sided coverage of the upper limit, nominal 98.75" + PCT + ".")
    T = ["% a2p_compare_table.tex -- generated by 07_Resubmit3/analysis/a2p_make_macros.py from a2p_rebuild.json, " + stamp,
         "% Do not edit. Five columns: needs full text width in the two-column supplement (table*).",
         BS + "begin{tabular}{@{}lllrl@{}}",
         BS + "toprule",
         "Quantity & A2 & A2$'$ & Width & Simulated coverage (A2$'$) " + BS + BS,
         " & (i.i.d." + BS + " segments) & (days independent) & ratio & S0--S3 (S4) " + BS + BS,
         BS + "midrule"]
    for r in rows:
        T.append(" & ".join(r) + " " + BS + BS)
    T += [BS + "bottomrule",
          BS + "multicolumn{5}{@{}p{" + BS + "linewidth}@{}}{" + BS + "footnotesize " + note + "}" + BS + BS,
          BS + "end{tabular}"]
    io.open(TAB, "w", encoding="utf-8", newline="\n").write("\n".join(T) + "\n")
    for p in (TEX, TAB):
        txt = io.open(p, encoding="utf-8").read()
        bad = [c for c in txt if ord(c) < 32 and c not in "\n"]
        if bad:
            raise SystemExit("control characters in %s: %r" % (p, bad[:5]))
    print("wrote %s (%d macros) and %s (%d rows); no C0 control characters" % (TEX, len(M), TAB, len(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
