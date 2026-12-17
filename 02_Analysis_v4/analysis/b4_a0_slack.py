#!/usr/bin/env python3
r"""B4: measured A0 slack -- live vs replay alert counts on identical hours (R3.1).

A0 = "replay of the recorded footage at the deployed configuration kappa
reproduces the deployed instance". This script measures how far it fails for
one channel at one site and decomposes the gap with the data on disk.

READ-ONLY. It reads, and never writes, the measurement tree:
  <meas>/runs/m1/<seg>.json|.csv            replay per segment (config echo + alerts)
  <meas>/analysis/live_alert_index_*.csv    live alerts (snapshot index)
  <meas>/analysis/tier0/manifest_rows_closed.csv   segment list (cross-check)
  <meas>/analysis/tier0/duration_corrections.json  substituted-clock stratum
  <meas>/analysis/ablation/{baseline,gate_on}.cell.json   gate ablation (optional)
  <meas>/ops/health_after_*.txt             processing calls / s vs src_fps (optional)
  <meas>/generated_counts.json              asserted totals (optional)
and writes one JSON (default: ./b4_a0_slack.json next to this script).

Site 2: every path, the segment-name pattern, the live column names, the event
type, the checker name and the time zone are arguments, so the same code runs
on the site-2 corpus once it is CLOSED (live alerts exported to a CSV with a
timestamp and a track column). Nothing here reads site-2 alert counts.

Definitions (registered here, before any site-2 number exists):
  * identical hours: a live alert counts only if its timestamp falls inside a
    recorded segment [start, start + frames_read/fps]; first matching segment
    wins (tier0_analysis.py rule). Replay alerts are segment-relative already.
  * A0 slack (count level): S = N_live / N_replay over the corpus, with a
    95 % segment-bootstrap interval, plus the per-segment distribution of
    n_live/n_replay over segments with n_replay >= MIN_SEG.
  * Episode: alerts of the channel inside one segment merged when consecutive
    alerts are <= g seconds apart (any track). S_g = E_live(g) / E_replay(g).
  * Track identity: N = T * a, T = distinct (segment, track) pairs that
    alerted, a = alerts per alerting track. S = (T_l/T_r) * (a_l/a_r) exactly.

Usage (site 1, defaults):
  python b4_a0_slack.py
Site 2 (after corpus close), e.g.:
  python b4_a0_slack.py --meas <site2 tree> --runs <dir> --live-index <csv>
      --seg-regex "^H2_(\d{8})_(\d{4})$" --site site2 --no-counts-assert
      --out b4_a0_slack_site2.json
"""
import argparse
import bisect
import collections
import csv
import datetime as dt
import glob
import hashlib
import io
import json
import math
import os
import random
import re
import statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MEAS = os.path.normpath(os.path.join(
    HERE, os.pardir, os.pardir, "01_Measurement"))
GAPS_S = (0, 1, 5, 10, 30, 60, 120, 300, 600)
GAPS_HEADLINE = (30, 60, 300)
N_BOOT = 5000
SEED = 20261129
MIN_SEG = 20


# ------------------------------------------------------------------ helpers
def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def q(xs, p):
    """Linear-interpolated quantile, p in [0, 1]."""
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * p
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def ratio(a, b):
    return (a / b) if b else None


def rnd(x, n=4):
    return None if x is None else round(x, n)


def boot_ratio(segs, num, den, rng, n=N_BOOT):
    """Segment (block) bootstrap of sum(num)/sum(den); 95 % percentile CI."""
    out = []
    for _ in range(n):
        smp = [segs[rng.randrange(len(segs))] for _ in segs]
        b = sum(den[s] for s in smp)
        if b:
            out.append(sum(num[s] for s in smp) / b)
    return (q(out, 0.025), q(out, 0.975)) if out else (None, None)


def episodes(ts, g):
    n, last = 0, None
    for t in sorted(ts):
        if last is None or t - last > g:
            n += 1
        last = t
    return n


def spearman(x, y):
    def rank(v):
        o = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
                j += 1
            for k in range(i, j + 1):
                r[o[k]] = (i + j) / 2.0
            i = j + 1
        return r
    rx, ry = rank(x), rank(y)
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else None


