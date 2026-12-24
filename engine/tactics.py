"""Default-off target-choice knobs (2026-12-23). All read the sprites the brain already has
(class + position) and the wave number; none reads game memory.

  FSM_ELEC_EXTENTS k   per-wave electrode shape. The ROM picks the electrode picture from
                       (wave-1) % 10 (robomame.asm $2A5F); waves 10, 20, ... use an 18x7 one, the
                       others at most 10x10. Sprites are reported from their top-left side (lab: the
                       blitter destination; console: the detector box sits a fixed distance from the
                       left edge and top, whatever the size), so a different picture's centre lies
                       elsewhere: k > 0 moves this wave's electrodes by that difference from 10x9, and
                       treats the part beyond 10x9 (x k) as solid, in the planner and in the FSM's
                       obstacle distance.
  FSM_FAM_CLUSTER      1 = brain waves only, 2 = all waves. Head for a group of >= 3 family members
                       (within 100 px of each other's centre member) when it is at most 1.5 x as far
                       as the nearest one, with hysteresis.
  FSM_HULK_CLUSTER_FAM with FSM_HULK_CLUSTER (planner): also hide family whose straight path enters
                       a group of >= 2 hulks.
  FSM_ENDGAME_FOCUS N  with <= 2 civilians and <= N killables left, hunt the nearest spheroid /
                       quark / tank / brain instead of walking to far civilians.
  FSM_MIKEY_LAST       brain waves (wave % 5 == 0): every brain targets the first family-list slot,
                       a Mikey (asm $1B95). Rescue the others first and leave that one.

The wave number comes from brain.set_wave(); unknown (None) switches the wave-dependent parts off.
State is per wave and per life (reset()).
"""
import math
import os

ELEC_EXTENTS = float(os.environ.get("FSM_ELEC_EXTENTS", "0"))
FAM_CLUSTER = int(os.environ.get("FSM_FAM_CLUSTER", "0"))
HULK_CLUSTER_FAM = int(os.environ.get("FSM_HULK_CLUSTER_FAM", "0"))
HULK_CLUSTER_R = float(os.environ.get("FSM_HULK_CLUSTER", "0"))     # the planner reads the same knob
ENDGAME_FOCUS = int(os.environ.get("FSM_ENDGAME_FOCUS", "0"))
MIKEY_LAST = int(os.environ.get("FSM_MIKEY_LAST", "0"))
MIKEY_LAST_BRAINS = int(os.environ.get("FSM_MIKEY_LAST_BRAINS", "1"))

FAMILY = frozenset(("Mikey", "Mommy", "Daddy"))
KILLABLE = frozenset(("Grunt", "Brain", "Prog", "Sphereoid", "Spheroid", "Quark", "Enforcer", "Tank"))
FOCUS_TARGETS = frozenset(("Sphereoid", "Spheroid", "Quark", "Tank", "Brain"))

# ── electrode shapes: (width, height) in ROM px by (wave-1) % 10, from the descriptors at $3B05 + $2A5F[i] ──
ELEC_SHAPE = ((10, 9), (10, 9), (10, 9), (10, 9), (6, 9), (10, 9), (10, 9), (10, 10), (10, 9), (18, 7))
ELEC_STD = (10, 9)
PX_PER_ROM_X, PX_PER_ROM_Y = 2.375, 2.3     # planner px per ROM px

CLUSTER_R = 100.0      # family group radius
CLUSTER_N = 3          # members (itself included) that make a group
CLUSTER_RATIO = 1.5    # group may be at most this x as far as the nearest member
CLUSTER_KEEP = 1.25    # hysteresis: a chosen target is kept out to RATIO x this
NEAR_KEEP = 50.0       # family this close is always left visible (a free grab)
FAM_TTL = 8            # ticks a missing family member is remembered
FAM_GATE = 25.0        # px per tick: family track association
TAKEN_R = 20.0         # a track that vanishes this close to the player was rescued
FOCUS_CIVS = 2         # endgame focus: at most this many civilians known
BRAIN_WIN = 24         # ticks of brain positions kept for the convergence test
BRAIN_MIN_SPAN = 8     # ticks a brain must have been tracked to vote
BRAIN_GATE = 25.0
MIKEY_EARLY = 20       # ticks from the wave start in which a lone Mikey is taken to be the target
MIKEY_WAIT = 30        # ticks all Mikeys are hidden while the target is not yet identified


