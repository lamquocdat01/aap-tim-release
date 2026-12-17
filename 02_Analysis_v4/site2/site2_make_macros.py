#!/usr/bin/env python3
r"""Site-2 macros and Supplement tables from the outputs of the frozen pipeline (nothing is typed by hand).

Reads   c5_site2.json, c6_site2.json, c7_site2.json, ref_score.json, author_H.json, c2_coverage_sim_site2.json,
        ../analysis/b4_a0_slack.json, the corpus manifest and validate_coco.json; running_check.json when present.
Writes  ../theory/site2_numbers.tex   (\StwoN<Name>)
        ../theory/site2_tab_*.tex     (tabular bodies for Supplementary Section S9)
Estimates and intervals are copied, not recomputed. Arithmetic done here: rounding, live/hours, replay count / hours,
the day-level limit 1 - 0.025^(1/G) of Proposition 1(b), and k <= alpha^(-1/n) of Supplementary Section S2.
"""
import csv, io, json, math, os, re, statistics
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R3 = os.path.dirname(H); TH = os.path.join(R3, "theory")
D = r"<private site-2 data>\site2_compute"
J = lambda p: json.load(io.open(p if os.path.isabs(p) else os.path.join(H, p), encoding="utf-8"))
c5, c6, c7, ref, au, sim = (J(f) for f in ("c5_site2.json", "c6_site2.json", "c7_site2.json", "ref_score.json", "author_H.json", "c2_coverage_sim_site2.json"))
coco = J(os.path.join(D, "ref", "validate_coco.json")); b4 = J(os.path.join(R3, "analysis", "b4_a0_slack.json"))
man = list(csv.DictReader(io.open(os.path.join(D, "manifest", "manifest_site2_corpus.csv"), encoding="utf-8")))
B = chr(92); M = []
CK = [("IntrusionChecker", "Intrusion"), ("HelmetChecker", "Helmet"), ("FallChecker", "Fall")]
ALPHA = 0.025


def m(name, val, note=""):
    assert re.fullmatch(r"[A-Za-z]+", name), name
    assert name not in [x[0] for x in M], name
    M.append((name, str(val), note))


th = lambda n: "{:,}".format(int(round(n))).replace(",", "{,}")
f = lambda x, d: "%.*f" % (d, x)
rd = lambda x: f(x, 2) if x >= 1 else f(x, 3)
iv = lambda a, fm=rd: "[%s, %s]" % (fm(a[0]), fm(a[1]))
main = c7["matrix"]["main"]; T = c5["exposure_h"]; K2, K3, K4 = main["K2"], main["K3"], main["K4"]
low, high = c7["section7"]["low"], c7["section7"]["high"]; lev = c7["section7_levels"]

# corpus
INJ_H = sum(s["injection_excluded_s"] for s in c5["segments"] if s["valid"]) / 3600
frame = [s for s in c5["segments"]]
m("Hours", f(T, 2), "c5 exposure_h after injection minutes"); m("Segments", c5["valid_segments"], "valid segments")
m("SegmentsFrame", len(frame), "segments in the 12-24 frame"); m("SegmentsExcluded", len(frame) - c5["valid_segments"])
m("Days", K4["days"], "calendar days, G"); m("ValidHours", f(T + INJ_H, 2), "valid recorded hours before injection minutes")
m("InjHours", f(INJ_H, 2))
bad = [s["file"] for s in frame if not s["valid"]]
m("ExclHours", f(sum(float(r["duration_s"]) for r in man if r["file"] in bad) / 3600, 2), "recorded hours of the excluded segments")
m("StallSec", f(sum(float(r["stall_s"] or 0) for r in man if r["file"] in bad), 0), "stalled seconds inside them")