# ------------------------------------------------------------------ readers
def load_replay(runs, checker, seg_re, tz):
    """Per segment: start, observed seconds (frames_read/fps, GT_PROTOCOL 5.8),
    config echo, replay alerts (t_alert, track) of `checker`."""
    segs = {}
    for jp in sorted(glob.glob(os.path.join(runs, "*.json"))):
        seg = os.path.basename(jp)[:-5]
        m = re.match(seg_re, seg)
        if not m:
            continue
        d = json.load(io.open(jp, encoding="utf-8"))
        fps = float(d.get("fps_effective") or d.get("fps") or 0)
        fr = int(d.get("frames_read") or 0)
        if fps <= 0 or fr <= 0:
            continue
        ymd, hm = m.group(1), m.group(2)
        t0 = dt.datetime(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]),
                         int(hm[:2]), int(hm[2:4]), tzinfo=tz)
        cfg = dict(d.get("config") or {})
        diag = d.get("diagnostics") or {}
        alerts = []
        cp = jp[:-5] + ".csv"
        if os.path.exists(cp):
            with io.open(cp, encoding="utf-8", newline="") as fh:
                for r in csv.DictReader(fh):
                    if r["checker"] == checker:
                        alerts.append((float(r["t_alert"]), r["track_id"]))
        segs[seg] = {
            "t0": t0, "sec": fr / fps, "frames": fr, "fps": fps,
            "ai_frames": diag.get("ai_frames"),
            "echo": {"dedup": d.get("dedup"), "virtual_clock": d.get("virtual_clock"),
                     "cooldown_mode": d.get("cooldown_mode"),
                     "cooldown_s": (d.get("per_checker_cooldown_s") or {}).get(checker),
                     "skip_frame": cfg.get("skip_frame"),
                     "adaptive_gate_enabled": cfg.get("adaptive_gate_enabled"),
                     "disable_motion_filter": cfg.get("disable_motion_filter"),
                     "confirm_frames": cfg.get("confirm_frames"),
                     "conf_threshold": cfg.get("conf_threshold"),
                     "protocol_version": d.get("protocol_version")},
            "alerts": alerts}
    return segs


