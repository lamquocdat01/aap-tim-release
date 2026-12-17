#!/usr/bin/env python3
r"""C5: site-2 analysis pipeline (PREREG_SITE2_FINAL.md), dry-run on the smoke segments.

Input = one pulled bundle directory (<private site-2 data>\site2\<d>\) or several,
extracted logs (logs_<d>.tar.gz), the manifest CSV and the pg_dump. Steps:
  1. segments from the manifest; frame filter (12:00-24:00 for the corpus;
     --frame none for smoke);
  2. exclusions: (a) interrupted / unreadable segments, (b) stall intervals from
     the 5-s rx log (rate < 8 KB/s or counter reset); if no rx5s exists for a
     period, a 1-s probe CSV can stand in (--probe), aggregated to 5 s;
     (c) injection blocks [start-60 s, end+60 s] rounded out to whole minutes,
     from inject.log / b8.log; (d) anything before the first NTP sync of a boot
     (--ntp-sync epoch list);
  3. alert counts of camera 1 per channel inside valid exposure (from ai_events
     in the dump, via pg_restore -a -t ai_events);
  4. injection statistics from the logs (positive phase: alerts, first-alert
     latency; negative phase: alerts);
  5. processing calls per recorded frame per segment (manifest).
Outputs a JSON. The corpus run (after CORPUS_CLOSED) uses the same code with
--frame 12-24 and every bundle; nothing here reads site-2 corpus alerts now.
"""
import argparse, csv, datetime as dt, glob, io, json, math, os, re, subprocess, tarfile

TZ = dt.timezone(dt.timedelta(hours=7))
RX_MIN = 8000.0


def ts(s):
    return dt.datetime.fromisoformat(s).timestamp()


def load_manifest(paths):
    rows = []
    for p in paths:
        for r in csv.DictReader(open(p, encoding="utf-8")):
            m = re.match(r"H2_(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})\.mp4", r["file"])
            start = dt.datetime(*map(int, m.groups()), tzinfo=TZ).timestamp()
            r["t0"] = start
            r["t1"] = start + float(r["duration_s"])
            rows.append(r)
    return sorted(rows, key=lambda r: r["t0"])


def rx_series(logdirs, probe):
    pts = []
    for d in logdirs:
        for f in glob.glob(os.path.join(d, "rx5s", "rx5s_*.csv")):
            for ln in open(f):
                p = ln.strip().split(",")
                if len(p) >= 3:
                    pts.append((float(p[0]), int(p[2]), "rx5s"))
    if probe:
        raw = []
        for r in csv.DictReader(open(probe)):
            raw.append((float(r["epoch"]), int(r["rx_bytes"])))
        raw.sort()
        # aggregate 1-s probe to ~5-s windows
        i = 0
        while i + 1 < len(raw):
            j = i
            while j + 1 < len(raw) and raw[j][0] - raw[i][0] < 5.0:
                j += 1
            if j == i:
                break
            e0, b0 = raw[i]; e1, b1 = raw[j]
            rate = (b1 - b0) / (e1 - e0) if b1 >= b0 else -1
            pts.append((e1, int(rate), "probe1s"))
            i = j
    pts.sort()
    return pts


def restart_times(logdirs):
    """FINAL section 4.1 'restarts > 0': epochs of watchdog restarts of the live engine.
    Same pattern and closed interval as seg_close.restarts() on the Orin (added 2026-12-04;
    before, c5 applied only the rx-stall half of the rule)."""
    out = set()
    for d in logdirs:
        for f in glob.glob(os.path.join(d, "watchdog.log")) + glob.glob(os.path.join(d, "*", "watchdog.log")):
            for ln in open(f, encoding="utf-8", errors="replace"):
                m = re.match(r"\[([^\]]+)\] RESTART aicamera", ln)
                if m:
                    out.add(dt.datetime.fromisoformat(m.group(1)).timestamp())
    return sorted(out)


def stall_intervals(pts, max_gap=30.0):
    """Stalls = runs of samples with rate < RX_MIN or -1 (counter reset). A gap of
    more than max_gap seconds between samples is NOT a stall: it is missing
    coverage, returned separately (segments overlapping it are invalid)."""
    iv, gaps, cur, prev = [], [], None, None
    for e, r, _ in pts:
        if prev is not None and e - prev > max_gap:
            if cur is not None:
                iv.append(tuple(cur)); cur = None
            gaps.append((prev, e))
            prev = e
            continue          # first sample after a gap carries no valid rate
        bad = r < RX_MIN
        if bad and cur is None:
            cur = [prev if prev is not None else e, e]
        elif bad:
            cur[1] = e
        elif cur is not None:
            iv.append(tuple(cur)); cur = None
        prev = e
    if cur:
        iv.append(tuple(cur))
    return iv, gaps