def elec_excess(wave):
    """(hx, hy): planner px by which this wave's electrode reaches beyond the standard 10x9 sprite on each
    side of its centre, x FSM_ELEC_EXTENTS. None = knob off, wave unknown, or an ordinary shape."""
    if ELEC_EXTENTS <= 0 or wave is None or wave < 1:
        return None
    w, h = ELEC_SHAPE[(wave - 1) % 10]
    hx = max(0, w - ELEC_STD[0]) / 2.0 * PX_PER_ROM_X * ELEC_EXTENTS
    hy = max(0, h - ELEC_STD[1]) / 2.0 * PX_PER_ROM_Y * ELEC_EXTENTS
    return (hx, hy) if hx > 0 or hy > 0 else None


def elec_shift(wave):
    """(dx, dy): planner px from where this wave's electrode is reported to where it is centred, relative to a
    standard 10x9 one (half the size difference; not scaled by k). None = knob off, wave unknown, or no shift.
    Right for positions anchored at the sprite's top-left side, as the console's and the lab's are; a source that
    already reports centres sets brain.elec_centred (the lab with LAB_ELEC_CENTRE=1)."""
    if ELEC_EXTENTS <= 0 or wave is None or wave < 1:
        return None
    w, h = ELEC_SHAPE[(wave - 1) % 10]
    dx = (w - ELEC_STD[0]) / 2.0 * PX_PER_ROM_X
    dy = (h - ELEC_STD[1]) / 2.0 * PX_PER_ROM_Y
    return (dx, dy) if dx or dy else None


def is_brain_wave(wave):
    return wave is not None and wave > 0 and wave % 5 == 0


def path_enters_cluster(px, py, tx, ty, hulks, r, step=15.0):
    """True when the straight walk from (px, py) to (tx, ty) comes within r of >= 2 hulks, and the
    player is not already within r of >= 2."""
    def inside(x, y):
        return sum(1 for hx, hy in hulks if (hx - x) ** 2 + (hy - y) ** 2 <= r * r) >= 2
    if len(hulks) < 2 or inside(px, py):
        return False
    d = math.hypot(tx - px, ty - py)
    n = max(1, int(math.ceil(d / step)))
    return any(inside(px + (tx - px) * i / n, py + (ty - py) * i / n) for i in range(1, n + 1))


class Track:
    __slots__ = ("x", "y", "name", "miss", "seen", "hist")

    def __init__(self, x, y, name):
        self.x, self.y, self.name, self.miss, self.seen, self.hist = x, y, name, 0, 1, []


def _associate(tracks, dets, gate, ttl):
    """Nearest-neighbour update of same-name tracks with this tick's detections [(x, y, name)]."""
    free = list(tracks)
    out = []
    for x, y, name in dets:
        best, bd = None, gate * gate
        for t in free:
            if t.name != name:
                continue
            g = 1 + min(t.miss, 2)
            d = ((t.x - x) ** 2 + (t.y - y) ** 2) / (g * g)
            if d <= bd:
                bd, best = d, t
        if best is None:
            out.append(Track(x, y, name))
        else:
            free.remove(best)
            best.x, best.y, best.miss = x, y, 0
            best.seen += 1
            out.append(best)
    for t in free:
        t.miss += 1
        if t.miss <= ttl:
            out.append(t)
    return out


def active():
    """True when any knob handled here needs the per-tick update."""
    return (FAM_CLUSTER > 0 or ENDGAME_FOCUS > 0 or MIKEY_LAST > 0
            or (HULK_CLUSTER_FAM > 0 and HULK_CLUSTER_R > 0))


