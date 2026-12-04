"""Cruise-missile knobs (2026-12). Both are OFF by default; with them off nothing here runs.

Why: on the console cruise missiles are 53% of the deaths on brain waves (docs/MAME_LAB.md, "Missile lab").
The fatal missile is on one of the 8 fire lanes two ticks in three but is shot at on one tick in three, and
41% of the fatal encounters are stalls (net displacement under 30 px in the last half second).

FSM_MISSILE_LANE_R (px, 0 = off): missile-lane fire priority. When a cruise missile within this distance of
    the player lies within FSM_MISSILE_LANE_W px (default 10) of one of the 8 fire lanes, fire that lane,
    ahead of every other target and exempt from fire alternation (the nearest such missile wins; the aim
    point is led by the missile's tracked velocity over the laser's flight time). Fire only: movement is
    never touched. The planner's alternation memory is set to the lane so the next tick alternates from it.

FSM_MISSILE_STALL (ticks, 0 = off): anti-stall under a missile swarm. When >= FSM_MISSILE_STALL_N (3) missiles
    are visible, the nearest is within FSM_MISSILE_STALL_R (150 px), the bot's net displacement over the last
    8 ticks is under 30 px, and a free heading exists (planner clearance >= its danger radius and room to
    travel at least 3 steps), commit to the best free heading for this many ticks (diagonals get a clearance
    bonus because they are faster than the missile); the commitment ends early when the heading stops being
    free. Gated on missiles, so it is separate from any general heading-commitment knob.

    FSM_MISSILE_LANE_GAP (ticks, default 0): after a lane override, leave this many ticks to the normal fire
    logic (and fire alternation) before overriding again; a held direction fires only every 8 frames, so
    overriding every tick throws away the alternation's doubled shot rate.
    FSM_MISSILE_LANE_URGENT (px, default 0 = off): do not override while a non-missile killable hostile
    (grunt, brain, prog, enforcer, tank, sphereoid, quark, spark, shell) is this close to the player.
    FSM_MISSILE_LANE_EMPTY (1 = on, default 0): override only a shot that would meet nothing: the fire lane the
    normal logic chose has no non-family entity on it (within LANE_W px, ahead of the player). Missile priority
    then costs no shot that was going to hit something (lab: 45% of shots meet nothing, console 55%).

The brain calls `StallState.push` (every decision tick) and `adjust` (after the planner) when a knob is on.
"""
import math
import os
from collections import deque

LANE_R = float(os.environ.get("FSM_MISSILE_LANE_R", "0"))
LANE_W = float(os.environ.get("FSM_MISSILE_LANE_W", "10"))
LANE_GAP = int(os.environ.get("FSM_MISSILE_LANE_GAP", "0"))
LANE_URGENT = float(os.environ.get("FSM_MISSILE_LANE_URGENT", "0"))
LANE_EMPTY = os.environ.get("FSM_MISSILE_LANE_EMPTY", "0") == "1"
STALL_TICKS = int(os.environ.get("FSM_MISSILE_STALL", "0"))
STALL_N = int(os.environ.get("FSM_MISSILE_STALL_N", "3"))
STALL_R = float(os.environ.get("FSM_MISSILE_STALL_R", "150"))
STALL_PX = 30.0          # net displacement under this over STALL_WIN ticks = stalled
STALL_WIN = 8
STALL_RUN = 3            # the chosen heading must allow this many unclamped steps
DIAG_BONUS = 10.0        # clearance bonus (planner px units) for the diagonal headings 2 4 6 8
LASER_PX_PER_TICK = 56.0  # = brain.LASER_PX_PER_TICK

# fire / move codes 1..8 = N NE E SE S SW W NW (screen y down)
_UV = {1: (0.0, -1.0), 2: (0.7071067811865476, -0.7071067811865476), 3: (1.0, 0.0),
       4: (0.7071067811865476, 0.7071067811865476), 5: (0.0, 1.0), 6: (-0.7071067811865476, 0.7071067811865476),
       7: (-1.0, 0.0), 8: (-0.7071067811865476, -0.7071067811865476)}
MISSILE = "CruiseMissile"


def active():
    return LANE_R > 0 or STALL_TICKS > 0


def lane_code(dx, dy, w):
    """The fire code of the lane (<= w px off its ray, in front) that offset (dx, dy) lies on, else 0; nearest ray wins."""
    best = (w + 1e-9, 0)
    for c, (ux, uy) in _UV.items():
        if dx * ux + dy * uy > 0.0:
            perp = abs(dx * uy - dy * ux)
            if perp < best[0]:
                best = (perp, c)
    return best[1]


