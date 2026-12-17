#!/usr/bin/env python3
r"""Fig. 3 (f3_frames.pdf) re-laid out for ONE column (3.5 in), same frames and masks.

The two-column F3 was drawn by scripts/make_figures_alpha.py f3() (2 x 4 grid,
7.16 in). That function cannot be re-run as is: its ex-situ source videos
(<ex-situ data>) are no longer on this machine, and they would in any case
be re-decoded. So this script keeps every image EXACTLY:

  ex-situ (top row)  the four rasters embedded in the approved two-column
                     F3 PDF (02_Manuscript/figures/f3_frames.pdf, SHA-256
                     checked), copied pixel for pixel and embedded unresampled
                     (interpolation "none"); no crop, no swap. Their titles are
                     read from the same PDF's text and shortened; the clip ids
                     are checked against figures_alpha_log.json.
  in-situ (bottom)   make_figures_alpha.approved_insitu() itself -- the PNGs
                     whose SHA-256 is APPROVED in 03_Dossier/FRAME_APPROVAL.md
                     (frame HOM_20260827_1800/10239 is REJECTED and refused
                     here as well), drawn whole with the same faint
                     field-of-view frame; the overlay text (channel, conf,
                     site-clock time, computed as f3() computes it) moves
                     into the panel title so it cannot cover a hull.

    python -B fig3_onecol.py <out.pdf>     # default: 07_Resubmit3/src/figures/f3_frames.pdf
"""
import io
import json
import hashlib
import os
import re
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
R3 = os.path.dirname(HERE)
TIM = os.path.dirname(R3)
sys.path.insert(0, os.path.join(TIM, "scripts"))
import make_figures_alpha as MF  # noqa: E402

import matplotlib.image as mpimg  # noqa: E402
import numpy as np  # noqa: E402
import pymupdf  # noqa: E402

plt = MF.plt
Rectangle = MF.Rectangle
TWO_COL = os.path.join(TIM, "02_Manuscript", "figures", "f3_frames.pdf")
TWO_COL_SHA = "ea1026c6f6efea7a26d8a77e9c66de02d8c0283e898cf33bed40a0c4a091a45a"   # = src/figures/f3_frames.pdf before the page cut
LOG = os.path.join(TIM, "02_Manuscript", "figures", "figures_alpha_log.json")
REJECTED = ("HOM_20260827_1800", 10239)
OUT = os.path.join(R3, "src", "figures", "f3_frames.pdf")
FS = 6.5


def sha256(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def exsitu_from_pdf():
    if sha256(TWO_COL) != TWO_COL_SHA:
        raise SystemExit("REFUSING: two-column F3 is not the approved one (sha mismatch)")
    doc = pymupdf.open(TWO_COL)
    pg = doc[0]
    top = []
    for im in pg.get_images(full=True):
        xref = im[0]
        rect = pg.get_image_rects(xref)[0]
        if rect.y0 < pg.rect.height / 2 and im[5] == "DeviceRGB":
            pix = pymupdf.Pixmap(doc, xref)
            assert pix.n == 3 and not pix.alpha, (xref, pix.n, pix.alpha)
            arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.w, pix.n).copy()
            top.append((rect.x0, rect, arr, xref))
    top.sort(key=lambda t: t[0])
    assert len(top) == 4, len(top)
    # titles: the text lines above each image
    lines = []
    for b in pg.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            s = "".join(sp["text"] for sp in ln["spans"])
            lines.append((ln["bbox"][0], ln["bbox"][1], ln["bbox"][2], s))
    out = []
    for x0, rect, arr, xref in top:
        mine = sorted((y, s) for lx0, y, lx1, s in lines
                      if y < rect.y0 and (lx0 + lx1) / 2 > rect.x0 and (lx0 + lx1) / 2 < rect.x1)
        txt = " | ".join(s for _, s in mine)
        out.append({"img": arr, "xref": xref, "printed_title": txt,
                    "pixel_sha256": hashlib.sha256(arr.tobytes()).hexdigest()})
    log = json.load(io.open(LOG, encoding="utf-8"))["f3"]["exsitu"]
    for e, src in zip(out, log):
        m = re.search(r"GMDCSA24 S(\d)/(\w+)/(\d+)", e["printed_title"])
        if m:
            assert "Subject_%s/%s/%s" % m.groups() in src, (e["printed_title"], src)
            conf = re.search(r"conf ([0-9.]+) \((TP)\)", e["printed_title"])
            # "GMDCSA24" and theta are in the caption
            e["title"] = "S%s/%s/%s\nconf %s (%s)" % (m.group(1), m.group(2), m.group(3), conf.group(1), conf.group(2))
        else:
            assert "FURG" in e["printed_title"] and "FURG" in src, (e["printed_title"], src)
            assert "no SmokeFire alert" in e["printed_title"], e["printed_title"]
            e["title"] = "FURG barbecue\nno SmokeFire alert"
        e["source"] = src
    return out