def load_live(path, ts_col, track_col, type_col, ev_type):
    rows, other, dup_md5 = [], collections.Counter(), 0
    seen = collections.Counter()
    with io.open(path, encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            if type_col and r.get(type_col) != ev_type:
                other[r.get(type_col)] += 1
                continue
            if "md5" in r:
                seen[r["md5"]] += 1
            rows.append((dt.datetime.fromisoformat(r[ts_col]), r.get(track_col, "")))
    dup_md5 = sum(v - 1 for v in seen.values() if v > 1)
    rows.sort()
    return rows, dict(other), dup_md5


def map_live(rows, segs):
    """First segment j with start_j <= t <= end_j (tier0_analysis.py rule)."""
    iv = sorted((s["t0"], s["t0"] + dt.timedelta(seconds=s["sec"]), k) for k, s in segs.items())
    out = {k: [] for k in segs}
    w0, w1 = iv[0][0], iv[-1][1]
    in_span = out_gap = 0
    starts = [a for a, _, _ in iv]
    for t, tr in rows:
        if t < w0 or t > w1:
            continue
        in_span += 1
        j = bisect.bisect_right(starts, t) - 1
        # segments overlap their neighbours by seconds at most; the FIRST
        # (earliest-starting) containing segment wins
        hits = [k for k in range(max(0, j - 3), j + 1) if iv[k][0] <= t <= iv[k][1]]
        hit = min(hits) if hits else None
        if hit is None:
            out_gap += 1
            continue
        a, _, seg = iv[hit]
        out[seg].append(((t - a).total_seconds(), tr))
    gaps = [(iv[i + 1][0] - iv[i][1]).total_seconds() for i in range(len(iv) - 1)]
    return out, {"window_start": w0.isoformat(), "window_end": w1.isoformat(),
                 "window_wall_h": (w1 - w0).total_seconds() / 3600.0,
                 "gap_h": sum(g for g in gaps if g > 0) / 3600.0,
                 "n_gaps_gt_60s": sum(1 for g in gaps if g > 60),
                 "largest_gaps_h": sorted((round(g / 3600.0, 3) for g in gaps), reverse=True)[:3],
                 "overlap_s": -sum(g for g in gaps if g < 0),
                 "n_overlaps": sum(1 for g in gaps if g < 0),
                 "live_in_window": in_span, "live_in_gaps": out_gap}


def health_calls_per_frame(paths):
    res = []
    for p in paths:
        txt = io.open(p, encoding="utf-8", errors="replace").read()
        m1 = re.search(r"processed fps \(frames/uptime delta\):\s*([\d.]+)\s*over\s*(\d+)\s*s", txt)
        m2 = re.search(r"src_fps\s+min/max/mean:\s*([\d.]+)\s*/\s*([\d.]+)\s*/\s*([\d.]+)", txt)
        if m1 and m2:
            calls, src = float(m1.group(1)), float(m2.group(3))
            res.append({"file": os.path.basename(p), "process_calls_per_s": calls,
                        "window_s": int(m1.group(2)), "src_fps_mean": src,
                        "src_fps_min": float(m2.group(1)), "src_fps_max": float(m2.group(2)),
                        "calls_per_frame": calls / src})
    return res


def ablation(dirp, checker, nl, nr):
    out = {}
    for cell in ("baseline", "gate_on"):
        p = os.path.join(dirp, cell + ".cell.json")
        if not os.path.exists(p):
            return None
        d = json.load(io.open(p, encoding="utf-8"))
        segs = [s["segment"] for s in d["segments"]]
        ai = sum(s["diagnostics"]["ai_frames"] for s in d["segments"])
        fr = sum(s["frames_read"] for s in d["segments"])
        out[cell] = {"segments": segs, "hours": d.get("observation_hours"),
                     "alerts": (d.get("alerts_by_checker") or {}).get(checker, 0),
                     "ai_frames_per_frame": ai / fr, "extra_flags": d.get("extra_flags"),
                     "image_digest": d.get("image_digest")}
    segs = out["baseline"]["segments"]
    if out["gate_on"]["segments"] != segs:
        raise SystemExit("ablation cells are not on the same segments")
    live = sum(len(nl.get(s, [])) for s in segs)
    m1 = sum(len(nr.get(s, [])) for s in segs)
    out["same_segments_live"] = live
    out["same_segments_replay_m1"] = m1
    out["live_over_replay_gate_off"] = ratio(live, out["baseline"]["alerts"])
    out["live_over_replay_gate_on"] = ratio(live, out["gate_on"]["alerts"])
    out["gate_multiplier"] = ratio(out["gate_on"]["alerts"], out["baseline"]["alerts"])
    out["per_segment_live_m1"] = {s: [len(nl.get(s, [])), len(nr.get(s, []))] for s in segs}
    return out


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--meas", default=os.environ.get("AAP_MEAS", DEFAULT_MEAS))
    ap.add_argument("--runs", default=None, help="replay dir (default <meas>/runs/m1)")
    ap.add_argument("--live-index", default=None,
                    help="live alert CSV (default <meas>/analysis/live_alert_index_20260902.csv)")
    ap.add_argument("--manifest", default=None)
    ap.add_argument("--corrections", default=None)
    ap.add_argument("--ablation-dir", default=None)
    ap.add_argument("--health", nargs="*", default=None)
    ap.add_argument("--counts", default=None, help="generated_counts.json to assert totals")
    ap.add_argument("--no-counts-assert", action="store_true")
    ap.add_argument("--seg-regex", default=r"^HOM_(\d{8})_(\d{4})$")
    ap.add_argument("--tz-hours", type=float, default=7.0)
    ap.add_argument("--live-ts-col", default="ts_site")
    ap.add_argument("--live-track-col", default="track_id")
    ap.add_argument("--live-type-col", default="event_type")
    ap.add_argument("--event-type", default="intrusion")
    ap.add_argument("--checker", default="IntrusionChecker")
    ap.add_argument("--site", default="site1")
    ap.add_argument("--out", default=os.path.join(HERE, "b4_a0_slack.json"))
    a = ap.parse_args()

    M = a.meas
    runs = a.runs or os.path.join(M, "runs", "m1")
    live_p = a.live_index or os.path.join(M, "analysis", "live_alert_index_20260902.csv")
    man_p = a.manifest or os.path.join(M, "analysis", "tier0", "manifest_rows_closed.csv")
    cor_p = a.corrections or os.path.join(M, "analysis", "tier0", "duration_corrections.json")
    abl_d = a.ablation_dir or os.path.join(M, "analysis", "ablation")
    health = a.health if a.health is not None else sorted(glob.glob(os.path.join(M, "ops", "health_after_*.txt")))
    counts_p = a.counts or os.path.join(M, "generated_counts.json")
    tz = dt.timezone(dt.timedelta(hours=a.tz_hours))
    rng = random.Random(SEED)

    segs = load_replay(runs, a.checker, a.seg_regex, tz)
    order = sorted(segs)
    rows, other, dup_md5 = load_live(live_p, a.live_ts_col, a.live_track_col,
                                     a.live_type_col, a.event_type)
    L, win = map_live(rows, segs)
    R = {k: segs[k]["alerts"] for k in order}
    nl = {k: len(L[k]) for k in order}
    nr = {k: len(R[k]) for k in order}
    NL, NR = sum(nl.values()), sum(nr.values())
    hours = sum(segs[k]["sec"] for k in order) / 3600.0

    # manifest cross-check (segment membership only)
    manifest = {}
    if os.path.exists(man_p):
        with io.open(man_p, encoding="utf-8", newline="") as fh:
            manifest = {r["file"].rsplit(".", 1)[0]: r for r in csv.DictReader(fh)}
    subst = set()
    if os.path.exists(cor_p):
        subst = {e["file"].rsplit(".", 1)[0] for e in
                 (json.load(io.open(cor_p, encoding="utf-8")).get("fixed") or [])}

    asserted = None
    if not a.no_counts_assert and os.path.exists(counts_p):
        c = json.load(io.open(counts_p, encoding="utf-8"))
        kl = "far_deployed_%s_alerts" % a.checker.lower()
        kr = "far_%s_pooled_alerts" % a.checker.lower()
        asserted = {kl: c.get(kl), kr: c.get(kr), "insitu_hours": c.get("insitu_hours")}
        if c.get(kl) is not None and int(c[kl]) != NL:
            raise SystemExit("live total %d != %s %s" % (NL, kl, c[kl]))
        if c.get(kr) is not None and int(c[kr]) != NR:
            raise SystemExit("replay total %d != %s %s" % (NR, kr, c[kr]))

    S = ratio(NL, NR)
    ci = boot_ratio(order, nl, nr, rng)

    # ---- per-segment slack distribution
    per_seg = [nl[k] / nr[k] for k in order if nr[k] >= MIN_SEG]
    seg_dist = {"min_replay_alerts": MIN_SEG, "n_segments": len(per_seg),
                "median": rnd(q(per_seg, .5)), "p10": rnd(q(per_seg, .1)),
                "p90": rnd(q(per_seg, .9)), "p5": rnd(q(per_seg, .05)), "p95": rnd(q(per_seg, .95)),
                "segments_live_pos_replay_zero": sum(1 for k in order if nl[k] and not nr[k]),
                "alerts_in_those": sum(nl[k] for k in order if nl[k] and not nr[k]),
                "segments_replay_pos_live_zero": sum(1 for k in order if nr[k] and not nl[k]),
                "segments_both_zero": sum(1 for k in order if not nr[k] and not nl[k]),
                "spearman_ratio_vs_replay_count": rnd(spearman(
                    [nr[k] for k in order if nr[k] >= MIN_SEG], per_seg))}

    # ---- episodes
    ep = {}
    for g in GAPS_S:
        el = {k: episodes([t for t, _ in L[k]], g) for k in order}
        er = {k: episodes([t for t, _ in R[k]], g) for k in order}
        lo, hi = boot_ratio(order, el, er, rng, n=2000)
        ep[str(g)] = {"live": sum(el.values()), "replay": sum(er.values()),
                      "ratio": rnd(ratio(sum(el.values()), sum(er.values()))),
                      "ci95": [rnd(lo), rnd(hi)],
                      "live_alerts_per_episode": rnd(ratio(NL, sum(el.values())), 3),
                      "replay_alerts_per_episode": rnd(ratio(NR, sum(er.values())), 3)}

    # ---- track identity decomposition
    TL = sum(len({tr for _, tr in L[k]}) for k in order)
    TR = sum(len({tr for _, tr in R[k]}) for k in order)
    aL, aR = ratio(NL, TL), ratio(NR, TR)

    def same_track_gaps(D):
        g = []
        for k in order:
            bt = collections.defaultdict(list)
            for t, tr in D[k]:
                bt[tr].append(t)
            for v in bt.values():
                v.sort()
                g += [y - x for x, y in zip(v, v[1:])]
        return g

    def consec_gaps(D):
        g = []
        for k in order:
            v = sorted(t for t, _ in D[k])
            g += [y - x for x, y in zip(v, v[1:])]
        return g

    gL, gR = same_track_gaps(L), same_track_gaps(R)
    cL, cR = consec_gaps(L), consec_gaps(R)

    def idnum(s):
        d = re.sub(r"\D", "", s)
        return int(d) if d else None

    spanL = spanR = 0
    nspan = 0
    for k in order:
        li = [x for x in (idnum(tr) for _, tr in L[k]) if x is not None]
        ri = [x for x in (idnum(tr) for _, tr in R[k]) if x is not None]
        if len(li) >= 2 and len(ri) >= 2:
            # ID spans can include out-of-order/reset IDs on live; use the
            # 5-95 % range to be robust to a reset inside a segment.
            spanL += q(li, .95) - q(li, .05)
            spanR += q(ri, .95) - q(ri, .05)
            nspan += 1
    # live tracker resets (engine restart: ID returns to a small value)
    w0 = dt.datetime.fromisoformat(win["window_start"])
    w1 = dt.datetime.fromisoformat(win["window_end"])
    lw = [(t, idnum(tr)) for t, tr in rows if idnum(tr) is not None and w0 <= t <= w1]
    resets = [(x[0].isoformat(), x[1], y[0].isoformat(), y[1]) for x, y in zip(lw, lw[1:])
              if y[1] < 0.1 * x[1] and x[1] > 100]

    track = {"alerting_tracks_live": TL, "alerting_tracks_replay": TR,
             "track_factor": rnd(ratio(TL, TR)),
             "alerts_per_track_live": rnd(aL), "alerts_per_track_replay": rnd(aR),
             "per_track_factor": rnd(ratio(aL, aR)),
             "identity_check": rnd(ratio(TL, TR) * ratio(aL, aR)),
             "same_track_repeat_alerts_live": len(gL),
             "same_track_repeat_alerts_replay": len(gR),
             "same_track_min_gap_s_live": rnd(min(gL), 3) if gL else None,
             "same_track_min_gap_s_replay": rnd(min(gR), 3) if gR else None,
             "same_track_gap_p50_s_replay": rnd(q(gR, .5), 3),
             "consecutive_alerts_same_second_frac_live": rnd(sum(1 for x in cL if x < 1) / len(cL)) if cL else None,
             "consecutive_alerts_lt1s_frac_replay": rnd(sum(1 for x in cR if x < 1) / len(cR)) if cR else None,
             "consecutive_alerts_lt30s_frac_live": rnd(sum(1 for x in cL if x < 30) / len(cL)) if cL else None,
             "consecutive_alerts_lt30s_frac_replay": rnd(sum(1 for x in cR if x < 30) / len(cR)) if cR else None,
             "track_id_span_segments": nspan,
             "track_id_span_live": rnd(spanL, 1), "track_id_span_replay": rnd(spanR, 1),
             "track_id_creation_factor": rnd(ratio(spanL, spanR), 2),
             "live_tracker_resets_in_window": len(resets), "live_tracker_resets": resets[:20]}

    # ---- clock alignment: nearest live alert to each replay alert
    offs = []
    for k in order:
        lt = sorted(t for t, _ in L[k])
        for t, _ in R[k]:
            i = bisect.bisect_left(lt, t)
            c = [lt[j] - t for j in (i - 1, i) if 0 <= j < len(lt)]
            if c:
                offs.append(min(c, key=abs))
    near = [x for x in offs if abs(x) <= 10]

    def frac_live_near(tol):
        m = 0
        for k in order:
            rt = sorted(t for t, _ in R[k])
            for t, _ in L[k]:
                i = bisect.bisect_left(rt, t - tol)
                if i < len(rt) and rt[i] <= t + tol:
                    m += 1
        return m / NL if NL else None

    align = {"replay_alerts_with_live_within_2s": rnd(sum(1 for x in offs if abs(x) <= 2) / len(offs)) if offs else None,
             "replay_alerts_with_live_within_10s": rnd(len(near) / len(offs)) if offs else None,
             "median_signed_offset_s_within_10s": rnd(st.median(near), 3) if near else None,
             "live_alerts_with_replay_within_2s": rnd(frac_live_near(2)),
             "live_alerts_with_replay_within_30s": rnd(frac_live_near(30)),
             "live_alerts_with_replay_within_300s": rnd(frac_live_near(300))}

    # ---- time of day / day / stratum
    by_hour = collections.defaultdict(lambda: [0, 0, 0.0])
    by_day = collections.defaultdict(lambda: [0, 0, 0.0])
    by_str = collections.defaultdict(lambda: [0, 0, 0.0])
    for k in order:
        t0 = segs[k]["t0"]
        for D, key in ((by_hour, "%02d" % t0.hour), (by_day, t0.date().isoformat()),
                       (by_str, "substituted" if k in subst else "native")):
            D[key][0] += nl[k]; D[key][1] += nr[k]; D[key][2] += segs[k]["sec"] / 3600.0

    def tab(D):
        return {k: {"live": v[0], "replay": v[1], "hours": rnd(v[2], 3),
                    "ratio": rnd(ratio(v[0], v[1]), 3),
                    "excess": v[0] - v[1]} for k, v in sorted(D.items())}

    excess = NL - NR
    hrs = tab(by_hour)
    top = sorted(hrs.items(), key=lambda kv: -kv[1]["excess"])
    cum = 0
    top_hours = []
    for h, v in top:
        cum += v["excess"]
        top_hours.append(h)
        if cum >= 0.5 * excess:
            break
    conc = {"hours_holding_half_the_excess": top_hours,
            "their_share_of_replay_alerts": rnd(sum(hrs[h]["replay"] for h in top_hours) / NR if NR else None),
            "their_share_of_excess": rnd(cum / excess if excess else None)}

    # ---- config echo, processing rate, ablation
    echo = collections.Counter(json.dumps(segs[k]["echo"], sort_keys=True) for k in order)
    ai = [segs[k]["ai_frames"] for k in order if segs[k]["ai_frames"] is not None]
    fr = [segs[k]["frames"] for k in order if segs[k]["ai_frames"] is not None]
    proc = {"replay_ai_frames_per_frame": rnd(sum(ai) / sum(fr)) if fr else None,
            "replay_process_calls_per_frame": 1.0,
            "live_health": health_calls_per_frame(health)}
    abl = ablation(abl_d, a.checker, L, R) if os.path.isdir(abl_d) else None

    inputs = [p for p in [live_p, man_p, cor_p, counts_p] + list(health) if os.path.exists(p)]
    if abl:
        inputs += [os.path.join(abl_d, c + ".cell.json") for c in ("baseline", "gate_on")]
    payload = {
        "site": a.site, "event_type": a.event_type, "checker": a.checker,
        "generated_by": "b4_a0_slack.py", "seed": SEED, "n_boot": N_BOOT,
        "provenance": [{"file": os.path.relpath(p, os.path.dirname(M)).replace(os.sep, "/"),
                        "sha256": sha256(p)} for p in inputs],
        "replay_runs_dir": os.path.relpath(runs, os.path.dirname(M)).replace(os.sep, "/"),
        "replay_segments": len(order),
        "manifest_segments": len(manifest),
        "manifest_minus_replay": sorted(set(manifest) - set(order))[:20],
        "observed_hours": rnd(hours),
        "asserted_against_generated_counts": asserted,
        "hours": win,
        "counting_unit": {"live": "snapshot-index rows of type %s (one per stored alert)" % a.event_type,
                          "replay": "dispatched alerts (on_violation rows of %s)" % a.checker,
                          "live_duplicate_md5_rows_all_history": dup_md5,
                          "live_other_types_ignored": other},
        "headline": {"live": NL, "replay": NR, "ratio": rnd(S), "ci95_segment_bootstrap": [rnd(ci[0]), rnd(ci[1])],
                     "live_rate_per_h": rnd(NL / hours), "replay_rate_per_h": rnd(NR / hours)},
        "per_segment_slack": seg_dist,
        "episodes": ep,
        "track_decomposition": track,
        "clock_alignment": align,
        "by_hour": hrs, "by_day": tab(by_day), "by_stratum": tab(by_str),
        "excess_concentration": conc,
        "replay_config_echo": {k: v for k, v in echo.items()},
        "processing": proc,
        "gate_ablation": abl,
    }
    with io.open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, indent=1, ensure_ascii=False)
    print("wrote", a.out)
    print("live %d replay %d ratio %.4f CI [%.3f, %.3f]" % (NL, NR, S, ci[0], ci[1]))
    print("tracks x%.3f  alerts/track x%.3f" % (ratio(TL, TR), ratio(aL, aR)))
    for g in GAPS_HEADLINE:
        print("episodes g=%ds: %s" % (g, ep[str(g)]))


if __name__ == "__main__":
    main()