_URGENT = frozenset(("Grunt", "Brain", "Prog", "Enforcer", "Tank", "Sphereoid", "Quark", "EnforcerBullet", "TankShell"))


_FAMILY = frozenset(("Mikey", "Mommy", "Daddy"))


def lane_is_empty(sprites, px, py, code, w):
    """True when no non-family entity lies within w px of the fire lane `code` ahead of the player (code 0 = no fire)."""
    if code not in _UV:
        return True
    ux, uy = _UV[code]
    for s in sprites:
        if s[2] in _FAMILY or s[2] == "Player":
            continue
        dx, dy = s[0] - px, s[1] - py
        if dx * ux + dy * uy > 0.0 and abs(dx * uy - dy * ux) <= w:
            return False
    return True


def lane_fire(sprites, px, py, fr, r=None, w=None, urgent=None, empty=None):
    """Missile-lane fire priority: the fire code for the nearest cruise missile within r that lies on a lane,
    else fr unchanged. sprites = [(x, y, name, vx, vy)] as the planner gets them."""
    r = LANE_R if r is None else r
    w = LANE_W if w is None else w
    urgent = LANE_URGENT if urgent is None else urgent
    empty = LANE_EMPTY if empty is None else empty
    if empty and not lane_is_empty(sprites, px, py, fr, w):
        return fr
    if urgent > 0 and any(s[2] in _URGENT and math.hypot(s[0] - px, s[1] - py) <= urgent for s in sprites):
        return fr
    best = None
    for s in sprites:
        if s[2] != MISSILE:
            continue
        d = math.hypot(s[0] - px, s[1] - py)
        if d > r or d < 1.0:
            continue
        lx, ly = s[0] + s[3] * d / LASER_PX_PER_TICK, s[1] + s[4] * d / LASER_PX_PER_TICK
        c = lane_code(lx - px, ly - py, w)
        if c and (best is None or d < best[0]):
            best = (d, c)
    return best[1] if best else fr


class StallState:
    """Position history and the commitment of FSM_MISSILE_STALL. One per brain; reset on death / wave change."""

    def __init__(self):
        self.pos = deque(maxlen=STALL_WIN + 1)
        self.hold = 0
        self.heading = 0
        self.gap = 0             # ticks left before the lane override may fire again (FSM_MISSILE_LANE_GAP)
        self.stats = {"stalls": 0, "committed_ticks": 0, "released": 0, "no_free": 0}

    def reset(self):
        self.pos.clear()
        self.hold = 0
        self.heading = 0
        self.gap = 0

    def push(self, xy):
        self.pos.append((float(xy[0]), float(xy[1])))

    def stalled(self):
        return len(self.pos) == STALL_WIN + 1 and math.hypot(
            self.pos[-1][0] - self.pos[0][0], self.pos[-1][1] - self.pos[0][1]) < STALL_PX

    def adjust(self, sprites, px, py, mv, clr, danger, dxy, bounds, ticks=None, n=None, r=None):
        """-> the move to send. clr = planner clearance per heading (index d-1) or None (no threats);
        dxy = planner per-step displacement by heading; bounds = (xmin, xmax, ymin, ymax) of the player."""
        ticks = STALL_TICKS if ticks is None else ticks
        n = STALL_N if n is None else n
        r = STALL_R if r is None else r
        if clr is None:
            self.hold = 0
            return mv
        if self.hold > 0:
            h = self.heading
            if h and clr[h - 1] >= danger:
                self.hold -= 1
                self.stats["committed_ticks"] += 1
                return h
            self.hold = 0
            self.stats["released"] += 1
        if not self.stalled():
            return mv
        ms = [math.hypot(s[0] - px, s[1] - py) for s in sprites if s[2] == MISSILE]
        if len(ms) < n or min(ms) > r:
            return mv
        xmin, xmax, ymin, ymax = bounds
        best = None
        for d in range(1, 9):
            if clr[d - 1] < danger:
                continue
            ddx, ddy = dxy[d]
            ex, ey = px + STALL_RUN * ddx, py + STALL_RUN * ddy
            if not (xmin <= ex <= xmax and ymin <= ey <= ymax):
                continue
            score = clr[d - 1] + (DIAG_BONUS if d % 2 == 0 else 0.0)
            if best is None or score > best[0]:
                best = (score, d)
        if best is None:
            self.stats["no_free"] += 1
            return mv
        self.stats["stalls"] += 1
        self.heading = best[1]
        self.hold = max(0, ticks - 1)
        self.stats["committed_ticks"] += 1
        return best[1]