ABORT_FALLBACK_S = 600   # longest planned block (inj_block.sh) is ~382 s; 600 s bounds every child process


def injection_blocks(logdirs):
    """Every block that wrote BLOCK START (b8.log: '=== B8 start') is excluded (decision
    2026-12-06, 1b; before, a block was kept only if its 'POS window end' line existed).
    End of the block = its BLOCK END ('=== B8 injection done') line. A block with no end
    line was killed: inj_block.sh writes no kill line, so the kill time is not logged and
    is bounded from above by max(last line the block wrote, start + ABORT_FALLBACK_S),
    and never later than the next BLOCK START (the lock was free again). A
    'skip: not armed' line is not evidence that the block is alive and is ignored."""
    blocks = []

    def close_open(info, last, nxt=None):
        end = max(last, info["start"] + ABORT_FALLBACK_S)
        if nxt is not None:
            end = max(last, min(end, nxt))
        info["end"] = end; info["completed"] = False
        info["end_rule"] = "no end line: max(last line, start + %d s)%s" % (ABORT_FALLBACK_S, ", capped at next start" if nxt is not None else "")
        blocks.append(info)

    for d in logdirs:
        for name in ("inject.log", "b8.log"):
            p = os.path.join(d, name)
            if not os.path.exists(p):
                continue
            start = None; info = {}; last = None
            for ln in open(p, encoding="utf-8", errors="replace"):
                m = re.match(r"\[([^\]]+)\] (.*)", ln.strip())
                if not m:
                    continue
                t, msg = ts(m.group(1)), m.group(2)
                if msg.startswith("BLOCK START") or (name == "b8.log" and msg.startswith("=== B8 start")):
                    if start is not None:
                        close_open(info, last, nxt=t)
                    start = t; info = {"source": name, "start": t}; last = t
                    continue
                if start is not None and not msg.startswith("skip: not armed"):
                    last = t
                if msg.startswith("NEG window start"):
                    info["neg_start"] = t
                elif msg.startswith("NEG window end"):
                    info["neg_alerts"] = len(re.findall(r"fall_detected@", msg))
                elif msg.startswith("POS window start"):
                    info["pos_start"] = t
                elif msg.startswith("POS window end"):
                    hits = re.findall(r"fall_detected@(\d\d:\d\d:\d\d)", msg)
                    info["pos_alerts"] = len(hits)
                    if hits and "pos_start" in info:
                        d0 = dt.datetime.fromtimestamp(info["pos_start"], TZ)
                        firsts = [dt.datetime.combine(d0.date(), dt.time.fromisoformat(h), TZ).timestamp() for h in hits]
                        info["first_alert_latency_s"] = round(min(firsts) - info["pos_start"], 1)
                elif (msg.startswith("BLOCK END") or msg.startswith("=== B8 injection done")) and start is not None:
                    info["end"] = t; info["completed"] = True; info["end_rule"] = "end line"
                    blocks.append(info)
                    start = None
            if start is not None:
                close_open(info, last)
    # de-duplicate (inject.log and b8.log describe the same block)
    seen, out = set(), []
    for b in sorted(blocks, key=lambda b: b["start"]):
        key = round(b.get("pos_start", b["start"]))
        if key in seen:
            continue
        seen.add(key); out.append(b)
    for b in out:
        b["excl"] = (math.floor((b["start"] - 60) / 60) * 60, math.ceil((b["end"] + 60) / 60) * 60)
        # FINAL 6 liveness verdict only for a block that ran both windows to the end
        b["pass"] = (b.get("pos_alerts", 0) >= 1 and b.get("neg_alerts", 0) == 0) if (b["completed"] and "pos_alerts" in b) else None
    return out


OPS_KEYS = ("source", "start", "end", "completed", "end_rule")   # what --ops-only may print about a block


