#!/usr/bin/env python3
r"""H1 checks, 17-12-2026, after unblinding (descriptive, outside the registration). Reads sealed inputs, changes none.

1. allocation of the 50-clip author sample (D11): cell sizes, quota, spill-over, redraw with the hashed seeds;
2. direction of the author/reference disagreements per cell, and split by item kind (alert / window): post hoc;
3. corpus boundary: the superseded v1 (last segment H2_<segment>, 337 valid) against the registered v2
   (H2_<segment>, 336 valid), from manifest_site2.csv.
Writes h1_checks.json (counts only, no item ids).
"""
import collections, csv, io, json, os, random

HERE = os.path.dirname(os.path.abspath(__file__)); B = "<private site-2 data>/site2_compute/"
R = lambda f: list(csv.DictReader(io.open(B + f, encoding="utf-8-sig", newline="")))
items = {r["item_id"]: r for r in R("sample/items.csv")}; ref = {r["item_id"]: r["ref_label"] for r in R("ref/ref_labels.csv")}
ir = {r["item_id"]: r for r in R("ref/ir_mode.csv")}; key = R("author/author_key.csv")
lab = {r["blind_id"]: r["label"].strip() for r in R("author/author_labels.csv")}
CELLS = [("day", "no_person"), ("day", "person"), ("night", "no_person"), ("night", "person")]
S = {c: sorted(i for i in items if (ir[i]["ir_mode"], ref[i]) == c) for c in CELLS}
quota = dict(zip(CELLS, (13, 13, 12, 12))); alloc = {c: min(quota[c], len(S[c])) for c in CELLS}; short = spill = 50 - sum(alloc.values())
while short:
    for c in CELLS:
        if short and alloc[c] < len(S[c]):
            alloc[c] += 1; short -= 1
pick = []
for k, c in enumerate(CELLS):
    pick += random.Random(20261216 + k).sample(S[c], alloc[c])
random.Random(20261217).shuffle(pick)
assert pick == [r["item_id"] for r in key], "redraw differs from the sealed key"
chroma = [float(r["chroma"]) for r in ir.values()]
out = {"allocation": {"%s|%s" % c: {"available": len(S[c]), "quota": quota[c], "drawn": alloc[c]} for c in CELLS}, "spill": spill, "redraw_equal": True,
       "chroma_ir_max": max(x for x in chroma if x < 1), "chroma_colour_min": min(x for x in chroma if x >= 1), "cells": {}, "by_kind": {}}
for c in CELLS:
    n = collections.Counter(lab[r["blind_id"]] for r in key if r["cell"] == "%s|%s" % c)
    out["cells"]["%s|%s" % c] = {"author_person": n["person"], "author_no_person": n["no_person"], "unsure": n["unsure"]}
for kind in ("alert", "window"):
    n = collections.Counter((r["ref_label"], lab[r["blind_id"]]) for r in key if r["kind"] == kind)
    out["by_kind"][kind] = {"n": sum(n.values()), "ref_person": n["person", "person"] + n["person", "no_person"], "ref_person_author_none": n["person", "no_person"],
                            "ref_none": n["no_person", "person"] + n["no_person", "no_person"], "ref_none_author_person": n["no_person", "person"]}
rows = [r for r in R("manifest/manifest_site2.csv") if r["file"] >= "H2_<segment>" and not r["file"].endswith("_1159.mp4")]
c5 = json.load(io.open(os.path.join(HERE, "c5_site2.json"), encoding="utf-8")); T = c5["exposure_h"]
bad = {"H2_<segment>.mp4", "H2_<segment>.mp4"}
assert {r["file"] for r in rows if r["interrupted"] == "y" and r["file"] <= "H2_<segment>.mp4"} == bad
def upto(last):
    v = [r for r in rows if r["file"] <= last and r["file"] not in bad]; return len(v), sum(float(r["duration_s"]) for r in v) / 3600
(n1, h1), (n2, h2) = upto("H2_<segment>.mp4"), upto("H2_<segment>.mp4")
out["boundary"] = {"v1_valid": n1, "v1_valid_h": h1, "v1_net_h": h1 - h2 + T, "v2_valid": n2, "v2_valid_h": h2, "v2_net_h": T, "segment_out": "H2_<segment>", "segment_h": h1 - h2}
json.dump(out, io.open(os.path.join(HERE, "h1_checks.json"), "w", encoding="utf-8"), indent=1); print(json.dumps(out, indent=1))
