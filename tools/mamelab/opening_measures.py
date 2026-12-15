#!/usr/bin/env python3
"""opening_measures.py - the human-vs-bot opening measures of the Dec 2026 video study, computed on lab traces.

  python3 opening_measures.py LABEL=DIR[:ARM] [LABEL=DIR[:ARM] ...] [--first N] [--min-wave W]

DIR is a run_ab result dir recorded with LAB_TRACE=1 (ARM defaults to the second arm name = the knob arm; use
`base` for arm 0). One column per LABEL. The opening of an episode is its first life: from the first tick with the full
grunt count until the first death or 10 s (15 decision ticks per second at ACT 4). The definitions are
human_metrics.py's (a copy of video_study/scripts/metrics.py, the same code that measured the human videos) and the
summary rows follow video_study/scripts/report_tables.py, plus the fire-direction statistics (fire_stats.py) and where
the lives were lost (position class, distance to the wall, seconds since the spawn, killer, bot mode at death).
Human reference columns (w19+, from table_main.md / table_fire_family.md) are printed with --human.
"""
import collections
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import human_metrics as hm   # noqa: E402

TPS = 15.0
FAMILY = ("Mikey", "Mommy", "Daddy")
HUMAN = {   # table_main.md / table_fire_family.md, waves 19+: HUM clean (n=7) | HUM 5dt (n=9)
    "died<=10s %": "0 | 44", "pos@5s centre/wall/corner %": "0/100/0 | 20/80/0", "wall dist@5s px mean": "7.7 | 28.2",
    "ticks within 50px of wall %": "51.8 | 35.8", "ticks moving along wall %": "27.8 | 14.5",
    "net px 3s": "186.5 | 191.6", "net/path 3s": "0.45 | 0.61", "run ticks 3s": "2.24 | 1.78", "chg/s 3s": "6.45 | 7.22",
    "dist grunt centroid @5s": "249.9 | 254.9", "dist nearest grunt @5s": "77.5 | 62.8", "circling after 5s |deg|": "164.3 | 166.7",
    "grunts left @5s": "51.8 | 63.6", "kills/s": "5.15 | 6.09", "fire-direction changes/s": "4.98 (clean video)",
}


def load_episodes(d, arm, first=0):
    d = Path(d)
    man = json.loads((d / "manifest.json").read_text())
    arm = arm or man["names"][1]
    out = []
    for ln in (d / "episodes.jsonl").read_text().splitlines():
        e = json.loads(ln)
        if not e.get("valid") or e["arm"] != arm:
            continue
        out.append((e["trial"], d / f"{man['prefix']}_{arm}_{e['port']}.jsonl.trace"))
    out.sort()
    if first:
        out = out[:first]
    return out


def read_trace(path):
    ticks, deaths = [], []
    try:
        for ln in open(path):
            r = json.loads(ln)
            if r["k"] == "t" and "e" in r:
                ticks.append(r)
            elif r["k"] == "d":
                deaths.append(r)
    except OSError:
        return None, None
    return ticks, deaths


def segment(ticks, deaths):
    """-> (segment dict for human_metrics, index of the opening, end index, death record of the first life or None)"""
    steps = np.array([t["v"][0] for t in ticks], float)
    t = (steps - steps[0]) / TPS
    P = np.array([[x["v"][2], x["v"][3]] for x in ticks])
    G = [np.array([[e[1], e[2]] for e in x["e"] if e[0] == "Grunt"], float).reshape(-1, 2) for x in ticks]
    mv = np.array([x["v"][4] for x in ticks], np.int8)
    fr = np.array([x["v"][5] for x in ticks], np.int8)
    ng = np.array([len(g) for g in G])
    i0 = 0
    for i in range(len(ng) - 3):
        if ng[i] >= 0.9 * ng[i:i + 26].max() and ng[i] >= 3:
            i0 = i
            break
    d1 = deaths[0] if deaths else None
    iend = len(ticks)
    if d1 is not None:
        iend = max(i0 + 1, int(np.searchsorted(steps, d1["step"], side="left")))
    iend = min(iend, next((i for i in range(i0, len(t)) if t[i] - t[i0] > 10.0), len(t)))
    seg = dict(t=t, player=P, grunts=G, hulks=[None] * len(t), fam=[None] * len(t), move=mv, fire=fr)
    return seg, i0, iend, d1, steps