# rates
for ck, n in CK:
    a = K2[ck]; e = K3[ck]["episode_g300"]; q = K4[ck]["alert"]; qe = K4[ck]["episode_g300"]; k = K4[ck]["day_k_hat"]
    m(n + "Alerts", th(a["alerts"])); m(n + "Rate", rd(a["rate"])); m(n + "RateLo", rd(a["A2p_95"][0])); m(n + "RateHi", rd(a["A2p_95"][1]))
    m(n + "RepAlerts", th(q["replay"])); m(n + "RepRate", rd(q["replay"] / T), "replay alerts / exposure")
    m(n + "EpRate", rd(e["rate"])); m(n + "EpRateLo", rd(e["A2p_95"][0])); m(n + "EpRateHi", rd(e["A2p_95"][1])); m(n + "Episodes", th(e["alerts"]))
    for tag, z in (("Ratio", q), ("EpRatio", qe)):
        m(n + tag, f(z["ratio"], 2)); m(n + tag + "Lo", f(z["A2p_95"][0], 2)); m(n + tag + "Hi", f(z["A2p_95"][1], 2))
    m(n + "DaysReplay", k["replay_pos_days"]); m(n + "DaysBoth", k["both_pos_days"])
    if k["replay_pos_days"] == k["both_pos_days"]:
        m(n + "KUpperDay", f(math.ceil(100 * ALPHA ** (-1 / k["replay_pos_days"])) / 100, 2), "alpha^(-1/n), rounded up (Supp S2 remark)")
for ck, n in (("SmokeFireChecker", "Smoke"),):
    assert K2[ck]["alerts"] == 0 and K4[ck]["alert"]["replay"] == 0
m("ZeroDayQHi", f(math.ceil(100 * (1 - 0.025 ** (1 / K4["days"]))) / 100, 2), "1 - 0.025^(1/G), G = days, rounded up: day-level limit under A2' alone; replaces the Poisson episode limit (H1, 17-12)")
assert all(v.get("n", {}).get("day", 0) == 0 for k, v in [("R", c6["channels"]["RunningChecker"]["main"])]), "running replay"
ratios = [K4[c]["episode_g300"]["ratio"] for c, _ in CK]
m("EpRatioMin", f(min(ratios), 2)); m("EpRatioMax", f(max(ratios), 2))
m("IntrusionLowRatio", f(low["K4"]["IntrusionChecker"]["alert"]["ratio"], 2))
m("IntrusionLowRatioLo", f(low["K4"]["IntrusionChecker"]["alert"]["A2p_95"][0], 2)); m("IntrusionLowRatioHi", f(low["K4"]["IntrusionChecker"]["alert"]["A2p_95"][1], 2))
m("IntrusionHighRatio", f(high["K4"]["IntrusionChecker"]["alert"]["ratio"], 2))
m("IntrusionHighRatioLo", f(high["K4"]["IntrusionChecker"]["alert"]["A2p_95"][0], 2)); m("IntrusionHighRatioHi", f(high["K4"]["IntrusionChecker"]["alert"]["A2p_95"][1], 2))

# processed/recorded ratio
v = np.array([float(s["ratio_proc_per_frame"]) for s in frame if s["valid"]])
p5, med, p95 = np.percentile(v, [5, 50, 95])
m("ProcMedian", f(med, 2)); m("ProcPfive", f(p5, 2)); m("ProcPninetyfive", f(p95, 2)); m("ProcSiteOne", f(b4["processing"]["live_health"][0]["calls_per_frame"], 2), "calls per frame, site 1 (b4)")
m("LevelThreshold", f(lev["threshold"], 3)); m("LevelAshman", f(lev["ashman_D"], 2)); m("LevelLowN", lev["n_low"]); m("LevelHighN", lev["n_high"])
m("LevelLowMean", f(lev["mean_low"], 2)); m("LevelHighMean", f(lev["mean_high"], 2)); m("LowRatioSegments", len(c7["low_ratio_segments"]), "ratio < 0.60")
m("SiteOneEpRatio", f(b4["episodes"]["300"]["ratio"], 2)); m("SiteOneAlertRatio", f(b4["headline"]["ratio"], 2))

