"""Grunt-swarm opening knobs (2026-12; all OFF by default, the decisions with them off are bit-identical).

On the console a grunt wave starts with 60-80 grunts all around the player at the screen centre; 79% of those
starts (83-92% from wave 19) end in a death within 10 s, 92% of them in the centre region, and the bot dithers
(about 7 reversals a second, 47 px net after 1 s). Two knobs live here (the third, VSEARCH_ANTI_DITHER, is in the
planner next to the heading choice it filters):

  FSM_BREAKOUT (0/1)   swarm breakout. Trigger: >= FSM_BREAKOUT_N grunts within 150 px and >= FSM_BREAKOUT_OCT of the
                       8 octants occupied within 150 px (a wave start or a respawn in a swarm, or being enclosed
                       later). Pick one of the 8 headings by the least blocked corridor (grunts weighted by nearness
                       and by how far inside the lane they stand; hulks count as walls; walls and a short runway
                       cost; grunts in the front half-plane cost) and COMMIT: move along it, fire along it when a
                       grunt stands in the lane (FSM_BREAKOUT_FIRE=1), take the planner's side-step only if it is
                       within FSM_BREAKOUT_DEV compass steps (default 1 = 45 degrees) of the corridor, never reverse. The corridor is
                       re-picked (at most FSM_BREAKOUT_REPICKS times) when it closes or the runway ends. The mode
                       ends outside the ring (>= 75% of the grunts within 200 px behind the player), or after
                       FSM_BREAKOUT_MAX ticks; FSM_BREAKOUT_AFTER=1 keeps the heading commitment (same corridor
                       rules, hysteresis) after the ring is left until fewer than 3 grunts remain within 250 px.
  FSM_SWARM_EVADE (N)  early swarm evasion without a commitment: with >= N grunts within FSM_SWARM_EVADE_R px move
                       along the least blocked corridor (same score, tie to the current heading) instead of away
                       from the single nearest grunt. FSM_SWARM_EVADE_STICK (default 0.4) is the corridor-cost
                       charge per compass step away from the last evade heading; FSM_SWARM_EVADE_FIRE=1 fires
                       along the corridor while a grunt stands in it. FSM_SWARM_EVADE_MODE=1 scores each heading
                       by simulated contacts instead (grunts and hulks chase at the planner's chase speeds for
                       FSM_SWARM_EVADE_H ticks, default 6).
                       Gate: FSM_SWARM_EVADE_WAVE_NG = G > 0 lets evade act only on a latched swarm wave, one on
                       which the most grunts seen at once (counted over ALL grunts, before the FSM's nearest-10
                       cap) is >= G; ROM waves: grunt swarms start with 60-80, standard waves 35, brain waves
                       25-30, so 50 separates them. The latch is cleared by reset(new_wave=True) (the harness calls it on a wave
                       change; a plain reset() counts as one) and survives reset(new_wave=False), which the harness
                       calls on a death within the wave. (An earlier version detected a new wave from a jump in the
                       grunt count; the empty ticks of a death animation fooled it, so the latch closed at respawns.)
                       FSM_SWARM_EVADE_RELEASE = K > 0 stops evade once K or fewer grunts remain, returning the
                       end of the wave to normal rescue and hunting.

  FSM_BREAKOUT_WALL=1  wall escape (arm C of the Dec 7 round): the breakout cost without the short-runway penalty (a small
                       charge for a far wall instead, so the nearest EMPTY wall wins), the breakout ends on reaching the
                       wall (runway < RUNWAY_MIN) and, like the orbit, starts only on a latched swarm wave (FSM_ORBIT_WAVE_NG).
                       FSM_BREAKOUT_FIRE=2 fires along the heading every tick of the escape, not only when a grunt stands in
                       the lane; the brain then also keeps that aim through the planner's FIREPLAN/FIRE_ALT fire changes.
  FSM_ORBIT (0/1)      orbit phase (the operator's "circle the herd at a standoff"). On a latched swarm wave (most grunts seen at once
                       >= FSM_ORBIT_WAVE_NG, default 50) once the player is outside the ring (the largest angular gap
                       between the grunts within 250 px is >= FSM_ORBIT_GAP degrees, default 100; it yields to the evade or
                       breakout below FSM_ORBIT_GAP_KEEP = 60 degrees) and more than FSM_ORBIT_K grunts remain, move around
                       the grunt centroid: desired = tangent + radial pull to the standoff radius FSM_ORBIT_R (default 150
                       px) + push off the walls closer than FSM_ORBIT_WALL (default 60 px). The rotation direction is held
                       and flips only when the chosen heading is blocked by a wall (runway < 40 px) or a hulk in the lane.
                       The planner still runs after it and overrides an unsafe move (counted). Fire is left to the stock FSM.
                       Hand-back: at <= FSM_ORBIT_K grunts (default 10) the orbit ends for the rest of the wave and the stock
                       FSM takes over (rescue, hunting). (The alternative "no spheroid/enforcer alive and <= 20 grunts" was
                       not built: it needs the entity list at every tick and the grunt count alone is the cleaner rule.)

Planner space: pixels, y down; headings 1=N 2=NE 3=E 4=SE 5=S 6=SW 7=W 8=NW (clearance_planner.DXY).
"""
from __future__ import annotations

