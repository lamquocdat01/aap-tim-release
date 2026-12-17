#!/usr/bin/env python3
"""Site-2 unblinding (prompt 17-12 item 5). Runs the frozen pipeline once, in the registered order, and writes
UNBLIND_LOG.md. Refuses to start unless: xcheck 5/5, frozen hashes OK, author labels sealed hash OK, replay 1344/1344 OK."""
import csv, datetime as dt, hashlib, io, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); R3 = os.path.dirname(HERE); TIM = os.path.dirname(R3)
AN = os.path.join(R3, "analysis"); D = r"<private site-2 data>\site2_compute"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
now = lambda: dt.datetime.now().astimezone().isoformat(timespec="seconds")
P = dict(manifest=D + r"\manifest\manifest_site2_corpus.csv", dump=D + r"\db\Active_AI_final_20261213.dump",
         logs=D + r"\logs\logs", replay=D + r"\replay_sealed\m2_site2", items=D + r"\sample\items.csv",
         ref=D + r"\ref\ref_labels.csv", key=D + r"\author\author_key.csv", lab=D + r"\author\author_labels.csv")
L = []
def need(name, ok, info=""):
    L.append("- %s: **%s** %s" % (name, "PASS" if ok else "FAIL", info)); print(L[-1])
    if not ok: sys.exit("precondition failed: " + name)
x = io.open(os.path.join(HERE, "xcheck.log"), encoding="utf-8").read()
need("D12 cross-check", "XCHECK END equal=5/5" in x)
bad = n = 0
for f in ("PREREG_SITE2_ADDENDUM3_FREEZE.sha256", "PREREG_SITE2_ADDENDUM3_D11.sha256"):
    for ln in io.open(os.path.join(TIM, "00_Plan", f), encoding="utf-8"):
        m = re.match(r"([0-9a-f]{64}) \*(.+)", ln.strip())
        if m and not m.group(2).startswith(("ORIN:", "TORCH:")):
            n += 1; bad += sha(os.path.join(TIM, m.group(2))) != m.group(1)
need("frozen code hashes (laptop)", bad == 0, "%d files" % n)
need("corpus manifest", sha(P["manifest"]).startswith("89a38522001749ec"))
need("author labels seal", sha(P["lab"]) == "8c006c0a1d76dc543e8f5341c249c958d000b1345803d225d8378ef7a0d96b6a")
need("sample/reference seals", sha(P["items"]).startswith("c1eae5a3") and sha(P["ref"]).startswith("5e556743"))
bad = n = 0
for ln in io.open(D + r"\replay_sealed\SHA256SUMS", encoding="utf-8"):
    h, p = ln.split(None, 1); n += 1; bad += sha(os.path.join(D, "replay_sealed", p.strip().lstrip("*"))) != h
need("sealed replay", bad == 0 and n == 1344, "%d files" % n)
if "--go" not in sys.argv: sys.exit("preconditions only; add --go to unblind")
t0 = now(); C = []
def run(script, *a):
    cmd = [sys.executable, os.path.join(AN, script)] + list(a); t = now()
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    C.append((t, " ".join([script] + [('"%s"' % z if " " in z else z) for z in a]), r.returncode)); print(script, r.returncode, r.stdout[-1500:], r.stderr[-1500:])
    if r.returncode: sys.exit("STOP: %s rc=%d" % (script, r.returncode))
o = lambda f: os.path.join(HERE, f)
run("c5_site2_pipeline.py", "--manifest", P["manifest"], "--logdir", P["logs"], "--dump", P["dump"], "--out", o("c5_site2.json"))
c = json.load(open(o("c5_site2.json"))); rt = {k: v["alerts"] for k, v in c["alert_rates_cam1"].items()}
live = {"IntrusionChecker": rt.get("intrusion", 0), "HelmetChecker": rt.get("no_helmet", 0), "FallChecker": rt.get("fall_detected", 0),
        "SmokeFireChecker": sum(rt.get(k, 0) for k in ("smoke", "fire", "smoke_fire"))}
json.dump(live, open(o("live_counts.json"), "w"), indent=1)
run("c6_site2_analysis.py", "--replay", P["replay"], "--c5", o("c5_site2.json"), "--logdir", P["logs"], "--live", o("live_counts.json"), "--out", o("c6_site2.json"))
run("c7_site2_rates.py", "--c5", o("c5_site2.json"), "--logdir", P["logs"], "--dump", P["dump"], "--replay", P["replay"], "--out", o("c7_site2.json"))
run("ref_agree_site2.py", "score", "--items", P["items"], "--ref", P["ref"], "--out", o("ref_score.json"))
run("author_ir_sample.py", "score", "--key", P["key"], "--labels", P["lab"], "--out", o("author_H.json"))
with io.open(os.path.join(R3, "UNBLIND_LOG.md"), "w", encoding="utf-8", newline="\n") as f:
    f.write("# UNBLIND_LOG — site 2\n\nOpened %s, finished %s (+07). Runner `site2_results/run_unblind.py` sha256 `%s`.\n\n## Preconditions\n%s\n\n" % (t0, now(), sha(os.path.abspath(__file__)), "\n".join(L)))
    f.write("## Inputs\n| input | path | sha256 |\n|---|---|---|\n")
    for k, p in P.items():
        f.write("| %s | `%s` | %s |\n" % (k, p, "`%s`" % sha(p) if os.path.isfile(p) else ("SHA256SUMS `%s`" % sha(D + r"\replay_sealed\SHA256SUMS") if k == "replay" else "directory")))
    for r, _, fs in os.walk(P["logs"]):
        for z in fs:
            if z in ("inject.log", "watchdog.log", "metrics_minute.csv", "b8.log"): f.write("| logs/%s | | `%s` |\n" % (z, sha(os.path.join(r, z))))
    f.write("\n## Commands (python %s, cwd any; scripts in `analysis/`)\n" % sys.version.split()[0])
    for t, c_, rc in C: f.write("- %s rc=%d `%s`\n" % (t, rc, c_))
    f.write("\n## Outputs (`site2_results/`)\n")
    for z in ("c5_site2.json", "live_counts.json", "c6_site2.json", "c7_site2.json", "ref_score.json", "author_H.json"): f.write("- `%s` `%s`\n" % (z, sha(o(z))))
print("UNBLIND done")
