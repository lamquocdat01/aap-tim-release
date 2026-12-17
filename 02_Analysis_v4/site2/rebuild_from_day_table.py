#!/usr/bin/env python3
"""Rebuild the site-2 alert rates and live/replay ratios of the article from release_day_table.csv alone.

The table holds one row per numbered day (1-15): no dates, no times, no per-segment rows. The intervals are the
day-cluster intervals A2' of ../analysis/a2p_rebuild.py. Every value is compared with ../theory/site2_numbers.tex;
the script stops at the first difference.
Not rebuildable from this table (aggregated results only): episode RATES over the whole stream (here episodes are
formed within a segment), the split by processing level, segment bootstrap (A2) and the autocorrelation check.
"""
import csv, io, os, re, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, os.pardir, "analysis"))
import a2p_rebuild as A  # noqa: E402
rows = list(csv.DictReader(io.open(os.path.join(H, "release_day_table.csv"), encoding="utf-8")))
TX = dict(re.findall(r"\\newcommand\{\\StwoN(\w+)\}\{(.*)\}", io.open(os.path.join(H, os.pardir, "theory", "site2_numbers.tex"), encoding="utf-8").read()))
h = np.array([float(r["hours"]) for r in rows]); day = np.arange(len(rows)); n = 0
col = lambda c: np.array([float(r[c]) for r in rows])
rd = lambda x: "%.2f" % x if x >= 1 else "%.3f" % x


def check(name, got):
    global n
    want = TX[name].replace("{,}", "")
    assert got == want, (name, got, want); n += 1


check("Hours", "%.2f" % h.sum()); check("Days", str(len(rows))); check("Segments", "%d" % col("segments").sum())
for ch, c in (("Intrusion", "intrusion"), ("Helmet", "helmet"), ("Fall", "fall")):
    L = col(c + "_live_alerts"); z = A.daycr_log(L, h, day, 0.95); iv = z["interval"]
    check(ch + "Alerts", "%d" % L.sum()); check(ch + "Rate", rd(z["rate"])); check(ch + "RateLo", rd(iv[0])); check(ch + "RateHi", rd(iv[1]))
    print("%-9s %6d alerts  %s /h [%s, %s]" % (ch, L.sum(), rd(z["rate"]), rd(iv[0]), rd(iv[1])))
    for tag, u in (("Ratio", "alerts"), ("EpRatio", "episodes")):
        z = A.daycr_log(col(c + "_live_" + u), col(c + "_replay_" + u), day, 0.95); iv = z["interval"]
        for s, v in (("", z["rate"]), ("Lo", iv[0]), ("Hi", iv[1])):
            check(ch + tag + s, "%.2f" % v)
        print("          live/replay, %-8s %.2f [%.2f, %.2f]" % (u, z["rate"], iv[0], iv[1]))
print("%d values equal to site2_numbers.tex" % n)
