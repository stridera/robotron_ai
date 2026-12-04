#!/usr/bin/env python3
"""killer_shift.py - which killers change between the two arms of a run_ab.py result directory (stdlib only).

  python3 tools/mamelab/killer_shift.py DIR [--band 5 25]

Deaths per game by killer group (killer = nearest non-family entity at the death, from the walllog), arm A, arm B and the
paired B - A difference with a 95% bootstrap interval over trials valid in both arms. Groups: projectiles (CruiseMissile,
EnforcerBullet, TankShell), Grunt, Hulk, Prog+Brain, everything else. With --band only deaths on waves in [lo, hi] count
(natural games); single-wave episodes need no band.
"""
import argparse
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import wallstats  # noqa: E402

GROUPS = [("projectiles", {"CruiseMissile", "EnforcerBullet", "TankShell"}), ("CruiseMissile", {"CruiseMissile"}),
          ("EnforcerBullet", {"EnforcerBullet"}), ("TankShell", {"TankShell"}), ("Grunt", {"Grunt"}), ("Hulk", {"Hulk"}),
          ("Prog+Brain", {"Prog", "Brain"})]


def boot(vals, n=4000, seed=11):
    k = len(vals)
    m = sum(vals) / k
    rng = random.Random(seed)
    bs = sorted(sum(vals[rng.randrange(k)] for _ in range(k)) / k for _ in range(n))
    return m, bs[int(0.025 * n)], bs[int(0.975 * n) - 1]


def game(d, prefix, arm, port, band):
    stem = Path(d) / f"{prefix}_{arm}_{port}"
    try:
        lines = Path(str(stem) + ".jsonl" + wallstats.SUFFIX).read_text().splitlines()
    except OSError:
        return None
    c = {g: 0 for g, _ in GROUPS}
    c["all"] = c["other"] = 0
    for ln in lines:
        r = json.loads(ln)
        if r["kind"] != "death" or (band and not band[0] <= r["wave"] <= band[1]):
            continue
        k = r["near"][0][0] if r["near"] else "none"
        c["all"] += 1
        hit = False
        for g, names in GROUPS:
            if k in names:
                c[g] += 1
                hit = True
        c["other"] += not any(k in names for g, names in GROUPS if g not in ("projectiles",))
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--band", type=int, nargs=2)
    a = ap.parse_args()
    d = Path(a.dir)
    man = json.loads((d / "manifest.json").read_text())
    names, prefix = man["names"], man["prefix"]
    arms = {n: {} for n in names}
    for ln in (d / "episodes.jsonl").read_text().splitlines():
        e = json.loads(ln)
        if e.get("valid"):
            g = game(d, prefix, e["arm"], e["port"], a.band)
            if g is not None:
                arms[e["arm"]][e["trial"]] = g
    ts = sorted(arms[names[0]].keys() & arms[names[1]].keys())
    print(f"{d}: {len(ts)} paired trials; deaths per game by killer ({names[0]} -> {names[1]}, diff = B - A)")
    for key in ["all"] + [g for g, _ in GROUPS] + ["other"]:
        xa = [arms[names[0]][t][key] for t in ts]
        xb = [arms[names[1]][t][key] for t in ts]
        m, lo, hi = boot([y - x for x, y in zip(xa, xb)])
        print(f"  {key:15s} {sum(xa) / len(ts):6.3f} -> {sum(xb) / len(ts):6.3f}   {m:+.3f} [{lo:+.3f}, {hi:+.3f}]")


if __name__ == "__main__":
    main()