def fire_stats(fire, mv, dur):
    nz = [int(x) for x in fire if x != 0]
    chg = sum(1 for a, b in zip(nz, nz[1:]) if a != b)
    big = sum(1 for a, b in zip(nz, nz[1:]) if min((a - b) % 8, (b - a) % 8) >= 2)
    return chg / dur if dur > 0 else np.nan, big / dur if dur > 0 else np.nan


def nm(xs):
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and np.isnan(x))]
    return (float(np.mean(xs)) if xs else float("nan")), len(xs)


def column(eps, min_wave=0):
    rows, lives = [], []
    for trial, path in eps:
        ticks, deaths = read_trace(path)
        if not ticks or len(ticks) < 20:
            continue
        if ticks[0]["v"][1] < min_wave:
            continue
        seg, i0, iend, d1, steps = segment(ticks, deaths)
        m = hm.compute(seg, i0, seg["move"], iend)
        tdeath = (d1["step"] - steps[i0]) / TPS if d1 is not None else None
        m["died"] = tdeath is not None and tdeath <= 10.0
        m["tdeath"] = tdeath
        dur = min(10.0, (seg["t"][iend - 1] - seg["t"][i0])) if iend > i0 else 0
        m["fchg"], m["fbig"] = fire_stats(seg["fire"][i0:iend], seg["move"][i0:iend], dur)
        rows.append(m)
        # every death of the episode: where, when after its spawn, which mode, who
        prev = steps[i0]
        for dr in deaths:
            near = [(float(np.hypot(e[1] - dr["x"], e[2] - dr["y"])), e[0]) for e in dr["ents"] if e[0] not in FAMILY]
            near.sort()
            k = int(np.searchsorted(steps, dr["step"], side="left")) - 1
            mode = int(ticks[k]["v"][10]) if 0 <= k < len(ticks) else 0
            lives.append(dict(cls=hm.wallclass((dr["x"], dr["y"])), wd=hm.dwall((dr["x"], dr["y"])), since=(dr["step"] - prev) / TPS,
                              killer=near[0][1] if near else "?", kd=near[0][0] if near else float("nan"), mode=mode,
                              first=dr is deaths[0]))
            prev = dr["step"]
    return rows, lives


def summarize(rows):
    o = {"n": len(rows)}
    o["died<=10s %"] = 100 * np.mean([r["died"] for r in rows]) if rows else np.nan
    for h, lab in (("sig3", "3s"), ("sig10", "10s")):
        g = lambda k: nm([r[h][k] for r in rows if r.get(h)])[0]       # noqa: E731
        o[f"net px {lab}"] = g("net")
        o[f"net/path {lab}"] = g("eff")
        o[f"run ticks {lab}"] = g("run")
        o[f"chg/s {lab}"] = g("chg_s")
        o[f"rev/s {lab}"] = g("rev_s")
    for h in (2, 5):
        ps = [r[f"pos{h}"] for r in rows if r.get(f"pos{h}")]
        c = collections.Counter(p[0] for p in ps)
        n = max(len(ps), 1)
        o[f"pos@{h}s centre/wall/corner %"] = "%d/%d/%d (n=%d)" % (100 * c["centre"] / n, 100 * c["wall"] / n, 100 * c["corner"] / n, len(ps))
    ps = [r["pos5"] for r in rows if r.get("pos5")]
    o["wall dist@5s px mean"] = float(np.mean([p[1] for p in ps])) if ps else np.nan
    o["ticks within 50px of wall %"] = 100 * nm([r["frac_wall_zone"] for r in rows])[0]
    o["ticks moving along wall %"] = 100 * nm([r["frac_along_wall"] for r in rows])[0]
    o["circling after 5s |deg|"] = nm([abs(r["circ_deg"]) for r in rows if r.get("circ_deg") is not None])[0]
    o["circling n"] = nm([r["circ_deg"] for r in rows if r.get("circ_deg") is not None])[1]
    for h in (0, 5):
        o[f"grunts left @{h}s"] = nm([r.get(f"ng{h}") for r in rows])[0]
    o["kills/s"] = nm([r.get("kills_s") for r in rows])[0]
    for h in (3, 5):
        o[f"dist grunt centroid @{h}s"] = float(np.nanmedian([r.get(f"dc{h}") if r.get(f"dc{h}") is not None else np.nan for r in rows])) if rows else np.nan
    o["dist nearest grunt @5s"] = float(np.nanmedian([r.get("dn5") if r.get("dn5") is not None else np.nan for r in rows])) if rows else np.nan
    o["fire-direction changes/s"] = nm([r["fchg"] for r in rows])[0]
    o["fire changes >=90deg /s"] = nm([r["fbig"] for r in rows])[0]
    return o


