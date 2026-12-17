#!/usr/bin/env python3
"""R2 fix round: redraw two figures and the sample table without touching frozen files.
- Fig. 1: scripts/make_figures_alpha.py f1 (footer label now "Table IV"), written to src/figures.
- Fig. S1: the frozen analysis/c1_sensitivity_fig.py, run from its source with k* rounded down in the legend.
- Sample tables: scripts/make_sample_table.py (column S/F), copied to src/tables.
"""
import io, math, os, shutil, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); R3 = os.path.dirname(H); T = os.path.dirname(R3); SRC = os.path.join(R3, "src")
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.join(T, "scripts"))
import make_figures_alpha as F
F.FIG = os.path.join(SRC, "figures"); F.f1()
p = os.path.join(R3, "analysis", "c1_sensitivity_fig.py"); s = io.open(p, encoding="utf-8").read()
for a, b in (('(lab, n, r["k_crit"][lv]))', '(lab, n, math.floor(100 * r["k_crit"][lv]) / 100))'),
             ('fig.savefig(os.path.join(HERE, "s_c1_sensitivity.png"), dpi=150)', ""), ('open(os.path.join(HERE, "c1_sensitivity_table.csv"), "w").write("\\n".join(rows) + "\\n")', "")):
    assert s.count(a) == 1, a; s = s.replace(a, b)
import matplotlib; matplotlib.rcdefaults()
exec(compile(s, p, "exec"), {"__file__": p, "__name__": "c1fig"})
import make_sample_table as ST
ST.OUT = tempfile.mkdtemp(); assert not ST.main()
for f in ("sample_table.tex", "sample_table_full.tex"):
    shutil.copy2(os.path.join(ST.OUT, f), os.path.join(SRC, "tables", f))
print("done")
