#!/usr/bin/env python3
r"""C6: site-2 paired zero-count test on U+ and U'+ (PREREG_SITE2_ADDENDUM2 (ii)),
the tau grid, the reload-after-restart rule (ADDENDUM3 section 5) and the K5 rows
of the ADDENDUM3 sensitivity matrix. Written 2026-12-04, before CORPUS_CLOSED and
before any site-2 replay output was read (the site-2 replay output is sealed).

Inputs
  --replay DIR   replay output of aap_offline_runner_m2.py, one segment per
                 <seg>.csv (alerts) + <seg>_tracks.csv (first/last sighting of
                 every track id) + <seg>.json (run meta, key "first_seen"),
                 either directly in DIR or in DIR/<seg>/ (sealed layout).
  --c5 JSON      output of c5_site2_pipeline.py on the closed corpus: segment
                 validity (FINAL 4.1), exposure, ratio_proc_per_frame. Without
                 it (--all-valid) every replayed segment counts as valid with
                 the exposure the run meta reports (site-1 dry runs).
  --logdir D..   site-2 log directories (inject.log, watchdog.log,
                 metrics_minute.csv): injection exclusion intervals (c5 rule,
                 imported, not copied) and the section-5 reload intervals.
  --live JSON    optional {"<checker>": live alert count in the valid exposure},
                 from c5's alert_rates_cam1 after the mapping in the paper.

Units and definitions (ADDENDUM1 (ii)-(iii), ADDENDUM2 (i)-(ii)):
  * U+ at level day / segment / episode(g): units with >= 1 replay alert of the
    channel inside valid exposure (alerts inside injection exclusions dropped).
  * A track is NEW when first_t_video > tau (seconds from the segment start;
    replay restarts the tracker in every segment). At the episode level it must
    also first appear after the last alert of the previous episode of the same
    channel in the same segment. U'+ = units with >= 1 alert of a NEW track.
  * An alert whose track_id is not in the tracks file (channels the harness
    does not track: smoke_fire pseudo ids) cannot be classified: it is kept in
    U+ and left out of U'+; the count is printed. A channel with no tracks file
    at all gets U'+ = "not computed (limit)", as ADDENDUM2 (ii) requires.
  * k* = 1 / (1 - alpha^(1/n)), alpha = 0.025 one-sided (c1_paired_zero.py).
  * Section 5 (if adopted): a segment that touches [watchdog RESTART line,
    end of the first metrics_minute row after it with d_frame_count > 0] is
    excluded, on top of FINAL 4.1. The row's ts is the end of its window, so
    the interval is closed conservatively late.
  * Low-processing flag (ADDENDUM3 section 6): a segment whose
    ratio_proc_per_frame < LOW_RATIO is "low"; the matrix has a column with the
    low segments left out. LOW_RATIO = 0.60 was fixed from the ops metric alone
    (bimodal: 0.48-0.54 vs 0.66-0.82 up to 04-12 20:30), before any result.

Main specification: tau = 30 s, g = 300 s, level = day, injection minutes out,
FINAL 4.1 exclusions plus section 5 (approved 2026-12-04), low segments kept.
Each matrix column changes one factor: tau grid, g grid, injection minutes kept,
section 5 toggled (= FINAL 4.1 only), low-ratio segments dropped.
Injection intervals come from c5.injection_blocks() (same rule as the
denominator): since 2026-12-06 every block with a BLOCK START line, up to its
BLOCK END line or, for a killed block, the c5 upper bound of the kill time.

Usage
  python c6_site2_analysis.py --replay DIR [--c5 c5.json | --all-valid]
         [--logdir D ...] [--live live.json] [--no-section5] --out c6.json
  python c6_site2_analysis.py --selftest DIR   (writes synthetic site-2-shaped
         data to DIR and checks the hand-computed answers)
"""
import argparse, collections, csv, datetime as dt, glob, io, json, math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import c5_site2_pipeline as C5          # noqa: E402  injection_blocks, restart_times (one source)

TZ = dt.timezone(dt.timedelta(hours=7))
ALPHA = 0.025
TAU_GRID = [0, 10, 30, 60]
TAU_MAIN = 30
G_GRID = [30, 60, 120, 300, 600]
G_MAIN = 300
LOW_RATIO = 0.60
SLOT_S = 1800        # a segment occupies the 30-min slot [t0, t0 + 1800 s]
CHANNELS = ["IntrusionChecker", "HelmetChecker", "FallChecker", "SmokeFireChecker", "RunningChecker"]
SEG_RE = re.compile(r"(?:H2|HOM|FAC)_(\d{8})_(\d{4})")


