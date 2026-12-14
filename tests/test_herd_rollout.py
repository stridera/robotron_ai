"""Tests for the herd model (engine/herd_model.py) and the rollout planner (engine/herd_rollout.py, FSM_WALLC_RUN=2/3;
default OFF). Planner pixels, y down, border x 10..655, y 10..482. Headings: 1=N 2=NE 3=E 4=SE 5=S 6=SW 7=W 8=NW.

Run from the package's parent directory:
    python -m unittest robotron_ai.tests.test_herd_rollout -v
"""
import math
import unittest

import numpy as np

from .. import knobs
from ..engine import grunt_open as go
from ..engine import herd_model as hm
from ..engine import herd_rollout as hr
from ..engine import wall_circuit as wc
from . import test_behaviour_knobs as tb
from .test_wall_circuit import _off, ring


def _ro_off():
    hr.configure(ROLL_M=3, ROLL_D=8, ROLL_B=8, ROLL_FIRE=1, ROLL_VETO=0, ROLL_TIME=0, ROLL_PSCALE=1.0, ROLL_AGE=0)


class HerdModelTest(unittest.TestCase):
    def test_ramp_is_static_then_rises(self):
        self.assertEqual(float(hm.p_at(0)), 0.0)
        self.assertEqual(float(hm.p_at(4)), 0.0)
        self.assertGreater(float(hm.p_at(10)), 0.0)
        self.assertLess(float(hm.p_at(10)), float(hm.p_at(30)))
        self.assertAlmostEqual(float(hm.p_at(60)), hm.P_SS, places=5)

    def test_step_moves_toward_the_player_per_axis_with_a_deadband(self):
        g = np.array([[100.0, 100.0], [300.0, 300.0], [200.0, 202.0]], np.float32)
        out = hm.step(g, np.array([[200.0, 200.0]], np.float32), 0.5)
        self.assertAlmostEqual(float(out[0, 0]), 100.0 + 0.5 * hm.STEP_X, places=3)
        self.assertAlmostEqual(float(out[0, 1]), 100.0 + 0.5 * hm.STEP_Y, places=3)
        self.assertLess(float(out[1, 0]), 300.0)
        self.assertLess(float(out[1, 1]), 300.0)
        self.assertAlmostEqual(float(out[2, 1]), 202.0, places=3)          # inside the y deadband: no y move

    def test_step_clamps_and_batches(self):
        g = np.zeros((3, 4, 2), np.float32) + 12.0
        out = hm.step(g, np.zeros((3, 1, 2), np.float32) + 5.0, 1.0)
        self.assertEqual(out.shape, g.shape)
        self.assertTrue((out >= 10.0).all())

    def test_predict_static_at_wave_start(self):
        g = np.array([[100.0, 100.0]], np.float32)
        out = hm.predict(g, np.tile([[300.0, 300.0]], (4, 1)), age0=0)
        self.assertTrue(np.allclose(out[:, 0], g[0]))

    def test_tracker_estimates_the_move_rate(self):
        trk = hm.Tracker()
        rng = np.random.default_rng(3)
        g = rng.uniform(50, 600, (60, 2)).astype(np.float32)
        for _ in range(120):
            trk.update(g)
            mv = rng.random(60) < 0.4
            g = g.copy()
            g[mv] += 9.5
        self.assertGreater(trk.p_steady(), 0.3)
        self.assertLess(trk.p_steady(), 0.5)


