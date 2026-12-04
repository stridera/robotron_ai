#!/usr/bin/env python3
"""ab_stats.py - paired statistics for a run_ab.py result directory.

  python3 tools/mamelab/ab_stats.py ~/Code/robotron_data/mamelab/results/<prefix> [--band 5 25] [--boot 10000]

If the games carry `.jsonl.walllog` files (mame_lab_pkg.py's wall-death instrument,
see wallstats.py) a "wall" block follows: wall exposure share, wall-death share, deaths per
1,000 ticks wall vs interior, wall / interior deaths per wave (band waves), each arm with
the paired B-A difference and bootstrap CI, then median dwell and nearest-threat guesses.

Reports per arm: games, mean/median max wave, deaths/wave (d/w), score/wave,
NET = score/25000 - d/w (wave-weighted over the band, same as the project's
analyze_collision_mame / native_stats), then the PAIRED difference B - A with a
95% bootstrap CI (resampling trials, a trial = the same MAME game seed in both
arms), plus the unpaired CI for comparison. Only trials valid in both arms
count. Stdlib only.
"""
import argparse, json, random, statistics, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))             # tools/analyze_collision_mame.py
from analyze_collision_mame import load   # noqa: E402
import wallstats                          # noqa: E402


def agg(games):
    n = sum(g["n"] for g in games)
    if not n:
        return None
    d = sum(g["d"] for g in games) / n
    s = sum(g["s"] for g in games) / n
    return dict(dw=d, spw=s, net=s / 25000 - d, rpw=sum(g.get("r", 0) for g in games) / n)


def waves(games):
    return statistics.mean(g["wave"] for g in games)


def pct(v, q):
    return v[min(len(v) - 1, max(0, int(q * len(v))))]


def wall_block(a, names, by, common, band, boot, out):
    """Wall-death metrics (wallstats.py) per arm + paired B-A bootstrap. Prints and
    fills out["wall"]; silent when no game has a walllog (older result dirs)."""
    wl = []
    for i, nm in enumerate(names):
        d = {}
        for t, g in by[i].items():
            port = int(g["game"].rsplit("-", 2)[1])
            w = wallstats.load_game(a.directory / f"{man_prefix(a)}_{nm}_{port}.jsonl{wallstats.SUFFIX}", band)
            if w is not None:
                d[t] = (w, g["n"])
        wl.append(d)
    trials = sorted(wl[0].keys() & wl[1].keys() & set(common))
    if not trials:
        return
    A = [wl[0][t] for t in trials]
    B = [wl[1][t] for t in trials]
    keys = wallstats.METRIC_NAMES
    pa, pb = wallstats.wall_metrics(A), wallstats.wall_metrics(B)
    rng = random.Random(1113)
    bs = {k: [] for k in keys}
    for _ in range(boot):
        idx = [rng.randrange(len(trials)) for _ in trials]
        ma = wallstats.wall_metrics([A[j] for j in idx])
        mb = wallstats.wall_metrics([B[j] for j in idx])
        for k in keys:
            if ma[k] == ma[k] and mb[k] == mb[k]:
                bs[k].append(mb[k] - ma[k])
    res = dict(trials=len(trials), arms={names[0]: pa, names[1]: pb}, diff={})
    for k in keys:
        s_ = sorted(bs[k])
        res["diff"][k] = dict(diff=pb[k] - pa[k], ci95=[pct(s_, .025), pct(s_, .975)] if s_ else None)
    for nm, W in zip(names, (A, B)):
        dw = sorted(x for g, _ in W for x in g["dwells"])
        kw, ki = Counter(), Counter()
        for g, _ in W:
            kw.update(g["killers_wall"]); ki.update(g["killers_int"])
        res.setdefault("detail", {})[nm] = dict(
            wall_deaths=len(dw), median_dwell=statistics.median(dw) if dw else None,
            corner_deaths=sum(g["corner_deaths"] for g, _ in W),
            killers_wall=kw.most_common(6), killers_interior=ki.most_common(6))
    out["wall"] = res
    f = lambda k, v: (f"{100 * v:6.2f}%" if k in ("wall_exposure", "wall_death_share") else f"{v:7.3f}")  # noqa: E731
    print(f"  wall (<= {wallstats.WALL_R:.0f} px, band W{band[0]}-{band[1]}, {len(trials)} paired trials):")
    for k in keys:
        d = res["diff"][k]
        ci = f"[{d['ci95'][0]:+.3f}, {d['ci95'][1]:+.3f}]" if d["ci95"] else "[n/a]"
        print(f"    {k:>20}: {names[0]}={f(k, pa[k])} {names[1]}={f(k, pb[k])}  B-A {d['diff']:+.4f} paired 95% {ci}")
    for nm in names:
        d = res["detail"][nm]
        print(f"    {nm}: {d['wall_deaths']} wall deaths ({d['corner_deaths']} corner), median dwell {d['median_dwell']} ticks;"
              f" nearest threat at wall {d['killers_wall']}; interior {d['killers_interior']}")


