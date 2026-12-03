#!/usr/bin/env python3
"""wavestate_compare.py - is a poked (--start-wave) wave the same as a naturally reached one?

  python3 tools/mamelab/wavestate_compare.py --natural DIR --poked DIR --wave 9 [--asm robomame.asm] [--min-lives 2]

Reads the `<stem>.wavestate` files that `run_ab.py --dump-wave-state` (mame_lab_pkg.py
--dump-wave-state) wrote into each directory and compares, for one wave number:

  1. the per-wave snapshot the ROM's $2B7C wrote at wave start ($BDEE-$BE03: 12 difficulty
     variables, then the object counts), natural wave-change dumps vs the poked games' start dumps;
  2. the live difficulty variables and counters $BE5C-$BE71 at the first in-play tick;
  3. entity counts by type at the first in-play tick;
  4. (optional, --asm) the snapshot against the ROM's own tables read from the disassembly: object
     counts ($2E24..) and the twelve difficulty variables (tables from $2C20, 43 bytes each, min/max
     clamped; valid for the ROM's normal difficulty, see below).

History: on waves 5-13 the ROM picks the difficulty column by the CMOS difficulty setting (3 here, "easier")
unless the player has >= 3 men after the wave-clear bonus man; from wave 14 on it always uses the normal
column ($2B7C). --min-lives (default 2 = header lives while playing the wave) keeps only the natural samples
that got the normal column; the poked games always do when started with --start-lives >= 2 (the default is 2).

Every byte offset is reported as the set of values seen in each group. A cell that differs between
groups is listed; fields that are history, not wave number (score, lives, next-free-man) are
listed separately. Exit status 1 if any wave-number-dependent cell differs.
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

BASE = 0xBDE4
# snapshot layout (robomame.asm): $BDEE.. 12 difficulty bytes ($BE5C-$BE67 equivalents), then counts
DIFF_NAMES = ["grunt_delay", "grunt_throttle", "enf_per_sph", "enf_spark", "sph_delay", "hulk_speed",
              "brain_missile", "brain_speed", "tank_fire", "shell_aim", "quark_delay", "quark_move"]
COUNT_NAMES = ["grunts", "electrodes", "mommies", "daddies", "mikeys", "hulks", "brains", "sphereoids",
               "quarks", "tanks"]
HISTORY = {"score": range(0xBDE4, 0xBDE8), "next_free_man": range(0xBDE8, 0xBDEC), "lives": [0xBDEC]}
COUNT_TABLE = {"grunts": 0x2E24, "electrodes": 0x2E4C, "mommies": 0x2E74, "daddies": 0x2E9C, "mikeys": 0x2EC4,
               "hulks": 0x2EEC, "brains": 0x2F14, "sphereoids": 0x2F3C, "quarks": 0x2F64}


def rom_bytes(asm_path):
    mem = {}
    for ln in Path(asm_path).read_text().splitlines():
        m = re.match(r"^([0-9A-F]{4}):\s+((?:[0-9A-F]{2}\s?)+)", ln)
        if m:
            a = int(m.group(1), 16)
            for i, b in enumerate(m.group(2).split()):
                mem[a + i] = int(b, 16)
    return mem


def rom_expected(mem, wave):
    """{cell address: value} the ROM's $2B7C writes for `wave` at the normal difficulty column."""
    i = wave
    while i > 40:
        i -= 20
    out = {}
    for k in range(12):
        base = 0x2C20 + 43 * k                       # [mult][min][max][40 values]
        v = min(max(mem[base + 2 + i], mem[base + 1]), mem[base + 2])
        out[0xBDEE + k] = v
    for n, t in COUNT_TABLE.items():
        out[0xBDFA + COUNT_NAMES.index(n)] = mem[t + i - 1]
    out[0xBE03] = 0                                  # tanks: none at wave start
    return out


def name_of(addr):
    if 0xBDEE <= addr < 0xBDFA:
        return DIFF_NAMES[addr - 0xBDEE]
    if 0xBDFA <= addr < 0xBE04:
        return COUNT_NAMES[addr - 0xBDFA]
    if 0xBE5C <= addr < 0xBE68:
        return "cur_" + DIFF_NAMES[addr - 0xBE5C]
    if 0xBE68 <= addr < 0xBE72:
        return "cur_" + COUNT_NAMES[addr - 0xBE68]
    for n, rg in HISTORY.items():
        if addr in rg:
            return n
    return f"${addr:04X}"


def load(directory, wave):
    """-> dict kind -> list of records for this wave. kind: start, transition, play."""
    out = {"start": [], "transition": [], "play": []}
    for p in sorted(Path(directory).glob("*.wavestate")):
        for ln in p.read_text().splitlines():
            r = json.loads(ln)
            if r["wave"] == wave:
                r["bytes"] = bytes.fromhex(r["block"])
                out[r["kind"]].append(r)
    return out


def values(recs, lo, hi):
    cells = {}
    for a in range(lo, hi):
        cells[a] = Counter(r["bytes"][a - BASE] for r in recs)
    return cells


