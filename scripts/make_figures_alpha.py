#!/usr/bin/env python3
r"""AAP alpha figures (CP-alpha2). Vector PDF, IEEEtran widths.

    python make_figures_alpha.py            # all figures
    python make_figures_alpha.py f2 f4      # some

F1 f1_pipeline.pdf         instrument diagram, 7 silent mechanisms, 6 exports (7.16 in)
F2 f2_timeline.pdf         7 days x channel alert timeline (7.16 in)
F3 f3_frames.pdf           ex-situ public frames (top) + in-situ silhouettes (bottom) (7.16 in)
                           The bottom row is drawn ONLY for PNGs whose SHA-256 is listed as
                           APPROVED in 03_Dossier/FRAME_APPROVAL.md; otherwise it is a labelled
                           placeholder.
F4 f4_identified_sets.pdf  coverage sets vs theta + FAR decision panel (3.5 in)
S1 s_pi_hist.pdf           8-segment rate: simple vs stratified PI (3.5 in)
S2 s_n_contour.pdf         Wilson N+(w, p) contours (3.5 in)
Every number comes from scripts/theory_checks/*.json (written by make_theory_numbers.py)
or from the measurement tree through LINKS.md. Seeds are inherited, not set here.
"""
import csv
import datetime as dt
import hashlib
import io
import json
import os
import re
import sys

import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "theory_checks"))
import _common as C  # noqa: E402

FIG = os.path.join(C.TIM, "02_Manuscript", "figures")
TC = os.path.join(HERE, "theory_checks")
EXSITU_DATA = "<ex-situ data>"
GMD = EXSITU_DATA + "/gmdcsa24/extracted/ekramalam-GMDCSA24-A-Dataset-for-Human-Fall-Detection-in-Videos-d3edb5d"
ONE, TWO = 3.5, 7.16
META = {"Creator": "make_figures_alpha.py (AAP alpha)", "Producer": "matplotlib", "Title": None,
        "Author": None, "Subject": None, "Keywords": None}

plt.rcParams.update({
    "font.family": "STIXGeneral", "mathtext.fontset": "stix", "font.size": 8,
    "axes.labelsize": 8, "axes.titlesize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 7, "pdf.fonttype": 42, "axes.linewidth": 0.6,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "lines.linewidth": 1.0,
})
COL = {"A": "#1f77b4", "B": "#ff7f0e", "Intr": "#7f7f7f", "Helm": "#2ca02c", "Fall": "#d62728",
       "dep": "#000000", "sil": "#c0392b", "exp": "#1a7f37"}


def tc(name):
    return json.load(io.open(os.path.join(TC, name), encoding="utf-8"))


def save(fig, name):
    p = os.path.join(FIG, name)
    fig.savefig(p, metadata=META)
    plt.close(fig)
    print("wrote", name)


