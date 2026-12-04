#!/usr/bin/env python3
"""abreport.py - one-wave paired A/B summary for a run_ab.py start-wave result dir (stdlib only).

  python3 tools/mamelab/abreport.py <results dir> [--json out] [--no-trace]

Per wave and per arm: deaths per episode, score per episode, lives economy per episode (score / 25000 - deaths),
the paired differences with 95% bootstrap intervals over the trials both arms played (deaths: A - B, economy and
score: B - A, so a positive number is a gain of arm B), and, when the arms carry LAB_TRACE=1 traces, the share of
episodes with a death in the first 10 s, reversals per second and net displacement at 3 s of the opening
(tools/mamelab/signature.py).
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import signature      # noqa: E402
import wave_stats     # noqa: E402

EXTRA_MAN = 25000.0


def scores(directory, arm):
    """{trial: {wave: score}} from the per-game jsonl rows."""
    d = Path(directory)
    man = json.loads((d / "manifest.json").read_text())
    out = {}
    for ln in (d / "episodes.jsonl").read_text().splitlines():
        e = json.loads(ln)
        if not e.get("valid") or e["arm"] != arm:
            continue
        p = d / f"{man['prefix']}_{arm}_{e['port']}.jsonl"
        try:
            rows = [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
        except OSError:
            continue
        out[e["trial"]] = {r["wave"]: r["score"] for r in rows}
    return out


def mean(v):
    return sum(v) / len(v) if v else float("nan")


def pdiff(a, b, trials):
    """bootstrap of mean(b - a) over trials; a, b = {trial: value}."""
    v = [b[t] - a[t] for t in sorted(trials) if t in a and t in b]
    return signature.boot(v)


def fmt(m):
    return f"{m[0]:+.3f} [{m[1]:+.3f}, {m[2]:+.3f}]"


def report(directory, with_trace=True):
    names, arms = wave_stats.load_arms(directory)
    a, b = names[0], names[1]
    sc = {n: scores(directory, n) for n in names if n in arms}
    L, res = [], {}
    waves = sorted({w for g in arms[a].values() for w in g})
    for w in waves:
        row = {}
        for n in names:
            if n not in arms:
                continue
            tr = {t: g[w] for t, g in arms[n].items() if w in g}
            dth = {t: float(r["deaths"]) for t, r in tr.items()}
            scr = {t: float(sc[n][t][w]) for t in tr if t in sc[n] and w in sc[n][t]}
            eco = {t: scr[t] / EXTRA_MAN - dth[t] for t in scr}
            row[n] = dict(n=len(tr), deaths=dth, score=scr, eco=eco)
        L.append(f"wave {w}  ({directory})")
        for n, r in row.items():
            L.append(f"  {n:6s} n={r['n']:3d}  deaths/ep {mean(list(r['deaths'].values())):.3f}  score/ep {mean(list(r['score'].values())):8.0f}"
                     f"  economy/ep {mean(list(r['eco'].values())):+.3f}")
        if b in row and a in row:
            common = row[a]["deaths"].keys() & row[b]["deaths"].keys()
            dd = pdiff(row[b]["deaths"], row[a]["deaths"], common)        # A - B: positive = fewer deaths with B
            ee = pdiff(row[a]["eco"], row[b]["eco"], common)
            ss = pdiff(row[a]["score"], row[b]["score"], common)
            L.append(f"  paired n={len(common)}: deaths A-B {fmt(dd)}   economy B-A {fmt(ee)}   score B-A {ss[0]:+.0f} [{ss[1]:+.0f}, {ss[2]:+.0f}]")
            res[w] = dict(n=len(common), deaths_a=mean(list(row[a]['deaths'].values())), deaths_b=mean(list(row[b]['deaths'].values())),
                          dd=dd, eco=ee, score=ss)
        if with_trace:
            tr_res = {}
            for n in names:
                if n not in arms:
                    continue
                try:
                    start, resp, deaths = signature.analyse(directory, n, 150)
                except (OSError, KeyError):
                    continue
                keep = row[a]["deaths"].keys() & row[b]["deaths"].keys() if (a in row and b in row) else row[n]["deaths"].keys()
                start = [s for s in start if s["trial"] in keep]
                resp = [s for s in resp if s["trial"] in keep]
                deaths = [x for x in deaths if x.get("trial") in keep]
                if not start:
                    continue
                d10 = {s["trial"]: float(s["died10"]) for s in start}
                tr_res[n] = d10
                r3 = [s["rev3"] for s in start if s["rev3"] is not None]
                n3 = [s["net3"] for s in start if s["net3"] is not None]
                rs = [float(s["died10"]) for s in resp]
                dm = {m: sum(1 for x in deaths if x.get("mode") == m) for m in (0, 1, 2)}
                dtxt = f"  deaths by mode (none/breakout/evade) {dm[0]}/{dm[1]}/{dm[2]}" if dm[1] + dm[2] else ""
                L.append(f"  {n:6s} first 10 s: died {100 * mean(list(d10.values())):.0f}%  rev/s {mean(r3):.1f}  net3 {mean(n3):.0f} px (n={len(n3)})"
                         f"  respawns died10 {100 * mean(rs):.0f}% (n={len(rs)}){dtxt}")
                res.setdefault(w, {}).setdefault("trace", {})[n] = dict(died10=mean(list(d10.values())), rev=mean(r3), net3=mean(n3))
            if a in tr_res and b in tr_res:
                m = pdiff(tr_res[a], tr_res[b], tr_res[a].keys() & tr_res[b].keys())
                L.append(f"  died-in-first-10-s share B-A {m[0] * 100:+.1f} pts [{m[1] * 100:+.1f}, {m[2] * 100:+.1f}]")
    return "\n".join(L), res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--json", default=None)
    ap.add_argument("--no-trace", action="store_true")
    a = ap.parse_args()
    text, res = report(a.dir, not a.no_trace)
    print(text)
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1, default=list))


if __name__ == "__main__":
    main()