# injection
bl = c5["injection_blocks"]; win = [b for b in bl if "2026-11-29T12:00" <= b["start"] < "2026-12-13T12:30"]
pre = [b for b in bl if b["start"] < "2026-11-29T12:00"]; post = [b for b in bl if b["start"] >= "2026-12-13T12:30"]
m("InjBlocks", len(win), "blocks inside the corpus window"); m("InjBlocksAll", len(bl)); m("InjPre", len(pre)); m("InjPost", len(post))
m("InjPass", sum(bool(b["pass"]) for b in win)); m("InjDays", len({b["start"][:10] for b in win})); m("InjNegAlerts", sum(b["neg_alerts"] for b in bl))
m("InjPosAlerts", sum(b["pos_alerts"] for b in win)); lat = [b["first_alert_latency_s"] for b in win]
m("InjLatMin", f(min(lat), 0)); m("InjLatMed", f(statistics.median(lat), 0)); m("InjLatMax", f(max(lat), 0))
assert all(b["completed"] for b in bl) and all(b["pass"] for b in bl)

# reference detector
for nm, z in (("RefAlert", ref["A_alert_person_share"]), ("RefWindow", ref["A_window_person_share"])):
    m(nm, f(z["p"], 2)); m(nm + "Lo", f(z["wilson95"][0], 2)); m(nm + "Hi", f(z["wilson95"][1], 2)); m(nm + "N", z["m"])
m("RefSens", f(coco["sensitivity"], 3)); m("RefSensLo", f(coco["sensitivity_wilson95"][0], 3)); m("RefSensHi", f(coco["sensitivity_wilson95"][1], 3))
m("RefSpec", f(coco["specificity"], 3)); m("RefSpecLo", f(coco["specificity_wilson95"][0], 3)); m("RefSpecHi", f(coco["specificity_wilson95"][1], 3))
m("RefImages", th(coco["coco_images_drawn"])); m("RefAmbig", coco["ambiguous_left_out"]); m("RefThr", f(ref["ref"]["score_thr"], 2))
cells = au["cells"]; pp, ps = au["pooled_plain"], au["pooled_stratified"]
m("AuthN", pp["n"]); m("AuthAgree", pp["agree"]); m("AuthUnsure", sum(c["unsure"] for c in cells.values()))
m("AuthStrat", f(ps["p"], 2)); m("AuthStratLo", f(ps["wilson95"][0], 2)); m("AuthStratHi", f(ps["wilson95"][1], 2))
for key, nm in (("day|person", "DayPerson"), ("day|no_person", "DayNone"), ("night|person", "NightPerson"), ("night|no_person", "NightNone")):
    m("Auth" + nm, "%d/%d" % (cells[key]["agree"], cells[key]["n_yes_no"])); m("Auth" + nm + "Miss", cells[key]["n_yes_no"] - cells[key]["agree"])
m("AuthNoneMiss", sum(cells[k]["n_yes_no"] - cells[k]["agree"] for k in cells if k.endswith("no_person"))); m("AuthNoneN", sum(cells[k]["n_yes_no"] for k in cells if k.endswith("no_person")))
m("AuthPersonMiss", sum(cells[k]["n_yes_no"] - cells[k]["agree"] for k in cells if k.endswith("|person"))); m("AuthPersonN", sum(cells[k]["n_yes_no"] for k in cells if k.endswith("|person")))

# simulated coverage on the site-2 day layout
def cov(ch, fam, meth, scen):
    F = sim["channels"][ch]["families"][fam]
    return [F[s]["layouts"]["csv"]["methods"][meth]["coverage_A"] for s in F if s[:2] in scen]