class Tactics:
    def __init__(self, stats):
        self.stats = stats          # shared with brain.save_stats (lab counters, never read by a decision)
        self.reset()

    def _bump(self, k, n=1):
        self.stats[k] = self.stats.get(k, 0) + n

    def reset(self):
        self.tick = 0
        self.fam = []               # family tracks
        self.brains = []            # brain tracks with position history
        self.brain_recent = []      # brain counts of the last ticks
        self.target = None          # FAM_CLUSTER: chosen Track
        self.marked = None          # MIKEY_LAST: the Track the brains are after
        self.marked_done = False    # it is gone: brains pick the nearest from now on
        self._marked_counted = False

    # ── one tick ──────────────────────────────────────────────────────────────
    def update(self, px, py, others, sel, wave):
        """others = every non-player sprite (x, y, name, vx, vy); sel = the sprites the FSM would see.
        Returns (new sel, focus (x, y) or None)."""
        self.tick += 1
        self._bump("tk_ticks")
        self.fam = _associate(self.fam, [(s[0], s[1], s[2]) for s in others if s[2] in FAMILY], FAM_GATE, FAM_TTL)
        self.fam = [t for t in self.fam
                    if not (t.miss and (t.x - px) ** 2 + (t.y - py) ** 2 <= TAKEN_R ** 2)]
        hidden = []                 # family tracks the FSM must not see
        if MIKEY_LAST > 0:
            hidden += self._mikey(others, wave)
        cand = [t for t in self.fam if t not in hidden]
        if HULK_CLUSTER_FAM > 0 and HULK_CLUSTER_R > 0:
            hulks = [(s[0], s[1]) for s in others if s[2] == "Hulk"]
            bad = [t for t in cand if path_enters_cluster(px, py, t.x, t.y, hulks, HULK_CLUSTER_R)]
            if bad:
                self._bump("tk_hc_famdrop")
                hidden += bad
                cand = [t for t in cand if t not in bad]
        focus = None
        if ENDGAME_FOCUS > 0:
            focus = self._focus(px, py, others)
            if focus is not None:
                far = [t for t in cand if math.hypot(t.x - px, t.y - py) > NEAR_KEEP]
                hidden += far
                cand = [t for t in cand if t not in far]
        chosen = None
        if FAM_CLUSTER == 2 or (FAM_CLUSTER == 1 and is_brain_wave(wave)):
            chosen = self._cluster(px, py, cand)
        if chosen is not None:
            for t in cand:
                if t is not chosen and math.hypot(t.x - px, t.y - py) > NEAR_KEEP:
                    hidden.append(t)
        return self._apply(sel, hidden, chosen), focus

    def _apply(self, sel, hidden, chosen):
        """Remove the hidden family tracks' sprites from sel; make sure `chosen` is in it (the slot selection
        keeps only the nearest 4 family, and a dropout would hide it for a tick: add it from the track)."""
        if not hidden and chosen is None:
            return sel
        gone = [(t.x, t.y, t.name) for t in hidden if not t.miss]
        out = [s for s in sel if (s[0], s[1], s[2]) not in gone]
        if chosen is not None and not any(s[2] == chosen.name and abs(s[0] - chosen.x) < 1e-6
                                          and abs(s[1] - chosen.y) < 1e-6 for s in out):
            out.append((chosen.x, chosen.y, chosen.name, 0.0, 0.0))
        return out

    # ── FSM_FAM_CLUSTER ───────────────────────────────────────────────────────
    def _cluster(self, px, py, cand):
        """The group member to head for, or None when the stock nearest-first choice is right."""
        if not cand:
            self.target = None
            return None
        dist = lambda t: math.hypot(t.x - px, t.y - py)          # noqa: E731
        group = lambda t: sum(1 for o in cand if (o.x - t.x) ** 2 + (o.y - t.y) ** 2 <= CLUSTER_R ** 2)  # noqa: E731
        nearest = min(cand, key=dist)
        d0 = dist(nearest)
        t = self.target
        if t is not None and (t not in cand or group(t) < CLUSTER_N
                              or dist(t) > CLUSTER_RATIO * CLUSTER_KEEP * d0):
            t = None
        if t is None and d0 > NEAR_KEEP:
            ok = [c for c in cand if not c.miss and dist(c) <= CLUSTER_RATIO * d0 and group(c) >= CLUSTER_N]
            if ok:
                t = min(ok, key=dist)
        self.target = t
        if t is None or t is nearest:
            return None
        self._bump("tk_fc_redirect")
        return t

    # ── FSM_ENDGAME_FOCUS ─────────────────────────────────────────────────────
    def _focus(self, px, py, others):
        if len(self.fam) > FOCUS_CIVS:
            return None
        if sum(1 for s in others if s[2] in KILLABLE) > ENDGAME_FOCUS:
            return None
        targets = [s for s in others if s[2] in FOCUS_TARGETS]
        if not targets:
            return None
        t = min(targets, key=lambda s: (s[0] - px) ** 2 + (s[1] - py) ** 2)
        self._bump("tk_ef_ticks")
        return (t[0], t[1])

    # ── FSM_MIKEY_LAST ────────────────────────────────────────────────────────
    def _mikey(self, others, wave):
        if not is_brain_wave(wave) or self.marked_done:
            return []
        seen = [(s[0], s[1], "Brain") for s in others if s[2] == "Brain"]
        self.brains = _associate(self.brains, seen, BRAIN_GATE, 4)
        for b in self.brains:
            if not b.miss:
                b.hist.append((self.tick, b.x, b.y))
                del b.hist[:-BRAIN_WIN]
        self.brain_recent = (self.brain_recent + [len(seen)])[-6:]
        mikeys = [t for t in self.fam if t.name == "Mikey"]
        rest = [t for t in self.fam if t.name != "Mikey"]
        if self.marked is not None and self.marked not in self.fam:
            self.marked, self.marked_done = None, True      # progged, killed or collected
            return []
        self._identify(mikeys, rest)
        if max(self.brain_recent) < MIKEY_LAST_BRAINS:
            return []
        if self.marked is not None:
            if len(self.fam) < 2:
                return []                                   # he is the only one left
            self._bump("tk_ml_hide")
            return [self.marked]
        if self.tick <= MIKEY_WAIT and rest and mikeys:
            self._bump("tk_ml_wait")
            return mikeys
        return []

    def _identify(self, mikeys, rest):
        """Which Mikey are the brains walking to? A lone Mikey among others at the wave start is it
        (the list's first slot holds a Mikey); else the one most brains' movement agrees with."""
        firm = [m for m in mikeys if m.seen >= 3]
        if self.marked is None and self.tick <= MIKEY_EARLY and len(mikeys) == 1 and firm and len(rest) >= 3:
            self._mark(firm[0])
            return
        if self.tick % 3 or not firm:
            return
        moves = []
        for b in self.brains:
            if b.miss or len(b.hist) < 2 or b.hist[-1][0] - b.hist[0][0] < BRAIN_MIN_SPAN:
                continue
            dx, dy = b.x - b.hist[0][1], b.y - b.hist[0][2]
            if math.hypot(dx, dy) >= 8.0:
                moves.append((b.x, b.y, dx, dy))
        if len(moves) < 2:
            return
        sign = lambda v, dead: 0 if abs(v) < dead else (1 if v > 0 else -1)      # noqa: E731
        votes = []
        for m in firm:
            # a brain steps one px per axis toward the target, and not on an axis where it is level with it
            n = sum(1 for bx, by, dx, dy in moves
                    if sign(dx, 4.0) == sign(m.x - bx, 12.0) and sign(dy, 4.0) == sign(m.y - by, 12.0))
            votes.append((n, m))
        votes.sort(key=lambda v: -v[0])
        n1, best = votes[0]
        n2 = votes[1][0] if len(votes) > 1 else 0
        if n1 < max(2, int(math.ceil(0.5 * len(moves)))) or (len(votes) > 1 and n1 - n2 < 2):
            return
        if self.marked is None:
            self._mark(best)
        elif best is not self.marked:
            have = next((n for n, m in votes if m is self.marked), 0)
            if n1 - have >= 3:
                self._bump("tk_ml_switch")
                self.marked = best

    def _mark(self, track):
        self.marked = track
        if not self._marked_counted:
            self._marked_counted = True
            self._bump("tk_ml_marked")
