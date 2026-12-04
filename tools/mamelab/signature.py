#!/usr/bin/env python3
"""signature.py - opening statistics from the LAB_TRACE=1 traces of a run_ab.py result dir (stdlib only).

  python3 tools/mamelab/signature.py <results dir> [--arm base] [--horizon 150] [--json out]

Console grunt-wave analysis (~/robotron_box/analysis_base4/grunt) rebuilt on the lab's per-tick traces
(tools/mamelab/trace_ep.py). A "life segment" is a run of in-play ticks from a wave start or a respawn
to the next death (or the episode's end). For each segment's first 10 s (150 in-play ticks):
  died10      share of segments that end in a death within the horizon, for wave-start segments and respawns
  rev/s       reversals per second over the first 3 s (consecutive non-zero move commands >= 135 degrees apart)
  chg/s       command changes per second over the same window
  net1/net3   net displacement (px) of the player after 1 s and 3 s; walked3 = net3 / path length
  per outcome net3 for segments that died within the horizon vs survived it
  deaths      position class (centre / wall <=50 px / corner), killer = nearest non-family entity, killing-grunt
              bearing against the movement of the last second (ahead <=45, behind >135, else side),
              grunts within 100 px and octants occupied within 150 px one tick before the death
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

W, H = 665.0, 492.0


def adiff(a, b):
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def wallclass(x, y):
    cx, cy = min(x, W - x), min(y, H - y)
    if cx <= 80 and cy <= 80:
        return "corner"
    return "wall" if min(cx, cy) <= 50 else "centre"


def boot(vals, n=2000, seed=7):
    vals = [v for v in vals if v == v]
    if not vals:
        return float("nan"), float("nan"), float("nan")
    m = sum(vals) / len(vals)
    if len(vals) == 1:
        return m, m, m
    rng = random.Random(seed)
    bs = sorted(sum(vals[rng.randrange(len(vals))] for _ in vals) / len(vals) for _ in range(n))
    return m, bs[int(0.025 * n)], bs[int(0.975 * n)]


def load_game(path):
    ticks, deaths = [], []
    for ln in Path(path).read_text().splitlines():
        r = json.loads(ln)
        if r["k"] == "t":
            ticks.append(r["v"])
        elif r["k"] == "d":
            deaths.append(r)
    return ticks, deaths


def segments(ticks, deaths):
    """[(ticks of the segment, death record or None, index in game)]; a segment ends at the first death whose
    step is after its last tick."""
    out, cur, di = [], [], 0
    dsteps = [d["step"] for d in deaths]
    for t in ticks:
        if di < len(dsteps) and t[0] >= dsteps[di] and cur:
            out.append((cur, deaths[di]))
            cur, di = [], di + 1
        cur.append(t)
    if cur:
        died = deaths[di] if di < len(dsteps) else None
        out.append((cur, died))
    return out


def seg_features(seg, horizon):
    first = seg[:horizon]
    out = {}
    for h, name in ((15, "1"), (45, "3")):
        w = first[:h + 1]
        if len(w) < h + 1:
            out["net" + name] = out["path" + name] = None
            continue
        net = math.hypot(w[-1][2] - w[0][2], w[-1][3] - w[0][3])
        path = sum(math.hypot(b[2] - a[2], b[3] - a[3]) for a, b in zip(w, w[1:]))
        out["net" + name], out["path" + name] = net, path
    w = [t[4] for t in first[:45] if t[4]]
    out["rev3"] = sum(1 for a, b in zip(w, w[1:]) if min((a - b) % 8, (b - a) % 8) >= 3) / 3.0 if len(first) >= 45 else None
    out["chg3"] = sum(1 for a, b in zip(w, w[1:]) if a != b) / 3.0 if len(first) >= 45 else None
    return out


def death_features(seg, d):
    x, y = d["x"], d["y"]
    ents = d["ents"]
    near = sorted(((math.hypot(ex - x, ey - y), n, ex, ey) for n, ex, ey in ents))
    killer = near[0] if near else None
    res = dict(pos=wallclass(x, y), killer=killer[1] if killer else "none")
    # movement of the last second before the death
    last = seg[-16:]
    mvx, mvy = last[-1][2] - last[0][2], last[-1][3] - last[0][3]
    res["bearing"] = "still"
    if killer and killer[1] == "Grunt" and math.hypot(mvx, mvy) >= 8.0:
        mdir = math.degrees(math.atan2(mvy, mvx))
        bdir = math.degrees(math.atan2(killer[3] - y, killer[2] - x))
        a = adiff(mdir, bdir)
        res["bearing"] = "ahead" if a <= 45 else "behind" if a > 135 else "side"
    elif not killer or killer[1] != "Grunt":
        res["bearing"] = "n/a"
    t = seg[-1]
    res["ng100"], res["oct150"] = t[6], t[7]
    return res


def analyse(directory, arm, horizon):
    d = Path(directory)
    man = json.loads((d / "manifest.json").read_text())
    prefix = man["prefix"]
    valid = {}
    for ln in (d / "episodes.jsonl").read_text().splitlines():
        e = json.loads(ln)
        if e.get("valid") and e["arm"] == arm:
            valid[e["port"]] = e
    start, resp, deaths = [], [], []
    for port in sorted(valid):
        p = d / f"{prefix}_{arm}_{port}.jsonl.trace"
        if not p.exists():
            continue
        ticks, dths = load_game(p)
        for i, (seg, dd) in enumerate(segments(ticks, dths)):
            f = seg_features(seg, horizon)
            f["died10"] = bool(dd is not None and len(seg) <= horizon)
            f["n"] = len(seg)
            f["game"] = port
            f["trial"] = valid[port]["trial"]
            (start if i == 0 else resp).append(f)
            if dd is not None:
                df = death_features(seg, dd)
                df["i"], df["t"] = i, len(seg) / 15.0
                df["trial"] = f["trial"]
                df["mode"] = seg[-1][10] if len(seg[-1]) > 10 else 0
                deaths.append(df)
    return start, resp, deaths


def pct(v):
    return f"{100.0 * sum(v) / len(v):.0f}%" if v else "n/a"


def ci(vals, fmt="{:.1f}"):
    m, lo, hi = boot(vals)
    return (fmt + " [" + fmt + ", " + fmt + "]").format(m, lo, hi)


def report(directory, arm, horizon):
    start, resp, deaths = analyse(directory, arm, horizon)
    L = [f"{directory} arm={arm}: {len(start)} wave-start segments, {len(resp)} respawn segments, {len(deaths)} deaths"]
    for name, segs in (("wave start", start), ("respawn", resp)):
        if not segs:
            continue
        ok3 = [s for s in segs if s["net3"] is not None]
        L.append(f"[{name}] n={len(segs)}  died within {horizon/15:.0f}s: {pct([s['died10'] for s in segs])}")
        L.append(f"  net 1s {ci([s['net1'] for s in segs if s['net1'] is not None])}   net 3s {ci([s['net3'] for s in ok3])}"
                 f"   walked3 {ci([s['net3'] / s['path3'] for s in ok3 if s['path3']], '{:.2f}')}")
        L.append(f"  rev/s (3 s) {ci([s['rev3'] for s in segs if s['rev3'] is not None])}   changes/s {ci([s['chg3'] for s in segs if s['chg3'] is not None])}")
        dd = [s["net3"] for s in ok3 if s["died10"]]
        ss = [s["net3"] for s in ok3 if not s["died10"]]
        if dd and ss:
            L.append(f"  net3 died {sum(dd)/len(dd):.0f} (n={len(dd)})  survived {sum(ss)/len(ss):.0f} (n={len(ss)})  diff {sum(dd)/len(dd) - sum(ss)/len(ss):+.0f}")
    if deaths:
        L.append(f"[deaths] n={len(deaths)}  position: " + ", ".join(f"{c} {pct([x['pos'] == c for x in deaths])}" for c in ("centre", "wall", "corner")))
        kc = {}
        for x in deaths:
            kc[x["killer"]] = kc.get(x["killer"], 0) + 1
        L.append("  killer: " + ", ".join(f"{k} {100 * v / len(deaths):.0f}%" for k, v in sorted(kc.items(), key=lambda kv: -kv[1])[:4]))
        g = [x for x in deaths if x["bearing"] in ("ahead", "side", "behind")]
        L.append(f"  killing-grunt bearing vs movement (n={len(g)}): " + ", ".join(f"{c} {pct([x['bearing'] == c for x in g])}" for c in ("ahead", "side", "behind")))
        L.append(f"  grunts within 100 px at death {sum(x['ng100'] for x in deaths)/len(deaths):.1f}, octants occupied within 150 px {sum(x['oct150'] for x in deaths)/len(deaths):.1f}")
    return "\n".join(L), dict(start=start, resp=resp, deaths=deaths)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--arm", default="base")
    ap.add_argument("--horizon", type=int, default=150)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    text, data = report(a.dir, a.arm, a.horizon)
    print(text)
    if a.json:
        Path(a.json).write_text(json.dumps(data))


if __name__ == "__main__":
    main()