def k_crit(n, a=ALPHA):
    return None if n == 0 else 1.0 / (1.0 - a ** (1.0 / n))


def seg_start(name):
    m = SEG_RE.search(name)
    d, hm = m.group(1), m.group(2)
    return dt.datetime(int(d[:4]), int(d[4:6]), int(d[6:]), int(hm[:2]), int(hm[2:]), tzinfo=TZ).timestamp(), d


# ---------------------------------------------------------------- inputs
def find_segments(rdir):
    out = {}
    for p in glob.glob(os.path.join(rdir, "*.csv")) + glob.glob(os.path.join(rdir, "*", "*.csv")):
        b = os.path.basename(p)[:-4]
        if b.endswith("_tracks") or b.endswith("_candidates") or not SEG_RE.fullmatch(b):
            continue
        d = os.path.dirname(p)
        out[b] = {"alerts": p,
                  "tracks": os.path.join(d, b + "_tracks.csv"),
                  "meta": os.path.join(d, b + ".json")}
    return out


def read_alerts(p):
    with io.open(p, encoding="utf-8", newline="") as fh:
        return [(r["checker"], float(r["t_alert"]), r["track_id"]) for r in csv.DictReader(fh)]


def read_tracks(p):
    if not os.path.exists(p):
        return None
    with io.open(p, encoding="utf-8", newline="") as fh:
        return {r["track_id"]: float(r["first_t_video"]) for r in csv.DictReader(fh)}


def reload_intervals(logdirs):
    """Section 5: [RESTART line, ts of first metrics_minute row after it with d_frame_count > 0]."""
    rst = C5.restart_times(logdirs)
    rows = []
    for d in logdirs:
        for f in glob.glob(os.path.join(d, "metrics_minute.csv")) + glob.glob(os.path.join(d, "*", "metrics_minute.csv")):
            with io.open(f, encoding="utf-8", newline="") as fh:
                for r in csv.DictReader(fh):
                    try:
                        rows.append((dt.datetime.fromisoformat(r["ts"]).timestamp(), float(r["d_frame_count"] or 0)))
                    except (ValueError, KeyError):
                        pass
    rows.sort()
    out = []
    for t in rst:
        end = next((x for x, dfc in rows if x > t and dfc > 0), None)
        out.append((t, end if end is not None else float("inf")))
    return out


# ---------------------------------------------------------------- units
def episodes(ts, g):
    """[(start, end, [indices])] runs of sorted alert times with gaps <= g."""
    out = []
    for i, t in sorted(enumerate(ts), key=lambda x: x[1]):
        if out and t - out[-1][1] <= g:
            out[-1][1] = t
            out[-1][2].append(i)
        else:
            out.append([t, t, [i]])
    return out


def units_for(seg_alerts, day_of, tau, g):
    """seg_alerts: {seg: [(t, first_t or None)]} of one channel.
    Returns n on U+ and U'+ at day / segment / episode(g), plus unclassified count."""
    pos = {"day": set(), "segment": set(), "episode": 0}
    new = {"day": set(), "segment": set(), "episode": 0}
    uncl = 0
    for s, al in seg_alerts.items():
        if not al:
            continue
        pos["segment"].add(s); pos["day"].add(day_of[s])
        if any(f is not None and f > tau for _, f in al):
            new["segment"].add(s); new["day"].add(day_of[s])
        uncl += sum(1 for _, f in al if f is None)
        prev_end = -1e18
        for st, en, idx in episodes([t for t, _ in al], g):
            pos["episode"] += 1
            if any(al[i][1] is not None and al[i][1] > tau and al[i][1] > prev_end for i in idx):
                new["episode"] += 1
            prev_end = en
    f = lambda d: {k: (len(v) if isinstance(v, set) else v) for k, v in d.items()}
    return f(pos), f(new), uncl


