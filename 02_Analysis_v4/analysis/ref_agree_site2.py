#!/usr/bin/env python3
r"""Site-2 intrusion: agreement with an independent reference detector (ADD3 section 8, DEVIATIONS D10).

Replaces the manual TP/FP labelling of FINAL section 10 (author decision 13-12 21:06). The FINAL
section 10 sampling design is kept unchanged; only the judge changes (reference detector instead of a
human), and the author checks the detector on 50 stratified random clips.

Reference detector (fixed before any site-2 result is opened; independent of the AAP pipeline, which
uses YOLO26 engines on the Orin):
  torchvision 0.29 fasterrcnn_resnet50_fpn_v2, COCO_V1 weights
  file fasterrcnn_resnet50_fpn_v2_coco-dd69338a.pth, sha256 dd69338a...06bf (checked at load),
  min_size 480, max_size 864, CPU, one worker; COCO label 1 (person), score >= 0.70.
  Frame positive  = at least one person box with score >= 0.70.
  Item "person"   = at least 2 positive frames, else "no_person".
  Alert item      : frames at t-2, t-1, t, t+1, t+2 s (t = live alert time); clip [t-2, t+2] s.
  No-alert window : frames at m+2.5, m+7.5, ..., m+57.5 s (12 frames); clip [m, m+60) s.
  Times are clamped into the segment. A frame that cannot be decoded is skipped; an item with no
  decodable frame is "unreadable" and leaves the estimate.

Sub-commands
  draw      --c5 J --logdir D.. --dump F --out-dir O
            alerts: live camera-1 intrusion alerts inside the kept exposure of the main-set segments
            (c7.segment_table/variant_rows/live_by_channel; injection minutes out). Stratum = day d
            (from D0) x 3-h block b (FINAL 10). All alerts if <= 10, else
            random.Random(20261129 + 100 d + b).sample(sorted times, 10).
            windows: c7.draw_fn (5 no-alert minutes per stratum, seed + 1).
            Writes items.csv (+ fn_windows.csv) and items.sha256; refuses to overwrite.
            Prints item totals only (no alert count, no N_h).
  cut       --items items.csv --video-dir V --clip-dir C      (ffmpeg, 640 px wide, no audio)
  detect    --items items.csv --video-dir V --out ref_labels.csv   (resumable; stops if free RAM < 6 GB
            for 30 min)
  validate  --coco-dir COCO2017 --out J    public check: 1000 val2017 images,
            random.Random(20261215).sample(sorted image ids, 1000); truth "person" = a non-crowd person
            annotation with area >= 1024 px^2, truth "no person" = no person annotation at all, other
            images (only small or crowd persons) are left out; image rule = frame rule above.
            Prints sensitivity and specificity with Wilson 95 %.
  author    --items --ref --clip-dir --out-dir   50 clips: strata = {alert, window} x {person,
            no_person} of the reference label; allocation proportional to stratum size with at least
            min(5, size) per non-empty stratum (largest remainder to 50); within a stratum
            random.Random(20261213 + k).sample(sorted item ids), k = 0-based stratum index in sorted
            order; display order random.Random(20261214).shuffle. Writes author_sheet.csv (blind_id,
            clip) and author_key.csv; sealed.
  score     --items --ref [--author-labels CSV --author-key CSV] --out J
            A_alert  = stratified share (weights N_h, c7.strat_prop: Cochran + FPC, Kish n_eff, Wilson)
                       of sampled alerts the reference labels "person";
            A_window = same for sampled no-alert windows (weights N_h minutes);
            H        = human-machine agreement on the 50 clips: author yes/no equal to the reference
                       label, Wilson 95 %; "unsure" reported separately and as a lower bound (counted
                       as disagreement). Per kind and pooled.
            FAR intrusion is NOT computed: without human labels it is not identified (ADD3 section 8).
"""
import argparse, bisect, csv, ctypes, datetime as dt, hashlib, io, json, math, os, random, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import c7_site2_rates as C7      # noqa: E402
import c5_site2_pipeline as C5   # noqa: E402
import c6_site2_analysis as C6   # noqa: E402
CM = C7.CM