def insitu():
    bot = MF.approved_insitu()
    assert len(bot) == 3 and all(b["approved"] for b in bot), [(b["png"], b["approved"]) for b in bot]
    for b in bot:
        assert (b["segment"], b["frame_idx"]) != REJECTED, "rejected frame"
        assert MF.hashlib.sha256(open(b["path"], "rb").read()).hexdigest() == b["sha256"]
    return bot


def stamp(b):
    """f3()'s site-clock timestamp: segment start + alert offset."""
    seg = b["segment"]
    hh, mm = int(seg.split("_")[2][:2]), int(seg.split("_")[2][2:4])
    tsec = hh * 3600 + mm * 60 + int(round(b["t_alert_s"]))
    return "%s/%s %02d:%02d:%02d" % (seg.split("_")[1][6:8], seg.split("_")[1][4:6],
                                     (tsec // 3600) % 24, (tsec // 60) % 60, tsec % 60)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else OUT
    top, bot = exsitu_from_pdf(), insitu()
    W = MF.ONE
    gx = 0.04                                   # horizontal gap (in)
    w1 = (W - 3 * gx) / 4
    h1 = w1 * top[0]["img"].shape[0] / top[0]["img"].shape[1]
    imgs = [mpimg.imread(b["path"]) for b in bot]
    w2 = (W - 2 * gx) / 3
    h2 = w2 * imgs[0].shape[0] / imgs[0].shape[1]
    tt = 2 * FS * 1.25 / 72 + 0.03             # two title lines + pad (in)
    H = tt + h1 + 0.06 + tt + h2 + 0.01
    fig = plt.figure(figsize=(W, H))

    def ax_at(x, y, w, h):
        return fig.add_axes([x / W, y / H, w / W, h / H])
    y1 = H - tt - h1
    for i, t in enumerate(top):
        a = ax_at(i * (w1 + gx), y1, w1, h1)
        a.imshow(t["img"], interpolation="none")
        a.set_title(t["title"], fontsize=FS, pad=1.5, linespacing=1.1)
    y2 = 0.01
    for i, (b, img) in enumerate(zip(bot, imgs)):
        a = ax_at(i * (w2 + gx), y2, w2, h2)
        a.imshow(img, interpolation="none")
        h_, w_ = img.shape[0], img.shape[1]
        a.add_patch(Rectangle((1, 1), w_ - 3, h_ - 3, fc="none", ec="#bbbbbb", lw=0.6, ls=(0, (3, 2))))
        # "in situ" is in the caption ("Bottom: in-situ replay alerts")
        ch = {"IntrusionChecker": "Intrusion", "HelmetChecker": "Helmet",
              "FallChecker": "Fall (non-body fragments)"}[b["checker"]]
        a.set_title("%s\nconf %.2f, %s" % (ch, b["confidence"], stamp(b)), fontsize=FS, pad=1.5, linespacing=1.1)
    for a in fig.axes:
        a.set_xticks([])
        a.set_yticks([])
    fig.savefig(out, metadata=MF.META)
    plt.close(fig)
    # post-check: every embedded image is the source pixel array (matplotlib stores
    # rasters bottom-up and flips them back with the image matrix, hence [::-1])
    doc = pymupdf.open(out)
    emb = []
    for im in doc[0].get_images(full=True):
        pix = pymupdf.Pixmap(doc, im[0])
        if pix.n != 3:
            pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
        emb.append(np.frombuffer(pix.samples, np.uint8).reshape(pix.h, pix.w, 3))
    assert len(emb) == 7, len(emb)
    for t, e in zip(top, emb[:4]):
        assert np.array_equal(t["img"], e[::-1]), "ex-situ raster changed"
    from PIL import Image
    for b, e in zip(bot, emb[4:]):
        p = np.asarray(Image.open(b["path"]).convert("RGB"))
        assert np.array_equal(p, e[::-1]), "in-situ mask changed: " + b["png"]
    print("post-check: 4 ex-situ rasters = approved two-column F3 pixels; 3 in-situ = APPROVED PNG pixels")
    info = {"out": out, "size_in": [W, round(H, 3)], "two_column_source": TWO_COL, "two_column_sha256": TWO_COL_SHA,
            "exsitu": [{"source": t["source"], "pdf_xref": t["xref"], "pixel_sha256": t["pixel_sha256"],
                        "printed_title": t["printed_title"], "title": t["title"]} for t in top],
            "insitu": [{"png": b["png"], "sha256": b["sha256"], "approved": b["approved"], "segment": b["segment"],
                        "frame_idx": b["frame_idx"]} for b in bot]}
    io.open(os.path.join(HERE, "fig3_onecol_log.json"), "w", encoding="utf-8", newline="\n").write(
        json.dumps(info, indent=1, ensure_ascii=False))
    print("wrote", out, "(%.2f x %.2f in)" % (W, H))
    return 0


if __name__ == "__main__":
    sys.exit(main())
