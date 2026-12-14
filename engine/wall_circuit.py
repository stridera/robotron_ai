"""Wall circuit (FSM_WALLC; default OFF, decisions with it off are bit-identical): a grunt-wave opening modelled on what
strong human players measurably do (Dec 2026 video study: 100% / 80% of them stand on a wall or in a corner at 5 s,
52% / 36% of their ticks are within 50 px of a wall, 15-28% moving along it, ~190 px net in 3 s with long straight runs,
a grunt centroid ~250 px behind them, fire changed ~5 times a second instead of 16).

On a latched swarm wave (the same latch as FSM_ORBIT_WAVE_NG / FSM_SWARM_EVADE_WAVE_NG) and while more than FSM_WALLC_K
grunts remain:

  phase 1  run to the wall. After FSM_WALLC_DELAY ticks of stock play, pick the top or bottom wall (FSM_WALLC_SIDE=1: the
           nearest wall of any side) by the emptiest lane (grunts in the lane, hulks as walls, no short-runway penalty,
           a small charge for the distance), and one of that wall's three headings (straight at it or 45 degrees off),
           and COMMIT to the heading for FSM_WALLC_HOLD ticks at least. The clearance planner runs after this and vetoes
           an unsafe move (counted). Fire goes along the heading while a grunt stands in the lane, else stock fire.
  phase 2  the circuit. Within FSM_WALLC_AT px of a wall: run along it (rotation direction chosen away from the grunt
           centroid, then held; one rotation round the playfield), hug it at FSM_WALLC_INSET px, turn at corners, flip the
           direction only when a hulk or a second pack (>= 4 grunts in a forward cone) blocks it. FSM_WALLC_D > 0 holds the
           distance to the grunt centroid near D px: stand still (the harness maps move 0 to the neutral stick) while the
           pack is farther than D + 30 px and nothing is within 120 px.
  fire     FSM_WALLC_FIRE=0 stock fire. 1: fire toward the densest part of the pack, the octant held for at least
           FSM_WALLC_FIRE_N ticks (humans change the fire direction ~5 times a second, the bot 16); a spheroid, quark,
           enforcer or tank within 450 px keeps the stock fire; never along a lane whose first target is a hulk.
           FSM_WALLC_FIRE=2 also fires along the committed heading on every tick of the run to the wall (not only when a
           grunt stands in the lane). FSM_WALLC_KEEPFIRE=1: the planner's FIREPLAN and FIRE_ALT may not change the fire the
           wall circuit set; 2: only FIRE_ALT may not (FIREPLAN, fire at the binding threat, still may) (brain.py keep_fire).
  veto     the planner always runs after the circuit. FSM_WALLC_DEV / _DEV_B (default 8 = unlimited) limit how many compass
           steps its move may turn away from the circuit's heading in the run to the wall / in the circuit: a larger turn
           is replaced by the heading itself (counted), so the planner can only nudge, not reverse, the committed run.
  sim run  FSM_WALLC_RUNMODE=1: the run to the wall picks its heading (all 8 headings with SIDE=1, else the six that leave
           the horizontal) by a contact simulation over FSM_WALLC_H ticks instead of the static corridor cost: the player
           runs the heading at the planner's step, the grunts stand still for the first FSM_WALLC_STATIC ticks of the
           wave (measured in the lab: they do not move for ~1.1 s) and then chase at FSM_WALLC_VG px/tick (their measured
           speed once the tracker reports one); the score is the smooth contact count within 26 px plus a charge for the
           distance still to go to a wall. Same hold and re-pick rules.
  no run   FSM_WALLC_RUN=0: no run to the wall at all; the stock FSM / FSM_SWARM_EVADE (G2) does the escape and the circuit
           starts only once the player is within FSM_WALLC_AT of a wall with the pack on one side (largest angular gap between
           the grunts within 250 px >= FSM_WALLC_GAP degrees, default 100); a running circuit yields to the escape again when
           that gap falls below FSM_WALLC_GAP_KEEP (60) and ends if the wall is lost (> 120 px away).
  hand-back at <= FSM_WALLC_K grunts (8 ticks in a row) for the rest of the wave; the stock FSM rescues and hunts.

All state lives in WallCircuit.reset(new_wave), owned by grunt_open.Breakout.reset (so brain.reset_knob_state clears it
on the console too): a death keeps the hand-back latch, a new wave clears it. Trace modes: 4 = run to the wall,
5 = circuit.
"""
from __future__ import annotations

