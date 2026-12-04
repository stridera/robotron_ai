"""Tick-scale fixes, tested without the lab (the lab runs at planner TICK_SCALE 1 and cannot exercise them).

The console's decision tick is ~0.86 of the nominal 66.7 ms, so the planner runs at TICK_SCALE k = 0.864. Tested here:
  (i)   without VSEARCH_THREAT_TICK_FIX a threat with tracked velocity v is advanced v x k per planner step
  (ii)  with it, v per step
  (iii) VSEARCH_PLAYER_STEP_MULT=1.08 multiplies the player's simulated step by 1.08 and nothing else
  (iv)  with VSEARCH_FIRE_TICK_FIX the laser lead uses 56 x k px per tick and the player velocity is not divided by k
  (v)   with all three unset and k = 0.864 the observables equal those of c61e0d3 (the values in C61E0D3 below were
        printed by tick_scale_probe.probe() run on a c61e0d3 checkout)
The planner is observed through the velocities it hands _heading_clearance and through LAST_CLR (the per-heading
clearances), checked against an independent straight-line simulation of one non-chasing threat.

    python -m unittest robotron_ai.tests.test_tick_scale_fix -v
"""
import math
import unittest

from .. import brain as brain_mod
from ..engine import clearance_planner as cp
from . import tick_scale_probe as probe

K = probe.K
V = (-6.0, 1.5)                                            # tracked velocity of the threat, px per decision tick
THREAT = (430.0, 250.0, "EnforcerBullet", V[0], V[1])      # not a chaser, not a reflector: a straight line
PLAYER = (330.0, 250.0, "Player", 0.0, 0.0)

# probe() on c61e0d3 (git archive c61e0d3; copy tests/tick_scale_probe.py in; run it), TICK_SCALE 0.864, no knobs
C61E0D3 = {'dxy3': [8.208, 0.0],
 'dxy6': [-8.208, 7.948799999999999],
 'clear_h_eff': 7,
 'planner_clr': [11.294000456451272, 29.767217595021613, 6.122179874828193, 8.558713263181241,
                 27.771069526732806, 27.80181105792676, 17.721444079050446, 9.225317135302893],
 'planner_out': [2, 3],
 'player_vel': [[0.0, -9.2], [9.5, -9.2], [9.5, 0.0], [9.5, 9.2], [0.0, 9.2], [-9.5, 9.2], [-9.5, 0.0],
                [-9.5, -9.2]],
 'lined_up': [3, 3, 3, 3, 3, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4,
              4, 4, 4, 4, 4, 4, 4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5,
              5, 5, 5, 5, 5, 5, 5, 5, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 6, 6, 6, 6, 6, 6, 6, 6, 6,
              6, 6, 6, 6, 6, 6, 6, 6, 6, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 7, 7, 7, 7, 7,
              7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 8, 8, 8, 8,
              8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1,
              1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 2,
              2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
              0, 0, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3],
 'aim': [3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4,
         4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5,
         5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6,
         6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7,
         7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8,
         8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1,
         1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2,
         2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3],
 'alt_fire': [4, 4, 4, 4, 4, 4, 4, 4]}



def _close(a, b, msg=""):
    if isinstance(a, (list, tuple)):
        assert len(a) == len(b), msg
        for x, y in zip(a, b):
            _close(x, y, msg)
    elif isinstance(a, float):
        assert abs(a - b) <= 1e-9 * max(1.0, abs(b)), (msg, a, b)
    else:
        assert a == b, (msg, a, b)


def _expected_clearance(d, threat_k, step_mult=1.0, k=K):
    """Min clearance over CLEAR_H_EFF steps for heading d against THREAT flown in a straight line at v x threat_k
    per step while the player moves (nominal step x k x step_mult) per step. Independent of cp.DXY and the planner."""
    ux, uy = cp._DXY_NOMINAL[d]
    dx, dy = ux * k * step_mult, uy * k * step_mult
    px, py = PLAYER[0], PLAYER[1]
    tx, ty = THREAT[0], THREAT[1]
    w = cp.SPARK_W                                          # EnforcerBullet's danger weight
    worst = 1e18
    for _ in range(cp.CLEAR_H_EFF):
        px = min(cp.PX_MAX, max(cp.PX_MIN, px + dx))
        py = min(cp.PY_MAX, max(cp.PY_MIN, py + dy))
        tx = min(cp.PX_MAX, max(cp.PX_MIN, tx + V[0] * threat_k))
        ty = min(cp.PY_MAX, max(cp.PY_MIN, ty + V[1] * threat_k))
        worst = min(worst, math.hypot(px - tx, py - ty) / w)
    return worst