# ------------------------------------------------------------------ F1
def f1():
    fig, ax = plt.subplots(figsize=(TWO, 2.35))
    fig.subplots_adjust(left=0.005, right=0.995, top=0.99, bottom=0.01)
    ax.set_xlim(0, 100)
    ax.set_ylim(-3.5, 38.5)
    ax.axis("off")

    def box(x, y, w, h, text, fc="#f2f2f2", ec="black", ls="-", fs=7):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=0.8",
                                    fc=fc, ec=ec, lw=0.7, ls=ls))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs)

    def arrow(x0, y0, x1, y1):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle="->", lw=0.7))

    box(0.8, 17, 11.2, 7, "IP camera\n1280$\\times$720\n15 fps")
    arrow(12.6, 20.5, 17, 20.5)
    ax.text(14.8, 21.3, "RTSP", ha="center", fontsize=7)
    ax.add_patch(Rectangle((17, 3), 66, 34, fc="none", ec="#555555", lw=0.6, ls=(0, (4, 2))))
    ax.text(18, 34.3, "Jetson Orin Nano 8 GB\ncontainer, frozen image digest $\\kappa$",
            fontsize=7, ha="left", va="center")
    box(19, 17, 11, 7, "decode\n+ motion gate")
    arrow(30.6, 20.5, 33, 20.5)
    box(33, 17, 11, 7, "shared\ndetector")
    arrow(44.6, 20.5, 47, 20.5)
    chans = ["Intrusion", "Helmet", "Fall", "Smoke/fire", "Running", "Enh. helmet", "Forklift spd."]
    for i, c in enumerate(chans):
        y = 31 - i * 4.0
        dashed = i >= 5
        box(47, y, 13, 2.8, c + (" (n.i.)" if dashed else ""), fc="white" if dashed else "#f2f2f2",
            ls=(0, (2, 1.5)) if dashed else "-", fs=7)
        arrow(60.6, y + 1.4, 66, 20.5)
    box(66, 17, 14, 7, "alert sink\nDB $\\cdot$ snapshots\n$\\cdot$ dashboard")
    arrow(80.6, 20.5, 86, 20.5)
    box(86, 17, 13, 7, "operator\n(alert stream)")
    # silent mechanisms (dashed red tags)
    sm = [("SM1", 24.5, 13.5), ("SM6", 7, 13.5), ("SM2", 53.5, 3.8), ("SM7", 92.5, 13.5),
          ("SM3", 70, 13.5), ("SM5", 75.5, 13.5), ("SM4", 64, 5.8)]
    for t, x, y in sm:
        ax.text(x, y, t, ha="center", va="center", fontsize=7, color=COL["sil"],
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec=COL["sil"], lw=0.6, ls=(0, (2, 1))))
    # exports that would break Z1/Z2 (green circles, numbered as the guideline box)
    ex = [("E4", 24.5, 26.5), ("E3", 40.5, 34.3), ("E1", 63.5, 33.0), ("E2", 63.5, 29.0),
          ("E5", 73, 26.5), ("E6", 6.4, 26.5)]
    for t, x, y in ex:
        ax.text(x, y, t, ha="center", va="center", fontsize=7, color=COL["exp"],
                bbox=dict(boxstyle="circle,pad=0.15", fc="white", ec=COL["exp"], lw=0.7))
    ax.text(50, -2.6, "SM1–SM7: declared-not-observed mechanisms (Table IV).  "
            "E1–E6: exports that break the Z1/Z2 equivalence (design guideline).  n.i.: not instantiated.",
            fontsize=7, ha="center", va="center")
    save(fig, "f1_pipeline.pdf")