def save_block(a, names, by, out):
    """FSM_SAVE_GRUNT counters (brain.save_stats, written to the walllog as kind "save"):
    share of ticks in protect / hold mode, how save mode ended, per arm. Silent when absent."""
    res = {}
    for i, nm in enumerate(names):
        tot, ng = Counter(), 0
        for t, g in by[i].items():
            port = int(g["game"].rsplit("-", 2)[1])
            w = wallstats.load_game(a.directory / f"{man_prefix(a)}_{nm}_{port}.jsonl{wallstats.SUFFIX}", (0, 999))
            if w is not None:
                tot.update(w["save"]); ng += 1
        if tot.get("protect") or tot.get("hold") or any(k.startswith("end_") for k in tot):
            res[nm] = dict(games=ng, **tot)
    if not res:
        return
    out["save"] = res
    print("  save mode (FSM_SAVE_GRUNT; all waves, whole games):")
    for nm, t in res.items():
        n = t.get("ticks", 0) or 1
        ends = {k[4:]: v for k, v in t.items() if k.startswith("end_")}
        hends = {k[8:]: v for k, v in t.items() if k.startswith("holdend_")}
        print(f"    {nm}: {t['games']} games, {t.get('ticks', 0)} ticks: protect {100 * t.get('protect', 0) / n:.2f}%, "
              f"hold {100 * t.get('hold', 0) / n:.2f}%, {t.get('starts', 0)} entries "
              f"({(t.get('protect', 0) + t.get('hold', 0)) / max(t.get('starts', 0), 1):.1f} ticks each); ended by {ends}; "
              f"{t.get('hold_starts', 0)} hold entries ({t.get('hold', 0) / max(t.get('hold_starts', 0), 1):.1f} hold ticks each), "
              f"hold ended by {hends}")


def man_prefix(a):
    return json.loads((a.directory / "manifest.json").read_text())["prefix"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("directory", type=Path)
    ap.add_argument("--band", type=int, nargs=2, default=(5, 25))
    ap.add_argument("--boot", type=int, default=10000)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    man = json.loads((a.directory / "manifest.json").read_text())
    names, prefix, base = man["names"], man["prefix"], man["port_base"]
    arms, excl = load(a.directory, prefix, band=tuple(a.band))
    by = []
    for i, nm in enumerate(names):
        d = {}
        for g in arms.get(f"{prefix}_{nm}", []):
            port = int(g["game"].rsplit("-", 2)[1])
            d[port - base - (0 if i == 0 else man.get("b_port_offset", 2000))] = g
        by.append(d)
    common = sorted(by[0].keys() & by[1].keys())
    out = dict(prefix=prefix, names=names, band=a.band, exclusions=dict(excl),
               paired_trials=len(common), arms={})
    for i, nm in enumerate(names):
        gs = list(by[i].values())
        inb = [g for g in gs if g["n"]]
        m = agg(gs)
        out["arms"][nm] = dict(games=len(gs), mean_wave=waves(gs), median_wave=statistics.median(g["wave"] for g in gs),
                               band_games=len(inb), **(m or {}))
    A = [by[0][t] for t in common]
    B = [by[1][t] for t in common]
    rng = random.Random(2084)
    keys = ("wave", "dw", "net")
    pt = dict(wave=waves(B) - waves(A), dw=agg(B)["dw"] - agg(A)["dw"], net=agg(B)["net"] - agg(A)["net"])
    boots = {k: [] for k in keys}
    ub = {k: [] for k in keys}
    for _ in range(a.boot):
        idx = [rng.randrange(len(common)) for _ in common]
        ra, rb = [A[j] for j in idx], [B[j] for j in idx]
        boots["wave"].append(waves(rb) - waves(ra))
        ma, mb = agg(ra), agg(rb)
        if ma and mb:
            boots["dw"].append(mb["dw"] - ma["dw"]); boots["net"].append(mb["net"] - ma["net"])
        ua = [rng.choice(A) for _ in A]; ub_ = [rng.choice(B) for _ in B]
        ub["wave"].append(waves(ub_) - waves(ua))
        xa, xb = agg(ua), agg(ub_)
        if xa and xb:
            ub["dw"].append(xb["dw"] - xa["dw"]); ub["net"].append(xb["net"] - xa["net"])
    out["paired_diff_B_minus_A"] = {}
    for k in keys:
        s = sorted(boots[k]); u = sorted(ub[k])
        out["paired_diff_B_minus_A"][k] = dict(
            diff=pt[k], ci95=[pct(s, .025), pct(s, .975)], unpaired_ci95=[pct(u, .025), pct(u, .975)])
    wl = [(b["wave"] > x["wave"]) - (b["wave"] < x["wave"]) for x, b in zip(A, B)]
    out["per_trial_wave"] = dict(B_wins=wl.count(1), ties=wl.count(0), A_wins=wl.count(-1),
                                 corr=None)
    try:
        out["per_trial_wave"]["corr"] = statistics.correlation([g["wave"] for g in A], [g["wave"] for g in B])
    except Exception:
        pass
    print(f"{prefix}  arms A={names[0]} B={names[1]}  band W{a.band[0]}-{a.band[1]}  paired trials={len(common)}")
    for nm, v in out["arms"].items():
        print(f"  {nm:>10}: n={v['games']:4d} meanW={v['mean_wave']:6.2f} medW={v['median_wave']:5.1f} "
              f"d/w={v.get('dw', float('nan')):.3f} score/w={v.get('spw', float('nan')):8.0f} NET={v.get('net', float('nan')):+.3f}"
              f" rescues/w={v.get('rpw', float('nan')):.3f}")
    for k, v in out["paired_diff_B_minus_A"].items():
        print(f"  B-A {k:>4}: {v['diff']:+.3f}  paired 95% [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}]"
              f"   unpaired [{v['unpaired_ci95'][0]:+.3f}, {v['unpaired_ci95'][1]:+.3f}]")
    p = out["per_trial_wave"]
    print(f"  per-trial wave: B wins {p['B_wins']}, ties {p['ties']}, A wins {p['A_wins']}; "
          f"A-B wave correlation {p['corr']}")
    if excl:
        print("  excluded:", dict(excl))
    wall_block(a, names, by, common, tuple(a.band), a.boot, out)
    save_block(a, names, by, out)
    if a.json:
        a.json.write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