import math
import os

import numpy as np

from . import clearance_planner as cp
from . import grunt_open as go
from . import herd_rollout as hro

WALLC = int(os.environ.get("FSM_WALLC", "0"))
WALLC_SIDE = int(os.environ.get("FSM_WALLC_SIDE", "0"))
WALLC_DELAY = int(os.environ.get("FSM_WALLC_DELAY", "0"))
WALLC_HOLD = int(os.environ.get("FSM_WALLC_HOLD", "4"))
WALLC_AT = float(os.environ.get("FSM_WALLC_AT", "35"))
WALLC_INSET = float(os.environ.get("FSM_WALLC_INSET", "25"))
WALLC_D = float(os.environ.get("FSM_WALLC_D", "250"))
WALLC_FIRE = int(os.environ.get("FSM_WALLC_FIRE", "0"))
WALLC_FIRE_N = int(os.environ.get("FSM_WALLC_FIRE_N", "3"))
WALLC_KEEPFIRE = int(os.environ.get("FSM_WALLC_KEEPFIRE", "0"))
WALLC_RUNMODE = int(os.environ.get("FSM_WALLC_RUNMODE", "0"))
WALLC_H = int(os.environ.get("FSM_WALLC_H", "24"))
WALLC_STATIC = int(os.environ.get("FSM_WALLC_STATIC", "16"))
WALLC_VG = float(os.environ.get("FSM_WALLC_VG", "4.5"))
WALLC_RUN = int(os.environ.get("FSM_WALLC_RUN", "1"))
WALLC_GAP = float(os.environ.get("FSM_WALLC_GAP", "100"))
WALLC_GAP_KEEP = float(os.environ.get("FSM_WALLC_GAP_KEEP", "60"))
WALLC_DEV = int(os.environ.get("FSM_WALLC_DEV", "8"))
WALLC_DEV_B = int(os.environ.get("FSM_WALLC_DEV_B", "8"))
WALLC_K = int(os.environ.get("FSM_WALLC_K", "10"))
WALLC_WAVE_NG = int(os.environ.get("FSM_WALLC_WAVE_NG", "50"))

A_MAX = 75               # ticks the run to the wall may last before the circuit starts wherever the player is
REPICK_MARGIN = 3.0      # corridor cost the committed heading may exceed the best by (after the hold) before a re-pick
CORNER_RW = 45.0         # px of runway along the circuit heading below which the circuit turns the corner
HUG_SLACK = 20.0         # px beyond WALLC_INSET before the circuit steers back toward the wall
FLIP_MIN = 20            # ticks between two direction flips
BLOCK_LEN, BLOCK_HALF, PACK_N = 90.0, 40.0, 4
FAR_SLACK, NEAR_MIN = 30.0, 120.0     # stand still when the centroid is D + FAR_SLACK away and nothing within NEAR_MIN
HANDBACK_TICKS = 8
FIRE_RANGE = 450.0
PRIORITY = ("Sphereoid", "Quark", "Enforcer", "Tank", "Brain")      # keep the stock fire at these (FSM chase / priority classes)