import math
import os

import numpy as np

from . import clearance_planner as cp

_UNIT = {1: (0.0, -1.0), 2: (0.7071, -0.7071), 3: (1.0, 0.0), 4: (0.7071, 0.7071),
         5: (0.0, 1.0), 6: (-0.7071, 0.7071), 7: (-1.0, 0.0), 8: (-0.7071, -0.7071)}
PX_MIN, PX_MAX, PY_MIN, PY_MAX = 10.0, 655.0, 10.0, 482.0

BREAKOUT = int(os.environ.get("FSM_BREAKOUT", "0"))
BREAKOUT_N = int(os.environ.get("FSM_BREAKOUT_N", "6"))
BREAKOUT_OCT = int(os.environ.get("FSM_BREAKOUT_OCT", "5"))
BREAKOUT_MAX = int(os.environ.get("FSM_BREAKOUT_MAX", "90"))
BREAKOUT_FIRE = int(os.environ.get("FSM_BREAKOUT_FIRE", "1"))
BREAKOUT_AFTER = int(os.environ.get("FSM_BREAKOUT_AFTER", "0"))
BREAKOUT_REPICKS = int(os.environ.get("FSM_BREAKOUT_REPICKS", "3"))
BREAKOUT_DEV = int(os.environ.get("FSM_BREAKOUT_DEV", "1"))
SWARM_EVADE = int(os.environ.get("FSM_SWARM_EVADE", "0"))
SWARM_EVADE_R = float(os.environ.get("FSM_SWARM_EVADE_R", "110"))
SWARM_EVADE_STICK = float(os.environ.get("FSM_SWARM_EVADE_STICK", "0.4"))
SWARM_EVADE_FIRE = int(os.environ.get("FSM_SWARM_EVADE_FIRE", "0"))
SWARM_EVADE_MODE = int(os.environ.get("FSM_SWARM_EVADE_MODE", "0"))
SWARM_EVADE_H = int(os.environ.get("FSM_SWARM_EVADE_H", "6"))
SWARM_EVADE_WAVE_NG = int(os.environ.get("FSM_SWARM_EVADE_WAVE_NG", "0"))
SWARM_EVADE_RELEASE = int(os.environ.get("FSM_SWARM_EVADE_RELEASE", "0"))
BREAKOUT_WALL = int(os.environ.get("FSM_BREAKOUT_WALL", "0"))
ORBIT = int(os.environ.get("FSM_ORBIT", "0"))
ORBIT_R = float(os.environ.get("FSM_ORBIT_R", "150"))
ORBIT_K = int(os.environ.get("FSM_ORBIT_K", "10"))
ORBIT_WALL = float(os.environ.get("FSM_ORBIT_WALL", "60"))
ORBIT_GAP = float(os.environ.get("FSM_ORBIT_GAP", "100"))
ORBIT_GAP_KEEP = float(os.environ.get("FSM_ORBIT_GAP_KEEP", "60"))
ORBIT_WAVE_NG = int(os.environ.get("FSM_ORBIT_WAVE_NG", "50"))
SIM_CONTACT_R = 24.0         # px: grunt-to-player distance that counts as a contact in the simulated risk
SIM_MAX = 40                 # nearest threats simulated

