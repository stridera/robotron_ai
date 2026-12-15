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
ROLL_NHITS = int(os.environ.get("FSM_ROLLOUT_NHITS", "1"))          # macro-moves of fire in a grunt's lane it takes to remove it in the model (the lab: ~50% within 5 ticks at 60-120 px)
ROLL_KRANGE = float(os.environ.get("FSM_ROLLOUT_KRANGE", "130"))   # px: the modelled laser credits kills within this reach
ROLL_LANE = float(os.environ.get("FSM_ROLLOUT_LANE", "18"))
ROLL_W_WALL = float(os.environ.get("FSM_ROLLOUT_W_WALL", "3.0"))
ROLL_W_CEN = float(os.environ.get("FSM_ROLLOUT_W_CEN", "2.0"))
ROLL_CEN = float(os.environ.get("FSM_ROLLOUT_CEN", "250"))
ROLL_W_RISK = float(os.environ.get("FSM_ROLLOUT_W_RISK", "1.5"))
ROLL_W_DEN = float(os.environ.get("FSM_ROLLOUT_W_DEN", "0.25"))
ROLL_W_KILL = float(os.environ.get("FSM_ROLLOUT_W_KILL", "0.4"))
ROLL_W_TURN = float(os.environ.get("FSM_ROLLOUT_W_TURN", "0.15"))
ROLL_WORST = float(os.environ.get("FSM_ROLLOUT_WORST", "0"))        # cost of a contact in the FIRST macro-move if every grunt steps on every tick (worst case); 0 = off
ROLL_AGE = int(os.environ.get("FSM_ROLLOUT_AGE", "0"))            # 0 = the rollout plays on; N = it hands the wave to the circuit-only logic (FSM_WALLC_RUN=0 behaviour) after N ticks
ROLL_STICK = float(os.environ.get("FSM_ROLLOUT_STICK", "0"))        # extra cost per compass step the FIRST macro-move turns from the last executed heading
ROLL_W_CORNER = float(os.environ.get("FSM_ROLLOUT_W_CORNER", "2.0"))
ROLL_PSCALE = float(os.environ.get("FSM_ROLLOUT_PSCALE", "1.0"))
ROLL_FIRE = int(os.environ.get("FSM_ROLLOUT_FIRE", "1"))      # 0 stock fire, 1 planned fire (kept against FIRE_ALT), 2 kept against everything
ROLL_KP = int(os.environ.get("FSM_ROLLOUT_KP", "0"))              # 1: the modelled grunt speed follows the KILLS so far (+ the modelled kills), not the wave age
ROLL_HOLD = int(os.environ.get("FSM_ROLLOUT_HOLD", "0"))          # with KP: below this many kills the rollout fires only along its own heading at a grunt within HRANGE (0 = off)
ROLL_HRANGE = float(os.environ.get("FSM_ROLLOUT_HRANGE", "100"))
ROLL_VETO = int(os.environ.get("FSM_ROLLOUT_VETO", "0"))      # 0 the clearance planner sees everything, 1 it does not see grunts, 2 it does not see them during the first FSM_ROLLOUT_VETO_AGE ticks of the wave
ROLL_VETO_AGE = int(os.environ.get("FSM_ROLLOUT_VETO_AGE", "20"))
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
        self.last_plan = []
        self.last_cost = 0.0
        self.t = 0                       # ticks of the wave this planner has seen
        self.plan_len = 0
        if new_wave:
            self.times = []

    def _count(self, k, n=1):
        key = "bo_roll_" + k
        self.stats[key] = self.stats.get(key, 0) + n

    # ---------------------------------------------------------------------------------------------
    def plan(self, px, py, grunts, hulks, others, age, side=False, kills=0):
        """-> (heading 1..8, fire 1..8 or 0). grunts: [(x, y)]; hulks: [(x, y)]; others: planner sprites for the other
        movers (name, x, y, vx, vy as in grunt_open: s[0], s[1], s[2], s[3], s[4]); age: ticks since the first
        full-herd tick of the wave."""
        t0 = time.perf_counter() if ROLL_TIME else 0.0
        self.trk.update(np.array(grunts, np.float32).reshape(-1, 2), learn=(not ROLL_KP) or kills >= 12)
        self.t += 1
        out = self._search(px, py, grunts, hulks, others, age, side, kills)
        if ROLL_TIME:
            self.times.append(time.perf_counter() - t0)
            self._count("plan_us", int((time.perf_counter() - t0) * 1e6))
        self._count("plans")
        return out

    def _search(self, px, py, grunts, hulks, others, age, side, kills0=0):
        M, D, B = ROLL_M, ROLL_D, ROLL_B
        g0 = np.array(grunts, np.float32).reshape(-1, 2)
        N = len(g0)
        if N == 0:
            return self.last_h or 1, 0
        p_ss = self.trk.p_steady() * ROLL_PSCALE
        # per-tick move probability along the horizon
        pt = hm.p_at(age + 1 + np.arange(M * D), p_ss) if age < hm.RAMP_AGE[-1] + M * D else np.full(M * D, p_ss, np.float32)
        pt = pt.astype(np.float32)
        if ROLL_KP:                                          # speed by kills: only the 'static' ticks stay age-gated
            pt = (age + 1 + np.arange(M * D) > hm.STATIC_TICKS).astype(np.float32)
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

        # beam state: separate x / y arrays (contiguous rows are much faster than strided views)
        px_ = np.array([px], np.float32)
        py_ = np.array([py], np.float32)
        Gx = g0[None, :, 0].copy()                           # (b, N)
        Gy = g0[None, :, 1].copy()
        alive = np.ones((1, N), bool)
        kcum = np.zeros(1, np.float32)                       # modelled kills so far per node (on top of kills0)
        hits = np.zeros((1, N), np.int8)                     # modelled laser hits taken (alive while < ROLL_NHITS)
        cost = np.zeros(1, np.float32)
        first = np.zeros((1, 2), np.int8)                    # first macro-move: (heading, fire)
        hist = np.zeros((1, 0), np.int8)                     # headings of each node's macro-moves so far
        prevh = np.full(1, self.last_h, np.int8)
        RC = ROLL_RCOL * 0.8                                 # box half-size ~ the circle's area
        walls_tb = not side
        hk = mv_[mv_[:, 5] > 0] if Hh else None
        sxs, sys_ = np.float32(hm.STEP_X), np.float32(hm.STEP_Y)
        tick = 0
        for lvl in range(D):
            b = len(px_)
            # ---- lane choice per parent (before the heading is known): weighted grunt count per direction
            rx = Gx - px_[:, None]                           # (b, N)
            ry = Gy - py_[:, None]
            al = rx[:, :, None] * UX + ry[:, :, None] * UY   # (b, N, 8)
            pe = np.abs(rx[:, :, None] * UY - ry[:, :, None] * UX)
            inl = (al > 12.0) & (al < ROLL_RANGE) & (pe < ROLL_LANE) & alive[:, :, None]
            alm = np.where(inl, al, 1e9)                     # along distance of in-lane grunts
            near_idx = alm.argmin(1)                         # (b, 8) nearest in-lane grunt
            near_al = np.take_along_axis(alm, near_idx[:, None, :], 1)[:, 0, :]   # (b, 8)
            lane_n = inl.sum(1).astype(np.float32)           # (b, 8)
            lane_w = lane_n / (1.0 + near_al.clip(0, 600) / 200.0)
            if Hh:                                           # a hulk nearer than the nearest grunt absorbs the shot
                hrx = hk[None, :, 0] - px_[:, None]
                hry = hk[None, :, 1] - py_[:, None]
                hal = hrx[:, :, None] * UX + hry[:, :, None] * UY
                hpe = np.abs(hrx[:, :, None] * UY - hry[:, :, None] * UX)
                hin = (hal > 0) & (hpe < ROLL_LANE + 10) & (hal < ROLL_RANGE)
                hmin = np.where(hin, hal, 1e9).min(1)         # (b, 8)
                lane_w = np.where(hmin < near_al, 0.0, lane_w)
            # ---- expand: child (parent i, heading h)
            c = b * 8
            ci = np.repeat(np.arange(b), 8)
            ch = np.tile(np.arange(8), b)
            best_l = lane_w.argmax(1)                         # (b,)
            fl = np.where(lane_w[ci, ch] > 0, ch, best_l[ci])  # (c,) lane: the macro's own heading when it holds a grunt
            fl_has = lane_w[ci, fl] > 0
            if ROLL_KP and ROLL_HOLD:                          # herd still slow: fire only to clear the way ahead
                hold_c = (kills0 + kcum[ci]) < ROLL_HOLD
                own_ok = (lane_w[ci, ch] > 0) & (near_al[ci, ch] <= ROLL_HRANGE)
                fl = np.where(hold_c, ch, fl)
                fl_has = np.where(hold_c, own_ok, fl_has)
            cx_ = Gx[ci]                                       # (c, N) copies
            cy_ = Gy[ci]
            ac = alive[ci]
            hc = hits[ci]
            ar = np.arange(c)
            # kills are credited at the END of the macro-move (a shot takes ~2 ticks + flight time; the lab's stock fire
            # removes the nearest lane grunt within 3 ticks at 0-60 px, within 5-8 at 60-120 px) and only within KRANGE
            kmask = np.zeros_like(ac)
            kills = np.zeros(c, np.float32)
            if ROLL_KILLS >= 1:
                k1 = near_idx[ci, fl]
                ok1 = fl_has & (near_al[ci, fl] <= ROLL_KRANGE)
                kmask[ar[ok1], k1[ok1]] = True
                kills += ok1
            if ROLL_KILLS >= 2 and (lvl % 2 == 0):
                alm2 = np.where(ac & ~kmask, alm[ci, :, fl], 1e9)       # (c, N)
                k2 = alm2.argmin(1)
                m2 = fl_has & (alm2[ar, k2] <= ROLL_KRANGE)
                kmask[ar[m2], k2[m2]] = True
                kills += m2
            # ---- player path of the macro and the herd response
            plx = px_[ci]
            ply = py_[ci]
            col = np.zeros(c, bool)
            if ROLL_KP:
                pkc = hm.p_kills(kills0 + kcum[ci], p_ss)[:, None]       # (c, 1) herd speed of each node's kill count
            colw = np.zeros(c, bool)
            if ROLL_WORST and lvl == 0:
                wx, wy = cx_.copy(), cy_.copy()
                qx, qy = plx, ply
                for m in range(M):
                    qx = np.clip(qx + DX[ch], PX_MIN, PX_MAX)
                    qy = np.clip(qy + DY[ch], PY_MIN, PY_MAX)
                    ddx = qx[:, None] - wx
                    ddy = qy[:, None] - wy
                    colw |= ((np.abs(ddx) < RC) & (np.abs(ddy) < RC) & ac).any(1)
                    wx += sxs * np.sign(ddx) * (np.abs(ddx) > hm.DEAD_X)
                    wy += sys_ * np.sign(ddy) * (np.abs(ddy) > hm.DEAD_Y)
            for m in range(M):
                plx = np.clip(plx + DX[ch], PX_MIN, PX_MAX)
                ply = np.clip(ply + DY[ch], PY_MIN, PY_MAX)
                dx = plx[:, None] - cx_
                dy = ply[:, None] - cy_
                ax = np.abs(dx)
                ay = np.abs(dy)
                col |= ((ax < RC) & (ay < RC) & ac).any(1)
                p = pt[tick] * pkc if ROLL_KP else pt[tick]
                cx_ += (p * sxs) * np.sign(dx) * (ax > hm.DEAD_X)
                cy_ += (p * sys_) * np.sign(dy) * (ay > hm.DEAD_Y)
                if len(mv_):                                   # other movers: constant velocity, circle test
                    tt = tick + 1
                    ex = plx[:, None] - (mv_[None, :, 0] + mv_[None, :, 2] * tt)
                    ey = ply[:, None] - (mv_[None, :, 1] + mv_[None, :, 3] * tt)
                    col |= ((ex * ex + ey * ey) < mv_[None, :, 4] ** 2).any(1)
                tick += 1
            tick -= 0
            hc += kmask
            kc = kcum[ci] + kills
            ac = hc < ROLL_NHITS
            # ---- scoring at the end of the macro
            dist = np.sqrt(dx * dx + dy * dy)                  # pre-move distances of the last tick (close enough)
            dist = np.where(ac, dist, 400.0)
            risk = (1.0 / (1.0 + np.exp(np.minimum(dist, 400.0) * (1.0 / 14.0) - 55.0 / 14.0))).sum(1)
            n80 = (dist < 80.0).sum(1).astype(np.float32)
            nal = ac.sum(1).clip(1)
            cenx = np.where(ac, cx_, 0.0).sum(1) / nal
            ceny = np.where(ac, cy_, 0.0).sum(1) / nal
            cd = np.hypot(plx - cenx, ply - ceny)
            wl_tb = np.minimum(ply - PY_MIN, PY_MAX - ply)
            wl_x = np.minimum(plx - PX_MIN, PX_MAX - plx)
            wl = wl_tb if walls_tb else np.minimum(wl_tb, wl_x)
            corner = (wl_tb < 80.0) & (wl_x < 80.0)
            ph = prevh[ci].astype(np.int16)
            nh = (ch + 1).astype(np.int16)
            turn = np.minimum((ph - nh) % 8, (nh - ph) % 8).astype(np.float32) * (ph > 0)
            if lvl == 0 and ROLL_STICK:
                turn = turn * (1.0 + ROLL_STICK / max(ROLL_W_TURN, 1e-6))
            step_cost = (ROLL_W_RISK * risk + ROLL_W_DEN * n80
                         + ROLL_W_WALL * np.minimum(wl, 160.0) * (1.0 / 160.0)
                         + ROLL_W_CEN * np.maximum(0.0, ROLL_CEN - cd) * (1.0 / ROLL_CEN)
                         + ROLL_W_CORNER * corner
                         + ROLL_W_TURN * turn
                         - ROLL_W_KILL * kills)
            step_cost = step_cost + np.where(col, BIG * (D - lvl), 0.0)
            if ROLL_WORST and lvl == 0:
                step_cost = step_cost + ROLL_WORST * colw
            ncost = cost[ci] + step_cost
            if lvl == 0:
                nfirst = np.stack((ch + 1, np.where(fl_has, fl + 1, 0)), axis=1).astype(np.int8)
            else:
                nfirst = first[ci]
            # ---- beam selection
            sel = np.argpartition(ncost, B)[:B] if c > B else np.arange(c)
            hist = np.concatenate((hist[ci][sel], (ch[sel] + 1).astype(np.int8)[:, None]), axis=1)
            px_, py_, Gx, Gy, alive, cost, first = plx[sel], ply[sel], cx_[sel], cy_[sel], ac[sel], ncost[sel], nfirst[sel]
            hits = hc[sel]
            kcum = kc[sel]
            prevh = (ch[sel] + 1).astype(np.int8)
        k = int(cost.argmin())
        h, f = int(first[k, 0]), int(first[k, 1])
        self.last_plan = hist[k].tolist()
        self.last_cost = float(cost[k])
        if cost[k] >= BIG:
            self._count("all_collide")
        self.last_h, self.last_f = h, f
        return h, f


def configure(**kw):
    """Set the module knobs after import (tests, A/B): configure(ROLL_D=6, ROLL_B=4, ...)."""
    g = globals()
    for k, v in kw.items():
        if k not in g or not k.isupper():
            raise KeyError(k)
        g[k] = type(g[k])(v)