meths = list(sim["channels"]["intrusion_live"]["families"]["ZC"]["S0_iid"]["layouts"]["csv"]["methods"]); DC = [x for x in meths if "day" in x.lower() and "log" in x.lower()]
assert len(DC) == 1, meths
DC = DC[0]; chs = list(sim["channels"]); S03 = ("S0", "S1", "S2", "S3")
z = [x for c in chs for x in cov(c, "ZC", DC, S03)]; m("CovRange", "%.2f--%.2f" % (min(z), max(z)), "dayCR-t-log, ZC, S0-S3, all channels")
m("CovStress", f(min(x for c in chs for x in cov(c, "ZC", DC, ("S4",))), 2), "ZC S4, min over channels")
z = [x for c in chs for x in cov(c, "LN", DC, S03)]; m("CovLNRange", "%.2f--%.2f" % (min(z), max(z))); m("CovLNStress", f(min(x for c in chs for x in cov(c, "LN", DC, ("S4",))), 2))
z = [x for c in chs for x in cov(c, "ZC", "a_iid", ("S1", "S2", "S3", "S4"))]; m("CovIidRange", "%.2f--%.2f" % (min(z), max(z)))

c3 = J(os.path.join(R3, "analysis", "c3_design_effect.json"))
m("DesignExample", [r for r in c3["rows"] if r["target"] == "wilson" and r["w"] == 0.1][0]["grid"]["m5_icc0.2"]["N"], "w 0.10, p 0.5, cluster size 5, ICC 0.2")

# site-1 layout: block bootstraps under long memory (S4, d=0.4), intrusion and helmet replay
c2s1 = J(os.path.join(R3, "analysis", "c2_coverage_sim.json"))
def s1cov(pref):
    return [x["coverage_A"] for v in c2s1["channels"].values() for s, sv in v["families"]["ZC"].items() if s[:2] == "S4" for k, x in sv["layouts"]["csv"]["methods"].items() if k.startswith(pref)]
for pref, nm in (("b_cbb", "SOneStressCbb"), ("d_sb", "SOneStressStationary"), ("f_day_cr_t_log", "SOneStressDay")):
    z = s1cov(pref); m(nm, "%.2f--%.2f" % (min(z), max(z)), "c2_coverage_sim.json, ZC S4, site-1 layout, " + pref)

# H1 checks (post hoc, descriptive)
h1 = J("h1_checks.json"); AL, BK, BD = h1["allocation"], h1["by_kind"], h1["boundary"]
for k, nm in (("day|person", "ColPer"), ("day|no_person", "ColNone"), ("night|person", "IrPer"), ("night|no_person", "IrNone")):
    m("Quota" + nm, AL[k]["quota"]); m("Drawn" + nm, AL[k]["drawn"]); m("Avail" + nm, AL[k]["available"])
m("AuthSpill", h1["spill"])
for kd, nm in (("alert", "Alert"), ("window", "Window")):
    b = BK[kd]; m("Auth%sN" % nm, b["n"]); m("Auth%sRefPer" % nm, b["ref_person"]); m("Auth%sRefPerMiss" % nm, b["ref_person_author_none"]); m("Auth%sRefNone" % nm, b["ref_none"]); m("Auth%sRefNoneMiss" % nm, b["ref_none_author_person"])
m("FirstValid", BD["v1_valid"]); m("FirstValidHours", f(BD["v1_valid_h"], 3)); m("FirstNetHours", f(BD["v1_net_h"], 3))

