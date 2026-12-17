#!/usr/bin/env python3
r"""ADD3 section 8, 50-clip author check: design of the author decision 13-12 22:10 (DEVIATIONS D11).

Replaces the `author` sub-command of ref_agree_site2.py (strata alert/window x reference label) by:
  strata  = IR mode of the clip (day / night) x reference label (person / no_person), 2 x 2;
  quota   = 50 split as equally as possible: 13, 13, 12, 12 over the cells in sorted key order
            (day|no_person, day|person, night|no_person, night|person); a cell with fewer items than its
            quota gives its shortfall one by one, in sorted order, to cells that still have items;
  draw    = random.Random(20261216 + k).sample(sorted item ids of cell k, n_k), k = 0-based cell index;
  order   = random.Random(20261217).shuffle of the 50 picks; blind ids v01..v50.
IR mode (an image property, not a detection): one frame per item, at t (alert) or m + 30 s (window),
decoded at 160x90 in YUV 4:4:4; chroma = mean(|U-128| + |V-128|). "night" (IR) if chroma < 1.0, else "day" (colour, incl. lamp-lit evening). Calibration on arbitrary
frames 13-12 (not alert times): IR frames 0.02, colour frames 4.2-9.6.
Item ids, kinds, reference labels, IR modes and cell sizes are written to sealed files only; stdout prints
nothing about labels.

    python author_ir_sample.py ir     --items items.csv --video-dir V --out ir_mode.csv
    python author_ir_sample.py author --items items.csv --ref ref_labels.csv --ir ir_mode.csv --out-dir AUTHOR
    python author_ir_sample.py score  --key AUTHOR/author_key.csv --labels author_labels.csv --out H.json
score: per cell, agreement = author person/no_person equal to the reference label (unsure apart), Wilson 95 %;
pooled = stratified over the 4 cells with weights = cell sizes (c7.strat_prop: Cochran + FPC, Kish n_eff,
Wilson), and the plain pooled share; unsure counted as disagreement as a lower bound.
"""
import argparse, csv, hashlib, io, json, os, subprocess, sys, random

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import ref_agree_site2 as RA   # noqa: E402
C7, CM = RA.C7, RA.CM

N, SEED_CELL, SEED_ORDER, IR_CHROMA_THR, W, H = 50, 20261216, 20261217, 1.0, 160, 90
CELLS = [("day", "no_person"), ("day", "person"), ("night", "no_person"), ("night", "person")]


def chroma(video, t):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % t, "-i", video, "-frames:v", "1", "-vf", "scale=%d:%d" % (W, H),
                        "-f", "rawvideo", "-pix_fmt", "yuv444p", "-"], capture_output=True).stdout
    if len(r) != 3 * W * H:
        return None
    u, v = r[W * H:2 * W * H], r[2 * W * H:]
    return sum(abs(a - 128) + abs(b - 128) for a, b in zip(u, v)) / (W * H)


def ir(a):
    if os.path.exists(a.out):
        sys.exit("ir_mode.csv exists")
    meta = {}
    with io.open(a.out, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["item_id", "chroma", "ir_mode"])
        for it in RA.read_items(a.items):
            v = os.path.join(a.video_dir, it["seg"] + ".mp4")
            if v not in meta:
                meta = {v: RA.seg_dur(v)}
            dur = meta[v][0]
            t = float(it["offset_s"]) + (0.0 if it["kind"] == "alert" else 30.0)
            c = chroma(v, min(max(t, 0.0), dur - 0.05))
            w.writerow([it["item_id"], "" if c is None else "%.3f" % c, "" if c is None else ("night" if c < IR_CHROMA_THR else "day")])
    print("ir modes written -> %s" % a.out)


