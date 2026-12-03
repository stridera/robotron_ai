#!/usr/bin/env python3
"""startwave_table.py - one table of single-wave base results next to the console figures (stdlib only).

  python3 tools/mamelab/startwave_table.py ROOT --waves 9 19 29 39 25 30 35 40 --acts 8 4 [--console FILE] [--arm base]

ROOT/act<A>/w<N> is a run_ab.py result directory (`--out-root ROOT/act<A> --prefix w<N>`). Prints a markdown
table per ACT setting: episodes, deaths per wave with 95% interval, share of episodes that cleared the wave,
mean game seconds, top 3 killers; and, from --console (analysis_base4/out/console_perwave.json,
{wave: [games, deaths, hud deaths]}), the console deaths per wave with a bootstrap-free normal interval
(per-game variance is not in that file, so only the point value and n are shown).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wave_stats  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", type=Path)
    ap.add_argument("--waves", type=int, nargs="+", required=True)
    ap.add_argument("--acts", type=int, nargs="+", default=[8, 4])
    ap.add_argument("--arm", default=None, help="arm name (default: the first arm that has games)")
    ap.add_argument("--console", type=Path)
    ap.add_argument("--boot", type=int, default=4000)
    ap.add_argument("--json", type=Path)
    a = ap.parse_args()
    console = json.loads(a.console.read_text()) if a.console else {}
    res = {}
    for act in a.acts:
        print(f"\nACT {act}\n")
        print("| wave | episodes | deaths/wave (95% CI) | cleared | mean s | top 3 killers (share of deaths) | console deaths/wave (n games) |")
        print("|---|---|---|---|---|---|---|")
        for w in a.waves:
            d = a.root / f"act{act}" / f"w{w}"
            if not (d / "episodes.jsonl").exists():
                print(f"| {w} | (no results) | | | | | |")
                continue
            names, arms = wave_stats.load_arms(d)
            nm = a.arm or next(iter(arms))
            row = wave_stats.wave_rows(arms[nm], a.boot).get(w)
            if row is None:
                print(f"| {w} | 0 | | | | | |")
                continue
            c = console.get(str(w))
            cs = f"{c[1] / c[0]:.2f} ({c[0]})" if c else "-"
            sec = f"{row['mean_seconds']:.0f}" if row["mean_seconds"] is not None else "-"
            print(f"| {w} | {row['games']} | {row['deaths_per_game']:.2f} [{row['ci95'][0]:.2f}, {row['ci95'][1]:.2f}] | "
                  f"{100 * row['cleared']:.0f}% | {sec} | {wave_stats.fmt_killers(row)} | {cs} |")
            res[f"act{act}_w{w}"] = dict(row, console=c)
    if a.json:
        a.json.write_text(json.dumps(res, indent=2, default=list))


if __name__ == "__main__":
    main()