class RolloutTest(unittest.TestCase):
    def setUp(self):
        tb._all_off()
        _off()
        _ro_off()

    def tearDown(self):
        _off()
        _ro_off()
        tb._all_off()

    def test_off_by_default(self):
        self.assertEqual(wc.WALLC, 0)
        self.assertEqual(wc.WALLC_RUN, 1)
        bo = go.Breakout()
        mv, fr = bo.pre(332.0, 246.0, ring(70, 100), 7, 4)
        self.assertEqual((mv, fr, bo.mode), (7, 4, 0))

    def test_flees_a_herd_that_stands_on_one_side(self):
        ro = hr.HerdRollout()
        g = [(332.0 + 60 + 6 * (i % 10), 120.0 + 10 * (i // 10) + 5 * (i % 3)) for i in range(60)]     # east and north-east
        h, f = ro.plan(332.0, 246.0, g, [], [], 40)
        self.assertIn(h, (4, 5, 6, 7))

    def test_never_picks_a_heading_into_an_adjacent_hulk(self):
        ro = hr.HerdRollout()
        g = [(100.0 + i, 80.0) for i in range(40)]
        others = [(332.0 + 60.0, 246.0, "Hulk", 0.0, 0.0)]
        for age in (40, 41, 42):
            h, _ = ro.plan(332.0, 246.0, g, [(392.0, 246.0)], others, age)
            self.assertNotIn(h, (2, 3, 4))

    def test_fire_lane_holds_a_grunt_and_not_a_hulk(self):
        ro = hr.HerdRollout()
        g = [(332.0 - 150.0, 246.0)] + [(600.0, 50.0 + 5 * i) for i in range(40)]
        _, f = ro.plan(332.0, 246.0, g, [], [], 40)
        self.assertGreaterEqual(f, 0)
        hk = ("Hulk", 332.0 - 80.0, 246.0)
        ro2 = hr.HerdRollout()
        others = [(332.0 - 80.0, 246.0, "Hulk", 0.0, 0.0)]
        _, f2 = ro2.plan(332.0, 246.0, [(332.0 - 150.0, 246.0)], [(332.0 - 80.0, 246.0)], others, 40)
        self.assertNotEqual(f2, 7)                                                   # the hulk eats the shot: no point firing west

    def test_empty_herd_is_safe(self):
        ro = hr.HerdRollout()
        h, f = ro.plan(332.0, 246.0, [], [], [], 40)
        self.assertIn(h, range(1, 9))

    def test_state_is_cleared_by_reset(self):
        ro = hr.HerdRollout()
        ro.plan(332.0, 246.0, [(q[0], q[1]) for q in ring(70, 100)], [], [], 40)
        self.assertGreater(ro.t, 0)
        ro.reset(False)
        self.assertEqual((ro.t, ro.last_h), (0, 0))

    def test_decision_time_is_small(self):
        import time
        ro = hr.HerdRollout()
        g = [(g_[0], g_[1]) for g_ in ring(70, 150)]
        ro.plan(332.0, 246.0, g, [], [], 40)
        t0 = time.perf_counter()
        for _ in range(10):
            ro.plan(332.0, 246.0, g, [], [], 40)
        self.assertLess((time.perf_counter() - t0) / 10, 0.05)                      # generous: CI machines are slow

    def test_wall_circuit_phase_one_runs_the_rollout(self):
        wc.configure(WALLC=1, WALLC_RUN=2)
        bo = go.Breakout()
        mv, fr = bo.pre(332.0, 246.0, ring(70, 120), 7, 4)
        self.assertEqual(bo.mode, 4)
        self.assertIn(mv, range(1, 9))
        self.assertEqual(bo.stats.get("bo_roll_plans"), 1)
        self.assertTrue(bo.wc.fire_set or fr == 4)

    def test_arrival_starts_the_circuit_and_enclosure_yields_back(self):
        wc.configure(WALLC=1, WALLC_RUN=2)
        bo = go.Breakout()
        herd = [(332.0 + 15.0 * (i % 14), 300.0 + 12.0 * (i // 14), "Grunt", 0.0, 0.0) for i in range(70)]
        bo.pre(332.0, 20.0, herd, 7, 4)                                              # at the top wall, pack all below
        self.assertEqual(bo.mode, 5)
        self.assertEqual(bo.wc.phase, 2)
        surround = ring(70, 90, 332.0, 30.0)
        bo.pre(332.0, 30.0, surround, 7, 4)
        self.assertEqual(bo.wc.phase, 1)                                             # enclosed again: back to the rollout
        self.assertEqual(bo.mode, 4)

    def test_run3_never_hands_to_the_circuit(self):
        wc.configure(WALLC=1, WALLC_RUN=3)
        bo = go.Breakout()
        herd = [(332.0 + 15.0 * (i % 14), 300.0 + 12.0 * (i // 14), "Grunt", 0.0, 0.0) for i in range(70)]
        bo.pre(332.0, 20.0, herd, 7, 4)
        self.assertEqual(bo.mode, 4)
        self.assertEqual(bo.wc.phase, 1)

    def test_hands_back_at_k_grunts(self):
        wc.configure(WALLC=1, WALLC_RUN=3)
        bo = go.Breakout()
        bo.pre(332.0, 246.0, ring(70, 120), 7, 4)
        few = ring(8, 120)
        for _ in range(wc.HANDBACK_TICKS + 1):
            mv, fr = bo.pre(332.0, 246.0, few, 7, 4)
        self.assertEqual((mv, fr, bo.mode), (7, 4, 0))

    def test_state_lives_in_breakout_reset(self):
        wc.configure(WALLC=1, WALLC_RUN=3)
        bo = go.Breakout()
        bo.pre(332.0, 246.0, ring(70, 120), 7, 4)
        self.assertGreater(bo.wc.ro.t, 0)
        bo.reset(new_wave=True)
        self.assertEqual(bo.wc.ro.t, 0)
        self.assertEqual(bo.wc.ro.last_h, 0)

    def test_rollout_age_hands_back_to_the_circuit_only_logic(self):
        wc.configure(WALLC=1, WALLC_RUN=2)
        hr.configure(ROLL_AGE=10)
        try:
            bo = go.Breakout()
            herd = ring(70, 120)
            for _ in range(10):
                bo.pre(332.0, 246.0, herd, 7, 4)
            self.assertEqual(bo.mode, 4)
            mv, fr = bo.pre(332.0, 246.0, herd, 7, 4)                      # tick 11: the rollout is done, the stock move stands
            self.assertEqual((mv, fr, bo.mode), (7, 4, 0))
            self.assertEqual(bo.stats.get("bo_wall_roll_done"), 1)
        finally:
            hr.configure(ROLL_AGE=0)

    def test_knobs_are_registered(self):
        for k in ("FSM_ROLLOUT_M", "FSM_ROLLOUT_D", "FSM_ROLLOUT_B", "FSM_ROLLOUT_FIRE", "FSM_ROLLOUT_VETO", "FSM_ROLLOUT_TIME"):
            self.assertIn(k, knobs.REGISTRY)


if __name__ == "__main__":
    unittest.main()
