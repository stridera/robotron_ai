#!/usr/bin/env python3
"""wave_stats.py - per-wave statistics for a run_ab.py result directory (stdlib only).

  python3 tools/mamelab/wave_stats.py <results dir> [--waves 9 19] [--boot 4000] [--console FILE] [--json out]

Built for start-wave / max-waves episodes (docs/MAME_LAB.md, "Start-wave episodes") but works on
natural games too. For every wave number and every arm:

  games      games (valid trials) that played the wave
  d/wave     deaths on that wave per game that played it, with a 95% bootstrap interval (games resampled)
  cleared    share of those games in which the wave was cleared (a death-limited game that ended on the wave is not)
  sec        mean game seconds spent on the wave (ticks / 15; `ticks` rows, else in-play ticks from the walllog)
  killers    top 3 of the nearest non-family entity at the moment of each death (walllog "death" records)

With two arms sharing trials it adds, per wave, the paired A - B difference of deaths per game with a 95%
bootstrap interval over the trials that played the wave in both arms. `--console FILE` (a JSON
{wave: [games, deaths, ...]} as written by analysis_base4/digits.py) adds the console deaths per wave
beside each lab figure. Games whose episodes.jsonl line is not valid are left out.
"""
import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import wallstats  # noqa: E402

TICKS_PER_S = 15.0       # one decision tick = 4 frames at 60 Hz


def boot_mean_ci(vals, boot=4000, seed=2084):
    """(mean, lo, hi): 95% percentile bootstrap interval of the mean."""
    n = len(vals)
    if not n:
        return float("nan"), float("nan"), float("nan")
    m = sum(vals) / n
    if n == 1:
        return m, m, m
    rng = random.Random(seed)
    bs = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(boot))
    return m, bs[int(0.025 * boot)], bs[min(boot - 1, int(0.975 * boot))]


def load_game(directory, prefix, arm, port):
    """One game -> {wave: dict(deaths, cleared, ticks, killers Counter)} or None if its files are missing."""
    stem = Path(directory) / f"{prefix}_{arm}_{port}"
    try:
        rows = [json.loads(ln) for ln in stem.with_suffix(".jsonl").read_text().splitlines() if ln.strip()]
    except OSError:
        return None
    waves = {}
    for i, r in enumerate(rows):
        waves[r["wave"]] = dict(deaths=r["deaths"], ticks=r.get("ticks"),
                                cleared=r["cleared"] if "cleared" in r else i + 1 < len(rows),
                                killers=Counter())
    try:
        wl = [json.loads(ln) for ln in Path(str(stem) + ".jsonl" + wallstats.SUFFIX).read_text().splitlines()]
    except OSError:
        wl = []
    for r in wl:
        if r["kind"] == "death" and r["wave"] in waves:
            waves[r["wave"]]["killers"][r["near"][0][0] if r["near"] else "none"] += 1
        elif r["kind"] == "game":
            for w, (t, _wt) in r["waves"].items():
                if int(w) in waves and waves[int(w)]["ticks"] is None:
                    waves[int(w)]["ticks_inplay"] = t
    return waves


def load_arms(directory):
    directory = Path(directory)
    man = json.loads((directory / "manifest.json").read_text())
    names, prefix = man["names"], man["prefix"]
    arms = {nm: {} for nm in names}
    for ln in (directory / "episodes.jsonl").read_text().splitlines():
        e = json.loads(ln)
        if not e.get("valid"):
            continue
        g = load_game(directory, prefix, e["arm"], e["port"])
        if g is not None:
            arms[e["arm"]][e["trial"]] = g
    return names, {nm: d for nm, d in arms.items() if d}


