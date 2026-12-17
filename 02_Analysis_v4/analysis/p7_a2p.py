#!/usr/bin/env python3
r"""P7 (guarded acceptance / decision map) rerun under A2'.

P7 itself is scripts/theory_checks/p7_decision_map.py (A2: every FAR upper
limit U is the upper end of the i.i.d. segment block-bootstrap 95 % interval).
That script is NOT modified and NOT run here (its main() writes into
scripts/theory_checks). Its row logic is re-stated below and first proved
identical: rebuilt with the A2 intervals it must reproduce the stored
p7_decision_map.json rows and decision examples exactly.

Then every FAR upper limit U is replaced by the upper end of the A2' day-cluster
ratio interval, computed with a2p_rebuild.daycr_log() (which is
c2_dependence.day_cr(): R = sum K / sum h, CR1 day-cluster s.e., delta method on
log R, t_{G-1}, G = 7 calendar days at site 1). Nothing else changes:
  rate (point)      R = sum K / sum h            (identical under A2 and A2')
  min budget        U                            (accept FAR <= B iff U <= B)
  guard band        w = U - R                    (JCGM 106 8.3.2)
  coverage sets     p3_identified_set.json CS95  (ex-situ Wilson x declared band;
                                                  A2' does not enter)
Data per theta: A1_FALL_BY_SEGMENT.json (the per-segment fall replay at
theta = 0.45 / 0.525 / 0.6, the file p6 and a2p_rebuild read), hours from the
same file, calendar day from the site-1 layout of a2p_rebuild/c2_dependence.
At theta = 0.45 the printed interval is Table I's (KI-alpha1), i.e. the A2'
Table I interval of a2p_rebuild.json; the script checks it equals the
recomputation. At theta = 0.525 it must equal the A2' P6 corpus CI.

Coverage: read from a2p_coverage_sim.json (no new simulation): theta = 0.45 is
channel fall_replay, theta = 0.525 is fall_replay_t0525; both the two-sided
95 % coverage and the one-sided coverage of U alone (key upper_975: U is a
nominal one-sided 97.5 % limit, and the budget decision uses only U). theta =
0.6 was never simulated: reported as missing, not filled in.

Writes p7_a2p.json (this folder) and ../theory/p7a2p_numbers.tex
(\ThNAtwoPPseven<Name>). No RNG. Read-only inputs; bytecode writing disabled.

    python -B p7_a2p.py
"""
import datetime as dt
import hashlib
import io
import json
import os
import re
import sys

sys.dont_write_bytecode = True
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
R3 = os.path.dirname(HERE)
TIM = os.path.dirname(R3)
TC = os.path.join(TIM, "scripts", "theory_checks")
SRC = os.path.join(R3, "src")
OUT = os.path.join(HERE, "p7_a2p.json")
TEX = os.path.join(R3, "theory", "p7a2p_numbers.tex")
sys.path.insert(0, HERE)
import a2p_rebuild as A  # noqa: E402  (estimator, loaders, coverage summariser)
import a2p_make_macros as MM  # noqa: E402  (number formats f4 / f3 / rng2)

D = A.D
BS = chr(92)
CHECKS = []
# examples exactly as p7_decision_map.py defines them
EXAMPLES = [("B=1.0/h, c*=0.05", 1.0, 0.05), ("B=0.5240/h (v5 demonstration), c*=0.10", 0.524, 0.10),
            ("B=2.0/h, c*=0.01", 2.0, 0.01)]
SIM_CHANNEL = {"0.45": "fall_replay", "0.525": "fall_replay_t0525"}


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


