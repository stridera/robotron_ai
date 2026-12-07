#!/usr/bin/env python3
"""orbit_report.py - one line per start-wave cell for the grunt-orbit round (stdlib only).

  python3 tools/mamelab/orbit_report.py <result dir> [<result dir> ...] [--counters] [--hulk]

Paired over the trials both arms played (arm 0 = base, arm 1 = the knob arm): deaths per episode of both arms, deaths A-B
(positive = fewer with the knob arm) and economy B-A (score/25000 - deaths) with 95% bootstrap intervals, rescues per
episode and B-A, time to clear (seconds = decision ticks / 15, episodes that cleared the wave; B-A over episodes cleared
in both), the cleared share. --counters: the bo_* mechanism counters of the knob arm (sum over episodes, and the number of
episodes with a nonzero orbit/breakout start). --hulk: share of the fire ticks whose first lane object is a Hulk
(needs LAB_TRACE=1 traces recorded by the round's trace_ep.py).
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import signature   # noqa: E402

EXTRA_MAN = 25000.0
TICKS_PER_S = 15.0


def load(d):
    d = Path(d)
    man = json.loads((d / "manifest.json").read_text())
    names = man["names"]
    arms = {n: {} for n in names}
    for ln in (d / "episodes.jsonl").read_text().splitlines():
        e = json.loads(ln)
        if not e.get("valid") or e["arm"] not in arms:
            continue
        stem = d / f"{man['prefix']}_{e['arm']}_{e['port']}"
        try:
            rows = [json.loads(x) for x in Path(str(stem) + ".jsonl").read_text().splitlines() if x.strip()]
        except OSError:
            continue
        if not rows:
            continue
        r = rows[-1]
        wl = {}
        try:
            for x in Path(str(stem) + ".jsonl.walllog").read_text().splitlines():
                j = json.loads(x)
                if j["kind"] == "save":
                    wl = j["stats"]
        except OSError:
            pass
        arms[e["arm"]][e["trial"]] = dict(deaths=float(r["deaths"]), score=float(r["score"]), rescues=float(r.get("rescues", 0)),
                                          cleared=bool(r.get("cleared")), ticks=float(r.get("ticks", 0)), stats=wl, stem=str(stem))
    return names, arms


def boot(v):
    return signature.boot(v)


def mean(v):
    return sum(v) / len(v) if v else float("nan")


def fm(m, scale=1.0, nd=2):
    return f"{m[0] * scale:+.{nd}f} [{m[1] * scale:+.{nd}f},{m[2] * scale:+.{nd}f}]"


def hulk_share(arm_eps, trials):
    fire = hulk = 0
    for t in trials:
        try:
            for ln in open(arm_eps[t]["stem"] + ".jsonl.trace"):
                r = json.loads(ln)
                if r["k"] == "t" and r["v"][5] >= 1:
                    fire += 1
                    hulk += 1 if r.get("fh") == 1 else 0
        except OSError:
            pass
    return fire, hulk


def cell(d, counters=False, hulk=False):
    names, arms = load(d)
    a, b = names[0], names[1]
    common = sorted(arms[a].keys() & arms[b].keys())
    A, B = arms[a], arms[b]
    out = []
    dd = boot([A[t]["deaths"] - B[t]["deaths"] for t in common])
    ee = boot([(B[t]["score"] / EXTRA_MAN - B[t]["deaths"]) - (A[t]["score"] / EXTRA_MAN - A[t]["deaths"]) for t in common])
    rr = boot([B[t]["rescues"] - A[t]["rescues"] for t in common])
    both = [t for t in common if A[t]["cleared"] and B[t]["cleared"]]
    tt = boot([(B[t]["ticks"] - A[t]["ticks"]) / TICKS_PER_S for t in both]) if both else (float("nan"),) * 3
    ca = mean([A[t]["ticks"] / TICKS_PER_S for t in common if A[t]["cleared"]])
    cb = mean([B[t]["ticks"] / TICKS_PER_S for t in common if B[t]["cleared"]])
    out.append(f"{Path(d).parent.name + '/' + Path(d).name:28s} n={len(common):3d} deaths {mean([A[t]['deaths'] for t in common]):.2f}->{mean([B[t]['deaths'] for t in common]):.2f}"
               f"  dA-B {fm(dd)}  eco B-A {fm(ee)}  resc {mean([A[t]['rescues'] for t in common]):.2f}->{mean([B[t]['rescues'] for t in common]):.2f} {fm(rr)}"
               f"  clear s {ca:.1f}->{cb:.1f} paired {fm(tt, nd=1)} (n={len(both)})  cleared {100 * mean([A[t]['cleared'] for t in common]):.0f}->{100 * mean([B[t]['cleared'] for t in common]):.0f}%")
    if counters:
        c = {}
        eps = {}
        for t in common:
            for k, v in B[t]["stats"].items():
                if k.startswith("bo_") or k.startswith("death_"):
                    c[k] = c.get(k, 0) + v
                    eps[k] = eps.get(k, 0) + 1
        keys = sorted(c)
        out.append("    counters " + " ".join(f"{k.replace('bo_', '')}={c[k]}({eps[k]}ep)" for k in keys))
        n_o = c.get("bo_orbit_ticks", 0)
        n_st = c.get("bo_orbit_starts", 0)
        if n_st:
            out.append(f"    orbit: {n_st} starts, {n_o / max(1, n_st):.0f} ticks per start, {n_o / max(1, len(common)):.1f} ticks per episode,"
                       f" planner overrides {100.0 * c.get('bo_orbit_planner_override', 0) / max(1, n_o):.1f}% of orbit ticks,"
                       f" flips {c.get('bo_orbit_flips', 0)}, hand-backs {c.get('bo_orbit_handbacks', 0)}")
    if hulk:
        fa, ha = hulk_share(A, common)
        fb, hb = hulk_share(B, common)
        out.append(f"    shots with a hulk first in the lane: base {ha}/{fa} fire ticks ({100.0 * ha / max(1, fa):.1f}%, {ha / max(1, len(common)):.1f} per episode),"
                   f" arm {hb}/{fb} ({100.0 * hb / max(1, fb):.1f}%, {hb / max(1, len(common)):.1f} per episode)")
    return "\n".join(out)


def main():
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    for d in args:
        try:
            print(cell(d, "--counters" in sys.argv, "--hulk" in sys.argv))
        except (OSError, KeyError, ValueError) as e:
            print(f"{d}: {type(e).__name__} {e}")


if __name__ == "__main__":
    main()