RING_R = 150.0
LANE_LEN = 320.0
REPICK_MARGIN = 3.0          # corridor cost the current heading may exceed the best by before a re-pick
REPICK_MIN_TICKS = 6
COOLDOWN_TICKS = 30          # after an ended breakout, no new one for this long (ticks)
RUNWAY_MIN = 45.0            # px to the wall along the heading below which the corridor is re-picked
OUT_FRAC, OUT_R = 0.75, 200.0
ORBIT_SCAN_R = 250.0         # px: grunts within this count for the ring-gap test
ORBIT_BLOCK_RW = 40.0        # px of runway below which the tangential heading counts as blocked by a wall
ORBIT_HULK_LEN, ORBIT_HULK_HALF = 90.0, 40.0   # a hulk this close ahead (px along, px across) blocks the heading
ORBIT_HANDBACK_TICKS = 8     # consecutive ticks at <= ORBIT_K grunts before the hand-back (death animations list few grunts)
ORBIT_FLIP_MIN = 12          # ticks between two direction flips
ORBIT_RADIAL_GAIN = 1.0
ORBIT_WALL_GAIN = 1.5
WALL_NEAR_COST = 0.5         # BREAKOUT_WALL: corridor charge for the farthest wall (nearer walls win ties)


def _angdist(a, b):
    d = abs(a - b)
    return min(d, 8 - d)


def runway(px, py, h):
    """px from (px, py) to the arena border along heading h."""
    ux, uy = _UNIT[h]
    t = 1e9
    if ux > 1e-6:
        t = min(t, (PX_MAX - px) / ux)
    elif ux < -1e-6:
        t = min(t, (PX_MIN - px) / ux)
    if uy > 1e-6:
        t = min(t, (PY_MAX - py) / uy)
    elif uy < -1e-6:
        t = min(t, (PY_MIN - py) / uy)
    return max(0.0, t)


def corridor_cost(px, py, h, grunts, hulks, wall=False):
    """How blocked the lane along heading h is: grunts in the lane (nearer and more central count more, the lane
    widens with distance because grunts converge), a small charge for every grunt in the front half-plane, hulks as
    walls, and a charge for a short runway to the border. Lower = more open."""
    ux, uy = _UNIT[h]
    cost = 0.0
    for gx, gy in grunts:
        rx, ry = gx - px, gy - py
        al = rx * ux + ry * uy
        if al <= -10.0 or al > LANE_LEN:
            continue
        if al > 0.0:
            cost += 0.08                                  # front half-plane within the lane length
        lat = abs(rx * uy - ry * ux)
        half = 38.0 + 0.12 * max(al, 0.0)
        if lat < half:
            cost += (1.0 - lat / half) * (1.0 + 120.0 / (max(al, 0.0) + 40.0))
    for hx, hy in hulks:
        rx, ry = hx - px, hy - py
        al = rx * ux + ry * uy
        if 0.0 < al < 220.0 and abs(rx * uy - ry * ux) < 45.0:
            cost += 4.0
    rw = runway(px, py, h)
    if wall:        # FSM_BREAKOUT_WALL: no short-runway penalty; prefer the nearer of two equally empty walls
        cost += WALL_NEAR_COST * min(rw, 400.0) / 400.0
    elif rw < 120.0:
        cost += (120.0 - rw) / 120.0 * 3.0
    return cost


def corridor_costs(px, py, grunts, hulks, wall=False):
    return {h: corridor_cost(px, py, h, grunts, hulks, wall) for h in range(1, 9)}


def max_gap(px, py, grunts, r=ORBIT_SCAN_R):
    """Largest angular gap in degrees between the bearings of the grunts within r px (360 with none or one)."""
    a = sorted(math.degrees(math.atan2(gy - py, gx - px)) for gx, gy in grunts
               if (gx - px) ** 2 + (gy - py) ** 2 <= r * r)
    if len(a) < 2:
        return 360.0
    gaps = [a[i + 1] - a[i] for i in range(len(a) - 1)] + [a[0] + 360.0 - a[-1]]
    return max(gaps)