# ----------------------------------------------------------------------------- P7 logic (re-stated)
def p7_row(th, far, cs95):
    """One row of the decision map, field for field as p7_decision_map.py builds it."""
    return {"theta": float(th),
            "far": far,
            "far_status": "identified (A1)" if far else
                          "not identified from the A1 record (below recorded threshold 0.45)",
            "min_budget_accepted": None if far is None else far["ci95"][1],
            "guard_band_w": None if far is None else far["ci95"][1] - far["rate"],
            "cov_CS95": cs95,
            "max_requirement_accepted": cs95[0],
            "requirements_indeterminate": [cs95[0], cs95[1]],
            "min_requirement_rejected_above": cs95[1]}


def decide(rows, B, cstar):
    """p7_decision_map.py's decide(), unchanged."""
    out = []
    for r in rows:
        if r["far"] is None:
            f = "FAR not identified"
        else:
            f = "accept" if r["far"]["ci95"][1] <= B else (
                "reject" if r["far"]["ci95"][0] > B else "indeterminate")
        lo, hi = r["cov_CS95"]
        c = "accept" if lo >= cstar else ("reject" if hi < cstar else "indeterminate")
        out.append({"theta": r["theta"], "far": f, "coverage": c})
    return out


def rows_a2(e12, p3, cnt):
    """The A2 rows exactly as p7_decision_map.main() forms them."""
    rows = []
    for th, r in sorted(p3["by_theta"].items(), key=lambda kv: float(kv[0])):
        pt = e12["axis_a1"]["points"].get("%g" % float(th))
        far = None if pt is None else {"rate": pt["rate_per_h"], "ci95": pt["block_bootstrap_ci95"],
                                       "alerts": pt["alerts"], "hours": pt["hours"], "source": "E12 axis A1"}
        if far is not None and abs(float(th) - 0.45) < 1e-9:
            far["ci95"] = [float(cnt["far_fallchecker_pooled_ci_lo"]), float(cnt["far_fallchecker_pooled_ci_hi"])]
            far["source"] = "Table I (generated_counts far_fallchecker_pooled_ci, KI-alpha1)"
        rows.append(p7_row(th, far, r["CS95"]))
    return rows


def close(a, b, tol):
    return all(abs(float(x) - float(y)) <= tol for x, y in zip(a, b))


def tex_macros_commented(path):
    """a2p_rebuild.tex_macros() for a file whose lines carry a trailing '% note'
    (a2p_numbers.tex): strip an unescaped % comment, then the same parse."""
    pat = re.compile(re.escape(BS) + r"newcommand\{" + re.escape(BS) + r"([A-Za-z]+)\}\{(.*)\}\s*$")
    out = {}
    for line in io.open(path, encoding="utf-8"):
        line = re.sub(r"(?<!" + re.escape(BS) + r")%.*$", "", line).strip()
        mt = pat.match(line)
        if mt:
            out[mt.group(1)] = mt.group(2)
    return out


