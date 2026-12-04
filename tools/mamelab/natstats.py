#!/usr/bin/env python3
"""natstats.py - whole-game paired comparison over natural-game result dirs (stdlib only).

  python3 tools/mamelab/natstats.py DIR [DIR ...] [--arms base knob] [--band 1 999] [--boot 4000]

Pools the paired games (same trial in both arms) of one or more run_ab.py dirs (several dirs = several seed
chunks) and prints, per arm: games, mean max wave, waves played, deaths per wave, score per wave, NET (score / 25000
- deaths, per wave), rescues per wave; deaths per wave on waves whose number ends in 9 (the grunt waves 9 19 29 39)
against the rest; the share of in-play ticks on which evade acted (walllog counters bo_evade_ticks); and the paired
difference knob - base for NET, max wave and deaths per wave with a 95% bootstrap interval over games. --band
restricts the waves counted (default all waves); the wave-weighted aggregate matches ab_stats' definition.
"""
import argparse
import json
import random
import sys
from pathlib import Path

EXTRA_MAN = 25000.0


def games(d, arm):
    d = Path(d)
    man = json.loads((d / "manifest.json").read_text())
    pfx = man["prefix"]
    out = {}
    for ln in (d / "episodes.jsonl").read_text().splitlines():
        e = json.loads(ln)
        if not e.get("valid") or e["arm"] != arm:
            continue
        stem = d / f"{pfx}_{arm}_{e['port']}"
        try:
            rows = [json.loads(x) for x in stem.with_suffix(".jsonl").read_text().splitlines() if x.strip()]
        except OSError:
            continue
        ev = ticks = 0
        try:
            for x in Path(str(stem) + ".jsonl.walllog").read_text().splitlines():
                r = json.loads(x)
                if r["kind"] == "save":
                    ev += r["stats"].get("bo_evade_ticks", 0)
                elif r["kind"] == "game":
                    ticks += sum(v[0] for v in r["waves"].values())
        except OSError:
            pass
        out[(str(d), e["trial"])] = dict(rows=rows, ev=ev, ticks=ticks)
    return out


def agg(gs, keys, band):
    w = dth = sc = rs = 0
    d9 = w9 = dr = wr = 0
    for k in keys:
        for r in gs[k]["rows"]:
            if not band[0] <= r["wave"] <= band[1]:
                continue
            w += 1; dth += r["deaths"]; sc += r["score"]; rs += r.get("rescues", 0)
            if r["wave"] % 10 == 9:
                w9 += 1; d9 += r["deaths"]
            else:
                wr += 1; dr += r["deaths"]
    return dict(waves=w, deaths=dth, score=sc, resc=rs, d9=d9, w9=w9, dr=dr, wr=wr)


def net(a):
    return a["score"] / EXTRA_MAN / a["waves"] - a["deaths"] / a["waves"] if a["waves"] else float("nan")


def maxwave(gs, keys):
    return sum(max((r["wave"] for r in gs[k]["rows"]), default=0) for k in keys) / len(keys)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--arms", nargs=2, default=["base", "knob"])
    ap.add_argument("--band", nargs=2, type=int, default=[1, 999])
    ap.add_argument("--boot", type=int, default=4000)
    a = ap.parse_args()
    A, B = {}, {}
    for d in a.dirs:
        A.update(games(d, a.arms[0])); B.update(games(d, a.arms[1]))
    keys = sorted(set(A) & set(B))
    band = tuple(a.band)
    print(f"paired games {len(keys)} (arm {a.arms[0]}: {len(A)}, arm {a.arms[1]}: {len(B)}) from {len(a.dirs)} dir(s), waves {band[0]}-{band[1]}")
    for nm, gs in zip(a.arms, (A, B)):
        g = agg(gs, keys, band)
        evs = sum(gs[k]["ev"] for k in keys); tk = sum(gs[k]["ticks"] for k in keys)
        print(f"  {nm:5s} maxW {maxwave(gs, keys):6.2f}  waves {g['waves']:6d}  deaths/wave {g['deaths'] / g['waves']:.3f}  score/wave {g['score'] / g['waves']:8.0f}"
              f"  rescues/wave {g['resc'] / g['waves']:.2f}  NET {net(g):+.4f}")
        print(f"        deaths/wave on waves ending in 9: {g['d9'] / max(g['w9'], 1):.3f} (n={g['w9']})   other waves: {g['dr'] / max(g['wr'], 1):.3f} (n={g['wr']})"
              f"   evade ticks {100 * evs / max(tk, 1):.1f}% of {tk} in-play ticks")
    rng = random.Random(1205)
    n = len(keys)
    stats = {"NET": [], "maxW": [], "d/w": [], "d9": [], "dr": []}
    for _ in range(a.boot):
        ks = [keys[rng.randrange(n)] for _ in range(n)]
        ga, gb = agg(A, ks, band), agg(B, ks, band)
        stats["NET"].append(net(gb) - net(ga))
        stats["maxW"].append(maxwave(B, ks) - maxwave(A, ks))
        stats["d/w"].append(gb["deaths"] / gb["waves"] - ga["deaths"] / ga["waves"])
        stats["d9"].append(gb["d9"] / max(gb["w9"], 1) - ga["d9"] / max(ga["w9"], 1))
        stats["dr"].append(gb["dr"] / max(gb["wr"], 1) - ga["dr"] / max(ga["wr"], 1))
    ga, gb = agg(A, keys, band), agg(B, keys, band)
    pt = {"NET": net(gb) - net(ga), "maxW": maxwave(B, keys) - maxwave(A, keys),
          "d/w": gb["deaths"] / gb["waves"] - ga["deaths"] / ga["waves"],
          "d9": gb["d9"] / max(gb["w9"], 1) - ga["d9"] / max(ga["w9"], 1),
          "dr": gb["dr"] / max(gb["wr"], 1) - ga["dr"] / max(ga["wr"], 1)}
    print(f"paired {a.arms[1]} - {a.arms[0]} (game bootstrap, 95%):")
    for k, v in stats.items():
        v.sort()
        print(f"  {k:5s} {pt[k]:+.4f} [{v[int(0.025 * a.boot)]:+.4f}, {v[int(0.975 * a.boot)]:+.4f}]")


if __name__ == "__main__":
    main()