class TickFixBase(unittest.TestCase):
    def setUp(self):
        self._saved = (cp.THREAT_TICK_FIX, cp.FIRE_TICK_FIX, cp.PLAYER_STEP_MULT,
                       cp.THREAT_SCALE_INJECT, cp.FIRE_SCALE_INJECT)
        self._reset()

    def tearDown(self):
        (cp.THREAT_TICK_FIX, cp.FIRE_TICK_FIX, cp.PLAYER_STEP_MULT,
         cp.THREAT_SCALE_INJECT, cp.FIRE_SCALE_INJECT) = self._saved
        self._rescale(1.0)

    @staticmethod
    def _reset():
        cp.THREAT_TICK_FIX = cp.FIRE_TICK_FIX = False
        cp.PLAYER_STEP_MULT = 1.0
        cp.THREAT_SCALE_INJECT = cp.FIRE_SCALE_INJECT = None
        TickFixBase._rescale(K)

    @staticmethod
    def _rescale(k):
        """Make set_tick_scale recompute DXY for the current PLAYER_STEP_MULT (it returns early when k is unchanged)."""
        cp.set_tick_scale(0.5)
        cp.set_tick_scale(k)

    @staticmethod
    def _search():
        """-> (T velocities the planner simulates, LAST_CLR) for the one-threat scene."""
        seen = []
        real = cp._heading_clearance

        def spy(px, py, T, *a, **kw):
            seen.append((list(T[2]), list(T[3])))
            return real(px, py, T, *a, **kw)

        cp._heading_clearance = spy
        try:
            cp._clearance_search_impl([PLAYER, THREAT], 3, 3)
        finally:
            cp._heading_clearance = real
        return seen[0], list(cp.LAST_CLR)


class ThreatTickTest(TickFixBase):
    def test_i_without_the_fix_a_threat_moves_v_times_k_per_step(self):
        (vx, vy), clr = self._search()
        self.assertAlmostEqual(vx[0], V[0] * K, places=12)
        self.assertAlmostEqual(vy[0], V[1] * K, places=12)
        for d in range(1, 9):
            self.assertAlmostEqual(clr[d - 1], _expected_clearance(d, K), places=9)
        # the check discriminates: advancing by v instead would give different clearances
        self.assertTrue(any(abs(clr[d - 1] - _expected_clearance(d, 1.0)) > 0.1 for d in range(1, 9)))

    def test_ii_with_the_fix_a_threat_moves_v_per_step(self):
        cp.THREAT_TICK_FIX = True
        (vx, vy), clr = self._search()
        self.assertEqual((vx[0], vy[0]), V)
        for d in range(1, 9):
            self.assertAlmostEqual(clr[d - 1], _expected_clearance(d, 1.0), places=9)

    def test_ii_the_fix_is_a_no_op_at_scale_one(self):
        self._rescale(1.0)
        _, off = self._search()
        cp.THREAT_TICK_FIX = True
        _, on = self._search()
        self.assertEqual(off, on)