# ----------------------------------------------------------------------------- main
def main():
    stamp = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    # site-1 layout, exactly as a2p_rebuild.main() forms it
    srows, _chans, src = D.load_site1(TC, None, None, A.REGEX, A.TZH)
    C = sys.modules["_common"]
    lay = D.layout(srows, 30)
    day = lay["day"]
    G = int(day.max()) + 1
    dmap = {r["seg"]: int(d) for r, d in zip(srows, day)}
    hmap = {r["seg"]: r["hours"] for r in srows}

    p7 = jload(os.path.join(TC, "p7_decision_map.json"))
    p3 = jload(os.path.join(TC, "p3_identified_set.json"))
    tn = jload(os.path.join(TC, "theory_numbers.json"))["macros"]
    e12 = jload(C.E12)
    a1 = jload(C.A1_FALL)["segments"]
    cnt = C.counts()
    a2p = jload(A.OUT)
    sim = jload(A.A2P_SIM)
    a2p_tex = tex_macros_commented(os.path.join(R3, "theory", "a2p_numbers.tex"))
    src_thn = A.tex_macros(os.path.join(SRC, "theory_numbers.tex"))

    # ---- 0. inputs are the ones the A2' rebuild used
    check("a2p_rebuild.json verdict OK, coverage complete", a2p["verdict"] == "OK" and a2p["coverage_status"] == "complete",
          [a2p["verdict"], a2p["coverage_status"]])
    for k, p in (("01_Measurement/analysis/e12/A1_FALL_BY_SEGMENT.json", C.A1_FALL),
                 ("01_Measurement/generated_counts.json", C.COUNTS)):
        rec = [v for kk, v in a2p["data"]["inputs_sha256"].items() if kk.endswith(k)]
        check("input %s = the file a2p_rebuild hashed" % os.path.basename(p), rec and rec[0] == sha256(p), rec)
    check("G = 7 calendar days (A2')", G == 7 == a2p["estimator"]["G"], G)

    # ---- 1. the re-stated P7 logic reproduces the stored A2 decision map exactly
    ra2 = rows_a2(e12, p3, cnt)
    check("A2 rows rebuilt = p7_decision_map.json rows (exact)", ra2 == p7["rows"])
    ex_a2 = {k: decide(ra2, B, cs) for k, B, cs in EXAMPLES}
    check("A2 decision examples rebuilt = p7_decision_map.json examples (exact)", ex_a2 == p7["examples"])
    r_by = {"%g" % r["theta"]: r for r in p7["rows"]}
    a2_print = {"PsevenDemoFARHi": r_by["0.525"]["far"]["ci95"][1], "PsevenDemoGuard": r_by["0.525"]["guard_band_w"],
                "PsevenFallZfFARHi": r_by["0.45"]["far"]["ci95"][1], "PsevenFallZfGuard": r_by["0.45"]["guard_band_w"],
                "PsevenSixFARHi": r_by["0.6"]["far"]["ci95"][1], "PsevenSixCSHi": r_by["0.6"]["cov_CS95"][1],
                "PsevenFallZfCSLo": r_by["0.45"]["cov_CS95"][0], "PsevenFallZfCSHi": r_by["0.45"]["cov_CS95"][1]}
    for k, v in a2_print.items():
        check("src/theory_numbers.tex ThN%s = p7 json (4 dp) = theory_numbers.json" % k,
              src_thn.get("ThN" + k) == MM.f4(v) == tn[k], [src_thn.get("ThN" + k), MM.f4(v), tn[k]])

    # ---- 2. A2' rows
    names = sorted(a1)
    check("A1_FALL segments = site-1 segments", set(names) == set(dmap), len(names))
    # Two hour sources exist and P7 already mixes them: the E12/A1 pass (A1_FALL hours, the
    # hours of every P7 rate) and the decoded-frame hours of the site-1 loader (Table I).
    # They differ by < 1e-5 h per segment; recorded, not hidden.
    hdiff = max(abs(a1[s]["hours"] - hmap[s]) for s in names)
    check("A1_FALL hours = site-1 decoded-frame hours per segment within 1e-5 h (max |diff| recorded)",
          hdiff < 1e-5, {"max_abs_diff_h": hdiff,
                         "total_A1_FALL_h": float(sum(a1[s]["hours"] for s in names)),
                         "total_site1_h": float(sum(hmap.values()))})
    check("A1_FALL '0.45' = Table I FallChecker per segment",
          all(a1[r["seg"]]["alerts"]["0.45"] == r["fall_replay"] for r in srows))
    Hp = np.array([a1[s]["hours"] for s in names])
    dayp = np.array([dmap[s] for s in names])
    rows, detail = [], {}
    for th, r in sorted(p3["by_theta"].items(), key=lambda kv: float(kv[0])):
        key = "%g" % float(th)
        pt = e12["axis_a1"]["points"].get(key)
        if pt is None:
            rows.append(p7_row(th, None, r["CS95"]))
            continue
        K = np.array([a1[s]["alerts"][key] for s in names], float)
        e = A.daycr_log(K, Hp, dayp, 0.95)
        check("theta %s: alerts = E12 axis A1" % key, int(K.sum()) == pt["alerts"], [int(K.sum()), pt["alerts"]])
        check("theta %s: hours = E12 axis A1 (1e-9)" % key, abs(Hp.sum() - pt["hours"]) < 1e-9, [float(Hp.sum()), pt["hours"]])
        check("theta %s: A2' rate = A2 rate (1e-12)" % key, abs(e["rate"] - pt["rate_per_h"]) < 1e-12, [e["rate"], pt["rate_per_h"]])
        check("theta %s: day_cr reproduced bitwise at 95 %%" % key, e["day_cr_95_reproduced_bitwise"])
        iv, source = e["interval"], "A2' dayCR-t-log on A1_FALL_BY_SEGMENT.json '%s' (a2p_rebuild.daycr_log)" % key
        if key == "0.45":
            t1 = a2p["table1"]["FallChecker"]
            # same counts and days, hours from the A1 pass instead of decoded frames: equal
            # to 1e-6 relative and identical at the printed 4 dp
            rel = max(abs(iv[i] - t1["interval"][i]) / t1["interval"][i] for i in (0, 1))
            check("theta 0.45: recomputed A2' interval = a2p_rebuild Table I FallChecker (rel 1e-6; 4 dp identical)",
                  rel < 1e-6 and [MM.f4(x) for x in iv] == [MM.f4(x) for x in t1["interval"]],
                  {"recomputed_A1_hours": iv, "table1": t1["interval"], "max_rel_diff": rel})
            check("theta 0.45: U (4 dp) = \\ThNAtwoPFallReplayHi, L = \\ThNAtwoPFallReplayLo",
                  MM.f4(t1["interval"][1]) == a2p_tex["ThNAtwoPFallReplayHi"]
                  and MM.f4(t1["interval"][0]) == a2p_tex["ThNAtwoPFallReplayLo"],
                  [MM.f4(t1["interval"][1]), a2p_tex["ThNAtwoPFallReplayHi"]])
            iv = list(t1["interval"])
            source = "Table I A2' interval (a2p_rebuild.json table1.FallChecker; KI-alpha1: one interval per quantity)"
        if key == "0.525":
            pp = a2p["p6"]["ci95"]
            check("theta 0.525: A2' interval = a2p_rebuild P6 corpus CI (1e-12)", close(iv, pp["interval"], 1e-12),
                  [iv, pp["interval"]])
            check("theta 0.525: U (3 dp) = \\ThNAtwoPPsixCIHi, L = \\ThNAtwoPPsixCILo",
                  MM.f3(iv[1]) == a2p_tex["ThNAtwoPPsixCIHi"] and MM.f3(iv[0]) == a2p_tex["ThNAtwoPPsixCILo"],
                  [MM.f3(iv[1]), a2p_tex["ThNAtwoPPsixCIHi"]])
        far = {"rate": e["rate"], "ci95": [float(iv[0]), float(iv[1])], "alerts": int(K.sum()),
               "hours": float(Hp.sum()), "source": source}
        rows.append(p7_row(th, far, r["CS95"]))
        detail[key] = {"estimator": e, "A2": {"ci95": r_by[key]["far"]["ci95"], "source": r_by[key]["far"]["source"],
                                              "guard_band_w": r_by[key]["guard_band_w"]}}
    examples = {k: decide(rows, B, cs) for k, B, cs in EXAMPLES}
    changed = [{"example": k, "theta": a["theta"], "A2": a, "A2prime": b}
               for k in examples for a, b in zip(ex_a2[k], examples[k]) if a != b]

    # ---- 3. coverage (read, never simulated here)
    cov = {}
    for key in ("0.45", "0.525", "0.6"):
        ch = SIM_CHANNEL.get(key)
        if ch is None or ch not in sim["channels"]:
            cov[key] = {"status": "NOT SIMULATED: a2p_coverage_sim.json has no channel for theta = %s; "
                                  "no coverage is reported for this interval" % key}
            continue
        cov[key] = {"channel": ch,
                    "two_sided_95": A.cov_a2p(sim, ch, "two_sided_95", 0.95),
                    "upper_975": A.cov_a2p(sim, ch, "upper_975", 0.975)}
    for key, name in (("0.45", "FallReplay"), ("0.525", "PsixCI")):
        mine = cov[key]["two_sided_95"]
        theirs = a2p["coverage"][name]
        check("coverage theta %s two-sided = a2p_rebuild coverage %s" % (key, name),
              mine["range_S0_S3"] == theirs["range_S0_S3"] and mine["stress_S4"] == theirs["stress_S4"],
              [mine["range_S0_S3"], theirs["range_S0_S3"]])
        check("coverage theta %s two-sided range = \\ThNAtwoPCov%sRange" % (key, name),
              MM.rng2(*mine["range_S0_S3"]) == a2p_tex["ThNAtwoPCov%sRange" % name])

    # ---- 4. macros
    rb = {"%g" % r["theta"]: r for r in rows}
    M = []

    def m(name, val, note):
        if not re.fullmatch(r"[A-Za-z]+", name):
            raise SystemExit("macro name must be letters only: %r" % name)
        M.append((name, val, note))
    for tag, key in (("Demo", "0.525"), ("FallZf", "0.45"), ("Six", "0.6")):
        r = rb[key]
        m(tag + "FARHi", MM.f4(r["far"]["ci95"][1]), "theta %s: min budget accepted = A2' upper limit U; replaces "
          % key + BS + "ThNPseven" + tag + "FARHi (A2 %s)" % MM.f4(r_by[key]["far"]["ci95"][1]))
        m(tag + "FARLo", MM.f4(r["far"]["ci95"][0]), "theta %s: A2' lower limit" % key)
        m(tag + "Rate", MM.f4(r["far"]["rate"]), "theta %s: rate sum K / sum h (same under A2)" % key)
        m(tag + "Guard", MM.f4(r["guard_band_w"]), "theta %s: guard band w = U - rate; A2 %s" % (key, MM.f4(r_by[key]["guard_band_w"])))
    m("FallZfCSLo", MM.f4(rb["0.45"]["cov_CS95"][0]), "theta 0.45 coverage CS95 (p3), unchanged by A2'")
    m("FallZfCSHi", MM.f4(rb["0.45"]["cov_CS95"][1]), "theta 0.45 coverage CS95 (p3), unchanged by A2'")
    m("SixCSHi", MM.f4(rb["0.6"]["cov_CS95"][1]), "theta 0.6 coverage CS95 upper (p3), unchanged by A2'")
    for tag, key in (("Demo", "0.525"), ("FallZf", "0.45")):
        c2s, cup = cov[key]["two_sided_95"], cov[key]["upper_975"]
        m("Cov" + tag + "Range", MM.rng2(*c2s["range_S0_S3"]), "theta %s, two-sided 95 %%, S0-S3 (%s)" % (key, c2s["source"]))
        m("Cov" + tag + "Stress", MM.f3(c2s["stress_S4"]), "theta %s, two-sided 95 %%, S4" % key)
        m("Cov" + tag + "UpperLo", MM.f3(cup["range_S0_S3"][0]), "theta %s, U alone (one-sided, nominal 97.5 %%), min S0-S3" % key)
        m("Cov" + tag + "UpperHi", MM.f3(cup["range_S0_S3"][1]), "theta %s, U alone, max S0-S3" % key)
        m("Cov" + tag + "UpperRange", MM.rng2(*cup["range_S0_S3"]), "theta %s, U alone, S0-S3, 2 dp" % key)
        m("Cov" + tag + "UpperStress", MM.f3(cup["stress_S4"]), "theta %s, U alone, S4" % key)

    out = {"check": "P7 decision map under A2'", "generated": stamp, "python": sys.version.split()[0],
           "numpy": np.__version__,
           "rule": p7["rule"],
           "estimator": a2p["estimator"],
           "what_changes": ("every FAR interval: A2 i.i.d. segment block bootstrap -> A2' day-cluster ratio interval; "
                            "rate, rule, coverage sets and examples unchanged"),
           "data": {"per_segment": "A1_FALL_BY_SEGMENT.json (read-only)", "segments": len(names), "hours": float(Hp.sum()),
                    "days": lay["days"], "day_rule": a2p["data"]["day_rule"],
                    "inputs_sha256": {os.path.relpath(p, TIM).replace(os.sep, "/"): sha256(p) for p in (
                        C.A1_FALL, C.E12, C.COUNTS, os.path.join(TC, "p7_decision_map.json"),
                        os.path.join(TC, "p3_identified_set.json"), os.path.join(TC, "theory_numbers.json"),
                        A.OUT, A.A2P_SIM, os.path.join(R3, "theory", "a2p_numbers.tex"))}},
           "rows": rows, "rows_A2": p7["rows"], "examples": examples, "examples_A2": p7["examples"],
           "examples_changed": changed, "estimator_detail": detail, "coverage": cov,
           "coverage_note": ("theta 0.45 and 0.525: a2p_coverage_sim.json (seed %s), ZC family, site-1 layout, "
                             "estimand theta_A; 'upper_975' is the one-sided coverage of U alone, which is what the "
                             "budget decision uses. theta 0.6: not simulated." % sim["seed"]),
           "macros": {"ThNAtwoPPseven" + n: v for n, v, _ in M},
           "checks": CHECKS}
    out["verdict"] = "OK" if all(c["ok"] for c in CHECKS) else "CHECK FAILED"
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    if out["verdict"] != "OK":
        print("P7 A2': %d checks, %d FAILED -- no macros written" % (len(CHECKS), sum(not c["ok"] for c in CHECKS)))
        return 1
    L = ["% p7a2p_numbers.tex -- generated by 07_Resubmit3/analysis/p7_a2p.py from p7_a2p.json, " + stamp,
         "% Do not edit. P7 (guarded acceptance) with every FAR upper limit U from the A2' day-cluster interval.",
         "% Coverage: a2p_coverage_sim.json (theta 0.45, 0.525); theta 0.6 not simulated."]
    for n, v, note in sorted(M):
        L.append(BS + "newcommand{" + BS + "ThNAtwoPPseven" + n + "}{" + v + "}" + ("  % " + note if note else ""))
    with io.open(TEX, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(L) + "\n")

    print("P7 under A2' (%s): %d checks" % (out["verdict"], len(CHECKS)))
    for r in rows:
        if r["far"] is None:
            print("  theta %.3f FAR: %s | CS95 [%.4f, %.4f]" % (r["theta"], r["far_status"], *r["cov_CS95"]))
            continue
        a = r_by["%g" % r["theta"]]
        print("  theta %.3f rate %.4f  A2 [%.4f, %.4f] w %.4f  ->  A2' [%.4f, %.4f] w %.4f | CS95 [%.4f, %.4f]" % (
            r["theta"], r["far"]["rate"], *a["far"]["ci95"], a["guard_band_w"], *r["far"]["ci95"], r["guard_band_w"],
            *r["cov_CS95"]))
    for k in cov:
        c = cov[k]
        print("  coverage theta %s: %s" % (k, c.get("status") or "two-sided %s | U alone %s" % (
            c["two_sided_95"]["phrase"], c["upper_975"]["phrase"])))
    for ch in changed:
        print("  decision changed: %s theta %.3f FAR %s -> %s" % (ch["example"], ch["theta"], ch["A2"]["far"], ch["A2prime"]["far"]))
    print("wrote", OUT, "and", TEX, "(%d macros)" % len(M))
    return 0


if __name__ == "__main__":
    sys.exit(main())