# ---------------------------------------------------------------- main analysis
def analyse(segs, valid, day_of, t0_of, inj, low, rel, live, tracked, sec5=True):
    """Returns the C1 table on U+/U'+ and the K5 sensitivity cells."""
    def build(use_inj=True, use_rel=False, drop_low=False, channel=None):
        per = {}
        for s, d in segs.items():
            if not valid.get(s) or (drop_low and low.get(s)):
                continue
            if use_rel and rel and any(t0_of[s] <= b and a <= t0_of[s] + SLOT_S for a, b in rel):
                continue
            per[s] = [(t, tr) for ck, t, tr in d["alerts"] if ck == channel
                      and not (use_inj and any(a <= t0_of[s] + t < b for a, b in inj))]
        return per

    def first(s, tr):
        tk = segs[s]["tracks"]
        return None if tk is None else tk.get(tr)

    res = {}
    for ck in CHANNELS:
        def cell(tau=TAU_MAIN, g=G_MAIN, **kw):
            per = build(channel=ck, **kw)
            sa = {s: [(t, first(s, tr)) for t, tr in al] for s, al in per.items()}
            p, n, u = units_for(sa, day_of, tau, g)
            return {"n": p, "k_star": {lv: k_crit(v) for lv, v in p.items()},
                    "n_new": n if tracked[ck] else None,
                    "k_star_new": ({lv: k_crit(v) for lv, v in n.items()} if tracked[ck] else None),
                    "unclassified_alerts": u}
        r = {"tracked": tracked[ck], "live_alerts": (live or {}).get(ck),
             "main": cell(use_rel=sec5),
             "tau_grid": {str(t): cell(tau=t, use_rel=sec5) for t in TAU_GRID},
             "g_grid": {str(g): cell(g=g, use_rel=sec5) for g in G_GRID},
             "injection_minutes_kept": cell(use_inj=False, use_rel=sec5),
             "section5_toggled": (cell(use_rel=not sec5) if rel is not None else "not applicable (no logs)"),
             "low_ratio_segments_dropped": cell(use_rel=sec5, drop_low=True)}
        lz = r["live_alerts"]
        r["decision_alpha_0025"] = (None if lz is None else
                                    ("reject Z2&B_k for k <= k*" if lz == 0 else "no zero: test not applicable"))
        if not tracked[ck]:
            r["u_prime_note"] = "U'+ not computed: harness logs no track first-seen time for this channel (ADDENDUM2 (ii) limit)"
        res[ck] = r
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--replay")
    ap.add_argument("--c5")
    ap.add_argument("--all-valid", action="store_true")
    ap.add_argument("--logdir", nargs="*", default=[])
    ap.add_argument("--live")
    ap.add_argument("--no-section5", action="store_true",
                    help="main spec without the reload rule (approved 2026-12-04, so it is in by default)")
    ap.add_argument("--out")
    ap.add_argument("--selftest")
    a = ap.parse_args()
    if a.selftest:
        return selftest(a.selftest)

    found = find_segments(a.replay)
    segs, valid, day_of, t0_of, low, meta_info = {}, {}, {}, {}, {}, {}
    c5 = json.load(io.open(a.c5, encoding="utf-8")) if a.c5 else None
    c5seg = {s["file"].replace(".mp4", ""): s for s in c5["segments"]} if c5 else {}
    for b, p in sorted(found.items()):
        t0, d = seg_start(b)
        tk = read_tracks(p["tracks"])
        segs[b] = {"alerts": read_alerts(p["alerts"]), "tracks": tk}
        day_of[b], t0_of[b] = d, t0
        if c5:
            s = c5seg.get(b)
            valid[b] = bool(s and s["valid"])
            r = s.get("ratio_proc_per_frame") if s else None
            low[b] = r not in (None, "") and float(r) < LOW_RATIO
        else:
            valid[b] = a.all_valid
            low[b] = False
        if os.path.exists(p["meta"]):
            m = json.load(io.open(p["meta"], encoding="utf-8"))
            meta_info[b] = {"video_seconds": m.get("video_seconds"), "first_seen": m.get("first_seen")}
    # a channel counts as tracked when every valid segment has a tracks file
    tracked = {ck: all(segs[s]["tracks"] is not None for s in segs if valid[s]) and ck != "SmokeFireChecker"
               for ck in CHANNELS}
    inj = [b["excl"] for b in C5.injection_blocks(a.logdir)] if a.logdir else []
    rel = reload_intervals(a.logdir) if a.logdir else None
    live = json.load(io.open(a.live, encoding="utf-8")) if a.live else None
    res = analyse(segs, valid, day_of, t0_of, inj, low, rel, live, tracked, sec5=not a.no_section5)
    out = {"check": "C6 site-2 C1 on U+ / U'+ (ADDENDUM2 ii), tau grid, ADDENDUM3 sec.5 and K5 matrix rows",
           "alpha": ALPHA, "tau_main_s": TAU_MAIN, "tau_grid_s": TAU_GRID, "g_main_s": G_MAIN, "g_grid_s": G_GRID,
           "low_ratio_threshold": LOW_RATIO, "section5_in_main": not a.no_section5,
           "segments_replayed": len(segs), "segments_valid": sum(valid.values()),
           "days": sorted(set(day_of[s] for s in segs if valid[s])),
           "segments_low_ratio": sorted(s for s in segs if low.get(s)),
           "injection_intervals": len(inj),
           "reload_intervals": [[dt.datetime.fromtimestamp(x, TZ).isoformat(),
                                 (dt.datetime.fromtimestamp(y, TZ).isoformat() if y != float("inf") else "open")]
                                for x, y in (rel or [])],
           "tracks_meta": meta_info, "channels": res}
    io.open(a.out, "w", encoding="utf-8", newline="\n").write(json.dumps(out, indent=1, default=str))
    for ck, r in res.items():
        m = r["main"]
        print("%-17s n %s k* %s | n' %s | uncl %d" % (ck, m["n"], {k: (round(v, 2) if v else v) for k, v in m["k_star"].items()},
                                                      m["n_new"], m["unclassified_alerts"]))
    return 0