# R2 fix round: registered dependence check, low-level episode ratio, site-1 rates at 3 significant digits
dep = J("c2_dependence_site2.json"); DC2 = dep["channels"]; two = [DC2["intrusion_live"], DC2["helmet_live"]]
m("DepLagOneLo", f(min(x["lag1"] for x in two), 2), "c2_dependence.py on site 2"); m("DepLagOneHi", f(max(x["lag1"] for x in two), 2))
m("DepDayLagMax", f(math.ceil(100 * max(abs(x["clock_24h"]) for x in DC2.values())) / 100, 2), "rounded up")
m("DepBlockMax", math.ceil(max(max(x["pw_block_stationary"], x["pw_block_circular"]) for x in DC2.values()))); m("DepSegPerDay", dep["segments_per_day_max"])
m("HelmetSilentDays", dep["days_without_alert"]["helmet"]["days"]); m("FallSilentDays", dep["days_without_alert"]["fall"]["days"])
assert dep["days_without_alert"]["intrusion"]["days"] == 0 and dep["days_without_alert"]["helmet"]["day_numbers"] == [K4["days"]] and dep["stall_health"]["all_connected"]
le = low["K4"]["IntrusionChecker"]["episode_g300"]
m("IntrusionLowEpRatio", f(le["ratio"], 2)); m("IntrusionLowEpRatioLo", f(le["A2p_95"][0], 2)); m("IntrusionLowEpRatioHi", f(le["A2p_95"][1], 2))
hr = high["K4"]["IntrusionChecker"]["episode_g300"]["A2p_95"]; assert hr[0] <= 1 <= hr[1]
TX = {}
for p in ("../src/generated_counts.tex", "../theory/a2p_numbers.tex"):
    TX.update(re.findall(r"\\newcommand\{\\([A-Za-z]+)\}\{([^{}]*)\}", io.open(os.path.join(H, p), encoding="utf-8").read()))
sg = lambda x, up=False: (lambda d: f((math.ceil if up else round)(x * 10 ** d) / 10 ** d, d))(max(0, 2 - math.floor(math.log10(x))))
m("SOneIntrDep", sg(float(TX["CntFarDeployedIntrusioncheckerRate"])), "3 significant digits"); m("SOneFarHi", sg(float(TX["ThNAtwoPIntrusionDepFarHiJoint"]), True), "3 significant digits, rounded up")
for nm, a, b in (("Intr", "Intrusion", "Intrusionchecker"), ("Helm", "Helmet", "Helmetchecker"), ("Fall", "Fall", "Fallchecker")):
    m("SOne" + nm, sg(float(TX["CntFar%sPooledRate" % b]))); m("SOne%sLo" % nm, sg(float(TX["ThNAtwoP%sReplayLo" % a]))); m("SOne%sHi" % nm, sg(float(TX["ThNAtwoP%sReplayHi" % a])))
m("BothPersonYears", f((float(TX["CntInsituHours"]) + T) / 8766, 3), "(site-1 hours + site-2 hours) / 8766")
ic = [r for r in csv.DictReader(io.open(os.path.join(H, "inj_clip_replay_site1.csv"), encoding="utf-8")) if r["checker"] == "FallChecker"]; assert len(ic) == 1
m("ProcDeclared", "--".join(x.replace(",", ".") for x in re.search(r"Khai báo trước:\*\* .*?\*\*(0,\d+)–(0,\d+)\*\*", io.open(os.path.join(R3, "..", "00_Plan", "PREREG_SITE2_FINAL.md"), encoding="utf-8").read()).groups()), "declared in FINAL section 5")
m("InjClipConf", f(float(ic[0]["confidence"]), 2), "replay of the injected (adapted, 15 fps) file")

# running channel positive control (after the test)
rp = os.path.join(H, "running_check.json")
if os.path.exists(rp):
    r = J(rp)
    for k in ("clips", "videos", "armA_detected", "armB_detected", "armA_alerts", "armB_alerts"):
        m("Run" + "".join(w.capitalize() for w in re.split("_", k)), r[k])

with io.open(os.path.join(TH, "site2_numbers.tex"), "w", encoding="utf-8", newline="\n") as g:
    g.write("% site2_numbers.tex -- generated by site2_results/site2_make_macros.py from the outputs listed in UNBLIND_LOG.md. Do not edit.\n")
    for n, val, note in M: g.write("%snewcommand{%sStwoN%s}{%s}%s\n" % (B, B, n, val, "  % " + note if note else ""))


def table(name, spec, head, rows):
    t = ["% generated by site2_results/site2_make_macros.py -- do not edit", B + "begin{tabular}{@{}%s@{}}" % spec, B + "toprule", " & ".join(head) + " " + B * 2, B + "midrule"]
    t += [r if isinstance(r, str) else " & ".join(str(x) for x in r) + " " + B * 2 for r in rows] + [B + "bottomrule", B + "end{tabular}"]
    io.open(os.path.join(TH, "site2_tab_%s.tex" % name), "w", encoding="utf-8", newline="\n").write("\n".join(t) + "\n")