class PlayerStepTest(TickFixBase):
    def test_iii_step_mult_scales_the_player_step_and_nothing_else(self):
        base_dxy = {d: cp.DXY[d] for d in range(1, 9)}
        base_h, base_k = cp.CLEAR_H_EFF, cp.TICK_SCALE
        (bvx, bvy), _ = self._search()
        cp.PLAYER_STEP_MULT = 1.08
        self._rescale(K)
        for d in range(1, 9):
            self.assertAlmostEqual(cp.DXY[d][0], base_dxy[d][0] * 1.08, places=12)
            self.assertAlmostEqual(cp.DXY[d][1], base_dxy[d][1] * 1.08, places=12)
            self.assertAlmostEqual(cp.DXY[d][0], cp._DXY_NOMINAL[d][0] * K * 1.08, places=12)
        self.assertEqual((cp.CLEAR_H_EFF, cp.TICK_SCALE), (base_h, base_k))   # horizon and scale untouched
        (vx, vy), clr = self._search()
        self.assertEqual((vx, vy), (bvx, bvy))                                # threat motion untouched
        for d in range(1, 9):                                                 # clearances: only the player step differs
            self.assertAlmostEqual(clr[d - 1], _expected_clearance(d, K, step_mult=1.08), places=9)
        self.assertEqual(cp.fire_k(), K)                                      # fire side untouched

    def test_iii_step_mult_does_nothing_at_scale_one(self):
        self._rescale(1.0)                                                   # the lab: TICK_SCALE 1, set_tick_scale never moves it
        cp.PLAYER_STEP_MULT = 1.08
        cp.set_tick_scale(1.0)                                               # unchanged scale: DXY is not recomputed
        for d in range(1, 9):
            self.assertEqual(cp.DXY[d], cp._DXY_NOMINAL[d])


class FireTickTest(TickFixBase):
    def setUp(self):
        super().setUp()
        self.b = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
        self.b.last_mv = 3

    def test_iv_laser_lead_and_player_velocity_units(self):
        # today: laser 56 px per NOMINAL tick against per-decision-tick velocities; player step divided by k
        self.assertEqual(self.b._laser_ppt(), brain_mod.LASER_PX_PER_TICK)
        self.assertAlmostEqual(self.b._player_vel()[0], cp.DXY[3][0] / K, places=9)
        self.assertEqual(cp.fire_k(), K)
        cp.FIRE_TICK_FIX = True
        self.assertAlmostEqual(self.b._laser_ppt(), 56.0 * K, places=9)       # flight time in decision ticks
        self.assertAlmostEqual(self.b._player_vel()[0], cp.DXY[3][0], places=9)   # no longer divided by k
        self.assertEqual(cp.fire_k(), 1.0)
        # the lead itself: a target 280 px away crossing at 6 px per decision tick is led by v d / ppt
        d = 280.0
        self.assertAlmostEqual(6.0 * d / self.b._laser_ppt(), 6.0 * d / (56.0 * K), places=9)
        cp.FIRE_TICK_FIX = False
        self.assertAlmostEqual(6.0 * d / self.b._laser_ppt(), 6.0 * d / 56.0, places=9)

    def test_iv_the_fix_is_a_no_op_at_scale_one(self):
        self._rescale(1.0)
        off = (self.b._laser_ppt(), self.b._player_vel(), cp.fire_k())
        cp.FIRE_TICK_FIX = True
        self.assertEqual(off, (self.b._laser_ppt(), self.b._player_vel(), cp.fire_k()))


class UnsetEqualsC61e0d3Test(TickFixBase):
    def test_v_all_unset_matches_the_c61e0d3_probe(self):
        got = probe.probe()
        self.assertEqual(sorted(got), sorted(C61E0D3))
        for key in C61E0D3:
            _close(got[key], C61E0D3[key], key)

    def test_v_the_probe_sees_each_fix(self):
        """Sensitivity: each knob moves its own observables away from the c61e0d3 values (so the equality above means something)."""
        cp.THREAT_TICK_FIX = True
        self.assertNotEqual(probe.probe()["planner_clr"], C61E0D3["planner_clr"])
        cp.THREAT_TICK_FIX = False
        cp.FIRE_TICK_FIX = True
        got = probe.probe()
        self.assertNotEqual(got["player_vel"], C61E0D3["player_vel"])
        self.assertNotEqual(got["lined_up"], C61E0D3["lined_up"])
        cp.FIRE_TICK_FIX = False
        cp.PLAYER_STEP_MULT = 1.08
        self._rescale(K)
        got = probe.probe()
        self.assertNotEqual(got["dxy3"], C61E0D3["dxy3"])
        self.assertNotEqual(got["planner_clr"], C61E0D3["planner_clr"])


if __name__ == "__main__":
    unittest.main()