def selftest():
    """Hand-checked cases for the 2026-12-06 block rule (no site-2 data)."""
    import tempfile
    d = tempfile.mkdtemp(prefix="c5st_")
    open(os.path.join(d, "inject.log"), "w", encoding="utf-8").write(
        "[2026-11-30T14:05:01+07:00] BLOCK START\n"            # complete block
        "[2026-11-30T14:08:00+07:00] POS window start\n"
        "[2026-11-30T14:11:17+07:00] POS window end; synthetic\n"
        "[2026-11-30T14:11:22+07:00] BLOCK END\n"
        "[2026-11-30T18:05:01+07:00] BLOCK START\n"            # killed during NEG: last line 18:06:10
        "[2026-11-30T18:06:10+07:00] NEG window start\n"
        "[2026-11-30T22:05:01+07:00] skip: block already running\n"   # outside any open block? no: block open -> alive
        "[2026-12-01T14:05:01+07:00] BLOCK START\n"            # killed, nothing after start, EOF
        "[2026-12-01T15:00:00+07:00] skip: not armed\n")
    b = injection_blocks([d])
    hm = lambda x: dt.datetime.fromtimestamp(x, TZ).strftime("%m-%d %H:%M:%S")
    got = [(hm(x["start"]), hm(x["end"]), x["completed"], hm(x["excl"][0]), hm(x["excl"][1]), x["pass"]) for x in b]
    want = [("11-30 14:05:01", "11-30 14:11:22", True, "11-30 14:04:00", "11-30 14:13:00", False),
            # open block 18:05:01; 'already running' at 22:05:01 proves it alive -> last = 22:05:01; next start 12-01 14:05:01
            ("11-30 18:05:01", "11-30 22:05:01", False, "11-30 18:04:00", "11-30 22:07:00", None),
            # EOF, only 'skip: not armed' after -> ignored; end = start + 600 s = 14:15:01
            ("12-01 14:05:01", "12-01 14:15:01", False, "12-01 14:04:00", "12-01 14:17:00", None)]
    ok = got == want
    for g_, w_ in zip(got, want):
        print("OK  " if g_ == w_ else "FAIL", g_, "" if g_ == w_ else "want %s" % (w_,))
    print("C5 SELFTEST", "PASS" if ok and len(got) == len(want) else "FAIL")
    return 0 if ok else 1


def events(dump, cam=1):
    out = subprocess.run(["pg_restore", "-a", "-t", "ai_events", "-f", "-", dump],
                         capture_output=True, text=True, encoding="utf-8").stdout
    cols, rows, on = None, [], False
    for ln in out.splitlines():
        if ln.startswith("COPY public.ai_events"):
            cols = [c.strip() for c in ln[ln.index("(") + 1:ln.index(")")].split(",")]; on = True; continue
        if on:
            if ln == "\\.":
                break
            v = dict(zip(cols, ln.split("\t")))
            if v.get("camera_id") == str(cam):
                rows.append((dt.datetime.fromisoformat(v["detected_at"].replace(" ", "T")).timestamp(), v["event_type"]))
    return rows


def overlap(a0, a1, ivs):
    return sum(max(0.0, min(a1, b1) - max(a0, b0)) for b0, b1 in ivs)


