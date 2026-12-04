#!/usr/bin/env python3
"""same_games.py - are the per-game outputs of two result directories identical? (stdlib only)

  python3 tools/mamelab/same_games.py OLD_DIR NEW_DIR --old-port-base 23000 --new-port-base 40000 --trials 10 [--prefix w1 --arm base]

Compares trial by trial (port = port_base + trial): the game line of the `.out` file (max wave, score,
deaths, steps; the seconds-per-game figure is timing, ignored), the per-wave `.jsonl` rows and the
`.walllog` records, ignoring the wall-clock stamp `t` and the game id (it contains the port). New-style
per-wave fields (`cleared`, `ticks`, `lives0`) in NEW are ignored unless --strict. Used for the
"no new flag = bit-identical" check (docs/MAME_LAB.md, Start-wave episodes). Exit status 1 on any difference.
"""
import argparse
import json
import re
import sys
from pathlib import Path

GAME = re.compile(r"\[lab\] game \d+/\d+: (maxW\s+\d+\s+score\s+\d+\s+deaths\s+\d+\s+steps\s+\d+)")
NEWKEYS = {"cleared", "ticks", "lives0"}


def game_line(path):
    m = GAME.search(Path(path).read_text(errors="replace"))
    return m.group(1) if m else None


def records(path, drop):
    out = []
    for ln in Path(path).read_text().splitlines():
        r = json.loads(ln)
        out.append({k: v for k, v in r.items() if k not in drop})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old", type=Path)
    ap.add_argument("new", type=Path)
    ap.add_argument("--old-port-base", type=int, required=True)
    ap.add_argument("--new-port-base", type=int, required=True)
    ap.add_argument("--trials", type=int, default=10)
    ap.add_argument("--prefix", default="w1")
    ap.add_argument("--arm", default="base")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    bad = same = 0
    for t in range(a.trials):
        o = a.old / f"{a.prefix}_{a.arm}_{a.old_port_base + t}"
        n = a.new / f"{a.prefix}_{a.arm}_{a.new_port_base + t}"
        diffs = []
        if game_line(str(o) + ".out") != game_line(str(n) + ".out"):
            diffs.append(f"game line {game_line(str(o) + '.out')!r} vs {game_line(str(n) + '.out')!r}")
        drop = {"t", "game"} | (set() if a.strict else NEWKEYS)
        if records(str(o) + ".jsonl", {"t", "game"}) != records(str(n) + ".jsonl", drop):
            diffs.append("per-wave rows differ")
        if records(str(o) + ".jsonl.walllog", {"game"}) != records(str(n) + ".jsonl.walllog", {"game"}):
            diffs.append("walllog differs")
        if diffs:
            bad += 1
            print(f"trial {t}: DIFFERENT: {'; '.join(diffs)}")
        else:
            same += 1
            print(f"trial {t}: identical ({game_line(str(n) + '.out')})")
    print(f"{same} identical, {bad} different of {a.trials}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
