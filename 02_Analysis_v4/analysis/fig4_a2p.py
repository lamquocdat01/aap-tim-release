#!/usr/bin/env python3
r"""Fig. 4 under A2': scripts/make_figures_alpha.py f4() with the P7 rows of
p7_a2p.json in place of p7_decision_map.json. make_figures_alpha.py is imported
(rcParams, colours, widths, save metadata) and NOT modified; f4() is re-stated
here line for line so that its P7 input and output folder can be changed.

    python -B fig4_a2p.py check  <out.pdf>   # A2 rows -> must render like the current F4
    python -B fig4_a2p.py full               # src/figures/f4_identified_sets.pdf, A2' rows
    python -B fig4_a2p.py split              # src/figures/f4_identified_sets.pdf (top panel only)
                                             # + src/figures/s_guard_band.pdf (bottom panel, A2')
"""
import io
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
R3 = os.path.dirname(HERE)
TIM = os.path.dirname(R3)
sys.path.insert(0, os.path.join(TIM, "scripts"))
import make_figures_alpha as MF  # noqa: E402

import numpy as np  # noqa: E402
plt = MF.plt
Rectangle = MF.Rectangle
OUTFIG = os.path.join(R3, "src", "figures")


def save(fig, path):
    fig.savefig(path, metadata=MF.META)
    plt.close(fig)
    print("wrote", path)


def sets_panel(a, p3, tn, th, x):
    off = 0.008
    for i, t in enumerate(th):
        r = p3["by_theta"][t]
        a.plot([x[i] - off] * 2, r["wilson95"], color="black", lw=1.0)
        a.plot(x[i] - off, r["cov_B"], "o", ms=2.5, color="black")
        a.plot([x[i] + off] * 2, r["CS95"], color=MF.COL["Fall"], lw=0.8)
        a.plot([x[i] + off] * 2, r["H_plugin"], color=MF.COL["Fall"], lw=3.0, solid_capstyle="butt")
    a.plot([], [], "o-", color="black", ms=2.5, label="COV$(B)$, Wilson 95 %")
    a.plot([], [], color=MF.COL["Fall"], lw=3.0, label="identified set of COV$(S)$")
    a.plot([], [], color=MF.COL["Fall"], lw=0.8, label="95 % confidence set for it")
    a.set_ylabel("fall coverage")
    a.set_ylim(0, 0.8)
    a.legend(loc="upper right", frameon=False)
    a.text(0.40, 0.60, "band $\\rho\\in[%s, %s]$; no band: $[0,1]$" % (tn["macros"]["RhoLo"], tn["macros"]["RhoHi"]),
           transform=a.transAxes, fontsize=7)


def far_panel(b, rows, x, ytop):
    B = 1.0
    for r in rows:
        if r["far"] is None:
            b.text(r["theta"], 0.15, "n.i.", ha="center", fontsize=7, color="#777777")
            continue
        lo, hi = r["far"]["ci95"]
        b.plot([r["theta"]] * 2, [lo, hi], color="black", lw=1.0)
        b.plot(r["theta"], r["far"]["rate"], "o", ms=2.5, color="black")
        b.add_patch(Rectangle((r["theta"] - 0.012, r["far"]["rate"]), 0.024, r["guard_band_w"],
                              fc="#cccccc", ec="none", alpha=0.6))
    b.axhline(B, color=MF.COL["Fall"], lw=0.8, ls="--")
    b.text(0.302, B + 0.06, "example budget $B$ = 1 h$^{-1}$", fontsize=7, color=MF.COL["Fall"])
    b.set_ylabel("Fall FAR (h$^{-1}$)")
    b.set_xlabel("operating point $\\theta$")
    b.set_xticks(x)
    b.set_ylim(0, ytop)


def despine(*axes):
    for ax_ in axes:
        for s in ("top", "right"):
            ax_.spines[s].set_visible(False)


def ytop_for(rows):
    """2.0 as in make_figures_alpha.f4(); raised in 0.2 steps when an upper limit would be cut off."""
    hi = max(r["far"]["ci95"][1] for r in rows if r["far"] is not None)
    return 2.0 if hi <= 1.9 else float(np.ceil(hi / 0.2) * 0.2 + 0.2)


def inputs(use_a2p):
    p3, tn = MF.tc("p3_identified_set.json"), MF.tc("theory_numbers.json")
    if use_a2p:
        d = json.load(io.open(os.path.join(HERE, "p7_a2p.json"), encoding="utf-8"))
        if d["verdict"] != "OK":
            raise SystemExit("REFUSING: p7_a2p.json verdict %s" % d["verdict"])
        rows = d["rows"]
    else:
        rows = MF.tc("p7_decision_map.json")["rows"]
    th = sorted(p3["by_theta"], key=float)
    x = np.array([float(t) for t in th])
    demo = p3["by_theta"]["0.525"]
    assert "%.4f" % demo["H_plugin"][0] == tn["macros"]["IdentifiedSetLo"]
    assert "%.4f" % demo["CS95"][1] == tn["macros"]["IdentifiedSetConfHi"]
    return p3, tn, rows, th, x


def full(path, use_a2p):
    p3, tn, rows, th, x = inputs(use_a2p)
    fig, (a, b) = plt.subplots(2, 1, figsize=(MF.ONE, 3.6), gridspec_kw={"height_ratios": [1.35, 1]}, sharex=True)
    sets_panel(a, p3, tn, th, x)
    far_panel(b, rows, x, ytop_for(rows))
    despine(a, b)
    fig.tight_layout(pad=0.6)
    save(fig, path)


def split():
    p3, tn, rows, th, x = inputs(True)
    # top panel alone, same width and the same panel height (3.6 in x 1.35 / 2.35 + axis labels)
    fig, a = plt.subplots(1, 1, figsize=(MF.ONE, 2.25))
    sets_panel(a, p3, tn, th, x)
    a.set_xlabel("operating point $\\theta$")
    a.set_xticks(x)
    despine(a)
    fig.tight_layout(pad=0.6)
    xlim = a.get_xlim()        # the bottom panel had this x-range through sharex
    save(fig, os.path.join(OUTFIG, "f4_identified_sets.pdf"))
    fig, b = plt.subplots(1, 1, figsize=(MF.ONE, 1.75))
    far_panel(b, rows, x, ytop_for(rows))
    b.set_xlim(*xlim)
    despine(b)
    fig.tight_layout(pad=0.6)
    save(fig, os.path.join(OUTFIG, "s_guard_band.pdf"))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "full"
    if mode == "check":
        full(sys.argv[2], use_a2p=False)
    elif mode == "full":
        full(os.path.join(OUTFIG, "f4_identified_sets.pdf"), use_a2p=True)
    elif mode == "split":
        split()
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