def inside(t, ivs):
    return any(b0 <= t < b1 for b0, b1 in ivs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", nargs="+")
    ap.add_argument("--logdir", nargs="+")
    ap.add_argument("--dump", help="pg_dump with ai_events (not read with --ops-only)")
    ap.add_argument("--ops-only", action="store_true",
                    help="operational numbers only: validity, exposure, injection block times; reads no alert and "
                         "prints no injection outcome (usable before CORPUS_CLOSED)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--probe", default=None)
    ap.add_argument("--frame", default="12-24", help="'12-24' or 'none'")
    ap.add_argument("--ntp-sync", nargs="*", type=float, default=[], help="first-sync epochs of boots inside the window")
    ap.add_argument("--boot", nargs="*", type=float, default=[], help="boot epochs matching --ntp-sync")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not (a.manifest and a.logdir and a.out and (a.dump or a.ops_only)):
        ap.error("--manifest, --logdir, --out and --dump (or --ops-only) are required")

    segs = load_manifest(a.manifest)
    if a.frame != "none":
        h0, h1 = map(int, a.frame.split("-"))
        segs = [s for s in segs if h0 <= dt.datetime.fromtimestamp(s["t0"], TZ).hour < h1]
    pts = rx_series(a.logdir, a.probe)
    stalls, gaps = stall_intervals(pts)
    rst = restart_times(a.logdir)
    blocks = injection_blocks(a.logdir)
    inj = [b["excl"] for b in blocks]
    pre_ntp = list(zip(a.boot, a.ntp_sync))
    ev = [] if a.ops_only else events(a.dump)
    rx_cov = (min(p[0] for p in pts), max(p[0] for p in pts)) if pts else None

    res_segs, exposure, counts = [], 0.0, {}
    for s in segs:
        t0, t1 = s["t0"], s["t1"]
        reasons = []
        if s["interrupted"] == "y":
            reasons.append("interrupted")
        nr = sum(1 for e in rst if t0 <= e <= t1)
        if nr > 0:
            reasons.append("restarts %d" % nr)
        st = overlap(t0, t1, stalls)
        if st > 0:
            reasons.append("stall %.0fs" % st)
        if rx_cov is None or t0 < rx_cov[0] or t1 > rx_cov[1] or overlap(t0, t1, gaps) > 0:
            reasons.append("no rx coverage")
        if overlap(t0, t1, pre_ntp) > 0:
            reasons.append("before NTP sync")
        valid = not reasons
        inj_s = overlap(t0, t1, inj)
        e = (t1 - t0 - inj_s) if valid else 0.0
        seg_counts = {}
        if valid:
            for t, typ in ev:
                if t0 <= t < t1 and not inside(t, inj):
                    seg_counts[typ] = seg_counts.get(typ, 0) + 1
                    counts[typ] = counts.get(typ, 0) + 1
            exposure += e
        res_segs.append({"file": s["file"], "valid": valid, "reasons": reasons, "injection_excluded_s": inj_s,
                         "exposure_s": e, "ratio_proc_per_frame": s.get("ratio_proc_per_frame"),
                         "fps_rec": s.get("fps_rec"), "alerts": seg_counts})
    H = exposure / 3600
    if a.ops_only:
        iso = lambda x: dt.datetime.fromtimestamp(x, TZ).isoformat()
        out = {"mode": "ops-only (no alert read, no injection outcome)", "segments": [
                   {k: r[k] for k in ("file", "valid", "reasons", "injection_excluded_s", "exposure_s", "ratio_proc_per_frame")}
                   for r in res_segs],
               "valid_segments": sum(r["valid"] for r in res_segs), "exposure_h": H,
               "injection_excluded_h_valid": sum(r["injection_excluded_s"] for r in res_segs if r["valid"]) / 3600,
               "stall_intervals": [(iso(x), iso(y)) for x, y in stalls], "restarts": [iso(x) for x in rst],
               "rx_gaps": [(iso(x), iso(y)) for x, y in gaps],
               "injection_blocks": [{k: (iso(b[k]) if k in ("start", "end") else b[k]) for k in OPS_KEYS} for b in blocks],
               "injection_blocks_started": len(blocks), "injection_blocks_completed": sum(b["completed"] for b in blocks)}
        json.dump(out, open(a.out, "w"), indent=1, default=str)
        print("segments %d valid %d exposure %.4f h injection-excluded (valid segs) %.4f h blocks %d (completed %d)" % (
            len(res_segs), out["valid_segments"], H, out["injection_excluded_h_valid"], len(blocks), out["injection_blocks_completed"]))
        for r in res_segs:
            if not r["valid"]:
                print("  invalid %s %s" % (r["file"], ";".join(r["reasons"])))
        return 0
    rates = {k: {"alerts": v, "per_hour": v / H if H else None} for k, v in counts.items()}
    ratios = sorted(float(s["ratio_proc_per_frame"]) for s in segs if s.get("ratio_proc_per_frame") and s["interrupted"] == "n")
    out = {"segments": res_segs, "valid_segments": sum(r["valid"] for r in res_segs), "exposure_h": H,
           "alert_rates_cam1": rates, "stall_intervals": [(dt.datetime.fromtimestamp(x, TZ).isoformat(), dt.datetime.fromtimestamp(y, TZ).isoformat()) for x, y in stalls],
           "rx_coverage": rx_cov, "rx_gaps": [(dt.datetime.fromtimestamp(x, TZ).isoformat(), dt.datetime.fromtimestamp(y, TZ).isoformat()) for x, y in gaps], "injection_blocks": [{k: (dt.datetime.fromtimestamp(v, TZ).isoformat() if k in ("start", "end", "neg_start", "pos_start") else v) for k, v in b.items() if k != "excl"} for b in blocks],
           "injection_blocks_started": len(blocks), "injection_blocks_completed": sum(b["completed"] for b in blocks),
           "injection_pass_fraction": ((lambda v: sum(v) / len(v) if v else None)([b["pass"] for b in blocks if b["pass"] is not None])),
           "ratio_proc_per_frame_full_segments": ratios}
    json.dump(out, open(a.out, "w"), indent=1, default=str)
    print("segments %d valid %d exposure %.2f h" % (len(res_segs), out["valid_segments"], H))
    for r in res_segs:
        print("  %s valid=%s %s inj_excl=%.0fs alerts=%s" % (r["file"], r["valid"], ";".join(r["reasons"]), r["injection_excluded_s"], r["alerts"]))
    print("rates", rates)
    print("stalls", out["stall_intervals"])
    print("injection", out["injection_blocks"], "pass", out["injection_pass_fraction"])
    print("ratios", ratios)


if __name__ == "__main__":
    import sys
    sys.exit(main())