def deaths_summary(lives):
    n = max(len(lives), 1)
    c = collections.Counter(x["cls"] for x in lives)
    km = collections.Counter(x["killer"] for x in lives)
    md = collections.Counter(x["mode"] for x in lives)
    top = ",".join(f"{k} {100 * v // n}" for k, v in km.most_common(3))
    return dict(
        n=len(lives),
        pos="%d/%d/%d" % (100 * c["centre"] / n, 100 * c["wall"] / n, 100 * c["corner"] / n),
        wall_dist=float(np.mean([x["wd"] for x in lives])) if lives else np.nan,
        since=float(np.median([x["since"] for x in lives])) if lives else np.nan,
        killer=top,
        kdist=float(np.nanmedian([x["kd"] for x in lives])) if lives else np.nan,
        modes="/".join("%d:%d%%" % (m, 100 * md[m] // n) for m in sorted(md)),
    )


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    first = int(sys.argv[sys.argv.index("--first") + 1]) if "--first" in sys.argv else 0
    minw = int(sys.argv[sys.argv.index("--min-wave") + 1]) if "--min-wave" in sys.argv else 0
    args = [a for a in args if a not in (str(first), str(minw))]
    cols, dcols, livess = collections.OrderedDict(), collections.OrderedDict(), collections.OrderedDict()
    for a in args:
        lab, spec = a.split("=", 1)
        d, _, arm = spec.partition(":")
        rows, lives = column(load_episodes(d, arm or None, first), minw)
        cols[lab] = summarize(rows)
        dcols[lab] = deaths_summary(lives)
        livess[lab] = lives
    keys = list(next(iter(cols.values())).keys())
    labs = list(cols)
    print("| measure | " + " | ".join(labs) + (" | humans (clean | 5dt) |" if "--human" in sys.argv else " |"))
    for k in keys:
        row = []
        for lab in labs:
            v = cols[lab][k]
            row.append(v if isinstance(v, str) else ("-" if v != v else ("%.2f" % v if abs(v) < 10 else "%.1f" % v)))
        print(f"| {k} | " + " | ".join(row) + (f" | {HUMAN.get(k, '')} |" if "--human" in sys.argv else " |"))
    print("\nlives lost (every death of the episode): n | centre/wall/corner % | mean wall dist px | median s since spawn | killers % | median killer dist px | mode at death (0 stock, 1 breakout, 2 evade, 3 orbit/wall)")
    for lab in labs:
        s = dcols[lab]
        print(f"  {lab:14s} {s['n']:4d} | {s['pos']} | {s['wall_dist']:.0f} | {s['since']:.1f} | {s['killer']} | {s['kdist']:.0f} | {s['modes']}")
    if "--bymode" in sys.argv:
        print("\ndeaths by bot mode: n | centre/wall/corner % | median wall dist px | median s since spawn | killers % | median killer dist px")
        for lab in labs:
            for m in sorted({x["mode"] for x in livess[lab]}):
                sub = [x for x in livess[lab] if x["mode"] == m]
                if len(sub) < 5:
                    continue
                d = deaths_summary(sub)
                wd = float(np.median([x["wd"] for x in sub]))
                print(f"  {lab:14s} mode {m}: {d['n']:4d} | {d['pos']} | {wd:.0f} | {d['since']:.1f} | {d['killer']} | {d['kdist']:.0f}")


if __name__ == "__main__":
    main()
