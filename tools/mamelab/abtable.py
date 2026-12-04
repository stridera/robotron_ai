#!/usr/bin/env python3
"""abtable.py - one line per (setting, wave) from abreport.py over several result dirs (stdlib only).

  python3 tools/mamelab/abtable.py <stage dir>        # stage/<setting>/w<wave>/ ... (iter.sh layout)
  python3 tools/mamelab/abtable.py <dir> <dir> ...    # explicit result dirs

Columns: base and knob deaths/episode, paired deaths difference A-B (positive = knob has fewer) with 95% interval,
economy difference B-A (score/25000 - deaths per episode), died-in-first-10-s share B-A in points, reversals/s and
net displacement at 3 s of the knob arm.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import abreport   # noqa: E402


def dirs(args):
    out = []
    for a in args:
        p = Path(a)
        if (p / "manifest.json").exists():
            out.append(p)
        else:
            out += sorted(q.parent for q in p.glob("*/*/manifest.json"))
    return out


def main():
    print(f"{'setting':22s} {'W':>3s} {'n':>4s} {'base':>6s} {'knob':>6s}  {'deaths A-B [95% CI]':26s} {'economy B-A [95% CI]':26s} {'d10 B-A':>8s} {'rev/s':>6s} {'net3':>5s}")
    for d in dirs(sys.argv[1:]):
        text, res = abreport.report(str(d), True)
        for w, r in res.items():
            if "dd" not in r:
                continue
            tr = r.get("trace", {}).get("knob", {})
            tb = r.get("trace", {}).get("base", {})
            d10 = (tr.get("died10", float("nan")) - tb.get("died10", float("nan"))) * 100 if tr and tb else float("nan")
            print(f"{d.parent.name + '/' + d.name:22s} {w:3d} {r['n']:4d} {r['deaths_a']:6.2f} {r['deaths_b']:6.2f}  "
                  f"{r['dd'][0]:+.2f} [{r['dd'][1]:+.2f},{r['dd'][2]:+.2f}]".ljust(66)
                  + f" {r['eco'][0]:+.2f} [{r['eco'][1]:+.2f},{r['eco'][2]:+.2f}]".ljust(27)
                  + f" {d10:+7.1f} {tr.get('rev', float('nan')):6.1f} {tr.get('net3', float('nan')):5.0f}")


if __name__ == "__main__":
    main()