# walls: T (top, y small), B, L, R. Headings: 1=N 2=NE 3=E 4=SE 5=S 6=SW 7=W 8=NW
TOWARD = {"T": 1, "B": 5, "L": 7, "R": 3}
SETS = {"T": (8, 1, 2), "B": (6, 5, 4), "L": (6, 7, 8), "R": (2, 3, 4)}
ALONG = {1: {"T": 3, "R": 5, "B": 7, "L": 1}, -1: {"T": 7, "L": 5, "B": 3, "R": 1}}       # 1 = clockwise on screen
NEXT = {1: {"T": "R", "R": "B", "B": "L", "L": "T"}, -1: {"T": "L", "L": "B", "B": "R", "R": "T"}}
DIAG = (2, 4, 6, 8)


def wall_dists(px, py):
    return {"T": py - go.PY_MIN, "B": go.PY_MAX - py, "L": px - go.PX_MIN, "R": go.PX_MAX - px}


def nearest_wall(px, py):
    d = wall_dists(px, py)
    w = min(d, key=lambda k: d[k])
    return w, d[w]


def pack_point(px, py, grunts, reach=FIRE_RANGE, rad=60.0):
    """(x, y) of the densest spot of the pack within reach: the grunt with most grunts within rad px of it."""
    cand = [g for g in grunts if (g[0] - px) ** 2 + (g[1] - py) ** 2 <= reach * reach]
    if not cand:
        return None
    best, bn = None, -1
    r2 = rad * rad
    for g in cand:
        n = sum(1 for h in cand if (h[0] - g[0]) ** 2 + (h[1] - g[1]) ** 2 <= r2)
        if n > bn:
            best, bn = g, n
    return best


def lane_first_is_hulk(px, py, h, grunts, hulks, reach=600.0, half=14.0):
    """True when a hulk stands in the lane along h nearer than every grunt in it."""
    ux, uy = go._UNIT[h]
    best_h = best_g = 1e9
    for pts, is_h in ((hulks, True), (grunts, False)):
        for x, y in pts:
            rx, ry = x - px, y - py
            al = rx * ux + ry * uy
            if 0.0 < al < reach and abs(rx * uy - ry * ux) <= half:
                if is_h:
                    best_h = min(best_h, al)
                else:
                    best_g = min(best_g, al)
    return best_h < best_g