mid = B + "midrule"; mat = c7["matrix"]; NAME = dict(CK)
# T1 live vs replay over g, and by level
rows = []
for ck, n in CK:
    for lab, key in (("alert", "alert"),) + tuple(("episode, $g=%d$" % g, "episode_g%d" % g) for g in (30, 60, 120, 300, 600)):
        q = K4[ck][key]; r3 = q["A2p_95"]; i2 = q["A2_95"]
        rows.append([n if key == "alert" else "", lab, th(q["live"]), th(q["replay"]), f(q["ratio"], 2), iv(r3, lambda x: f(x, 2)), iv(i2, lambda x: f(x, 2)), "yes" if r3[0] <= 1 <= r3[1] else "no"])
    rows.append(mid)
table("ratio", "llrrrllc", ["Channel", "Unit", "Live", "Replay", "Ratio", "A2$'$ nominal 95" + B + "," + B + "%", "A2 nominal 95" + B + "," + B + "%", "contains 1"], rows[:-1])
# T2 sensitivity of rates (K2, K3)
cols = [("main", "main"), ("injection_minutes_kept", "injection kept"), ("final41_only", "no reload rule"), ("low_ratio_dropped", "low ratio dropped")]
rows = []
for ck, n in CK:
    rows.append([n, "alerts"] + ["%s %s" % (rd(mat[c]["K2"][ck]["rate"]), iv(mat[c]["K2"][ck]["A2p_95"])) for c, _ in cols])
    rows.append(["", "episodes"] + ["%s %s" % (rd(mat[c]["K3"][ck]["episode_g300"]["rate"]), iv(mat[c]["K3"][ck]["episode_g300"]["A2p_95"])) for c, _ in cols])
table("sens", "llllll", ["Channel", "Rate (h$^{-1}$)"] + [x for _, x in cols], rows)
# T3 episode rate grid
table("epgrid", "llllll", ["Channel"] + ["$g=%d$" % g for g in (30, 60, 120, 300, 600)],
      [[n] + ["%s %s" % (rd(K3[ck]["episode_g%d" % g]["rate"]), iv(K3[ck]["episode_g%d" % g]["A2p_95"])) for g in (30, 60, 120, 300, 600)] for ck, n in CK])
# T4 processing levels
rows = []
for ck, n in CK:
    for nm, L in (("low", low), ("high", high)):
        a = L["K2"][ck]; q = L["K4"][ck]; k = q["day_k_hat"]; fr = lambda x: f(x, 2)
        rows.append([n if nm == "low" else "", nm, "%s %s" % (rd(a["rate"]), iv(a["A2p_95"])), "%s %s" % (fr(q["alert"]["ratio"]), iv(q["alert"]["A2p_95"], fr)),
                     "%s %s" % (fr(q["episode_g300"]["ratio"]), iv(q["episode_g300"]["A2p_95"], fr)), "%d/%d" % (k["both_pos_days"], k["replay_pos_days"])])
table("levels", "llllll", ["Channel", "Level", "Live rate (h$^{-1}$)", "Alert ratio", "Episode ratio", "Days live/replay"], rows)
# T5 positive units for the paired test
rows = []
for ck, n in CK:
    x = c6["channels"][ck]; nn = lambda d: " / ".join(str(d[l]) for l in ("day", "segment", "episode")); kk = lambda d: " / ".join(f(math.floor(100 * d[l]) / 100, 2) for l in ("day", "segment", "episode"))
    for i, (lab, d) in enumerate([("main ($" + B + "tau=30$)", x["main"])] + [("$" + B + "tau=%s$" % t, x["tau_grid"][t]) for t in ("0", "10", "60")] + [("low ratio dropped", x["low_ratio_segments_dropped"])]):
        rows.append([n if i == 0 else "", lab, nn(d["n"]), kk(d["k_star"]), nn(d["n_new"]), kk(d["k_star_new"])])