SOFT = {0xBE6A, 0xBE6B, 0xBE6C}     # family counters: a human can already be dead on the first in-play tick


def compare_cells(label, ca, cb, na, nb):
    """Value sets per cell. A SOFT cell (family counter) only counts as a difference when the largest value differs."""
    bad, hist = [], []
    print(f"  {label}")
    for a in sorted(ca):
        sa, sb = set(ca[a]), set(cb[a])
        nm = name_of(a)
        hs = any(a in rg for rg in HISTORY.values())
        if sa != sb:
            soft = a in SOFT and max(sa) == max(sb)
            if not soft:
                (hist if hs else bad).append(a)
            print(f"    {'soft' if soft else 'DIFF'} {nm:>16} ${a:04X}: natural {dict(sorted(ca[a].items()))} poked {dict(sorted(cb[a].items()))}")
    if not bad and not hist:
        print(f"    all {len(ca)} cells identical (value sets over {na} natural / {nb} poked samples)")
    return bad, hist


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--natural", type=Path, required=True)
    ap.add_argument("--poked", type=Path, required=True)
    ap.add_argument("--wave", type=int, required=True)
    ap.add_argument("--asm", type=Path, help="robomame.asm (the ROM disassembly) for the table check")
    ap.add_argument("--min-lives", type=int, default=2,
                    help="keep samples (natural and poked) whose header lives while playing the wave is >= this")
    ap.add_argument("--max-lives", type=int, default=99, help="... and <= this")
    a = ap.parse_args()
    nat, pok = load(a.natural, a.wave), load(a.poked, a.wave)
    # natural: the wave-change ("transition") dump; poked: the "start" dump taken when the warp replies
    n_tr, p_tr = nat["transition"], pok["start"]
    n_pl, p_pl = nat["play"], pok["play"]
    print("natural lives while playing the wave:", dict(sorted(Counter(r['lives'] for r in n_pl).items())))
    print("poked lives while playing the wave:   ", dict(sorted(Counter(r['lives'] for r in p_pl).items())))

    def strat(tr, pl):
        keep = {r["game"] for r in pl if a.min_lives <= r["lives"] <= a.max_lives}
        return [r for r in tr if r["game"] in keep], [r for r in pl if r["game"] in keep]
    n_tr, n_pl = strat(n_tr, n_pl)
    p_tr, p_pl = strat(p_tr, p_pl)
    print(f"kept with {a.min_lives} <= lives <= {a.max_lives}: natural {len(n_pl)}, poked {len(p_pl)}")
    print(f"wave {a.wave}: natural {len(n_tr)} transition / {len(n_pl)} play dumps; "
          f"poked {len(p_tr)} start / {len(p_pl)} play dumps")
    if not (n_tr and p_tr and n_pl and p_pl):
        print("not enough samples")
        return 2
    bad = []
    b1, h1 = compare_cells("1. ROM snapshot $BDEE-$BE03 at wave start", values(n_tr, 0xBDEE, 0xBE04),
                           values(p_tr, 0xBDEE, 0xBE04), len(n_tr), len(p_tr))
    b2, h2 = compare_cells("2. live difficulty vars + counters $BE5C-$BE71 at first in-play tick",
                           values(n_pl, 0xBE5C, 0xBE72), values(p_pl, 0xBE5C, 0xBE72), len(n_pl), len(p_pl))
    bad = b1 + b2
    print("  history fields (expected to differ or not): ")
    for nm, rg in HISTORY.items():
        for src, recs in (("natural", n_tr), ("poked", p_tr)):
            vs = Counter(bytes(r["bytes"][x - BASE] for x in rg).hex() for r in recs)
            print(f"    {nm:>14} {src:>8}: {dict(vs.most_common(6))}")
    print("  3. entity counts by type at the first in-play tick (min..max over samples):")
    names = sorted({k for r in n_pl + p_pl for k in r["ents"]})
    for k in names:
        va = [r["ents"].get(k, 0) for r in n_pl]
        vb = [r["ents"].get(k, 0) for r in p_pl]
        flag = "" if (min(va), max(va)) == (min(vb), max(vb)) else "   <-- range differs"
        print(f"    {k:>16}: natural {min(va)}..{max(va)}   poked {min(vb)}..{max(vb)}{flag}")
    if a.asm:
        want = rom_expected(rom_bytes(a.asm), a.wave)
        print("  4. snapshot vs the ROM tables read from the disassembly:")
        for addr, v in sorted(want.items()):
            for src, recs in (("natural", n_tr), ("poked", p_tr)):
                got = {r["bytes"][addr - BASE] for r in recs}
                if got != {v}:
                    print(f"    {name_of(addr):>16} ${addr:04X} table {v:3d}  {src:>8} {sorted(got)}   <-- MISMATCH")
                    bad.append(addr)
        if not [x for x in bad if x in want]:
            print(f"    all {len(want)} cells (12 difficulty variables, object counts) equal the ROM table value, natural and poked")
    print("RESULT:", "wave-number-dependent cells DIFFER" if bad else "no wave-number-dependent cell differs")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
