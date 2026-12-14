"""herd_rollout.py - long-horizon rollout planner for the first seconds of a grunt wave (FSM_WALLC_RUN=2 / 3).

The clearance planner looks ~6 ticks ahead. Grunt motion is nearly deterministic in expectation (engine/herd_model.py,
validated on lab traces), so this planner simulates the herd 24-45 ticks ahead and searches the player's path:

  * macro-moves: hold one of the 8 headings for FSM_ROLLOUT_M ticks (default 3; humans hold ~3.7), depth
    FSM_ROLLOUT_D macro-moves (default 8 = 24 ticks), beam width FSM_ROLLOUT_B (default 8). Every beam node carries its
    own expected herd (the grunts chase the player's own simulated path) and an alive mask;
  * fire: at each macro-move the lane (one of 8 directions) with the most weighted grunts is fired along (the lane of
    the macro's own heading wins when it holds a grunt, so lasers clear the path); the nearest 1-2 grunts in it are
    removed from the node's herd (FSM_ROLLOUT_KILLS per macro-move; a hulk nearer than the grunt in the lane absorbs
    the shot: nothing is removed). Range FSM_ROLLOUT_RANGE;
  * cost: a collision within FSM_ROLLOUT_RCOL px (any tick) costs 1000 x remaining depth (so later is better); then the
    soft contact risk, grunts within 80 px, a charge for the distance to the nearest top / bottom wall (all four with
    FSM_WALLC_SIDE=1), a charge for being closer than FSM_ROLLOUT_CEN px to the grunt centroid, a corner charge, a
    turn charge against the previous heading, and a small reward per kill. Hulks, spheroids, enforcers, tanks move on
    their tracked velocity and cost like grunts (hulks: a larger radius).

The result of one plan() call is (heading, fire direction); the brain replans on every tick. All state lives in
HerdRollout.reset(new_wave) (owned by WallCircuit.reset -> Breakout.reset). Needs numpy only.
"""
from __future__ import annotations

import os
import time

import numpy as np

from . import clearance_planner as cp
from . import herd_model as hm

ROLL_M = int(os.environ.get("FSM_ROLLOUT_M", "3"))
ROLL_D = int(os.environ.get("FSM_ROLLOUT_D", "8"))
ROLL_B = int(os.environ.get("FSM_ROLLOUT_B", "8"))
ROLL_RCOL = float(os.environ.get("FSM_ROLLOUT_RCOL", "34"))
ROLL_RHULK = float(os.environ.get("FSM_ROLLOUT_RHULK", "42"))
ROLL_KILLS = int(os.environ.get("FSM_ROLLOUT_KILLS", "2"))
ROLL_RANGE = float(os.environ.get("FSM_ROLLOUT_RANGE", "330"))
ROLL_LANE = float(os.environ.get("FSM_ROLLOUT_LANE", "18"))
ROLL_W_WALL = float(os.environ.get("FSM_ROLLOUT_W_WALL", "3.0"))
ROLL_W_CEN = float(os.environ.get("FSM_ROLLOUT_W_CEN", "2.0"))
ROLL_CEN = float(os.environ.get("FSM_ROLLOUT_CEN", "250"))
ROLL_W_RISK = float(os.environ.get("FSM_ROLLOUT_W_RISK", "1.5"))
ROLL_W_DEN = float(os.environ.get("FSM_ROLLOUT_W_DEN", "0.25"))
ROLL_W_KILL = float(os.environ.get("FSM_ROLLOUT_W_KILL", "0.4"))
ROLL_W_TURN = float(os.environ.get("FSM_ROLLOUT_W_TURN", "0.15"))
ROLL_W_CORNER = float(os.environ.get("FSM_ROLLOUT_W_CORNER", "2.0"))
ROLL_PSCALE = float(os.environ.get("FSM_ROLLOUT_PSCALE", "1.0"))
ROLL_FIRE = int(os.environ.get("FSM_ROLLOUT_FIRE", "1"))      # 0 stock fire, 1 planned fire (kept against FIRE_ALT), 2 kept against everything
ROLL_VETO = int(os.environ.get("FSM_ROLLOUT_VETO", "0"))      # 0 the clearance planner sees everything, 1 it does not see grunts
ROLL_TIME = int(os.environ.get("FSM_ROLLOUT_TIME", "0"))      # 1: record the decision wall time (lab only)