table("units", "llllll", ["Channel", "Column", "$n$ (day/seg/ep)", "$k^{*}$", "$n'$ (day/seg/ep)", "$k'^{*}$"], rows)
# T6 author check
lab = {"day|person": ("colour", "person"), "day|no_person": ("colour", "no person"), "night|person": ("infrared", "person"), "night|no_person": ("infrared", "no person")}
table("author", "llrrrrlrr", ["Image mode", "Reference", "Items", "Drawn", "Agree", "Unsure", "Share, Wilson 95" + B + "," + B + "%", "Author: person", "Author: none"],
      [[*lab[k], cells[k]["cell_size"], cells[k]["n_drawn"], cells[k]["agree"], cells[k]["unsure"], "%s %s" % (f(cells[k]["share"], 2), iv(cells[k]["wilson95"], lambda x: f(x, 2))), h1["cells"][k]["author_person"], h1["cells"][k]["author_no_person"]] for k in lab])
# T7 registered comparison columns: A2 beside A2' for K2/K3, K5 (day level) under the exclusion variants
rows = []; kk5 = lambda x: "%d / %s" % (x["n"]["day"], f(math.floor(100 * x["k_star"]["day"]) / 100, 2))
for ck, n in CK:
    x = c6["channels"][ck]; a, e = K2[ck], K3[ck]["episode_g300"]
    rows.append([n, "alerts", "%s %s" % (rd(a["rate"]), iv(a["A2p_95"])), iv(a["A2_95"]), kk5(x["main"]), kk5(x["injection_minutes_kept"]), kk5(x["section5_toggled"]), kk5(x["low_ratio_segments_dropped"])])
    rows.append(["", "episodes", "%s %s" % (rd(e["rate"]), iv(e["A2p_95"])), iv(e["A2_95"]), "", "", "", ""])
table("matrix", "llllllll", ["Channel", "Rate", "Rate, A2$'$", "A2", "main", "injection kept", "reload rule toggled", "low ratio dropped"], rows)
# site-1 comparison table: the output of the frozen a2p_make_macros.py with the silent-channel row restated (H1, item 2)
s = io.open(os.path.join(R3, "analysis", "a2p_compare_table.tex"), encoding="utf-8").read()
for a, b in (("Smoke/fire, running & $" + B + "le 0.0439$ ep. & unchanged & 1.00 & Poisson episodes", "Smoke/fire (no alert) & $" + B + "le 0.0439$ ep.$^{d}$ & $q" + B + "le" + TX["ThNAtwoPZeroDayQHi"] + "$ per day & -- & exact, days independent"),
             ("nominal 98.75" + B + "," + B + "%.}" + B * 2, "nominal 98.75" + B + "," + B + "%. $^{d}$Poisson limit on the episode rate (h$^{-1}$), no longer used; $q$: probability that a day carries an alert (Proposition~1(b)).}" + B * 2)):
    assert s.count(a) == 1, a; s = s.replace(a, b)
for a, b in (("Quantity & A2 & A2$'$", "Quantity & A2 (earlier method) & A2$'$ (used now)"), ("(i.i.d." + B + " segments)", "(i.i.d.; Poisson$^{d}$)"), ("Rates in h$^{-1}$; A2: i.i.d." + B + " segment bootstrap;", "Rates in h$^{-1}$; A2: the earlier calculation, i.i.d." + B + " segment bootstrap (Poisson in the last row), shown for comparison only;")):   # H2, item 1
    assert s.count(a) == 1, a; s = s.replace(a, b)
io.open(os.path.join(TH, "site2_tab_atwopcompare.tex"), "w", encoding="utf-8", newline="\n").write(s)
print(len(M), "macros"); print("\n".join("%s = %s" % x[:2] for x in M))