def author(a):
    os.makedirs(a.out_dir, exist_ok=True)
    kp = os.path.join(a.out_dir, "author_key.csv")
    if os.path.exists(kp):
        sys.exit("author sample exists")
    ref = {r["item_id"]: r["ref_label"] for r in RA.read_items(a.ref)}
    irm = {r["item_id"]: r["ir_mode"] for r in RA.read_items(a.ir)}
    kind = {r["item_id"]: r["kind"] for r in RA.read_items(a.items)}
    S = {c: [] for c in CELLS}
    for iid in sorted(kind):
        c = (irm.get(iid), ref.get(iid))
        if c in S:
            S[c].append(iid)
    quota = {c: N // 4 + (1 if k < N % 4 else 0) for k, c in enumerate(CELLS)}
    alloc = {c: min(quota[c], len(S[c])) for c in CELLS}
    short = N - sum(alloc.values())
    while short > 0 and any(alloc[c] < len(S[c]) for c in CELLS):
        for c in CELLS:
            if short and alloc[c] < len(S[c]):
                alloc[c] += 1; short -= 1
    pick = []
    for k, c in enumerate(CELLS):
        for iid in random.Random(SEED_CELL + k).sample(S[c], alloc[c]):
            pick.append((iid, c))
    random.Random(SEED_ORDER).shuffle(pick)
    with io.open(kp, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["blind_id", "item_id", "kind", "ref_label", "ir_mode", "cell", "cell_size"])
        for j, (iid, c) in enumerate(pick):
            w.writerow(["v%02d" % (j + 1), iid, kind[iid], c[1], c[0], "%s|%s" % c, len(S[c])])
    sp = os.path.join(a.out_dir, "author_sheet.csv")
    with io.open(sp, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["blind_id", "clip"])
        for j, _ in enumerate(pick):
            w.writerow(["v%02d" % (j + 1), "v%02d.mp4" % (j + 1)])
    with io.open(os.path.join(a.out_dir, "author.sha256"), "w", encoding="utf-8", newline="\n") as fh:
        for f in ("author_key.csv", "author_sheet.csv"):
            fh.write("%s *%s\n" % (RA.sha256(os.path.join(a.out_dir, f)), f))
    print("author sample sealed: %d clips" % len(pick))


def score(a):
    key = RA.read_items(a.key)
    lab = {}
    with io.open(a.labels, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            lab[r["blind_id"]] = r["label"].strip()
    res = {"cells": {}}
    items = []
    for c in ["%s|%s" % x for x in CELLS]:
        rows = [k for k in key if k["cell"] == c]
        n = ag = uns = 0
        for k in rows:
            l = lab.get(k["blind_id"], "")
            if l == "unsure":
                uns += 1
            elif l in ("person", "no_person"):
                n += 1; ag += l == k["ref_label"]
            items.append((c, float(k["cell_size"]), "agree" if l == k["ref_label"] else ("unsure" if l == "unsure" else ("disagree" if l else "missing"))))
        res["cells"][c] = {"cell_size": int(rows[0]["cell_size"]) if rows else 0, "n_drawn": len(rows), "n_yes_no": n, "agree": ag,
                           "unsure": uns, "share": ag / n if n else None, "wilson95": CM.wilson(ag, n, C7.Z95)}
    res["pooled_stratified"] = C7.strat_prop(items, lambda l: 1 if l == "agree" else 0, ("agree", "disagree"))
    res["pooled_stratified_unsure_as_disagree"] = C7.strat_prop(items, lambda l: 1 if l == "agree" else 0, ("agree", "disagree", "unsure"))
    n = sum(v["n_yes_no"] for v in res["cells"].values()); ag = sum(v["agree"] for v in res["cells"].values())
    res["pooled_plain"] = {"n": n, "agree": ag, "share": ag / n if n else None, "wilson95": CM.wilson(ag, n, C7.Z95)}
    json.dump(res, io.open(a.out, "w", encoding="utf-8"), indent=1)
    print("H -> %s" % a.out)


def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("ir"); p.add_argument("--items", required=True); p.add_argument("--video-dir", required=True); p.add_argument("--out", required=True)
    p = sp.add_parser("author"); p.add_argument("--items", required=True); p.add_argument("--ref", required=True); p.add_argument("--ir", required=True); p.add_argument("--out-dir", required=True)
    p = sp.add_parser("score"); p.add_argument("--key", required=True); p.add_argument("--labels", required=True); p.add_argument("--out", required=True)
    a = ap.parse_args()
    {"ir": ir, "author": author, "score": score}[a.cmd](a)


if __name__ == "__main__":
    main()