def vec_heading(dx, dy):
    """Compass heading (1..8) nearest to the vector (dx, dy), y down."""
    k = int(round(math.degrees(math.atan2(dy, dx)) / 45.0))
    return (k + 2) % 8 + 1


def orbit_desired(px, py, grunts, direction, R=None, wall_m=None):
    """Desired move vector of the orbit: tangent around the grunt centroid (direction +1/-1) plus a radial pull to
    the standoff radius plus a push off the walls closer than wall_m. -> (dx, dy)."""
    R = ORBIT_R if R is None else R
    wm = ORBIT_WALL if wall_m is None else wall_m
    cx = sum(g[0] for g in grunts) / len(grunts)
    cy = sum(g[1] for g in grunts) / len(grunts)
    rx, ry = px - cx, py - cy
    d = math.hypot(rx, ry)
    if d < 1.0:
        rx, ry, d = 1.0, 0.0, 1.0
    ux, uy = rx / d, ry / d
    k = max(-1.0, min(1.0, (R - d) / R)) * ORBIT_RADIAL_GAIN
    dx = -uy * direction + ux * k
    dy = ux * direction + uy * k
    if wm > 0.0:
        for dist, nx, ny in ((px - PX_MIN, 1.0, 0.0), (PX_MAX - px, -1.0, 0.0),
                             (py - PY_MIN, 0.0, 1.0), (PY_MAX - py, 0.0, -1.0)):
            if dist < wm:
                w = (wm - max(dist, 0.0)) / wm * ORBIT_WALL_GAIN
                dx += nx * w
                dy += ny * w
    return dx, dy


def orbit_blocked(px, py, h, hulks):
    """The orbit heading runs into a wall (runway < ORBIT_BLOCK_RW) or toward a hulk in the lane."""
    if runway(px, py, h) < ORBIT_BLOCK_RW:
        return True
    ux, uy = _UNIT[h]
    for hx, hy in hulks:
        rx, ry = hx - px, hy - py
        al = rx * ux + ry * uy
        if 0.0 < al < ORBIT_HULK_LEN and abs(rx * uy - ry * ux) < ORBIT_HULK_HALF:
            return True
    return False


def best_heading(costs, prev=0, stick=0.0, exclude=()):
    """Argmin of cost (+ stick x compass steps from prev); ties to the lower number."""
    cand = [h for h in range(1, 9) if h not in exclude] or list(range(1, 9))
    return min(cand, key=lambda h: (costs[h] + (stick * _angdist(h, prev) if prev else 0.0), h))


def sim_costs(px, py, others, horizon=None):
    """FSM_SWARM_EVADE_MODE=1: expected contacts if the player runs along each heading for `horizon` ticks while
    every grunt (and hulk, slower) chases it at the planner's chase speed and re-aims every tick. Contact is a
    smooth step at SIM_CONTACT_R px, summed over ticks and threats. Lower = safer."""
    H = horizon or SWARM_EVADE_H
    thr = []
    for s_ in others:
        if s_[2] not in ("Grunt", "Hulk"):
            continue
        d2 = (s_[0] - px) ** 2 + (s_[1] - py) ** 2
        spd = math.hypot(s_[3], s_[4]) * cp.TICK_SCALE if len(s_) > 4 else 0.0
        sp = cp._spd(spd, 5.0, 13.0) if s_[2] == "Grunt" else cp._spd(spd, 2.0, 5.0)
        thr.append((d2, s_[0], s_[1], sp))
    thr.sort()
    thr = thr[:SIM_MAX]
    if not thr:
        return {h: 0.0 for h in range(1, 9)}
    tx0 = np.array([t[1] for t in thr])
    ty0 = np.array([t[2] for t in thr])
    sp = np.array([t[3] for t in thr])
    out = {}
    for h in range(1, 9):
        dx, dy = cp.DXY[h]
        ppx, ppy = px, py
        tx, ty = tx0.copy(), ty0.copy()
        risk = 0.0
        for _ in range(H):
            ppx = min(PX_MAX, max(PX_MIN, ppx + dx))
            ppy = min(PY_MAX, max(PY_MIN, ppy + dy))
            ax, ay = ppx - tx, ppy - ty
            dist = np.sqrt(ax * ax + ay * ay) + 1e-6
            k = np.minimum(sp, dist) / dist
            tx, ty = tx + ax * k, ty + ay * k
            dist = np.sqrt((ppx - tx) ** 2 + (ppy - ty) ** 2)
            risk += float((1.0 / (1.0 + np.exp((dist - SIM_CONTACT_R) / 5.0))).sum())
        out[h] = risk
    return out