# ---------------------------------------------------------------- self test (synthetic, site-2 shaped)
def selftest(d):
    """Three days x 2 segments, a restart, an injection block, a low-ratio segment.
    Every expected number below is worked out by hand from the rows written here."""
    os.makedirs(d, exist_ok=True)
    rep = os.path.join(d, "replay"); logs = os.path.join(d, "logs")
    os.makedirs(rep, exist_ok=True); os.makedirs(logs, exist_ok=True)
    A = {  # seg: [(checker, t_alert, track_id)], tracks: {id: first_t}
        "H2_20261129_1200": ([("IntrusionChecker", 40.0, "std_1"), ("IntrusionChecker", 45.0, "std_1")], {"std_1": 35.0}),
        "H2_20261129_1230": ([("IntrusionChecker", 20.0, "std_0")], {"std_0": 0.0}),          # carried-over track, low ratio
        "H2_20261130_1400": ([("IntrusionChecker", 400.0, "std_2"),                              # inside injection 14:05-14:12
                              ("HelmetChecker", 200.0, "ppe_0"), ("HelmetChecker", 230.0, "ppe_0"),
                              ("HelmetChecker", 800.0, "ppe_3"), ("HelmetChecker", 820.0, "ppe_7")],
                             {"std_2": 390.0, "ppe_0": 5.0, "ppe_3": 50.0, "ppe_7": 790.0}),
        "H2_20261130_1430": ([("SmokeFireChecker", 60.0, "smoke")], {}),
        "H2_20261201_1200": ([("IntrusionChecker", 700.0, "std_4")], {"std_4": 20.0}),         # new only for tau < 20
        "H2_20261201_1230": ([("IntrusionChecker", 100.0, "std_5")], {"std_5": 50.0}),         # restart 12:31
    }
    for s, (al, tk) in A.items():
        with io.open(os.path.join(rep, s + ".csv"), "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh); w.writerow(["run_id", "video_id", "checker", "t_alert", "confidence", "frame_idx", "track_id", "event_type"])
            for ck, t, tr in al:
                w.writerow(["x", s, ck, t, "", 0, tr, "v"])
        with io.open(os.path.join(rep, s + "_tracks.csv"), "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh); w.writerow(["track_id", "first_frame_idx", "first_t_video", "last_frame_idx", "last_t_video", "n_frames_seen"])
            for tr, f in tk.items():
                w.writerow([tr, 0, f, 0, f, 1])
    segs = [{"file": s + ".mp4", "valid": True, "ratio_proc_per_frame": (0.5 if s.endswith("1129_1230") else 0.77)} for s in A]
    json.dump({"segments": segs}, io.open(os.path.join(d, "c5.json"), "w", encoding="utf-8"))
    io.open(os.path.join(logs, "inject.log"), "w", encoding="utf-8").write(
        "[2026-11-30T14:05:01+07:00] BLOCK START\n[2026-11-30T14:09:34+07:00] POS window start\n"
        "[2026-11-30T14:11:17+07:00] POS window end: synthetic\n[2026-11-30T14:11:22+07:00] BLOCK END\n")
    io.open(os.path.join(logs, "watchdog.log"), "w", encoding="utf-8").write(
        "[2026-12-01T12:31:00+07:00] RESTART aicamera_ai_engine (reason)\n")
    with io.open(os.path.join(logs, "metrics_minute.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["ts", "epoch", "health_ok", "connected", "src_fps", "frame_count", "rx_win_Bps", "d_frame_count", "stalled", "note"])
        w.writerow(["2026-12-01T12:32:10+07:00", 0, 0, 0, 0, 0, 0, 0, 0, ""])
        w.writerow(["2026-12-01T12:33:10+07:00", 0, 1, 1, 15, 100, 0, 300, 0, ""])
    out = os.path.join(d, "c6_selftest.json")
    sys.argv = ["c6", "--replay", rep, "--c5", os.path.join(d, "c5.json"), "--logdir", logs, "--out", out]
    main()
    r = json.load(io.open(out, encoding="utf-8"))
    ch = r["channels"]; I = ch["IntrusionChecker"]; H = ch["HelmetChecker"]; S = ch["SmokeFireChecker"]
    exp = [
        # injection block 14:05:01-14:11:22 -> excl [14:04, 14:13); std_2 at 14:06:40 drops out
        ("injection intervals", r["injection_intervals"], 1),
        ("reload interval", r["reload_intervals"], [["2026-12-01T12:31:00+07:00", "2026-12-01T12:33:10+07:00"]]),
        # main (reload rule present -> 1201_1230 out): intrusion segs 1129_1200, 1129_1230, 1201_1200
        ("intr n main", I["main"]["n"], {"day": 2, "segment": 3, "episode": 3}),
        # new at tau 30: std_1 (35) yes, std_0 no, std_4 (20) no -> 1 seg, 1 day
        ("intr n' main", I["main"]["n_new"], {"day": 1, "segment": 1, "episode": 1}),
        ("intr n' tau0", I["tau_grid"]["0"]["n_new"], {"day": 2, "segment": 2, "episode": 2}),
        ("intr n' tau10", I["tau_grid"]["10"]["n_new"], {"day": 2, "segment": 2, "episode": 2}),
        ("intr n' tau60", I["tau_grid"]["60"]["n_new"], {"day": 0, "segment": 0, "episode": 0}),
        ("intr inj kept", I["injection_minutes_kept"]["n"], {"day": 3, "segment": 4, "episode": 4}),
        # section 5 toggled off (FINAL 4.1 only): 1201_1230 (std_5, first 50 s) comes back
        ("intr FINAL-only n", I["section5_toggled"]["n"], {"day": 2, "segment": 4, "episode": 4}),
        ("intr FINAL-only n'", I["section5_toggled"]["n_new"], {"day": 2, "segment": 2, "episode": 2}),
        # low-ratio drop: 1129_1230 (ratio 0.5) out -> 1129_1200, 1201_1200 remain
        ("intr low dropped", I["low_ratio_segments_dropped"]["n"], {"day": 2, "segment": 2, "episode": 2}),
        # helmet (injection excl = [240, 780) s of that segment): ppe_0 (first 5 s) at 200, 230 -> episode 1;
        # 800 (ppe_3, first 50 s) and 820 (ppe_7, first 790 s) -> episode 2. ppe_3 appeared before the last
        # alert of episode 1 (230), so only ppe_7 makes episode 2 new; at segment level ppe_3 alone suffices.
        ("helmet n", H["main"]["n"], {"day": 1, "segment": 1, "episode": 2}),
        ("helmet n'", H["main"]["n_new"], {"day": 1, "segment": 1, "episode": 1}),
        ("helmet n' tau60 (ppe_7 still new)", H["tau_grid"]["60"]["n_new"], {"day": 1, "segment": 1, "episode": 1}),
        # g = 30: 230 - 200 = 30 <= g -> one episode; 800 starts another -> 2. g = 600: 800 - 230 = 570 -> 1
        ("helmet g30 n", H["g_grid"]["30"]["n"]["episode"], 2),
        ("helmet g600 n", H["g_grid"]["600"]["n"]["episode"], 1),
        ("smoke n", S["main"]["n"], {"day": 1, "segment": 1, "episode": 1}),
        ("smoke U' limit", S["main"]["n_new"], None),
        ("smoke unclassified", S["main"]["unclassified_alerts"], 1),
        ("k* n=3 day", round(I["main"]["k_star"]["segment"], 4), round(1 / (1 - 0.025 ** (1 / 3)), 4)),
    ]
    bad = [(nm, got, want) for nm, got, want in exp if got != want]
    for nm, got, want in exp:
        print("%-48s %s" % (nm, "OK" if got == want else "FAIL got %s want %s" % (got, want)))
    print("SELFTEST", "PASS" if not bad else "FAIL (%d)" % len(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