REF = {"arch": "torchvision.models.detection.fasterrcnn_resnet50_fpn_v2", "weights": "COCO_V1",
       "file": "fasterrcnn_resnet50_fpn_v2_coco-dd69338a.pth",
       "sha256": "dd69338a24b8d7381807e247652bdc356325bcbaf1cd3e092e00e0a1a58706bf",
       "min_size": 480, "max_size": 864, "person_label": 1, "score_thr": 0.70, "min_pos_frames": 2}
ALERT_OFFSETS = (-2.0, -1.0, 0.0, 1.0, 2.0)
WIN_OFFSETS = tuple(2.5 + 5.0 * i for i in range(12))
ALERT_CLIP, WIN_LEN = (-2.0, 2.0), 60.0
ALERTS_PER_STRATUM, SEED_BASE = 10, C7.SEED_BASE
AUTHOR_N, AUTHOR_MIN, SEED_AUTHOR, SEED_ORDER, SEED_COCO, COCO_N, COCO_MIN_AREA = 50, 5, 20261213, 20261214, 20261215, 1000, 1024
MIN_FREE_GB = 6.0
TZ, D0 = C7.TZ, C7.D0
Z95 = C7.Z95
ITEM_COLS = ["item_id", "kind", "stratum", "N_h", "t_epoch", "t_local", "seg", "offset_s"]


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def stratum_of(t):
    lt = dt.datetime.fromtimestamp(t, TZ)
    return (lt.date() - D0.date()).days + 1, (lt.hour - C7.FRAME_START_H) // C7.BLOCK_H + 1


def seg_of(t, rows):
    starts = [r["t0"] for r in rows]
    i = bisect.bisect_right(starts, t) - 1
    if i < 0 or not (rows[i]["t0"] <= t < rows[i]["t1"]):
        raise ValueError("time outside the main-set segments: %s" % t)
    return rows[i]["seg"], t - rows[i]["t0"]


def read_items(p):
    with io.open(p, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


# ------------------------------------------------------------------ draw
def draw(a):
    os.makedirs(a.out_dir, exist_ok=True)
    out = os.path.join(a.out_dir, "items.csv")
    if os.path.exists(out):
        sys.exit("items.csv exists: the sample is drawn once and sealed")
    c5 = json.load(io.open(a.c5, encoding="utf-8"))
    inj = [b["excl"] for b in C5.injection_blocks(a.logdir)]
    rel = C6.reload_intervals(a.logdir)
    rows = C7.variant_rows(C7.segment_table(c5, rel))
    live = C5.events(a.dump)
    intr = C7.live_by_channel(live, rows, inj)["IntrusionChecker"]
    strata = {}
    for t in intr:
        strata.setdefault(stratum_of(t), []).append(t)
    items = []
    for (d, b), cand in sorted(strata.items()):
        cand = sorted(cand)
        pick = cand if len(cand) <= ALERTS_PER_STRATUM else random.Random(SEED_BASE + 100 * d + b).sample(cand, ALERTS_PER_STRATUM)
        for t in sorted(pick):
            s, off = seg_of(t, rows)
            items.append({"kind": "alert", "stratum": "d%02d|b%d" % (d, b), "N_h": len(cand), "t_epoch": "%.3f" % t,
                          "t_local": dt.datetime.fromtimestamp(t, TZ).isoformat(timespec="milliseconds"), "seg": s, "offset_s": "%.3f" % off})
    fn_csv = os.path.join(a.out_dir, "fn_windows.csv")
    for r in C7.draw_fn(c5, a.logdir, live, fn_csv):
        t = dt.datetime.fromisoformat(r["start_local"]).timestamp()
        s, off = seg_of(t, rows)
        items.append({"kind": "window", "stratum": r["stratum"], "N_h": r["N_h"], "t_epoch": "%.3f" % t,
                      "t_local": r["start_local"], "seg": s, "offset_s": "%.3f" % off})
    with io.open(out, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, ITEM_COLS); w.writeheader()
        for i, r in enumerate(items):
            w.writerow(dict(item_id="%s_%04d" % ("a" if r["kind"] == "alert" else "w", i + 1), **r))
    seal = os.path.join(a.out_dir, "items.sha256")
    with io.open(seal, "w", encoding="utf-8", newline="\n") as fh:
        for f in ("items.csv", "fn_windows.csv", "fn_windows.csv.sha256"):
            fh.write("%s *%s\n" % (sha256(os.path.join(a.out_dir, f)), f))
    na = sum(1 for r in items if r["kind"] == "alert")
    print("sealed %s: alert items %d, window items %d, sha256(items.csv) %s" % (seal, na, len(items) - na, sha256(out)))


# ------------------------------------------------------------------ video helpers
def seg_dur(video):
    o = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=width,height", "-select_streams", "v:0",
                        "-of", "json", video], capture_output=True, text=True).stdout
    j = json.loads(o)
    return float(j["format"]["duration"]), int(j["streams"][0]["width"]), int(j["streams"][0]["height"])


