#!/usr/bin/env python3
"""missile_signatures.py - the console's cruise-missile death signatures, measured on lab traces (stdlib + numpy).

  python3 tools/mamelab/missile_signatures.py DIR [DIR ...] [--arm base] [--json out.json]

Reads the per-tick traces `<stem>.jsonl.trace` that mame_lab_pkg.py writes with LAB_TRACE=1 (pass `--a-env LAB_TRACE=1`
to run_ab.py; true entity positions in planner pixels, the move/fire the brain chose that tick, death markers).
Per directory (one wave cell) it prints, for comparison with the console numbers in docs/MAME_LAB.md ("Missile lab"):

* deaths, deaths whose nearest entity at the hit is a CruiseMissile, missiles visible at the hit
* stall: net displacement of the bot over the 8 ticks before the hit < 30 px (fatal) against the same figure at the start of
  every missile encounter (a run of ticks with a missile within 60 px) that did not end in a death; lethality of an encounter
  when stalled / when moving (an encounter is lethal when a missile death follows within 3 ticks of its last tick)
* fire: ticks with a missile within 120 px lying on one of the 8 fire lanes (<= 10 px off the lane ray) and the share of them on
  which the fire stick points down that lane; the same for the nearest on-lane missile in the last 9 ticks before a missile death
* share of all shots whose lane (<= 10 px) meets no entity at all
* share of deaths within 50 px of the arena wall
Nothing here touches the brain or the games.
"""
import argparse
import glob
import json
import math
import sys
from pathlib import Path

# fire/move codes 1..8: N NE E SE S SW W NW  (screen y down)
UV = {1: (0, -1), 2: (1, -1), 3: (1, 0), 4: (1, 1), 5: (0, 1), 6: (-1, 1), 7: (-1, 0), 8: (-1, -1)}
UV = {k: (x / math.hypot(x, y), y / math.hypot(x, y)) for k, (x, y) in UV.items()}
FAMILY = {"Mikey", "Mommy", "Daddy"}
LANE_W = 10.0
NEAR_FIRE = 120.0
ENC_R = 60.0
STALL_PX = 30.0
STALL_TICKS = 8
WALL_PX = 50.0
PW, PH = 665.0, 492.0


def lane_of(dx, dy, w=LANE_W):
    """Fire code of the lane the offset (dx, dy) lies on (perpendicular distance <= w, ahead), else 0."""
    for c, (ux, uy) in UV.items():
        if dx * ux + dy * uy > 0 and abs(dx * uy - dy * ux) <= w:
            return c
    return 0


def load_episodes(path):
    ticks, deaths = [], []
    for ln in Path(path).read_text().splitlines():
        r = json.loads(ln)
        if r.get("k") == "t":          # trace_ep.py record -> {s, w, p, m, f, sc, e}
            v = r["v"]
            ticks.append({"s": v[0], "w": v[1], "p": [round(v[2]), round(v[3])], "m": v[4], "f": v[5],
                          "sc": r.get("sc", 0), "e": r.get("e", [])})
        elif r.get("k") == "d":
            deaths.append(r["step"])
    return ticks, deaths


def disp(ticks, i, n=STALL_TICKS):
    """Net displacement of the bot over the n ticks before index i (None when the history is short or has a gap)."""
    j = i - n
    if j < 0 or ticks[i]["s"] - ticks[j]["s"] != n:
        return None
    return math.hypot(ticks[i]["p"][0] - ticks[j]["p"][0], ticks[i]["p"][1] - ticks[j]["p"][1])


