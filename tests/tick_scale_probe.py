"""One probe of the tick-scale observables, written to run unchanged on c61e0d3 (before the missile
branch) and on the merged tree: it touches only names that exist in both. test_tick_scale_fix.py
compares the merged tree's output, with every knob unset and the planner at TICK_SCALE 0.864,
against the literal values this probe printed on a c61e0d3 checkout.

    python -c "from robotron_ai.tests import tick_scale_probe as p; print(p.probe())"
"""
import math

from .. import brain as brain_mod
from ..engine import clearance_planner as cp
from ..engine import robotron_fsm as fsm

K = 0.864
PLAYER = (330.0, 250.0, "Player", 0.0, 0.0)
SCENE = [PLAYER,
         (430.0, 250.0, "EnforcerBullet", -6.0, 1.5),
         (200.0, 300.0, "Hulk", 1.5, -0.5),
         (330.0, 140.0, "CruiseMissile", 0.0, 5.0),
         (380.0, 330.0, "Grunt", -1.0, -1.5),
         (250.0, 200.0, "TankShell", 4.0, 3.0)]


def probe():
    """-> dict of plain floats / ints / lists (JSON-able) at planner TICK_SCALE K."""
    saved = (brain_mod.FIRE_FALLBACK_REACH, cp.FIRE_ALT, cp.FIRE_ALT_R, cp.SKIP_RECEDING, cp.HULK_CLOSING,
             fsm.SKIP_RECEDING, fsm.HULK_CLOSING)
    real = cp._heading_clearance
    seen = []

    def spy(*a, **kw):
        r = real(*a, **kw)
        seen.append(r)
        return r

    out = {}
    try:
        cp.set_tick_scale(K)
        out["dxy3"] = list(cp.DXY[3])
        out["dxy6"] = list(cp.DXY[6])
        out["clear_h_eff"] = cp.CLEAR_H_EFF
        cp._heading_clearance = spy
        try:
            mv, fire = cp._clearance_search_impl(SCENE, 3, 3)
        finally:
            cp._heading_clearance = real
        out["planner_clr"] = [float(x) for x in seen[:8]]
        out["planner_out"] = [mv, fire]
        brain = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
        out["player_vel"] = []
        for m in range(1, 9):
            brain.last_mv = m
            out["player_vel"].append([float(v) for v in brain._player_vel()])
        # laser lead: which fire direction the two fallbacks pick for a sweep of moving targets
        brain_mod.FIRE_FALLBACK_REACH = 600.0
        fsm.SKIP_RECEDING = False
        brain.last_mv = 4
        lined, aim = [], []
        for ang in range(0, 360, 4):
            for dist in (120.0, 220.0, 330.0):
                a = math.radians(ang)
                tx, ty = 330.0 + dist * math.cos(a), 250.0 + dist * math.sin(a)
                v = (-7.0 * math.sin(a), 7.0 * math.cos(a))          # crossing the line of sight
                others = [(tx, ty, "Grunt", v[0], v[1])]
                lined.append(brain._lined_up_fire(330.0, 250.0, others))
                aim.append(brain._aim_fallback(330.0, 250.0, others))
        out["lined_up"], out["aim"] = lined, aim
        # fire alternation gate (receding test uses the threat velocity x k and the player step)
        cp.set_fire_alt(True, 400.0)
        cp.set_fire_gates(False, True)
        alt = []
        for m in range(1, 9):
            cp.LAST_FIRE = 3
            alt.append(cp._alternate_fire(SCENE, 3, m))
        out["alt_fire"] = alt
    finally:
        cp._heading_clearance = real
        cp.set_fire_alt(saved[1], saved[2])
        cp.set_fire_gates(saved[4], saved[3])
        fsm.SKIP_RECEDING, fsm.HULK_CLOSING = saved[5], saved[6]
        brain_mod.FIRE_FALLBACK_REACH = saved[0]
        cp.set_tick_scale(1.0)
    return out
