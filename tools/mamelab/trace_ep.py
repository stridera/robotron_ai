"""trace_ep.py - per-tick episode trace for the pkg lab (stdlib only; off unless LAB_TRACE=1).

mame_lab_pkg.py feeds an EpTrace one record per in-play decision tick and one per death and writes
`<stem>.jsonl.trace` (JSON lines: kind "t" tick, "d" death). Nothing here is read by the decision.

  t: [step, wave, x, y, mv, fr, ng100, oct150, ng150, nearest_grunt_px, mode, all_grunts]   (mode: 0, 1 breakout, 2 evade; player position BEFORE the step)
     plus "sc" (score) and "e" ([[name, x, y]] of every entity, integer pixels) for missile_signatures.py, which converts
     these records back to its own per-tick form (one trace implementation serves both the opening and the missile tools)
  d: step, wave, x, y, mv (the last command), ents = [[name, x, y]] of the non-family entities within 250 px
signature.py turns these into the console-style opening statistics (docs/MAME_LAB.md).
"""
import json
import math

SUFFIX = ".trace"
FAMILY = frozenset(("Mikey", "Mommy", "Daddy"))


def enclosure(x, y, ents):
    """(grunts within 100 px, octants occupied by a grunt within 150 px, grunts within 150 px, nearest grunt px)."""
    n100 = n150 = 0
    octs = set()
    near = 1e9
    for name, ex, ey in ents:
        if name != "Grunt":
            continue
        d = math.hypot(ex - x, ey - y)
        near = min(near, d)
        if d <= 100.0:
            n100 += 1
        if d <= 150.0:
            n150 += 1
            octs.add(int(((math.degrees(math.atan2(ey - y, ex - x)) + 22.5) % 360.0) // 45.0))
    return n100, len(octs), n150, round(near, 1)


class EpTrace:
    def __init__(self, game_id):
        self.game = game_id
        self.lines = []

    def tick(self, step, wave, x, y, mv, fr, ents, mode=0, score=0):
        """ents = [(name, x, y)] in planner pixels."""
        n100, o150, n150, near = enclosure(x, y, ents)
        self.lines.append(dict(k="t", v=[step, wave, round(x, 1), round(y, 1), mv, fr, n100, o150, n150, near, mode, sum(1 for e in ents if e[0] == "Grunt")],
                               sc=score, e=[[n, round(ex), round(ey)] for n, ex, ey in ents]))

    def death(self, step, wave, x, y, mv, ents):
        near = [[n, round(ex, 1), round(ey, 1)] for n, ex, ey in ents
                if n not in FAMILY and math.hypot(ex - x, ey - y) <= 250.0]
        self.lines.append(dict(k="d", step=step, wave=wave, x=round(x, 1), y=round(y, 1), mv=mv, ents=near))

    def write(self, path):
        with open(path, "a") as f:
            f.write(json.dumps(dict(k="g", game=self.game)) + "\n")
            for r in self.lines:
                f.write(json.dumps(r) + "\n")
