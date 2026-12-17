#!/usr/bin/env python3
r"""R2 fix round, 17-12-2026, after unblinding.

(a) Builds the site-2 per-segment table (alerts in kept exposure / kept hours) with the functions of the frozen
    c7_site2_rates.py and runs the frozen c2_dependence.py on it (registered check, ADDENDUM1 iii). The table and the
    full JSON hold clock times, so they stay in <datasets root>; only a summary without dates comes back here.
(b) Days without an alert per channel (FINAL section 6) and /health samples around the in-window stall (FINAL 4b).
(c) Day table for the release: counts per numbered day 1-15, no dates and no segment times.
"""
import csv, io, json, os, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); AN = os.path.join(os.path.dirname(HERE), "analysis")
sys.dont_write_bytecode = True; sys.path.insert(0, AN)
import c7_site2_rates as C7
PRIV = "<private site-2 data>/site2_compute/r2fix"; os.makedirs(PRIV, exist_ok=True)
c7 = json.load(io.open(os.path.join(HERE, "c7_site2.json"), encoding="utf-8")); I = c7["inputs"]
c5 = json.load(io.open(I["c5"], encoding="utf-8")); live = C7.read_live(I["dump"], None); replay = C7.read_replay(I["replay"])
inj = [b["excl"] for b in C7.C5.injection_blocks(I["logdir"])]; rel = C7.C6.reload_intervals(I["logdir"])
rows = C7.variant_rows(C7.segment_table(c5, rel)); H = C7.hours_of(rows, inj); day, days = C7.day_index(rows)
spans = C7.kept_intervals(rows, inj); per = C7.live_by_channel(live, rows, inj)
CK = [("IntrusionChecker", "intrusion"), ("HelmetChecker", "helmet"), ("FallChecker", "fall")]
K = {n + "_live": C7.counts_per_seg(per[ck], rows) for ck, n in CK}
M = c7["matrix"]["main"]
for ck, n in CK:
    assert K[n + "_live"].sum() == M["K2"][ck]["alerts"], n
assert abs(H.sum() - c5["exposure_h"]) < 1e-6
path = os.path.join(PRIV, "c2_site2_segments_in.csv")
with io.open(path, "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, lineterminator="\n"); w.writerow(["seg", "start", "hours"] + list(K))
    for i, r in enumerate(rows):
        w.writerow([r["seg"], "", "%.6f" % H[i]] + [int(K[k][i]) for k in K])
out = os.path.join(PRIV, "c2_dependence_site2_full.json")
subprocess.run([sys.executable, "-B", os.path.join(AN, "c2_dependence.py"), "--segments-csv", path, "--out", out,
                "--seg-out", os.path.join(PRIV, "c2_site2_segments.csv")], check=True)
d = json.load(io.open(out, encoding="utf-8")); s = {"check": "c2_dependence.py (frozen) on site 2", "seed": d["seed"], "segments": d["segments"],
     "hours": d["hours"], "days": len(d["days"]), "segments_per_day_max": max(d["segments_per_day"]), "channels": {}}
for k, v in d["channels"].items():
    kd = np.bincount(day, weights=K[k]) / np.bincount(day, weights=H); x = kd - kd.mean()
    iv = v["intervals95"]
    s["channels"][k] = {"lag1": v["acf_summary"]["lag1"], "clock_24h": v["acf_summary"]["lag48_clock_24h"], "pairs_24h": v["acf_summary"]["pairs_at_24h"],
                        "pw_block_stationary": iv["pw_block"]["stationary_mean"], "pw_block_circular": iv["pw_block"]["circular"],
                        "ljung_box24_p": v["ljung_box_sequence"]["24"]["p_perm"], "day_rate_lag1": float(x[:-1] @ x[1:] / (x @ x)),
                        "day_cr_log": iv["f_day_cr_t_log"]}
s["days_without_alert"] = {n: {"days": int((np.bincount(day, weights=K[n + "_live"]) == 0).sum()),
                               "day_numbers": [int(i) + 1 for i in np.where(np.bincount(day, weights=K[n + "_live"]) == 0)[0]]} for _, n in CK}
s["last_day_hours"] = float(np.bincount(day, weights=H)[-1])
mm = list(csv.DictReader(io.open(I["logdir"][0] + "/metrics_minute.csv", encoding="utf-8")))
w = [r for r in mm if "<time>" <= r["ts"][:16] <= "<time>"]
s["stall_health"] = {"samples": len(w), "all_connected": all(r["connected"] == "1" and r["health_ok"] == "1" for r in w), "sampling_s": 60}
json.dump(s, io.open(os.path.join(HERE, "c2_dependence_site2.json"), "w", encoding="utf-8"), indent=1)
# (c) day table: live/replay alerts and within-segment episodes (g = 300 s), same rules as c7.k4; rates and ratios rebuilt from it
import bisect
st = [r["t0"] for r in rows]; col = {}
for ck, n in CK:
    L = {r["seg"]: [] for r in rows}
    for t in per[ck]:
        r = rows[bisect.bisect_right(st, t) - 1]; L[r["seg"]].append(t - r["t0"])
    Q = {r["seg"]: [t for c, t, _ in replay[r["seg"]] if c == ck and not C7.inside(r["t0"] + t, inj) and t < r["t1"] - r["t0"]] for r in rows}
    for tag, X in (("live", L), ("replay", Q)):
        col["%s_%s_alerts" % (n, tag)] = np.bincount(day, weights=[len(X[r["seg"]]) for r in rows]).astype(int)
        col["%s_%s_episodes" % (n, tag)] = np.bincount(day, weights=[len(C7.C6.episodes(X[r["seg"]], 300)) for r in rows]).astype(int)
hd = np.bincount(day, weights=H); sd = np.bincount(day); G = np.arange(len(days))
with io.open(os.path.join(HERE, "release_day_table.csv"), "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, lineterminator="\n"); w.writerow(["day", "segments", "hours"] + list(col))
    for i in G: w.writerow([i + 1, sd[i], "%.4f" % hd[i]] + [col[k][i] for k in col])
for ck, n in CK:   # rebuild from the day table alone
    a = C7.A.daycr_log(col[n + "_live_alerts"].astype(float), np.round(hd, 4), G, 0.95)["interval"]
    assert np.allclose(a, M["K2"][ck]["A2p_95"], rtol=1e-4), (n, a)
    for tag in ("alert", "episode_g300"):
        u = "alerts" if tag == "alert" else "episodes"; z = M["K4"][ck][tag]
        assert (col[n + "_live_" + u].sum(), col[n + "_replay_" + u].sum()) == (z["live"], z["replay"]), (n, tag)
        c = C7.ratio_cell(col[n + "_live_" + u].astype(float), col[n + "_replay_" + u].astype(float), G, False); assert np.allclose(c["A2p_95"], z["A2p_95"]), (n, tag)
print("release_day_table.csv: rates and ratios with A2' intervals rebuilt from 15 day rows")