def frame_at(video, t, w, h):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % t, "-i", video, "-frames:v", "1", "-f", "rawvideo",
                        "-pix_fmt", "rgb24", "-"], capture_output=True)
    return r.stdout if len(r.stdout) == w * h * 3 else None


def item_times(it, dur):
    off = float(it["offset_s"])
    offs = ALERT_OFFSETS if it["kind"] == "alert" else WIN_OFFSETS
    return [min(max(off + o, 0.0), max(dur - 0.05, 0.0)) for o in offs]


def cut(a):
    os.makedirs(a.clip_dir, exist_ok=True)
    n = 0
    for it in read_items(a.items):
        dst = os.path.join(a.clip_dir, it["item_id"] + ".mp4")
        if os.path.exists(dst):
            continue
        v = os.path.join(a.video_dir, it["seg"] + ".mp4")
        dur, _, _ = seg_dur(v)
        off = float(it["offset_s"])
        s, e = (off + ALERT_CLIP[0], off + ALERT_CLIP[1]) if it["kind"] == "alert" else (off, off + WIN_LEN)
        s, e = max(0.0, s), min(dur, e)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % s, "-i", v, "-t", "%.3f" % (e - s), "-an",
                        "-vf", "scale=640:-2", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", dst], check=True)
        n += 1
    print("clips written %d -> %s" % (n, a.clip_dir))


# ------------------------------------------------------------------ reference detector
def free_gb():
    class M(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tot", ctypes.c_ulonglong), ("avail", ctypes.c_ulonglong),
                    ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong),
                    ("ae", ctypes.c_ulonglong)]
    m = M(); m.l = ctypes.sizeof(M)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.avail / 2 ** 30


def wait_ram():
    t0 = time.time()
    while free_gb() < MIN_FREE_GB:
        if time.time() - t0 > 1800:
            sys.exit("STOP: free RAM < %.0f GB for 30 min" % MIN_FREE_GB)
        time.sleep(60)


def load_model():
    import torch
    from torchvision.models.detection import fasterrcnn_resnet50_fpn_v2, FasterRCNN_ResNet50_FPN_V2_Weights
    p = os.path.join(torch.hub.get_dir(), "checkpoints", REF["file"])
    if not os.path.exists(p) or sha256(p) != REF["sha256"]:
        sys.exit("reference weights missing or sha256 mismatch: %s" % p)
    torch.set_num_threads(4)
    m = fasterrcnn_resnet50_fpn_v2(weights=FasterRCNN_ResNet50_FPN_V2_Weights.COCO_V1,
                                   min_size=REF["min_size"], max_size=REF["max_size"]).eval()
    return torch, m


def person_scores(torch, m, rgb, w, h):
    x = torch.frombuffer(bytearray(rgb), dtype=torch.uint8).reshape(h, w, 3).permute(2, 0, 1).float() / 255.0
    with torch.inference_mode():
        o = m([x])[0]
    return [float(s) for s, l in zip(o["scores"], o["labels"]) if int(l) == REF["person_label"]]


def frame_pos(sc):
    return any(s >= REF["score_thr"] for s in sc)


def detect(a):
    torch, m = load_model()
    done = set()
    if os.path.exists(a.out):
        done = {r["item_id"] for r in read_items(a.out)}
    new = not os.path.exists(a.out)
    fh = io.open(a.out, "a", encoding="utf-8", newline="")
    w = csv.DictWriter(fh, ["item_id", "n_frames", "n_pos_frames", "max_person_score", "ref_label"])
    if new:
        w.writeheader()
    meta = {}
    for it in read_items(a.items):
        if it["item_id"] in done:
            continue
        wait_ram()
        v = os.path.join(a.video_dir, it["seg"] + ".mp4")
        if v not in meta:
            meta = {v: seg_dur(v)}
        dur, W, H = meta[v]
        nf = npos = 0; mx = 0.0
        for t in item_times(it, dur):
            rgb = frame_at(v, t, W, H)
            if rgb is None:
                continue
            sc = person_scores(torch, m, rgb, W, H)
            nf += 1; npos += frame_pos(sc); mx = max([mx] + sc)
        lab = "unreadable" if nf == 0 else ("person" if npos >= REF["min_pos_frames"] else "no_person")
        w.writerow({"item_id": it["item_id"], "n_frames": nf, "n_pos_frames": npos, "max_person_score": "%.4f" % mx, "ref_label": lab})
        fh.flush()
    fh.close()
    print("detect done -> %s" % a.out)


