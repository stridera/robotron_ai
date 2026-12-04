#!/usr/bin/env python3
"""missile_screen.py - paired single-wave screen summary: deaths, missile deaths, score, rescues and the lives economy (stdlib only).

  python3 tools/mamelab/missile_screen.py DIR [DIR ...] [--md] [--json out.json]

DIR = a run_ab.py result directory of a start-wave episode run with two arms (A first, e.g. base, then B). Only trials
present and valid in BOTH arms count, so an arm A reused from a bigger base cell is cut to the B trials. Per directory
(wave cell) it prints, for the wave that was played: episodes, deaths per episode of A and B, the paired B - A difference
with a 95% bootstrap interval (trials resampled), cruise-missile deaths per episode (killer = nearest non-family entity at
the death, walllog), score per episode, rescue-bonus events per episode (family rescued) and the lives economy per episode
(score / 25000 - deaths; positive = more lives gained than spent) for A, B and its paired B - A difference with interval.
"""
import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wave_stats  # noqa: E402

LIFE = 25000.0


def boot(vals, n=4000, seed=2084):
    k = len(vals)
    m = sum(vals) / k
    rng = random.Random(seed)
    bs = sorted(sum(vals[rng.randrange(k)] for _ in range(k)) / k for _ in range(n))
    return m, bs[int(0.025 * n)], bs[int(0.975 * n) - 1]


def load(directory):
    d = Path(directory)
    man = json.loads((d / "manifest.json").read_text())
    names, prefix = man["names"], man["prefix"]
    arms = {n: {} for n in names}
    for ln in (d / "episodes.jsonl").read_text().splitlines():
        e = json.loads(ln)
        if not e.get("valid"):
            continue
        g = wave_stats.load_game(d, prefix, e["arm"], e["port"])
        stem = d / f"{prefix}_{e['arm']}_{e['port']}"
        try:
            rows = [json.loads(x) for x in stem.with_suffix(".jsonl").read_text().splitlines() if x.strip()]
        except OSError:
            continue
        if g is None or not rows:
            continue
        r = rows[0]                                  # one-wave episodes: the first (and only) row is the played wave
        arms[e["arm"]][e["trial"]] = dict(deaths=r["deaths"], score=r["score"], rescues=r["rescues"], wave=r["wave"],
                                          missile=g[r["wave"]]["killers"].get("CruiseMissile", 0) if r["wave"] in g else 0)
    return names, arms, man


def summarize(directory):
    names, arms, man = load(directory)
    a, b = arms[names[0]], arms[names[1]]
    ts = sorted(a.keys() & b.keys())
    if not ts:
        return None
    col = lambda arm, f: [f(arm[t]) for t in ts]                       # noqa: E731
    econ = lambda r: r["score"] / LIFE - r["deaths"]                  # noqa: E731
    out = dict(directory=str(directory), wave=a[ts[0]]["wave"], n=len(ts), act=man.get("act_frames"), names=names)
    for key, f in (("deaths", lambda r: r["deaths"]), ("missile", lambda r: r["missile"]), ("score", lambda r: r["score"]),
                   ("rescues", lambda r: r["rescues"]), ("econ", econ)):
        xa, xb = col(a, f), col(b, f)
        out[key] = dict(a=sum(xa) / len(ts), b=sum(xb) / len(ts), diff=boot([y - x for x, y in zip(xa, xb)]))
    return out


def fmt(s):
    d, m, sc, rs, ec = (s[k] for k in ("deaths", "missile", "score", "rescues", "econ"))
    ci = lambda t: f"{t[0]:+.3f} [{t[1]:+.3f}, {t[2]:+.3f}]"           # noqa: E731
    return (f"W{s['wave']} ACT {s['act']} n={s['n']}: deaths/ep {d['a']:.2f} -> {d['b']:.2f}  diff {ci(d['diff'])} | "
            f"missile deaths/ep {m['a']:.2f} -> {m['b']:.2f} {ci(m['diff'])} | score/ep {sc['a']:.0f} -> {sc['b']:.0f} "
            f"{sc['diff'][0]:+.0f} [{sc['diff'][1]:+.0f}, {sc['diff'][2]:+.0f}] | rescues/ep {rs['a']:.2f} -> {rs['b']:.2f} "
            f"{ci(rs['diff'])} | economy/ep {ec['a']:+.3f} -> {ec['b']:+.3f}  diff {ci(ec['diff'])}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--json")
    a = ap.parse_args()
    res = []
    for d in a.dirs:
        s = summarize(d)
        if s is None:
            print(f"{d}: no paired episodes yet")
            continue
        res.append(s)
        print(fmt(s) + f"   [{d}]")
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