def analyse(files):
    R = dict(episodes=0, deaths=0, missile_deaths=0, vis_at_hit=[], stall_fatal=[0, 0], wall_deaths=0,
             enc=[[0, 0], [0, 0]], enc_all=[0, 0],            # [stalled|moving][lethal count, encounters]
             lane_ticks=0, lane_fired=0, fatal_lane_ticks=0, fatal_lane_fired=0, shots=0, shots_empty=0, ticks=0,
             all_ticks=0, swarm_ticks=0,
             tk=[[0, 0], [0, 0]])                              # per tick with a missile within 60 px: [stalled|moving][death within 3 ticks, ticks]
    for f in files:
        ticks, deaths = load_episodes(f)
        R["episodes"] += 1
        by_step = {t["s"]: i for i, t in enumerate(ticks)}
        R["deaths"] += len(deaths)
        # per tick: missile distances
        info = []
        for t in ticks:
            px, py = t["p"]
            ms = [(math.hypot(x - px, y - py), x - px, y - py) for n, x, y in t["e"] if n == "CruiseMissile"]
            info.append(ms)
        mdeath_ticks = []
        for ds in deaths:
            # the last recorded tick before the death marker
            idx = [i for i, t in enumerate(ticks) if t["s"] < ds]
            if not idx:
                continue
            i = idx[-1]
            t = ticks[i]
            px, py = t["p"]
            hostile = [(math.hypot(x - px, y - py), n) for n, x, y in t["e"] if n not in FAMILY]
            if not hostile:
                continue
            d, name = min(hostile)
            if name == "CruiseMissile" and d <= 60:
                R["missile_deaths"] += 1
                mdeath_ticks.append(i)
                R["vis_at_hit"].append(len(info[i]))
                dd = disp(ticks, i)
                if dd is not None:
                    R["stall_fatal"][1] += 1
                    R["stall_fatal"][0] += dd < STALL_PX
                R["wall_deaths"] += min(px, py, PW - px, PH - py) < WALL_PX
                # last 9 ticks: nearest on-lane missile within reach, was the lane fired?
                for k in range(max(0, i - 8), i + 1):
                    tk = ticks[k]
                    best = None
                    for d2, dx, dy in info[k]:
                        if d2 <= NEAR_FIRE and (L := lane_of(dx, dy)) and (best is None or d2 < best[0]):
                            best = (d2, L)
                    if best:
                        R["fatal_lane_ticks"] += 1
                        R["fatal_lane_fired"] += tk["f"] == best[1]
        # encounters
        i, n = 0, len(ticks)
        while i < n:
            if any(d <= ENC_R for d, _, _ in info[i]):
                j = i
                while j + 1 < n and any(d <= ENC_R for d, _, _ in info[j + 1]) and ticks[j + 1]["s"] - ticks[j]["s"] <= 3:
                    j += 1
                dd = disp(ticks, i)
                lethal = any(ticks[i]["s"] <= ticks[k]["s"] <= ticks[j]["s"] + 3 for k in mdeath_ticks)
                if dd is not None:
                    s = 0 if dd < STALL_PX else 1
                    R["enc"][s][1] += 1
                    R["enc"][s][0] += bool(lethal)
                i = j + 1
            else:
                i += 1
        for k, t in enumerate(ticks):                     # per-tick hazard by stall status measured at the same tick
            if any(d <= ENC_R for d, _, _ in info[k]):
                dd = disp(ticks, k)
                if dd is not None:
                    c = R["tk"][0 if dd < STALL_PX else 1]
                    c[1] += 1
                    c[0] += any(0 <= ticks[m]["s"] - t["s"] <= 3 for m in mdeath_ticks)
        # per-tick fire statistics
        for k, t in enumerate(ticks):
            R["all_ticks"] += 1
            if len(info[k]) >= 3:
                R["swarm_ticks"] += 1
            best = None
            for d2, dx, dy in info[k]:
                if d2 <= NEAR_FIRE and (L := lane_of(dx, dy)) and (best is None or d2 < best[0]):
                    best = (d2, L)
            if best:
                R["lane_ticks"] += 1
                R["lane_fired"] += t["f"] == best[1]
            f = t["f"]
            if f in UV:
                px, py = t["p"]
                R["shots"] += 1
                hit = any(lane_of(x - px, y - py) == f for n_, x, y in t["e"])
                R["shots_empty"] += not hit
    return R


def pct(a, b):
    return f"{100.0 * a / b:.1f}%" if b else "n/a"


def report(name, R, waves_per_ep=1):
    d = R["deaths"]
    out = [f"== {name}: {R['episodes']} episodes, {d} deaths ({d / max(1, R['episodes']):.2f}/ep), missile deaths {R['missile_deaths']} "
           f"({pct(R['missile_deaths'], d)}; {R['missile_deaths'] / max(1, R['episodes']):.2f}/ep)"]
    v = R["vis_at_hit"]
    out.append(f"  missiles visible at the hit: mean {sum(v) / len(v):.1f}" if v else "  no missile deaths")
    out.append(f"  stalled (<{STALL_PX:.0f} px in {STALL_TICKS} ticks) before a missile death: {pct(*R['stall_fatal'])} "
               f"(n {R['stall_fatal'][1]}); console 41%")
    (sl, sn), (ml, mn) = R["enc"]
    out.append(f"  encounter lethality (missile within {ENC_R:.0f} px): stalled {pct(sl, sn)} (n {sn}) vs moving {pct(ml, mn)} (n {mn}); "
               f"console 25.5% vs 8.8%; share of encounters that start stalled {pct(sn, sn + mn)}")
    (sl, sn), (ml, mn) = R["tk"]
    out.append(f"  per-tick hazard with a missile within {ENC_R:.0f} px (missile death within 3 ticks): stalled {pct(sl, sn)} (n {sn}) vs moving {pct(ml, mn)} (n {mn}); "
               f"share of such ticks stalled {pct(sn, sn + mn)}")
    out.append(f"  on-lane missile within {NEAR_FIRE:.0f} px: lane fired on {pct(R['lane_fired'], R['lane_ticks'])} of {R['lane_ticks']} ticks "
               f"(console 38%); last 9 ticks before a missile death {pct(R['fatal_lane_fired'], R['fatal_lane_ticks'])} of {R['fatal_lane_ticks']} (console 34%)")
    out.append(f"  shots meeting nothing: {pct(R['shots_empty'], R['shots'])} (console 55%); swarm (>=3 missiles) ticks {pct(R['swarm_ticks'], R['all_ticks'])}; "
               f"missile deaths within {WALL_PX:.0f} px of a wall {pct(R['wall_deaths'], R['missile_deaths'])} (console 59%)")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--arm", default=None, help="only files of this arm name (default: all *.trace in the directory)")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    res = {}
    for d in a.dirs:
        pat = f"*_{a.arm}_*.trace" if a.arm else "*.trace"
        files = sorted(glob.glob(str(Path(d) / pat)))
        if not files:
            print(f"== {d}: no trace files", file=sys.stderr)
            continue
        R = analyse(files)
        res[d] = R
        print(report(d, R))
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