# ------------------------------------------------------------------ F2
def f2():
    ins = C.load_insitu()
    TZ = dt.timezone(dt.timedelta(hours=7))
    views = {r["file"].replace(".mp4", ""): r["view"] for r in csv.DictReader(io.open(C.FOV, encoding="utf-8"))}
    segs = []
    for s in ins["order"]:
        _, d, hm = s.split("_")
        st = dt.datetime(int(d[:4]), int(d[4:6]), int(d[6:8]), int(hm[:2]), int(hm[2:4]), tzinfo=TZ)
        meta = json.load(io.open(os.path.join(C.RUNS_M1, s + ".json"), encoding="utf-8"))
        rows = list(csv.DictReader(io.open(os.path.join(C.RUNS_M1, s + ".csv"), encoding="utf-8")))
        segs.append({"seg": s, "start": st, "h": ins["hours"][s], "view": views[s],
                     "sub": s in ins["order"][:ins["n_sub"]],
                     "gate0": (meta.get("diagnostics") or {}).get("ai_frames", 1) == 0,
                     "alerts": [(r["checker"], float(r["t_alert"])) for r in rows]})
    segs.sort(key=lambda x: x["start"])
    # deployed intrusion alerts, as in make_sample_table.py (tier0 rule)
    dep = []
    w0 = segs[0]["start"]
    w1 = max(x["start"] + dt.timedelta(hours=x["h"]) for x in segs)
    with io.open(C.LIVE_INDEX, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            t = dt.datetime.fromisoformat(r["ts_site"])
            if w0 <= t <= w1 and r["event_type"] == "intrusion":
                if any(x["start"] <= t <= x["start"] + dt.timedelta(hours=x["h"]) for x in segs):
                    dep.append(t)
    days = sorted({x["start"].date() for x in segs})
    lanes = [("dep", "Intrusion (deployed)"), ("IntrusionChecker", "Intrusion (replay)"),
             ("HelmetChecker", "Helmet (replay)"), ("FallChecker", "Fall (replay)")]
    fig, ax = plt.subplots(figsize=(TWO, 4.3))
    rowh = 1.0
    yt, yl = [], []
    for di, day in enumerate(days):
        base = (len(days) - 1 - di) * (len(lanes) + 1.2)
        for x in segs:
            if x["start"].date() != day:
                continue
            h0 = x["start"].hour + x["start"].minute / 60
            ax.add_patch(Rectangle((h0, base - 0.45), x["h"], len(lanes) - 0.1,
                                   fc=("#dbe9f6" if x["view"] == "A" else "#fde8d4"),
                                   ec="none", hatch=("////" if x["sub"] else None), lw=0))
            if x["gate0"]:
                ax.add_patch(Rectangle((h0, base - 0.45), x["h"], 0.25, fc="#999999", ec="none"))
            for li, (ck, _) in enumerate(lanes[1:], start=1):
                ts = [h0 + t / 3600 for c, t in x["alerts"] if c == ck]
                if ts:
                    col = {"IntrusionChecker": COL["Intr"], "HelmetChecker": COL["Helm"], "FallChecker": COL["Fall"]}[ck]
                    ax.plot(ts, [base + (len(lanes) - 1 - li) * rowh] * len(ts), "|", ms=3.2, mew=0.35, color=col)
        ts = [t.hour + t.minute / 60 + t.second / 3600 for t in dep if t.date() == day]
        ax.plot(ts, [base + (len(lanes) - 1) * rowh] * len(ts), "|", ms=3.2, mew=0.25, color=COL["dep"])
        yt.append(base + (len(lanes) - 1) / 2)
        yl.append(day.strftime("%d/%m"))
    ax.set_yticks(yt)
    ax.set_yticklabels(yl)
    ax.set_xlim(0, 24)
    ax.set_xticks(range(0, 25, 3))
    ax.set_xlabel("time of day (site clock, h)")
    ax.set_ylim(-1, len(days) * (len(lanes) + 1.2) - 0.5)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    h = [Line2D([], [], ls="", marker="|", color=COL["dep"], label="Intrusion, deployed"),
         Line2D([], [], ls="", marker="|", color=COL["Intr"], label="Intrusion, replay"),
         Line2D([], [], ls="", marker="|", color=COL["Helm"], label="Helmet, replay"),
         Line2D([], [], ls="", marker="|", color=COL["Fall"], label="Fall, replay"),
         Patch(fc="#dbe9f6", label="view A"), Patch(fc="#fde8d4", label="view B"),
         Patch(fc="white", ec="black", hatch="////", lw=0.4, label="substituted clock"),
         Patch(fc="#999999", label="gate never opened")]
    ax.legend(handles=h, ncol=8, loc="upper center", bbox_to_anchor=(0.5, 1.09), frameon=False,
              handlelength=1.0, columnspacing=0.8, fontsize=7)
    fig.tight_layout()
    save(fig, "f2_timeline.pdf")
    return {"segments": len(segs), "deployed_intrusion_plotted": len(dep)}


# ------------------------------------------------------------------ F3
def exsitu_frames():
    import cv2
    score = json.load(io.open(os.path.join(C.MEAS, "exsitu", "SCORE_X4_t0525.json"), encoding="utf-8"))
    pcs = score["results"]["extended"]["per_clip"]
    chosen, seen = [], set()
    for c in sorted(pcs, key=lambda c: c["clip_id"]):
        subj = c["clip_id"].split("/")[0]
        if c["tp"] == 1 and c["fp"] == 0 and c["repeat"] == 0 and subj not in seen and len(chosen) < 3:
            chosen.append(c["clip_id"])
            seen.add(subj)
    out = []
    preds = EXSITU_DATA + "/preds_x4_t0525"
    for cid in chosen:
        stem = cid.replace("/", "_")
        rows = [r for r in csv.DictReader(io.open(os.path.join(preds, stem + ".csv"), encoding="utf-8"))
                if r["checker"] == "FallChecker"]
        assert len(rows) == 1, (cid, len(rows))
        subj, kind, num = cid.split("/")
        cap = cv2.VideoCapture(os.path.join(GMD, subj.replace("_", " "), kind, num + ".mp4"))
        nfr = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        # an alert can be stamped with the index one past the last frame (end-of-clip
        # flush); the frame shown is then the last decodable one, and the log says so
        fi = min(int(rows[0]["frame_idx"]), nfr - 1)
        cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
        ok, f = cap.read()
        cap.release()
        assert ok, cid
        out.append({"img": cv2.cvtColor(f, cv2.COLOR_BGR2RGB),
                    "label": "GMDCSA24 %s/%s/%s\nFall alert, $\\theta$=0.525, conf %.2f (TP)" % (
                        subj.replace("Subject_", "S"), kind, num, float(rows[0]["confidence"])),
                    "src": "GMDCSA24 (CC BY 4.0) %s alert frame_idx %s, shown frame %d of %d" % (cid, rows[0]["frame_idx"], fi, nfr)})
    cap = cv2.VideoCapture(EXSITU_DATA + "/furg/barbecue.mp4")
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.set(cv2.CAP_PROP_POS_FRAMES, n // 2)
    ok, f = cap.read()
    cap.release()
    out.append({"img": cv2.cvtColor(f, cv2.COLOR_BGR2RGB),
                "label": "FURG barbecue (fire in GT)\nno SmokeFire alert: coverage void",
                "src": "FURG Fire (CC0-1.0) barbecue frame %d" % (n // 2)})
    return out


def approved_insitu():
    p = os.path.join(C.TIM, "03_Dossier", "FRAME_APPROVAL.md")
    log = json.load(io.open(os.path.join(FIG, "_review", "f3_insitu_log.json"), encoding="utf-8"))
    ok = set()
    if os.path.exists(p):
        txt = io.open(p, encoding="utf-8").read()
        ok = set(re.findall(r"APPROVED\s+([0-9a-f]{64})", txt))
    res = []
    for im in log["images"]:
        path = os.path.join(C.TIM, "02_Manuscript", im["png"])
        sha = hashlib.sha256(open(path, "rb").read()).hexdigest()
        res.append(dict(im, approved=(sha in ok and sha == im["sha256"]), path=path))
    return res


def f3():
    import matplotlib.image as mpimg
    top = exsitu_frames()
    bot = approved_insitu()
    fig, axs = plt.subplots(2, 4, figsize=(TWO, 3.0))
    for i, t in enumerate(top):
        axs[0, i].imshow(t["img"])
        axs[0, i].set_title(t["label"], fontsize=7)
    for i in range(4):
        a = axs[1, i]
        if i < len(bot) and bot[i]["approved"]:
            b = bot[i]
            img = mpimg.imread(b["path"])          # the approved PNG, read-only; overlays are drawn on the axes
            a.imshow(img)
            h_, w_ = img.shape[0], img.shape[1]
            # faint field-of-view frame, drawn at assembly (not part of the approved PNG)
            a.add_patch(Rectangle((1, 1), w_ - 3, h_ - 3, fc="none", ec="#bbbbbb", lw=0.6, ls=(0, (3, 2))))
            # site-clock timestamp = segment start (from its name) + alert offset
            seg = b["segment"]
            hh, mm = int(seg.split("_")[2][:2]), int(seg.split("_")[2][2:4])
            tsec = hh * 3600 + mm * 60 + int(round(b["t_alert_s"]))
            stamp = "%s/%s %02d:%02d:%02d" % (seg.split("_")[1][6:8], seg.split("_")[1][4:6],
                                               (tsec // 3600) % 24, (tsec // 60) % 60, tsec % 60)
            ch = b["checker"].replace("Checker", "")
            a.text(0.03, 0.95, "%s replay alert\nconf %.2f\n%s" % (ch, b["confidence"], stamp),
                   transform=a.transAxes, ha="left", va="top", fontsize=7, color="#333333")
            a.set_title({"IntrusionChecker": "in situ: Intrusion",
                         "HelmetChecker": "in situ: Helmet",
                         "FallChecker": "in situ: Fall (non-body fragments)"}[b["checker"]], fontsize=7)
        elif i < len(bot):
            a.add_patch(Rectangle((0, 0), 1, 1, fc="#eeeeee", ec="#999999", transform=a.transAxes))
            a.text(0.5, 0.5, "in-situ silhouette\n(%s)\nPENDING AUTHOR REVIEW" % bot[i]["checker"].replace("Checker", ""),
                   ha="center", va="center", fontsize=7, transform=a.transAxes)
        else:
            a.set_visible(False)
    for a in axs.ravel():
        a.set_xticks([])
        a.set_yticks([])
    fig.tight_layout(pad=0.4)
    save(fig, "f3_frames.pdf")
    return {"exsitu": [t["src"] for t in top],
            "insitu": [{"png": b["png"], "approved": b["approved"]} for b in bot]}


def s_exsitu_more():
    """Supplement S8: every other GMDCSA24 true positive at theta = 0.525 (the
    three in F3 are the first TP clip of subjects 1-3; these are the rest)."""
    import cv2
    score = json.load(io.open(os.path.join(C.MEAS, "exsitu", "SCORE_X4_t0525.json"), encoding="utf-8"))
    pcs = sorted(score["results"]["extended"]["per_clip"], key=lambda c: c["clip_id"])
    tps = [c["clip_id"] for c in pcs if c["tp"] >= 1]
    first = {}
    for cid in tps:
        first.setdefault(cid.split("/")[0], cid)
    shown_in_f3 = [first[s] for s in sorted(first)][:3]
    rest = [c for c in tps if c not in shown_in_f3]
    fig, axs = plt.subplots(2, 3, figsize=(TWO, 3.1))
    for a, cid in zip(axs.ravel(), rest):
        stem = cid.replace("/", "_")
        rows = [r for r in csv.DictReader(io.open(os.path.join(EXSITU_DATA + "/preds_x4_t0525", stem + ".csv"),
                                                  encoding="utf-8")) if r["checker"] == "FallChecker"]
        subj, kind, num = cid.split("/")
        cap = cv2.VideoCapture(os.path.join(GMD, subj.replace("_", " "), kind, num + ".mp4"))
        nfr = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.set(cv2.CAP_PROP_POS_FRAMES, min(int(rows[0]["frame_idx"]), nfr - 1))
        ok, f = cap.read()
        cap.release()
        a.imshow(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
        a.set_title("%s/%s/%s, conf %.2f" % (subj.replace("Subject_", "S"), kind, num, float(rows[0]["confidence"])),
                    fontsize=7)
    for a in axs.ravel():
        a.set_xticks([])
        a.set_yticks([])
    fig.tight_layout(pad=0.4)
    save(fig, "s_exsitu_more.pdf")
    return {"tp_clips": tps, "in_f3": shown_in_f3, "here": rest}


# ------------------------------------------------------------------ F4
def f4():
    p3, p7, tn = tc("p3_identified_set.json"), tc("p7_decision_map.json"), tc("theory_numbers.json")
    th = sorted(p3["by_theta"], key=float)
    x = np.array([float(t) for t in th])
    demo = p3["by_theta"]["0.525"]
    assert "%.4f" % demo["H_plugin"][0] == tn["macros"]["IdentifiedSetLo"]
    assert "%.4f" % demo["CS95"][1] == tn["macros"]["IdentifiedSetConfHi"]
    fig, (a, b) = plt.subplots(2, 1, figsize=(ONE, 3.6), gridspec_kw={"height_ratios": [1.35, 1]}, sharex=True)
    off = 0.008
    for i, t in enumerate(th):
        r = p3["by_theta"][t]
        a.plot([x[i] - off] * 2, r["wilson95"], color="black", lw=1.0)
        a.plot(x[i] - off, r["cov_B"], "o", ms=2.5, color="black")
        a.plot([x[i] + off] * 2, r["CS95"], color=COL["Fall"], lw=0.8)
        a.plot([x[i] + off] * 2, r["H_plugin"], color=COL["Fall"], lw=3.0, solid_capstyle="butt")
    a.plot([], [], "o-", color="black", ms=2.5, label="COV$(B)$, Wilson 95 %")
    a.plot([], [], color=COL["Fall"], lw=3.0, label="identified set of COV$(S)$")
    a.plot([], [], color=COL["Fall"], lw=0.8, label="95 % confidence set for it")
    a.set_ylabel("fall coverage")
    a.set_ylim(0, 0.8)
    a.legend(loc="upper right", frameon=False)
    a.text(0.40, 0.60, "band $\\rho\\in[%s, %s]$; no band: $[0,1]$" % (tn["macros"]["RhoLo"], tn["macros"]["RhoHi"]),
           transform=a.transAxes, fontsize=7)
    B = 1.0
    for r in p7["rows"]:
        if r["far"] is None:
            b.text(r["theta"], 0.15, "n.i.", ha="center", fontsize=7, color="#777777")
            continue
        lo, hi = r["far"]["ci95"]
        b.plot([r["theta"]] * 2, [lo, hi], color="black", lw=1.0)
        b.plot(r["theta"], r["far"]["rate"], "o", ms=2.5, color="black")
        b.add_patch(Rectangle((r["theta"] - 0.012, r["far"]["rate"]), 0.024, r["guard_band_w"],
                              fc="#cccccc", ec="none", alpha=0.6))
    b.axhline(B, color=COL["Fall"], lw=0.8, ls="--")
    b.text(0.302, B + 0.06, "example budget $B$ = 1 h$^{-1}$", fontsize=7, color=COL["Fall"])
    b.set_ylabel("Fall FAR (h$^{-1}$)")
    b.set_xlabel("operating point $\\theta$")
    b.set_xticks(x)
    b.set_ylim(0, 2.0)
    for ax_ in (a, b):
        for s in ("top", "right"):
            ax_.spines[s].set_visible(False)
    fig.tight_layout(pad=0.6)
    save(fig, "f4_identified_sets.pdf")


# ------------------------------------------------------------------ supplement
def s_pi_hist():
    simple = np.load(os.path.join(TC, "p6_rates_simple.npy"))
    strat = np.load(os.path.join(TC, "p6_rates_stratified.npy"))
    p6, p6s = tc("p6_prediction_interval.json"), tc("p6_stratified.json")
    fig, ax = plt.subplots(figsize=(ONE, 2.0))
    bins = np.linspace(0, 6, 61)
    ax.hist(simple, bins=bins, histtype="step", color="black", label="simple random 8 segments")
    ax.hist(strat, bins=bins, histtype="step", color=COL["Fall"], label="registered stratified draw")
    ax.axvline(p6["observed_d5s_oos"], color="#555555", ls=":", lw=0.9, label="verification, 1.7538 h$^{-1}$")
    ax.axvline(p6["pi95_8seg"][1], color="black", lw=0.6, ls="--", label="PI$_{95}$ upper, simple")
    ax.axvline(p6s["universes"]["conditional"]["pi95"][1], color=COL["Fall"], lw=0.6, ls="--",
               label="PI$_{95}$ upper, stratified")
    ax.set_yscale("log")
    ax.set_xlabel("Fall alert rate of an 8-segment sample (h$^{-1}$), $\\theta$ = 0.525")
    ax.set_ylabel("replicates (of 20 000)")
    ax.legend(frameon=False, loc="upper right")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout(pad=0.6)
    save(fig, "s_pi_hist.pdf")


def s_n_contour():
    z = 1.959963984540054
    w = np.linspace(0.04, 0.35, 120)
    p = np.linspace(0.05, 0.95, 120)
    Wg, Pg = np.meshgrid(w, p)
    # smallest N with Wilson half-width <= w, solved numerically per cell
    N = np.zeros_like(Wg)
    for i in range(Wg.shape[0]):
        for j in range(Wg.shape[1]):
            # real-valued N by bisection (half-width decreases in N): smooth contours;
            # the integer requirement is the ceiling of this value
            lo_, hi_ = 0.5, 5000.0
            for _ in range(60):
                n = (lo_ + hi_) / 2
                den = 1 + z * z / n
                h = z * np.sqrt(Pg[i, j] * (1 - Pg[i, j]) / n + z * z / (4 * n * n)) / den
                lo_, hi_ = (lo_, n) if h <= Wg[i, j] else (n, hi_)
            N[i, j] = hi_
    fig, ax = plt.subplots(figsize=(ONE, 2.4))
    cs = ax.contour(Wg, Pg, N, levels=[5, 10, 21, 36, 60, 93, 200, 381], colors="black", linewidths=0.6)
    ax.clabel(cs, fmt="%d", fontsize=7)
    ax.set_xlabel("required Wilson half-width $w$")
    ax.set_ylabel("site coverage $p$")
    ax.set_title("site events $N^+$ needed (95 %)", fontsize=8)
    fig.tight_layout(pad=0.6)
    save(fig, "s_n_contour.pdf")


def main():
    want = sys.argv[1:] or ["f1", "f2", "f3", "f4", "s1", "s2", "s3"]
    info = {}
    fns = {"f1": f1, "f2": f2, "f3": f3, "f4": f4, "s1": s_pi_hist, "s2": s_n_contour, "s3": s_exsitu_more}
    for k in want:
        info[k] = fns[k]()
    # merge with the existing log: a partial run (e.g. only f2) must not erase the
    # F3 entries that check_figures.py verifies against FRAME_APPROVAL.md
    logp = os.path.join(FIG, "figures_alpha_log.json")
    log = json.load(io.open(logp, encoding="utf-8")) if os.path.exists(logp) else {}
    log.update({k: v for k, v in info.items() if v})
    io.open(logp, "w", encoding="utf-8", newline="\n").write(json.dumps(log, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