def wave_rows(games, boot):
    """games: {trial: {wave: rec}} -> {wave: row}."""
    per = defaultdict(list)
    for t, g in games.items():
        for w, rec in g.items():
            per[w].append((t, rec))
    out = {}
    for w, lst in sorted(per.items()):
        d = [rec["deaths"] for _, rec in lst]
        m, lo, hi = boot_mean_ci(d, boot)
        ticks = [rec["ticks"] if rec["ticks"] is not None else rec.get("ticks_inplay") for _, rec in lst]
        ticks = [x for x in ticks if x is not None]
        kil = Counter()
        for _, rec in lst:
            kil.update(rec["killers"])
        out[w] = dict(games=len(lst), deaths_per_game=m, ci95=[lo, hi],
                      cleared=sum(1 for _, rec in lst if rec["cleared"]) / len(lst),
                      mean_seconds=(sum(ticks) / len(ticks) / TICKS_PER_S) if ticks else None,
                      deaths_total=sum(d), killers=kil.most_common(3),
                      killer_total=sum(kil.values()))
    return out


def paired(ga, gb, boot):
    """{wave: dict(n, diff, ci95)}: A - B deaths per game over trials that played the wave in both arms."""
    out = {}
    waves = {w for g in ga.values() for w in g} & {w for g in gb.values() for w in g}
    for w in sorted(waves):
        diffs = [ga[t][w]["deaths"] - gb[t][w]["deaths"] for t in sorted(ga.keys() & gb.keys())
                 if w in ga[t] and w in gb[t]]
        if diffs:
            m, lo, hi = boot_mean_ci(diffs, boot, seed=1203)
            out[w] = dict(n=len(diffs), diff=m, ci95=[lo, hi])
    return out


def fmt_killers(row):
    tot = row["killer_total"] or 1
    return ", ".join(f"{n} {100 * c / tot:.0f}%" for n, c in row["killers"]) or "-"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("directory", type=Path)
    ap.add_argument("--waves", type=int, nargs="*", help="only these wave numbers (default: all that were played)")
    ap.add_argument("--boot", type=int, default=4000)
    ap.add_argument("--console", type=Path, help="console per-wave JSON {wave: [games, deaths, ...]}")
    ap.add_argument("--min-games", type=int, default=1)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    names, arms = load_arms(a.directory)
    console = json.loads(a.console.read_text()) if a.console else {}
    res = dict(directory=str(a.directory), arms={}, paired={})
    for nm, games in arms.items():
        res["arms"][nm] = dict(episodes=len(games), waves=wave_rows(games, a.boot))
    print(f"{a.directory}")
    for nm, v in res["arms"].items():
        print(f"arm {nm}: {v['episodes']} valid episodes")
        print("  wave games  d/wave [95% CI]        cleared  sec    console d/w (n)   top killers")
        for w, r in v["waves"].items():
            if (a.waves and w not in a.waves) or r["games"] < a.min_games:
                continue
            c = console.get(str(w))
            cs = f"{c[1] / c[0]:5.2f} ({c[0]:3d})" if c else "      -     "
            sec = f"{r['mean_seconds']:5.1f}" if r["mean_seconds"] is not None else "    -"
            print(f"  {w:4d} {r['games']:5d}  {r['deaths_per_game']:5.2f} [{r['ci95'][0]:5.2f},{r['ci95'][1]:5.2f}]  "
                  f"{100 * r['cleared']:5.1f}%  {sec}  {cs}   {fmt_killers(r)}")
    if len(names) == 2 and all(n in arms for n in names):
        pa = paired(arms[names[0]], arms[names[1]], a.boot)
        res["paired"] = pa
        print(f"paired {names[0]} - {names[1]} (deaths per game, same trials):")
        for w, p in pa.items():
            if a.waves and w not in a.waves:
                continue
            print(f"  wave {w:3d}: n={p['n']:4d}  {p['diff']:+.3f}  [{p['ci95'][0]:+.3f},{p['ci95'][1]:+.3f}]")
    if a.json:
        a.json.write_text(json.dumps(res, indent=2, default=list))


if __name__ == "__main__":
    main()