PX_MIN, PX_MAX, PY_MIN, PY_MAX = 10.0, 655.0, 10.0, 482.0
HEADS = np.arange(1, 9)
DX = np.array([cp.DXY[h][0] for h in range(1, 9)], np.float32)
DY = np.array([cp.DXY[h][1] for h in range(1, 9)], np.float32)
_n = np.hypot(DX, DY)
UX, UY = DX / _n, DY / _n                      # unit fire directions of the 8 headings
BIG = 1000.0


def _angdist(a, b):
    d = abs(a - b) % 8
    return min(d, 8 - d)


class HerdRollout:
    def __init__(self, stats=None):
        self.stats = {} if stats is None else stats
        self.times = []
        self.reset(True)

    def reset(self, new_wave=True):
        self.trk = hm.Tracker()
        self.last_h = 0
        self.last_f = 0
        self.t = 0                       # ticks of the wave this planner has seen
        self.plan_len = 0
        if new_wave:
            self.times = []

    def _count(self, k, n=1):
        key = "bo_roll_" + k
        self.stats[key] = self.stats.get(key, 0) + n

    # ---------------------------------------------------------------------------------------------
    def plan(self, px, py, grunts, hulks, others, age, side=False, hand_walls=None):
        """-> (heading 1..8, fire 1..8 or 0). grunts: [(x, y)]; hulks: [(x, y)]; others: planner sprites for the other
        movers (name, x, y, vx, vy as in grunt_open: s[0], s[1], s[2], s[3], s[4]); age: ticks since the first
        full-herd tick of the wave."""
        t0 = time.perf_counter() if ROLL_TIME else 0.0
        self.trk.update(np.array(grunts, np.float32).reshape(-1, 2))
        self.t += 1
        out = self._search(px, py, grunts, hulks, others, age, side)
        if ROLL_TIME:
            self.times.append(time.perf_counter() - t0)
            self._count("plan_us", int((time.perf_counter() - t0) * 1e6))
        self._count("plans")
        return out

    def _search(self, px, py, grunts, hulks, others, age, side):
        M, D, B = ROLL_M, ROLL_D, ROLL_B
        g0 = np.array(grunts, np.float32).reshape(-1, 2)
        N = len(g0)
        if N == 0:
            return self.last_h or 1, 0
        p_ss = self.trk.p_steady() * ROLL_PSCALE
        # per-tick move probability along the horizon
        pt = hm.p_at(age + 1 + np.arange(M * D), p_ss) if age < hm.RAMP_AGE[-1] + M * D else np.full(M * D, p_ss, np.float32)
        pt = pt.astype(np.float32)
        # other movers on their tracked velocity: (x, y, vx, vy, radius)
        mov = []
        for s in others:
            nm = s[2]
            if nm == "Grunt" or nm in ("Mikey", "Mommy", "Daddy", "Player"):
                continue
            vx = s[3] if len(s) > 4 else 0.0
            vy = s[4] if len(s) > 4 else 0.0
            if nm == "Hulk":
                mov.append((s[0], s[1], vx, vy, ROLL_RHULK, 1))
            elif nm in ("Sphereoid", "Quark", "Enforcer", "Tank", "Brain", "Prog", "Cruise", "EnforcerBullet", "Spark", "Shell", "Missile"):
                mov.append((s[0], s[1], vx, vy, ROLL_RCOL, 0))
        mv_ = np.array(mov, np.float32).reshape(-1, 6)
        Hh = int(mv_[:, 5].sum()) if len(mv_) else 0

        # beam state
        pos = np.array([[px, py]], np.float32)               # (b, 2)
        G = g0[None].copy()                                  # (b, N, 2)
        alive = np.ones((1, N), bool)
        cost = np.zeros(1, np.float32)
        first = np.zeros((1, 2), np.int8)                    # first macro-move: (heading, fire)
        prevh = np.full(1, self.last_h, np.int8)
        hulk_idx = np.zeros(0, int)
        R2 = ROLL_RCOL * ROLL_RCOL
        walls_tb = not side
        tick = 0
        for lvl in range(D):
            b = len(pos)
            # ---- lane choice per parent (before the heading is known): weighted grunt count per direction
            rx = G[:, :, 0] - pos[:, None, 0]                # (b, N)
            ry = G[:, :, 1] - pos[:, None, 1]
            al = rx[:, :, None] * UX[None, None, :] + ry[:, :, None] * UY[None, None, :]      # (b, N, 8)
            pe = np.abs(rx[:, :, None] * UY[None, None, :] - ry[:, :, None] * UX[None, None, :])
            inl = (al > 12.0) & (al < ROLL_RANGE) & (pe < ROLL_LANE) & alive[:, :, None]
            alm = np.where(inl, al, 1e9)                     # along distance of in-lane grunts
            near_idx = alm.argmin(1)                         # (b, 8) nearest in-lane grunt
            near_al = np.take_along_axis(alm, near_idx[:, None, :], 1)[:, 0, :]   # (b, 8)
            lane_n = inl.sum(1).astype(np.float32)           # (b, 8)
            lane_w = lane_n / (1.0 + near_al.clip(0, 600) / 200.0)
            # hulk in the lane nearer than the nearest grunt absorbs the shot
            if Hh:
                hk = mv_[mv_[:, 5] > 0]
                hrx = hk[None, :, 0] - pos[:, None, 0]
                hry = hk[None, :, 1] - pos[:, None, 1]
                hal = hrx[:, :, None] * UX[None, None, :] + hry[:, :, None] * UY[None, None, :]
                hpe = np.abs(hrx[:, :, None] * UY[None, None, :] - hry[:, :, None] * UX[None, None, :])
                hin = (hal > 0) & (hpe < ROLL_LANE + 10) & (hal < ROLL_RANGE)
                hmin = np.where(hin, hal, 1e9).min(1)         # (b, 8)
                blocked = hmin < near_al
                lane_w = np.where(blocked, 0.0, lane_w)
            # ---- expand: child (parent i, heading h)
            c = b * 8
            ci = np.repeat(np.arange(b), 8)
            ch = np.tile(np.arange(8), b)
            # fire lane: the macro's own heading when its lane holds a grunt, else the best lane
            best_l = lane_w.argmax(1)                         # (b,)
            own = lane_w[ci, ch]
            fl = np.where(own > 0, ch, best_l[ci])            # (c,) lane index
            fl_has = lane_w[ci, fl] > 0
            # kills: the nearest grunt(s) of that lane
            Gc = G[ci].copy()                                  # (c, N, 2)
            ac = alive[ci].copy()                              # (c, N)
            kills = np.zeros(c, np.float32)
            k1 = near_idx[ci, fl]
            m1 = fl_has
            if ROLL_KILLS >= 1:
                ac[np.arange(c)[m1], k1[m1]] = False
                kills += m1
            if ROLL_KILLS >= 2 and (lvl % 2 == 0):
                alm2 = alm[ci, :, fl]                          # (c, N)
                alm2 = np.where(ac, alm2, 1e9)
                k2 = alm2.argmin(1)
                m2 = fl_has & (alm2[np.arange(c), k2] < 1e8)
                ac[np.arange(c)[m2], k2[m2]] = False
                kills += m2
            # ---- player path of the macro and the herd response
            pl = pos[ci].copy()                                # (c, 2)
            col = np.zeros(c, bool)
            risk = np.zeros(c, np.float32)
            for m in range(M):
                pl[:, 0] = np.clip(pl[:, 0] + DX[ch], PX_MIN, PX_MAX)
                pl[:, 1] = np.clip(pl[:, 1] + DY[ch], PY_MIN, PY_MAX)
                dx = pl[:, None, 0] - Gc[:, :, 0]
                dy = pl[:, None, 1] - Gc[:, :, 1]
                d2 = dx * dx + dy * dy
                col |= ((d2 < R2) & ac).any(1)
                p = pt[tick]
                sx = np.where(np.abs(dx) > hm.DEAD_X, np.sign(dx), 0.0)
                sy = np.where(np.abs(dy) > hm.DEAD_Y, np.sign(dy), 0.0)
                Gc[:, :, 0] = np.clip(Gc[:, :, 0] + (p * hm.STEP_X) * sx, hm.LO[0], hm.HI[0])
                Gc[:, :, 1] = np.clip(Gc[:, :, 1] + (p * hm.STEP_Y) * sy, hm.LO[1], hm.HI[1])
                tick += 1
            tick -= M                                          # (all children share the tick clock)
            # other movers along the same ticks (constant velocity), collision only
            if len(mv_):
                for m in range(M):
                    tt = (tick + m + 1)
                    mx = mv_[:, 0] + mv_[:, 2] * tt
                    my = mv_[:, 1] + mv_[:, 3] * tt
                    # approximate: compare with the player's position at the end of the macro for all its ticks
                    # (the macro path is short relative to the radius), plus the start point
                    for q in (pl,):
                        dxo = q[:, None, 0] - mx[None, :]
                        dyo = q[:, None, 1] - my[None, :]
                        col |= ((dxo * dxo + dyo * dyo) < (mv_[None, :, 4] ** 2)).any(1)
            tick += M
            # ---- scoring at the end of the macro
            dx = pl[:, None, 0] - Gc[:, :, 0]
            dy = pl[:, None, 1] - Gc[:, :, 1]
            dist = np.sqrt(dx * dx + dy * dy)
            dist = np.where(ac, dist, 1e4)
            risk = (1.0 / (1.0 + np.exp(np.minimum(dist, 400.0) / 14.0 - 55.0 / 14.0))).sum(1)
            n80 = (dist < 80.0).sum(1).astype(np.float32)
            nal = ac.sum(1).clip(1)
            cenx = (np.where(ac, Gc[:, :, 0], 0.0)).sum(1) / nal
            ceny = (np.where(ac, Gc[:, :, 1], 0.0)).sum(1) / nal
            cd = np.hypot(pl[:, 0] - cenx, pl[:, 1] - ceny)
            wl_tb = np.minimum(pl[:, 1] - PY_MIN, PY_MAX - pl[:, 1])
            wl = wl_tb if walls_tb else np.minimum(wl_tb, np.minimum(pl[:, 0] - PX_MIN, PX_MAX - pl[:, 0]))
            wl_x = np.minimum(pl[:, 0] - PX_MIN, PX_MAX - pl[:, 0])
            corner = (wl_tb < 80.0) & (wl_x < 80.0)
            ph = prevh[ci]
            turn = np.array([_angdist(int(a), int(b_)) if a else 0 for a, b_ in zip(ph, ch + 1)], np.float32) if lvl == 0 else \
                np.minimum((ph - (ch + 1)) % 8, (ch + 1 - ph) % 8).astype(np.float32)
            step_cost = (ROLL_W_RISK * risk + ROLL_W_DEN * n80
                         + ROLL_W_WALL * np.minimum(wl, 160.0) / 160.0
                         + ROLL_W_CEN * np.maximum(0.0, ROLL_CEN - cd) / ROLL_CEN
                         + ROLL_W_CORNER * corner
                         + ROLL_W_TURN * turn
                         - ROLL_W_KILL * kills)
            step_cost = step_cost + np.where(col, BIG * (D - lvl), 0.0)
            ncost = cost[ci] + step_cost
            if lvl == 0:
                nfirst = np.stack((ch + 1, fl + 1), axis=1).astype(np.int8)
                nfirst[~fl_has] = np.stack((ch[~fl_has] + 1, np.zeros((~fl_has).sum(), int)), axis=1)
            else:
                nfirst = first[ci]
            # ---- beam selection
            if c > B:
                sel = np.argpartition(ncost, B)[:B]
            else:
                sel = np.arange(c)
            pos, G, alive, cost, first = pl[sel], Gc[sel], ac[sel], ncost[sel], nfirst[sel]
            prevh = (ch[sel] + 1).astype(np.int8)
        k = int(cost.argmin())
        h, f = int(first[k, 0]), int(first[k, 1])
        if cost[k] >= BIG:
            self._count("all_collide")
        self.last_h, self.last_f = h, f
        return h, f
