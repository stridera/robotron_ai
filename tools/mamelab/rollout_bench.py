#!/usr/bin/env python3
"""rollout_bench.py - wall time of engine/herd_rollout.py per decision on real lab scenes (one process, run it pinned:
`taskset -c N python3 tools/mamelab/rollout_bench.py DIR`).

  rollout_bench.py DIR [DIR ...] [--n 1500] [--B 8] [--D 8] [--M 3] [--first 60] [--every 3]

Scenes = the in-play ticks (first life, every EVERY-th tick) of the traces (LAB_TRACE=1 .jsonl.trace files): the
entity list of the tick as planner sprites (zero velocities), age = tick index. Prints median / p95 / p99 / max of the
decision time in ms (plan() only, as the brain calls it; the detector and the rest of the tick are not included).
"""
import argparse
import glob
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PKG_PARENT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, PKG_PARENT)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--n", type=int, default=1500)
    ap.add_argument("--first", type=int, default=60)
    ap.add_argument("--every", type=int, default=3)
    ap.add_argument("--B", type=int)
    ap.add_argument("--D", type=int)
    ap.add_argument("--M", type=int)
    ap.add_argument("--pkg", default=None, help="importable package name of the checkout (default: robotron_ai if importable, else engine)")
    a = ap.parse_args()
    try:
        import importlib
        pkg = a.pkg or os.path.basename(os.path.abspath(os.path.join(HERE, "..", "..")))
        hr = importlib.import_module(pkg + ".engine.herd_rollout")
    except ImportError:
        sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
        from engine import herd_rollout as hr
    kw = {k: v for k, v in (("ROLL_B", a.B), ("ROLL_D", a.D), ("ROLL_M", a.M)) if v}
    hr.configure(**kw)
    scenes = []
    for d in a.dirs:
        for f in sorted(glob.glob(os.path.join(d, "*.jsonl.trace")))[: a.first]:
            ticks = []
            for ln in open(f):
                r = json.loads(ln)
                if r.get("k") == "t":
                    ticks.append(r)
                elif r.get("k") == "d":
                    break
            for i in range(0, len(ticks), a.every):
                r = ticks[i]
                sp = [(e[1], e[2], e[0], 0.0, 0.0) for e in r["e"] if e[0] != "Player"]
                scenes.append((r["v"][2], r["v"][3], sp, i))
    scenes = scenes[: a.n]
    ts = []
    ro = hr.HerdRollout()
    for px, py, sp, age in scenes:
        g = [(s[0], s[1]) for s in sp if s[2] == "Grunt"]
        hk = [(s[0], s[1]) for s in sp if s[2] == "Hulk"]
        t0 = time.perf_counter()
        ro.plan(px, py, g, hk, sp, age)
        ts.append((time.perf_counter() - t0) * 1000.0)
    ts = np.array(ts[5:])
    print(f"scenes {len(ts)}  B={hr.ROLL_B} D={hr.ROLL_D} M={hr.ROLL_M}  ms: median {np.median(ts):.2f}  p95 {np.percentile(ts, 95):.2f}"
          f"  p99 {np.percentile(ts, 99):.2f}  max {ts.max():.2f}")


if __name__ == "__main__":
    main()
