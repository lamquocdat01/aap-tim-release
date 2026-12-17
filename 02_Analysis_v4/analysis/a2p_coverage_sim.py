#!/usr/bin/env python3
r"""A2' coverage simulation -- coverage of the day-cluster interval dayCR-t-log at
every level the A2' rebuild prints.

Extends c2_coverage_sim.py and imports it unchanged: same latent model, same ZC
family, same calibration (grid search on zero fraction, lag-1/lag-4 ACF, day
share eta^2, SD of log non-zero rate), same scenarios S0-S4, same site-1 layout
(the 175 segments, 7 days, gaps), same estimand theta_A (expected rate over the
fixed layout). The interval is c2_dependence.day_cr() (95 %) and
c2_dependence.log_ci() with t(G-1) at 0.9875 (97.5 %), checked bit for bit.

New relative to C2
  * channels C2 did not simulate: fall replay at theta 0.45 (Table I), fall
    replay at theta 0.525 (P6 corpus CI; column fall_replay_t0525) and deployed
    (live) intrusion (rate component of the FAR bound);
  * only dayCR-t-log is evaluated (closed form, no bootstrap), so more
    replications are affordable (default 20 000 per scenario);
  * coverage at: two-sided 95 % and 97.5 %, and the one-sided coverage of each
    upper limit (nominal 97.5 % and 98.75 %); 98.75 % is the rate component of
    the "joint >= 95 %" FAR bound;
  * validation: intrusion and helmet replay re-simulated with the parameters C2
    calibrated (read from c2_coverage_sim.json, not recalibrated); two-sided
    95 % coverage must agree with C2's f_day_cr_t_log within Monte Carlo error
    (|a - b| <= z sqrt(se_a^2 + se_b^2), z = 2.807 = Bonferroni over 10 tests).
Seeds: numpy SeedSequence([SEED, channel_id, 0]) for calibration and
  SeedSequence([SEED, channel_id, 1 + scenario_index]) for coverage (spawned per
  chunk), so each channel is reproducible on its own.
Compute guards (laptop rule): refuses to start with less than --min-free-gb free
  physical RAM, stops if free RAM falls below it or the wall time exceeds
  --max-wall; <= 4 worker processes; BLAS threads pinned to 1 per process.
Input: a2p_site1_segments.csv (written by a2p_rebuild.py). No measurement data
  and no site-2 data are read.
"""
import argparse
import concurrent.futures as cf
import ctypes
import hashlib
import io
import json
import math
import os
import sys
import time

sys.dont_write_bytecode = True
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
import numpy as np  # noqa: E402
from scipy import stats  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import c2_coverage_sim as S  # noqa: E402
import c2_dependence as D  # noqa: E402

SEED = 20261201
CHANNEL_ID = {"fall_replay": 1, "fall_replay_t0525": 2, "intrusion_live": 3,
              "intrusion_replay": 4, "helmet_replay": 5}
NEW = ["fall_replay", "fall_replay_t0525", "intrusion_live"]
VALIDATE = ["intrusion_replay", "helmet_replay"]
Z_VALID = 2.807033768343811          # Phi^-1(1 - 0.05 / 20): two-sided, Bonferroni over 10 comparisons
NOMINAL = {"two_sided_95": 0.95, "upper_975": 0.975, "two_sided_975": 0.975, "upper_9875": 0.9875}