def swarm_stats(px, py, grunts, r=RING_R):
    """(grunts within r, octants occupied within r)."""
    n, octs = 0, set()
    for gx, gy in grunts:
        if (gx - px) ** 2 + (gy - py) ** 2 <= r * r:
            n += 1
            octs.add(int(((math.degrees(math.atan2(gy - py, gx - px)) + 22.5) % 360.0) // 45.0))
    return n, len(octs)


def rear_fraction(px, py, h, grunts, r=OUT_R):
    """(share of the grunts within r that are behind the player along heading h, how many)."""
    ux, uy = _UNIT[h]
    n = rear = 0
    for gx, gy in grunts:
        rx, ry = gx - px, gy - py
        if rx * rx + ry * ry <= r * r:
            n += 1
            rear += (rx * ux + ry * uy) < 0.0
    return (rear / n if n else 1.0), n


def lane_grunt(px, py, h, grunts, reach=260.0, half=35.0):
    """True when a grunt stands in the lane ahead (so firing along h hits one)."""
    ux, uy = _UNIT[h]
    for gx, gy in grunts:
        rx, ry = gx - px, gy - py
        al = rx * ux + ry * uy
        if 0.0 < al <= reach and abs(rx * uy - ry * ux) <= half:
            return True
    return False


def split(others):
    """Grunt and hulk positions out of the planner sprites ((x, y, name, ...))."""
    g = [(s[0], s[1]) for s in others if s[2] == "Grunt"]
    hk = [(s[0], s[1]) for s in others if s[2] == "Hulk"]
    return g, hk


class Breakout:
    """FSM_BREAKOUT / FSM_SWARM_EVADE state machine. pre() runs after the FSM (and the fire fallbacks) and
    before the planner; post() filters the planner's move."""

    def __init__(self, stats=None):
        self.stats = {} if stats is None else stats      # the brain passes its lab counters (keys get a bo_ prefix)
        self.wave_max = 0      # latched: most grunts seen at once this wave (survives reset(new_wave=False))
        self.orb_done = False
        self.orb_seen = False
        self.cmd = 0           # the move the wall circuit asked for on the last tick (post() counts planner overrides)
        self.wc = wcm.WallCircuit(self.stats)      # FSM_WALLC state (engine/wall_circuit.py); cleared by reset() below
        self.reset()

    def reset(self, new_wave=True):
        if new_wave:
            self.wave_max = 0                              # FSM_SWARM_EVADE_WAVE_NG latch: a new wave starts afresh
        self.active = False
        self.h0 = 0
        self.age = 0
        self.picks = 0
        self.since_pick = 0
        self.out = False
        self.cool = 0
        self.prev = 0          # last heading this module chose (evade stickiness)
        self.mode = 0          # what the last pre() did: 0 nothing, 1 breakout, 2 evade, 3 orbit (lab trace only)
        self.orb = False       # orbit running
        self.orb_dir = 1       # rotation direction held (+1 / -1)
        self.orb_since_flip = 99
        self.orb_lo = 0        # consecutive ticks with <= ORBIT_K grunts
        self.orb_h = 0         # heading the orbit chose on the last tick
        self.orb_done = self.orb_done if not new_wave else False   # handed back this wave (survives a death in the wave)
        self.orb_seen = self.orb_seen if not new_wave else False   # an orbit started this wave
        self.wc.reset(new_wave)                        # FSM_WALLC phase / direction / hand-back latch
        self.cmd = 0

    def swarm_wave(self, n_all, ng=None):
        """Update the per-wave grunt latch with this tick's grunt count; True when the wave is a swarm wave."""
        self.wave_max = max(self.wave_max, n_all)
        return self.wave_max >= (SWARM_EVADE_WAVE_NG if ng is None else ng)

    def _count(self, k):
        self.stats["bo_" + k] = self.stats.get("bo_" + k, 0) + 1

    def pre(self, px, py, others, mv, fr):
        """-> (mv, fr). Called every tick the brain decides."""
        grunts, hulks = split(others)
        self.mode = 0
        if self.cool > 0:
            self.cool -= 1
        if BREAKOUT:
            n, octs = swarm_stats(px, py, grunts)
            if not self.active:
                if self.cool == 0 and n >= BREAKOUT_N and octs >= BREAKOUT_OCT and (
                        not BREAKOUT_WALL or self.swarm_wave(len(grunts), ORBIT_WAVE_NG)):
                    costs = corridor_costs(px, py, grunts, hulks, BREAKOUT_WALL > 0)
                    self.h0 = best_heading(costs)
                    self.active, self.age, self.picks, self.since_pick, self.out = True, 0, 1, 0, False
                    self._count("starts")
            else:
                self._step(px, py, grunts, hulks)
            if self.active:
                self._count("ticks")
                if BREAKOUT_FIRE and not self.out and (BREAKOUT_FIRE >= 2 or lane_grunt(px, py, self.h0, grunts)):
                    fr = self.h0
                self.mode = 1
                return self.h0, fr
        if wcm.WALLC:
            ok = self.swarm_wave(len(grunts), wcm.WALLC_WAVE_NG)
            mv2, fr2, acted = self.wc.step(px, py, others, grunts, hulks, mv, fr, ok)
            if acted:
                self.mode = 4 if self.wc.phase == 1 else 5
                self.cmd = mv2
                return mv2, fr2
        if ORBIT > 0:
            res = self._orbit(px, py, grunts, hulks, mv)
            if res is not None:
                self.mode = 3
                return res, fr
        if SWARM_EVADE > 0:
            allowed = True
            if SWARM_EVADE_WAVE_NG > 0:
                allowed = self.swarm_wave(len(grunts))
                if not allowed:
                    self._count("evade_gated_ticks")
            if allowed and SWARM_EVADE_RELEASE > 0 and len(grunts) <= SWARM_EVADE_RELEASE:
                allowed = False
                self._count("evade_released_ticks")
            n, _ = swarm_stats(px, py, grunts, SWARM_EVADE_R) if allowed else (0, 0)
            if allowed and n >= SWARM_EVADE:
                costs = sim_costs(px, py, others) if SWARM_EVADE_MODE == 1 else corridor_costs(px, py, grunts, hulks)
                h = best_heading(costs, self.prev or mv, stick=SWARM_EVADE_STICK)
                self.prev = h
                if SWARM_EVADE_FIRE and lane_grunt(px, py, h, grunts):
                    fr = h
                self._count("evade_ticks")
                self.mode = 2
                return h, fr
        return mv, fr

    def _step(self, px, py, grunts, hulks):
        self.age += 1
        self.since_pick += 1
        n250, _ = swarm_stats(px, py, grunts, 250.0)
        frac, nn = rear_fraction(px, py, self.h0, grunts)
        if not self.out and nn >= 3 and frac >= OUT_FRAC:
            self.out = True
            self._count("ring_exit")
            if not BREAKOUT_AFTER:
                return self._end("out")
        if self.age >= BREAKOUT_MAX:
            return self._end("timeout")
        if self.out and n250 < 3:
            return self._end("clear")
        costs = corridor_costs(px, py, grunts, hulks, BREAKOUT_WALL > 0)
        blocked = runway(px, py, self.h0) < RUNWAY_MIN
        if blocked and BREAKOUT_WALL:
            return self._end("wall")                       # reached the wall: hand over (to the orbit)
        if self.since_pick >= REPICK_MIN_TICKS and (blocked or costs[self.h0] > min(costs.values()) + REPICK_MARGIN):
            if self.picks > BREAKOUT_REPICKS:
                return self._end("repicks")
            ex = {self.h0} if blocked else ()
            h = best_heading(costs, self.h0, stick=0.5, exclude=ex)
            if h != self.h0:
                self.h0, self.picks, self.since_pick = h, self.picks + 1, 0
                self._count("repicks")

    def _orbit(self, px, py, grunts, hulks, mv):
        """The orbit phase. -> heading, or None when it does not act this tick (not started / handed back / enclosed)."""
        if self.orb_done or not self.swarm_wave(len(grunts), ORBIT_WAVE_NG):
            return None
        n = len(grunts)
        if n <= ORBIT_K:
            self.orb_lo += 1
            if self.orb_lo >= ORBIT_HANDBACK_TICKS:        # debounced: a death animation shows a partial grunt list
                if self.orb or self.orb_seen:
                    self._count("orbit_handbacks")
                self.orb, self.orb_done = False, True
            return None
        self.orb_lo = 0
        gap = max_gap(px, py, grunts)
        if not self.orb:
            if gap < ORBIT_GAP:
                self._count("orbit_pre_ticks")             # still inside the ring: the escape (evade / breakout) runs
                return None
            self.orb, self.orb_seen, self.orb_since_flip = True, True, 99
            self._count("orbit_starts")
        elif gap < ORBIT_GAP_KEEP:
            self._count("orbit_enclosed_ticks")            # enclosed again: yield to the escape for this tick
            return None
        self.orb_since_flip += 1
        dx, dy = orbit_desired(px, py, grunts, self.orb_dir)
        h = vec_heading(dx, dy)
        if orbit_blocked(px, py, h, hulks) and self.orb_since_flip >= ORBIT_FLIP_MIN:
            self.orb_dir = -self.orb_dir
            self.orb_since_flip = 0
            self._count("orbit_flips")
            dx, dy = orbit_desired(px, py, grunts, self.orb_dir)
            h = vec_heading(dx, dy)
        self.orb_h = h
        self._count("orbit_ticks")
        return h

    def death(self):
        """Lab counter (never read by a decision): where the last decision was when the player died."""
        if not (ORBIT or BREAKOUT_WALL or wcm.WALLC):
            return
        if self.mode == 3:
            self._count("death_orbit")
        elif self.mode == 4:
            self._count("death_wall_run")
        elif self.mode == 5:
            self._count("death_wall_circuit")
        elif self.orb_done or self.wc.done:
            self._count("death_after_handback")
        elif self.mode == 1:
            self._count("death_breakout")
        else:
            self._count("death_before_orbit")

    def _end(self, why):
        self.active = False
        self.cool = COOLDOWN_TICKS
        self._count("end_" + why)

    def post(self, mv):
        """The planner's move: keep it only within one compass step of the corridor, else stay in the lane."""
        if self.active and _angdist(mv, self.h0) > BREAKOUT_DEV:
            self._count("lane_kept")
            return self.h0
        if self.mode == 3 and mv != self.orb_h:
            self._count("orbit_planner_override")          # the planner judged the tangential move unsafe and won
        if self.mode in (4, 5) and mv != self.cmd:
            tag = "a" if self.mode == 4 else "b"
            self._count("wall_override_" + tag)                                  # the planner vetoed the wall circuit's move
            dev = wcm.WALLC_DEV if self.mode == 4 else wcm.WALLC_DEV_B
            if self.cmd >= 1 and mv >= 1 and _angdist(mv, self.cmd) > dev:
                self._count("wall_lane_kept_" + tag)                             # a bigger turn than allowed: keep the heading
                return self.cmd
        return mv


def configure(**kw):
    """Set the module knobs after import (tests, A/B): configure(BREAKOUT=1, BREAKOUT_N=4, ...)."""
    g = globals()
    for k, v in kw.items():
        if k not in g or not k.isupper():
            raise KeyError(k)
        g[k] = type(g[k])(v)


from . import wall_circuit as wcm      # noqa: E402  (FSM_WALLC; imported last: wall_circuit imports this module)