class WallCircuit:
    def __init__(self, stats):
        self.stats = stats
        self.done = False
        self.t_wave = 0
        self.nmax = 0
        self.ro = hro.HerdRollout(stats)
        self.reset(True)

    def reset(self, new_wave=True):
        if new_wave:
            self.done = False
        self.phase = 0            # 0 not running, 1 run to the wall, 2 circuit
        self.h = 0                # committed heading (phase 1) / last circuit heading
        self.age = 0              # ticks on the committed heading / in the phase
        self.wall = "T"
        self.cw = 1
        self.since_flip = 99
        self.lo = 0               # consecutive ticks at <= WALLC_K grunts
        self.delay = 0
        self.pause = False        # the last step() asked for the neutral stick
        self.along = 0            # heading that would have been taken (for the planner check of a pause)
        self.fire_set = False     # the last step() set the fire direction (brain: keep_fire)
        self.nmax = self.nmax if not new_wave else 0       # most grunts seen this wave (kills so far = nmax - now); a death keeps it
        self.t_wave = self.t_wave if not new_wave else 0   # decision ticks since the wave's first swarm tick (a death keeps it)
        self.since_pick = 0       # ticks since the run's heading was last chosen (RUNMODE=1)
        self.fo = 0               # held fire octant
        self.fage = 99
        self.blind = False        # rollout run: the clearance planner does not see grunts this tick (brain.py)
        self.keep = 0             # rollout run: the fire it set survives FIRE_ALT (2) / everything (1) in the brain
        self.age0 = self.t_wave if not new_wave else 0      # t_wave when this life's herd (re)started
        self.ro.reset(new_wave)

    def _count(self, k, n=1):
        key = "bo_wall_" + k
        self.stats[key] = self.stats.get(key, 0) + n

    # ------------------------------------------------------------------------------------------------
    def step(self, px, py, others, grunts, hulks, mv, fr, wave_ok):
        """-> (mv, fr, acted). mv == 0 means 'stand still' (self.pause)."""
        self.pause = False
        self.fire_set = False
        self.keep = 0
        self.blind = False
        n = len(grunts)
        if self.done or not wave_ok:
            return mv, fr, False
        if n <= WALLC_K:
            self.lo += 1
            if self.lo >= HANDBACK_TICKS:
                if self.phase:
                    self._count("handbacks")
                self.phase, self.done = 0, True
            return mv, fr, False
        self.lo = 0
        self.t_wave += 1
        self.nmax = max(self.nmax, n)
        # RUN=0 behaviour (circuit only, escape left to the stock FSM / swarm evade): always with RUN=0, and with RUN=2 once
        # FSM_ROLLOUT_AGE ticks of the wave have passed (the rollout only plays the static opening)
        run0 = (not WALLC_RUN) or (WALLC_RUN == 2 and hro.ROLL_AGE > 0 and self.t_wave - self.age0 > hro.ROLL_AGE)
        if run0 and self.phase == 1:
            self.phase = 0
            self._count("roll_done")
        if self.phase == 0 and run0:
            w, dw = nearest_wall(px, py)
            if dw > WALLC_AT or go.max_gap(px, py, grunts) < WALLC_GAP:
                self._count("wait_ticks")
                return mv, fr, False
            self.phase, self.age = 2, 0
            self._begin_circuit(px, py, grunts, w)
            self._count("starts")
            self._count("arrivals")
        elif self.phase == 0:
            if self.delay < WALLC_DELAY:
                self.delay += 1
                self._count("delay_ticks")
                return mv, fr, False
            self.phase, self.age, self.h = 1, 0, 0
            self._count("starts")
        self.age += 1
        w, dw = nearest_wall(px, py)
        if self.phase == 1 and WALLC_RUN == 2:
            if dw <= WALLC_AT and go.max_gap(px, py, grunts) >= WALLC_GAP:
                self.phase, self.age = 2, 0
                self._begin_circuit(px, py, grunts, w)
                self._count("arrivals")
        elif self.phase == 1 and WALLC_RUN != 3 and (dw <= WALLC_AT or self.age > A_MAX):
            self.phase, self.age = 2, 0
            self._begin_circuit(px, py, grunts, w)
            self._count("arrivals" if dw <= WALLC_AT else "a_timeouts")
        if self.phase == 2 and WALLC_RUN == 2 and not run0:
            if dw > 120.0 or go.max_gap(px, py, grunts) < WALLC_GAP_KEEP:
                self.phase, self.age = 1, 0                      # lost the wall / enclosed again: the rollout takes over
                self._count("lost_wall" if dw > 120.0 else "yield_ticks")
        if self.phase == 2 and run0:
            if dw > 120.0:
                self.phase = 0                                   # lost the wall: wait for the escape to bring us back
                self._count("lost_wall")
                return mv, fr, False
            if go.max_gap(px, py, grunts) < WALLC_GAP_KEEP:
                self._count("yield_ticks")                       # enclosed again: the escape takes this tick
                return mv, fr, False
        if self.phase == 1 and WALLC_RUN >= 2:
            age = self.t_wave - self.age0
            h, f = self.ro.plan(px, py, grunts, hulks, others, age, side=bool(WALLC_SIDE), kills=self.nmax - n)
            self.blind = hro.ROLL_VETO == 1 or (hro.ROLL_VETO == 2 and age <= hro.ROLL_VETO_AGE)
            self._count("a_ticks")
            if hro.ROLL_FIRE and (f or (hro.ROLL_KP and hro.ROLL_HOLD and self.nmax - n < hro.ROLL_HOLD)):
                fr = f                                           # 0 = hold fire (the herd is still slow: every kill speeds it up)
                self.fire_set = True
                self.keep = 2 if hro.ROLL_FIRE == 1 else 1
            return h, fr, True
        if self.phase == 1:
            h = self._run_sim(px, py, others, grunts, hulks) if WALLC_RUNMODE == 1 else self._run_to_wall(px, py, grunts, hulks)
            self._count("a_ticks")
            if WALLC_FIRE >= 2 or go.lane_grunt(px, py, h, grunts):
                fr = h
                self.fire_set = True
            return h, fr, True
        h, stand = self._circuit(px, py, grunts, hulks)
        self._count("b_ticks")
        fr = self._fire(px, py, others, grunts, hulks, fr)
        if stand:
            self.pause = True
            self.along = h
            self._count("pause_ticks")
            return 0, fr, True
        return h, fr, True

    # ------------------------------------------------------------------------------------------------
    def _begin_circuit(self, px, py, grunts, w):
        """Start the circuit on wall w: rotation direction away from the grunt centroid."""
        n = len(grunts)
        cx = sum(g[0] for g in grunts) / n
        cy = sum(g[1] for g in grunts) / n
        self.wall = w
        self.cw = {"T": 1 if px >= cx else -1, "B": 1 if px < cx else -1,
                   "L": 1 if py < cy else -1, "R": 1 if py > cy else -1}[w]
        self.since_flip = 99

    def _run_to_wall(self, px, py, grunts, hulks):
        costs = go.corridor_costs(px, py, grunts, hulks, True)
        walls = ("T", "B", "L", "R") if WALLC_SIDE else ("T", "B")
        d = wall_dists(px, py)

        def wcost(wl):
            return min(costs[h] + (0.3 if h in DIAG else 0.0) for h in SETS[wl]) + d[wl] / 250.0

        if self.h == 0 or (self.age % max(WALLC_HOLD, 1) == 0 and costs[self.h] > min(costs[h] for w_ in walls for h in SETS[w_]) + REPICK_MARGIN):
            wl = min(walls, key=wcost)
            h = min(SETS[wl], key=lambda k: (costs[k] + (0.3 if k in DIAG else 0.0), k))
            if h != self.h:
                if self.h:
                    self._count("a_repicks")
                self.h = h
        return self.h

    def _run_sim(self, px, py, others, grunts, hulks):
        """Heading by simulated contacts (see the module doc, 'sim run'); held for WALLC_HOLD ticks unless it turns unsafe."""
        cand = (1, 2, 3, 4, 5, 6, 7, 8) if WALLC_SIDE else (8, 1, 2, 6, 5, 4)
        self.since_pick += 1
        if self.h and self.since_pick < max(WALLC_HOLD, 1):
            return self.h
        thr = [(s_[0], s_[1], s_[2], math.hypot(s_[3], s_[4]) if len(s_) > 4 else 0.0) for s_ in others if s_[2] in ("Grunt", "Hulk")]
        if not thr:
            return self.h or cand[0]
        tx0 = np.array([t[0] for t in thr])
        ty0 = np.array([t[1] for t in thr])
        isg = np.array([t[2] == "Grunt" for t in thr])
        vel = np.array([t[3] for t in thr])
        moving = float(np.median(vel[isg])) > 1.0 if isg.any() else False
        static = 0 if moving else max(0, WALLC_STATIC - self.t_wave)
        spd = np.where(isg, WALLC_VG, 1.5)
        H = WALLC_H
        best, bh = None, 0
        for h in cand:
            dx, dy = cp.DXY[h]
            ppx, ppy = px, py
            tx, ty = tx0.copy(), ty0.copy()
            risk = 0.0
            for t in range(H):
                ppx = min(go.PX_MAX, max(go.PX_MIN, ppx + dx))
                ppy = min(go.PY_MAX, max(go.PY_MIN, ppy + dy))
                if t >= static:
                    ax, ay = ppx - tx, ppy - ty
                    dist = np.sqrt(ax * ax + ay * ay) + 1e-6
                    k = np.minimum(spd, dist) / dist
                    tx, ty = tx + ax * k, ty + ay * k
                dist = np.sqrt((ppx - tx) ** 2 + (ppy - ty) ** 2)
                risk += float((1.0 / (1.0 + np.exp((dist - 26.0) / 6.0))).sum())
            rem = min(ppy - go.PY_MIN, go.PY_MAX - ppy, ppx - go.PX_MIN, go.PX_MAX - ppx) if WALLC_SIDE else min(ppy - go.PY_MIN, go.PY_MAX - ppy)
            score = risk + 2.0 * min(rem, 250.0) / 250.0 + (0.4 * go._angdist(h, self.h) if self.h else 0.0)
            if best is None or score < best:
                best, bh = score, h
        if self.h and bh != self.h:
            self._count("a_repicks")
        self.h = bh
        self.since_pick = 0
        return bh

    def _circuit(self, px, py, grunts, hulks):
        n = len(grunts)
        # which wall: the nearest, with hysteresis toward the one already followed
        w, dw = nearest_wall(px, py)
        cur = wall_dists(px, py)[self.wall]
        if w != self.wall and cur > dw + 15.0:
            self.wall = w
        self.since_flip += 1
        ha = ALONG[self.cw][self.wall]
        if go.runway(px, py, ha) < CORNER_RW:
            self.wall = NEXT[self.cw][self.wall]
            ha = ALONG[self.cw][self.wall]
            self._count("corner_turns")
        if self._blocked(px, py, ha, grunts, hulks) and self.since_flip >= FLIP_MIN:
            self.cw = -self.cw
            self.since_flip = 0
            ha = ALONG[self.cw][self.wall]
            self._count("flips")
        h = ha
        dist = wall_dists(px, py)[self.wall]
        if dist > WALLC_INSET + HUG_SLACK:
            ux, uy = go._UNIT[ha]
            tx, ty = go._UNIT[TOWARD[self.wall]]
            h = go.vec_heading(ux + tx, uy + ty)
        self.h = h
        stand = False
        if WALLC_D > 0.0 and n:
            cx = sum(g[0] for g in grunts) / n
            cy = sum(g[1] for g in grunts) / n
            near = min(math.hypot(g[0] - px, g[1] - py) for g in grunts)
            if math.hypot(cx - px, cy - py) > WALLC_D + FAR_SLACK and near > NEAR_MIN:
                stand = True
        return h, stand

    def _blocked(self, px, py, h, grunts, hulks):
        ux, uy = go._UNIT[h]
        for hx, hy in hulks:
            rx, ry = hx - px, hy - py
            al = rx * ux + ry * uy
            if 0.0 < al < BLOCK_LEN and abs(rx * uy - ry * ux) < BLOCK_HALF:
                return True
        k = 0
        for gx, gy in grunts:
            rx, ry = gx - px, gy - py
            al = rx * ux + ry * uy
            if 0.0 < al < 160.0 and abs(rx * uy - ry * ux) < 45.0:
                k += 1
        return k >= PACK_N

    def _fire(self, px, py, others, grunts, hulks, fr):
        if WALLC_FIRE < 1:
            return fr
        r2 = FIRE_RANGE * FIRE_RANGE
        for s in others:
            if s[2] in PRIORITY and (s[0] - px) ** 2 + (s[1] - py) ** 2 <= r2:
                return fr                                           # a priority target in range: the stock fire
        pt = pack_point(px, py, grunts)
        if pt is None:
            return fr
        want = go.vec_heading(pt[0] - px, pt[1] - py)
        self.fage += 1
        if self.fo == 0 or (want != self.fo and self.fage >= WALLC_FIRE_N):
            self.fo, self.fage = want, 0
        if lane_first_is_hulk(px, py, self.fo, grunts, hulks):
            self._count("fire_hulk_skip")
            return fr
        self.fire_set = True
        self._count("fire_held_ticks")
        return self.fo


def configure(**kw):
    """Set the module knobs after import (tests, A/B): configure(WALLC=1, WALLC_D=0, ...)."""
    g = globals()
    for k, v in kw.items():
        if k not in g or not k.isupper():
            raise KeyError(k)
        g[k] = type(g[k])(v)