def validate(a):
    from PIL import Image
    torch, m = load_model()
    ann = json.load(open(os.path.join(a.coco_dir, "annotations", "instances_val2017.json"), encoding="utf-8"))
    ids = sorted(i["id"] for i in ann["images"])
    fn = {i["id"]: i["file_name"] for i in ann["images"]}
    per = {}
    for x in ann["annotations"]:
        if x["category_id"] == 1:
            per.setdefault(x["image_id"], []).append(x)
    pick = random.Random(SEED_COCO).sample(ids, COCO_N)
    tp = fn_ = tn = fp = amb = 0
    rows = []
    for k, i in enumerate(pick):
        p = per.get(i, [])
        truth = "person" if any(not x["iscrowd"] and x["area"] >= COCO_MIN_AREA for x in p) else ("no_person" if not p else None)
        if truth is None:
            amb += 1; continue
        wait_ram()
        im = Image.open(os.path.join(a.coco_dir, "val2017", fn[i])).convert("RGB")
        sc = person_scores(torch, m, im.tobytes(), im.width, im.height)
        pred = "person" if frame_pos(sc) else "no_person"
        rows.append((i, truth, pred, max(sc + [0.0])))
        if truth == "person":
            tp += pred == "person"; fn_ += pred != "person"
        else:
            tn += pred == "no_person"; fp += pred != "no_person"
    res = {"ref": REF, "coco_images_drawn": COCO_N, "seed": SEED_COCO, "ambiguous_left_out": amb,
           "tp": tp, "fn": fn_, "tn": tn, "fp": fp,
           "sensitivity": tp / (tp + fn_) if tp + fn_ else None, "sensitivity_wilson95": CM.wilson(tp, tp + fn_, Z95),
           "specificity": tn / (tn + fp) if tn + fp else None, "specificity_wilson95": CM.wilson(tn, tn + fp, Z95)}
    json.dump(res, io.open(a.out, "w", encoding="utf-8"), indent=1)
    with io.open(a.out.replace(".json", "_images.csv"), "w", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerows([("image_id", "truth", "pred", "max_person_score")] + rows)
    print(json.dumps({k: res[k] for k in res if k != "ref"}))


# ------------------------------------------------------------------ author check
def author(a):
    os.makedirs(a.out_dir, exist_ok=True)
    key_p = os.path.join(a.out_dir, "author_key.csv")
    if os.path.exists(key_p):
        sys.exit("author sample exists")
    ref = {r["item_id"]: r["ref_label"] for r in read_items(a.ref)}
    S = {}
    for it in read_items(a.items):
        lab = ref.get(it["item_id"])
        if lab in ("person", "no_person"):
            S.setdefault((it["kind"], lab), []).append(it["item_id"])
    keys = sorted(S)
    tot = sum(len(v) for v in S.values())
    base = {k: min(AUTHOR_MIN, len(S[k])) for k in keys}
    rest = AUTHOR_N - sum(base.values())
    quota = {k: AUTHOR_N * len(S[k]) / tot for k in keys}
    extra = {k: max(0.0, quota[k] - base[k]) for k in keys}
    ex_tot = sum(extra.values())
    alloc = {k: base[k] + (int(math.floor(rest * extra[k] / ex_tot)) if ex_tot else 0) for k in keys}
    left = AUTHOR_N - sum(alloc.values())
    order = sorted(keys, key=lambda k: -((rest * extra[k] / ex_tot if ex_tot else 0) % 1))
    for k in order:
        if left <= 0:
            break
        if alloc[k] < len(S[k]):
            alloc[k] += 1; left -= 1
    alloc = {k: min(alloc[k], len(S[k])) for k in keys}
    pick = []
    for idx, k in enumerate(keys):
        for iid in random.Random(SEED_AUTHOR + idx).sample(sorted(S[k]), alloc[k]):
            pick.append((iid, k))
    random.Random(SEED_ORDER).shuffle(pick)
    with io.open(key_p, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["blind_id", "item_id", "kind", "ref_label", "stratum_size"])
        for j, (iid, k) in enumerate(pick):
            w.writerow(["v%02d" % (j + 1), iid, k[0], k[1], len(S[k])])
    sheet = os.path.join(a.out_dir, "author_sheet.csv")
    with io.open(sheet, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh); w.writerow(["blind_id", "clip"])
        for j, (iid, _) in enumerate(pick):
            w.writerow(["v%02d" % (j + 1), iid + ".mp4"])
    with io.open(os.path.join(a.out_dir, "author.sha256"), "w", encoding="utf-8", newline="\n") as fh:
        for f in ("author_key.csv", "author_sheet.csv"):
            fh.write("%s *%s\n" % (sha256(os.path.join(a.out_dir, f)), f))
    print("author sample %d clips sealed (strata %s)" % (len(pick), {"%s|%s" % k: alloc[k] for k in keys}))


# ------------------------------------------------------------------ score
def score(a):
    ref = {r["item_id"]: r["ref_label"] for r in read_items(a.ref)}
    its = read_items(a.items)
    res = {"ref": REF, "FAR_intrusion": "not identified without human labels (ADD3 section 8)"}
    for kind, name in (("alert", "A_alert_person_share"), ("window", "A_window_person_share")):
        it = [(r["stratum"], float(r["N_h"]), ref.get(r["item_id"], "missing")) for r in its if r["kind"] == kind]
        res[name] = C7.strat_prop(it, lambda l: 1 if l == "person" else 0, ("person", "no_person"))
        res[name]["labels"] = {l: sum(1 for x in it if x[2] == l) for l in sorted(set(x[2] for x in it))}
    if a.author_labels:
        key = {r["blind_id"]: r for r in read_items(a.author_key)}
        lab = {}
        with io.open(a.author_labels, encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh):
                lab[r["blind_id"]] = r["label"].strip()
        H = {}
        for grp in ("pooled", "alert", "window"):
            n = agree = uns = 0
            for b, k in key.items():
                if grp != "pooled" and k["kind"] != grp:
                    continue
                l = lab.get(b, "")
                if l == "unsure":
                    uns += 1; continue
                if l not in ("person", "no_person"):
                    continue
                n += 1; agree += l == k["ref_label"]
            H[grp] = {"n_yes_no": n, "agree": agree, "unsure": uns, "share": agree / n if n else None,
                      "wilson95": CM.wilson(agree, n, Z95),
                      "lower_bound_unsure_as_disagree": agree / (n + uns) if n + uns else None,
                      "wilson95_unsure_as_disagree": CM.wilson(agree, n + uns, Z95)}
        res["H_human_machine_agreement"] = H
    json.dump(res, io.open(a.out, "w", encoding="utf-8"), indent=1)
    print("score -> %s" % a.out)


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("draw"); p.add_argument("--c5", required=True); p.add_argument("--logdir", nargs="+", required=True)
    p.add_argument("--dump", required=True); p.add_argument("--out-dir", required=True)
    p = sp.add_parser("cut"); p.add_argument("--items", required=True); p.add_argument("--video-dir", required=True); p.add_argument("--clip-dir", required=True)
    p = sp.add_parser("detect"); p.add_argument("--items", required=True); p.add_argument("--video-dir", required=True); p.add_argument("--out", required=True)
    p = sp.add_parser("validate"); p.add_argument("--coco-dir", required=True); p.add_argument("--out", required=True)
    p = sp.add_parser("author"); p.add_argument("--items", required=True); p.add_argument("--ref", required=True); p.add_argument("--out-dir", required=True)
    p = sp.add_parser("score"); p.add_argument("--items", required=True); p.add_argument("--ref", required=True)
    p.add_argument("--author-labels"); p.add_argument("--author-key"); p.add_argument("--out", required=True)
    a = ap.parse_args()
    {"draw": draw, "cut": cut, "detect": detect, "validate": validate, "author": author, "score": score}[a.cmd](a)


if __name__ == "__main__":
    main()