# ----------------------------------------------------------------------------- guards
class _MS(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def set_priority(level):
    """Windows priority class of this process (inherited by the worker processes
    created afterwards): 'belownormal' keeps the run from competing with another job."""
    cls = {"normal": 0x20, "belownormal": 0x4000, "idle": 0x40}[level]
    k = ctypes.windll.kernel32
    k.GetCurrentProcess.restype = ctypes.c_void_p          # 64-bit pseudo-handle; default int truncates it
    k.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    k.GetPriorityClass.argtypes = [ctypes.c_void_p]
    h = k.GetCurrentProcess()
    return bool(k.SetPriorityClass(h, cls)) and k.GetPriorityClass(h) == cls


def free_ram_gb():
    m = _MS()
    m.dwLength = ctypes.sizeof(_MS)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        raise OSError("GlobalMemoryStatusEx failed")
    return m.ullAvailPhys / 2 ** 30


class Guard:
    def __init__(self, min_gb, max_wall):
        self.min_gb, self.max_wall, self.t0 = min_gb, max_wall, time.time()
        self.min_seen = free_ram_gb()
        if self.min_seen < min_gb:
            raise SystemExit("REFUSING TO START: %.2f GB free < %.1f GB" % (self.min_seen, min_gb))

    def ok(self):
        f = free_ram_gb()
        self.min_seen = min(self.min_seen, f)
        if f < self.min_gb:
            return "free RAM %.2f GB < %.1f GB" % (f, self.min_gb)
        if time.time() - self.t0 > self.max_wall:
            return "wall time %.0f s > %.0f s" % (time.time() - self.t0, self.max_wall)
        return None


# ----------------------------------------------------------------------------- estimator
def dcr_two_levels(k, H, day, t9875):
    """dayCR-t-log at 95 % (day_cr itself) and at 97.5 % (same s.e., t at 0.9875)."""
    lin, lg, se, G, t975 = D.day_cr(k, H, day)
    nd = int(day.max()) + 1
    kd = np.bincount(day, weights=k, minlength=nd)
    hd = np.bincount(day, weights=H, minlength=nd)
    ok = hd > 0
    R = kd[ok].sum() / hd[ok].sum()
    if D.log_ci(R, se, t975) != lg:
        raise AssertionError("day_cr not reproduced")
    lg2 = D.log_ci(R, se, t9875)
    return lg[0], lg[1], lg2[0], lg2[1], R


def worker(task):
    lay, prof, sc, m, nrep, seed = task
    rng = np.random.default_rng(seed)
    t = S.seg_terms(sc, lay, prof)
    Lc = S.chol_factor(sc["kind"], sc["par"], lay["n_slots"])
    K = S.simulate(rng, lay, sc, t, Lc, m, nrep)
    H, day = lay["hours"], lay["day"]
    G = int(len(np.unique(day[H > 0])))
    t9875 = float(stats.t.ppf(0.9875, G - 1))
    res = np.empty((nrep, 6))
    for i, k in enumerate(K):
        res[i, :5] = dcr_two_levels(k, H, day, t9875)
        res[i, 5] = k.sum()
    return res


def summarize(res, thA, thB):
    lo95, hi95, lo975, hi975, R, tot = res.T
    N = len(R)
    out = {}
    for key, lo, hi, two in (("two_sided_95", lo95, hi95, True), ("upper_975", lo95, hi95, False),
                             ("two_sided_975", lo975, hi975, True), ("upper_9875", lo975, hi975, False)):
        nom = NOMINAL[key]
        cov = ((lo <= thA) & (thA <= hi)) if two else (thA <= hi)
        covB = ((lo <= thB) & (thB <= hi)) if two else (thB <= hi)
        c = float(cov.mean())
        band = 1.959963984540054 * math.sqrt(nom * (1 - nom) / N)
        out[key] = {"nominal": nom, "coverage": c, "mc_se": math.sqrt(c * (1 - c) / N),
                    "within_mc_of_nominal": bool(abs(c - nom) <= band),
                    "mc_band_at_nominal": [nom - band, nom + band],
                    "miss_low": float((thA < lo).mean()) if two else None,
                    "miss_high": float((thA > hi).mean()),
                    "coverage_B": float(covB.mean()),
                    "median_rel_width": float(np.median((hi - lo) / thA)) if two else None,
                    "median_rel_upper": float(np.median(hi / thA))}
    return out, int(np.sum(tot == 0))


def run_scenario(ex, guard, lay, prof, sc, m, reps, chunk, ss):
    chunks = [chunk] * (reps // chunk) + ([reps % chunk] if reps % chunk else [])
    scc = {k: v for k, v in sc.items() if k != "calibration"}
    tasks = [(lay, prof, scc, m, c, s) for c, s in zip(chunks, ss.spawn(len(chunks)))]
    futs = [ex.submit(worker, tk) for tk in tasks]
    parts = [None] * len(futs)
    index = {f: i for i, f in enumerate(futs)}
    for f in cf.as_completed(futs):
        parts[index[f]] = f.result()
        why = guard.ok()
        if why:
            for g in futs:
                g.cancel()
            raise SystemExit("STOPPED: " + why)
    res = np.vstack(parts)
    cov, zero = summarize(res, sc["thA"], sc["thB"])
    return {"reps": int(len(res)), "chunks": len(chunks), "thA": sc["thA"], "thB": sc["thB"], "b0": sc["b0"],
            "all_zero_corpora": zero, "coverage": cov}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ----------------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description="A2' coverage simulation (dayCR-t-log)")
    ap.add_argument("--calib-csv", default=os.path.join(HERE, "a2p_site1_segments.csv"))
    ap.add_argument("--c2-json", default=os.path.join(HERE, "c2_coverage_sim.json"))
    ap.add_argument("--channels", nargs="+", default=NEW)
    ap.add_argument("--validate", nargs="*", default=VALIDATE)
    ap.add_argument("--reps", type=int, default=20000)
    ap.add_argument("--reps-validate", type=int, default=10000)
    ap.add_argument("--chunk", type=int, default=1000)
    ap.add_argument("--calib-sims", type=int, default=100)
    ap.add_argument("--slot-min", type=int, default=30)
    ap.add_argument("--min-hours", type=float, default=0.1)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--min-free-gb", type=float, default=6.0)
    ap.add_argument("--max-wall", type=float, default=900.0)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--priority", default="belownormal", choices=["normal", "belownormal", "idle"])
    ap.add_argument("--out", default=os.path.join(HERE, "a2p_coverage_sim.json"))
    args = ap.parse_args(argv)
    if not 1 <= args.workers <= 4:
        raise SystemExit("workers must be 1..4 (laptop rule)")
    if args.reps < 1000 or args.reps_validate < 1000:
        raise SystemExit("at least 1 000 replications")
    guard = Guard(args.min_free_gb, args.max_wall)
    prio_ok = set_priority(args.priority)
    print("free RAM at start %.2f GB; workers %d; BLAS threads %s; priority %s (%s)" % (
        guard.min_seen, args.workers, os.environ.get("OPENBLAS_NUM_THREADS"), args.priority,
        "set" if prio_ok else "NOT set"), flush=True)
    lay, rows, chans = S.layout_from_csv(args.calib_csv, args.slot_min)
    H = lay["hours"]
    c2 = json.load(io.open(args.c2_json, encoding="utf-8"))
    out = {"check": "A2' coverage simulation (dayCR-t-log)", "seed": args.seed, "numpy": np.__version__,
           "scipy": __import__("scipy").__version__, "calib_csv": os.path.basename(args.calib_csv),
           "calib_csv_sha256": sha256(args.calib_csv), "model": "c2_coverage_sim.py (imported unchanged), ZC family",
           "estimator": "c2_dependence.day_cr (95 %) + log_ci with t(G-1) at 0.9875 (97.5 %)",
           "layout": {"segments": int(len(H)), "days": len(lay["days"]), "hours": float(H.sum()),
                      "n_slots": lay["n_slots"]},
           "nominal": NOMINAL, "channels": {}, "validation": {}}
    t_start = time.time()
    with cf.ProcessPoolExecutor(max_workers=args.workers) as ex:
        for ch in list(args.channels) + list(args.validate):
            role = "validation" if ch in args.validate else "new"
            cid = CHANNEL_ID[ch]
            K = np.array([r[ch] for r in rows], float)
            target = float(K.sum() / H.sum())
            prof = S.profiles(K, H, lay["hod"])
            ref = S.corpus_stats(K, H, lay["day"], args.min_hours)
            m = S.CLUSTER_MEAN.get(ch, 2.0)
            och = {"role": role, "channel_id": cid, "reference_rate": target, "alerts": int(K.sum()),
                   "reference_stats": dict(zip(S.STAT_NAMES, ref)), "cluster_mean": m, "scenarios": {}}
            print("channel %s (%s): R=%.4f ref %s" % (ch, role, target, dict(zip(S.STAT_NAMES, np.round(ref, 3)))), flush=True)
            if role == "new":
                och["calibration_note"] = ("calibrated here exactly as c2_coverage_sim.calibrate (ZC grid, %d sims "
                                           "per point, seed [%d, %d, 0])" % (args.calib_sims, args.seed, cid))
                rng_cal = np.random.default_rng(np.random.SeedSequence([args.seed, cid, 0]))
            else:
                och["calibration_note"] = "parameters as calibrated by C2 (c2_coverage_sim.json, ZC), not recalibrated"
                c2fam = c2["channels"][ch]["families"]["ZC"]
            for j, (name, kind, grid, struct) in enumerate(S.SPECS):
                t0 = time.time()
                if role == "new":
                    sc = S.calibrate(rng_cal, lay, prof, target, ref, m, "ZC", name, kind, grid, struct,
                                     args.calib_sims, args.min_hours)
                    cal = sc["calibration"]
                else:
                    sc = {k: v for k, v in c2fam[name]["params"].items()}
                    b0_c2 = sc["b0"]
                    cal = c2fam[name]["calibration"]
                scl = dict(sc)
                S.set_b0(scl, lay, S.seg_terms(scl, lay, prof), target)
                if role == "validation" and abs(scl["b0"] - b0_c2) > 1e-9:
                    raise SystemExit("b0 differs from C2 for %s %s" % (ch, name))
                why = guard.ok()
                if why:
                    raise SystemExit("STOPPED: " + why)
                reps = args.reps if role == "new" else args.reps_validate
                r = run_scenario(ex, guard, lay, prof, scl, m, reps, args.chunk,
                                 np.random.SeedSequence([args.seed, cid, 1 + j]))
                r["params"] = {k: v for k, v in scl.items() if k not in ("calibration",)}
                r["calibration"] = cal
                r["seconds"] = time.time() - t0
                och["scenarios"][name] = r
                cv = r["coverage"]
                print("  %-27s %5.0fs  95%%=%.4f (lo %.4f hi %.4f)  up97.5=%.4f  97.5%%=%.4f  up98.75=%.4f  "
                      "zero=%d  par=%s s_e=%s w=%s  RAMmin=%.1fGB" % (
                          name, r["seconds"], cv["two_sided_95"]["coverage"], cv["two_sided_95"]["miss_low"],
                          cv["two_sided_95"]["miss_high"], cv["upper_975"]["coverage"],
                          cv["two_sided_975"]["coverage"], cv["upper_9875"]["coverage"], r["all_zero_corpora"],
                          scl.get("par"), scl.get("s_e"), scl.get("w"), guard.min_seen), flush=True)
                if role == "validation":
                    m2 = c2fam[name]["layouts"]["csv"]["methods"]["f_day_cr_t_log"]
                    a, na = cv["two_sided_95"]["coverage"], r["reps"]
                    b, nb = m2["coverage_A"], c2fam[name]["layouts"]["csv"]["reps"]
                    tol = Z_VALID * math.sqrt(a * (1 - a) / na + b * (1 - b) / nb)
                    out["validation"]["%s/%s" % (ch, name)] = {
                        "channel": ch, "scenario": name, "a2p": a, "a2p_reps": na, "c2": b, "c2_reps": nb,
                        "diff": a - b, "tolerance": tol, "z": Z_VALID, "agree": bool(abs(a - b) <= tol)}
            out["channels"][ch] = och
    out["runtime_s"] = time.time() - t_start
    out["guards"] = {"workers": args.workers, "priority": args.priority, "priority_set": prio_ok,
                     "blas_threads": os.environ.get("OPENBLAS_NUM_THREADS"),
                     "min_free_gb_required": args.min_free_gb,
                     "min_free_gb_seen": guard.min_seen, "max_wall_s": args.max_wall}
    out["args"] = vars(args)
    with io.open(args.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False, default=float)
    print("validation: %d/%d agree" % (sum(v["agree"] for v in out["validation"].values()), len(out["validation"])))
    print("wrote %s (%.0f s, min free RAM %.2f GB)" % (args.out, out["runtime_s"], guard.min_seen))
    return 0


if __name__ == "__main__":
    sys.exit(main())
