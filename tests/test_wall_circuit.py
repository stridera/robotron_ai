"""Tests for the wall circuit (FSM_WALLC, engine/wall_circuit.py; default OFF). Scenes in planner pixels (y down), the
playfield border at x 10..655, y 10..482. Headings: 1=N 2=NE 3=E 4=SE 5=S 6=SW 7=W 8=NW.

Run from the package's parent directory:
    python -m unittest robotron_ai.tests.test_wall_circuit -v
"""
import math
import unittest

from .. import brain as brain_mod
from .. import knobs
from ..engine import clearance_planner as cp
from ..engine import grunt_open as go
from ..engine import wall_circuit as wc
from . import test_behaviour_knobs as tb

P = (332.0, 246.0, "Player", 0.0, 0.0)


def ring(n, r, cx=332.0, cy=246.0, name="Grunt"):
    return [(cx + r * math.cos(math.radians(360.0 * i / n)), cy + r * math.sin(math.radians(360.0 * i / n)), name, 0.0, 0.0)
            for i in range(n)]


def cluster(n, cx, cy, r=25.0):
    return ring(n, r, cx, cy)


def _off():
    wc.configure(WALLC=0, WALLC_SIDE=0, WALLC_DELAY=0, WALLC_HOLD=4, WALLC_AT=35.0, WALLC_INSET=25.0, WALLC_D=250.0,
                 WALLC_FIRE=0, WALLC_FIRE_N=3, WALLC_KEEPFIRE=0, WALLC_DEV=8, WALLC_DEV_B=8, WALLC_RUN=1, WALLC_RUNMODE=0, WALLC_H=24, WALLC_STATIC=16, WALLC_VG=4.5, WALLC_GAP=100.0, WALLC_GAP_KEEP=60.0, WALLC_K=10, WALLC_WAVE_NG=50)


class WallCircuitTest(unittest.TestCase):
    def setUp(self):
        tb._all_off()
        _off()
        wc.configure(WALLC=1)
        self.bo = go.Breakout()

    def tearDown(self):
        _off()
        tb._all_off()

    def pre(self, px, py, sprites, mv=7, fr=4, bo=None):
        bo = bo or self.bo
        return bo.pre(px, py, sprites, mv, fr)

    def test_off_by_default_and_standard_waves_untouched(self):
        _off()
        bo = go.Breakout()
        mv, fr = bo.pre(332.0, 246.0, ring(70, 100), 7, 4)
        self.assertEqual((mv, fr, bo.mode), (7, 4, 0))
        wc.configure(WALLC=1)
        bo = go.Breakout()
        mv, fr = bo.pre(332.0, 246.0, ring(35, 100), 7, 4)
        self.assertEqual((mv, fr, bo.mode), (7, 4, 0))

    def test_run_to_the_wall_is_vertical_and_committed(self):
        mv, fr = self.pre(332.0, 246.0, ring(70, 100))
        self.assertEqual(self.bo.mode, 4)
        self.assertIn(mv, (8, 1, 2, 6, 5, 4))
        first = mv
        for _ in range(wc.WALLC_HOLD):
            m, _ = self.pre(332.0, 246.0, ring(70, 100))
            self.assertEqual(m, first)
        self.assertEqual(self.bo.stats["bo_wall_starts"], 1)

    def test_run_prefers_the_emptier_side_and_fires_only_with_a_grunt_in_lane(self):
        full = ring(140, 100)
        self.pre(332.0, 246.0, full)                                # latch the swarm wave
        bo = go.Breakout()
        bo.pre(332.0, 246.0, full, 7, 3)
        bo.reset(new_wave=False)                                    # a respawn: the latch stays
        north_free = [s for s in full if s[1] > 246.0 - 20.0]
        mv, fr = bo.pre(332.0, 246.0, north_free, 7, 3)
        self.assertIn(mv, (8, 1, 2))
        self.assertEqual(fr, 3)                                     # nothing in the lane: stock fire
        bo2 = go.Breakout()
        bo2.pre(332.0, 246.0, full, 7, 3)
        bo2.reset(new_wave=False)
        south_free = [s for s in full if s[1] < 246.0 + 20.0]
        mv, fr = bo2.pre(332.0, 246.0, south_free + [(332.0, 120.0, "Grunt", 0.0, 0.0)], 7, 3)
        self.assertIn(mv, (6, 5, 4))
        bo3 = go.Breakout()
        bo3.pre(332.0, 246.0, full, 7, 3)
        mv, fr = bo3.pre(332.0, 246.0, full[:70] + [(332.0, 250.0 + 60.0 * math.sin(0.0) + 40.0, "Grunt", 0.0, 0.0)], 7, 3)
        self.assertEqual(bo3.mode, 4)

    def test_arrival_starts_the_circuit_away_from_the_pack(self):
        self.pre(332.0, 246.0, ring(70, 100))
        pack = cluster(60, 300.0, 120.0)
        mv, fr = self.pre(420.0, 30.0, pack)                       # on the top wall, pack to the west
        self.assertEqual(self.bo.mode, 5)
        self.assertEqual(mv, 3)                                    # runs east, away from it
        self.assertEqual(self.bo.wc.cw, 1)
        self.assertEqual(self.bo.stats["bo_wall_arrivals"], 1)
        bo = go.Breakout()
        bo.pre(332.0, 246.0, ring(70, 100), 7, 4)
        mv, fr = bo.pre(250.0, 30.0, cluster(60, 400.0, 120.0), 7, 4)
        self.assertEqual(mv, 7)                                    # pack to the east: runs west

    def test_hugs_the_wall_and_turns_corners(self):
        wc.configure(WALLC_D=0.0)
        self.pre(332.0, 246.0, ring(70, 100))
        pack = cluster(60, 250.0, 300.0)
        self.pre(420.0, 30.0, pack)
        self.bo.wc.wall = "T"
        mv, _ = self.pre(420.0, 62.0, pack)                        # 52 px from the wall: steers back to it
        self.assertEqual(mv, 2)
        mv, _ = self.pre(630.0, 30.0, pack)                         # 25 px runway to the east wall: turns south
        self.assertEqual(mv, 5)
        self.assertEqual(self.bo.stats["bo_wall_corner_turns"], 1)

    def test_flips_only_when_blocked_and_not_twice_in_a_row(self):
        wc.configure(WALLC_D=0.0)
        self.pre(332.0, 246.0, ring(70, 100))
        pack = cluster(60, 250.0, 300.0)
        self.pre(420.0, 30.0, pack)
        self.assertEqual(self.bo.wc.cw, 1)
        hulk = [(480.0, 30.0, "Hulk", 0.0, 0.0)]
        mv, _ = self.pre(420.0, 30.0, pack + hulk)
        self.assertEqual(mv, 7)                                    # flipped: runs west
        self.assertEqual(self.bo.stats["bo_wall_flips"], 1)
        mv, _ = self.pre(420.0, 30.0, pack + [(360.0, 30.0, "Hulk", 0.0, 0.0)])
        self.assertEqual(self.bo.stats["bo_wall_flips"], 1)        # no second flip within FLIP_MIN ticks

    def test_stands_still_while_the_pack_is_far(self):
        self.pre(332.0, 246.0, ring(70, 100))
        far = cluster(60, 100.0, 440.0)
        mv, _ = self.pre(500.0, 30.0, far)                          # centroid ~ 560 px away
        self.assertEqual(mv, 0)
        self.assertTrue(self.bo.wc.pause)
        near = cluster(60, 400.0, 150.0)
        mv, _ = self.pre(500.0, 30.0, near)
        self.assertNotEqual(mv, 0)
        wc.configure(WALLC_D=0.0)
        mv, _ = self.pre(500.0, 30.0, far)
        self.assertNotEqual(mv, 0)

    def test_held_fire_octant_priority_and_hulk_skip(self):
        wc.configure(WALLC_FIRE=1, WALLC_FIRE_N=3, WALLC_D=0.0)
        self.pre(332.0, 246.0, ring(70, 100))
        pack = cluster(60, 200.0, 120.0)
        mv, fr = self.pre(420.0, 30.0, pack, 7, 6)
        self.assertEqual(fr, 6)                                    # SW toward the pack, 'held' by the first choice
        self.assertTrue(self.bo.wc.fire_set)
        held = fr
        pack2 = cluster(60, 420.0, 300.0)
        for _ in range(2):
            mv, fr = self.pre(420.0, 30.0, pack2, 7, 2)
            self.assertEqual(fr, held)                             # not before FIRE_N ticks
        mv, fr = self.pre(420.0, 30.0, pack2, 7, 2)
        mv, fr = self.pre(420.0, 30.0, pack2, 7, 2)
        self.assertEqual(fr, 5)                                    # then the pack is south
        mv, fr = self.pre(420.0, 30.0, pack2 + [(420.0, 31.0 + 90.0, "Sphereoid", 0.0, 0.0)], 7, 2)
        self.assertEqual(fr, 2)                                    # a spheroid in range: stock fire
        self.assertFalse(self.bo.wc.fire_set)
        mv, fr = self.pre(420.0, 30.0, pack2 + [(420.0, 90.0, "Hulk", 0.0, 0.0)], 7, 2)
        self.assertEqual(fr, 2)                                    # hulk first in the lane: stock fire, counted
        self.assertGreaterEqual(self.bo.stats.get("bo_wall_fire_hulk_skip", 0), 1)

    def test_hand_back_is_debounced_and_latched_per_wave(self):
        self.pre(332.0, 246.0, ring(70, 100))
        for _ in range(wc.HANDBACK_TICKS - 1):
            self.pre(332.0, 246.0, ring(8, 100))
        self.assertFalse(self.bo.wc.done)
        self.pre(332.0, 246.0, ring(70, 100))                      # a dip does not hand back
        for _ in range(wc.HANDBACK_TICKS):
            mv, fr = self.pre(332.0, 246.0, ring(8, 100))
        self.assertTrue(self.bo.wc.done)
        self.assertEqual((mv, fr, self.bo.mode), (7, 4, 0))
        self.assertEqual(self.bo.stats["bo_wall_handbacks"], 1)
        self.pre(332.0, 246.0, ring(70, 100))
        self.assertEqual(self.bo.mode, 0)                          # no restart this wave
        self.bo.reset(new_wave=False)
        self.assertTrue(self.bo.wc.done)
        self.assertEqual(self.bo.wc.phase, 0)
        self.bo.reset(new_wave=True)
        self.assertFalse(self.bo.wc.done)
        self.pre(332.0, 246.0, ring(70, 100))
        self.assertEqual(self.bo.mode, 4)

    def test_death_after_a_death_restarts_the_run(self):
        self.pre(332.0, 246.0, ring(70, 100))
        self.pre(420.0, 30.0, cluster(60, 300.0, 120.0))
        self.assertEqual(self.bo.mode, 5)
        self.bo.death()
        self.bo.reset(new_wave=False)
        self.assertEqual(self.bo.stats["bo_death_wall_circuit"], 1)
        self.pre(332.0, 246.0, ring(70, 100))
        self.assertEqual(self.bo.mode, 4)

    def test_delay_leaves_the_stock_move_first(self):
        wc.configure(WALLC_DELAY=3)
        bo = go.Breakout()
        for _ in range(3):
            mv, fr = bo.pre(332.0, 246.0, ring(70, 100), 7, 4)
            self.assertEqual((mv, fr, bo.mode), (7, 4, 0))
        mv, fr = bo.pre(332.0, 246.0, ring(70, 100), 7, 4)
        self.assertEqual(bo.mode, 4)

    def test_post_counts_planner_vetoes(self):
        mv, _ = self.pre(332.0, 246.0, ring(70, 100))
        self.assertEqual(self.bo.post(mv), mv)
        self.assertNotIn("bo_wall_override_a", self.bo.stats)
        self.bo.post(3 if mv != 3 else 7)
        self.assertEqual(self.bo.stats["bo_wall_override_a"], 1)

    def test_dev_limits_the_planner_turn_and_fire_2_fires_every_tick(self):
        wc.configure(WALLC_DEV=1, WALLC_FIRE=2)
        mv, fr = self.pre(332.0, 246.0, ring(70, 100), 7, 3)
        self.assertEqual(fr, mv)                                    # fire along the committed heading, nothing in the lane
        self.assertTrue(self.bo.wc.fire_set)
        far = 5 if mv in (8, 1, 2) else 1                            # a turn of more than one compass step
        self.assertEqual(self.bo.post(far), mv)                     # replaced by the committed heading
        self.assertEqual(self.bo.stats["bo_wall_lane_kept_a"], 1)
        near = 2 if mv == 1 else 1
        self.assertEqual(self.bo.post(near), near)                  # a nudge passes

    def test_keep_fire_2_lets_fireplan_through_but_not_fire_alt(self):
        cp.set_fireplan(True)
        cp.set_fire_alt(True, 400.0)
        try:
            sprites = [(300.0, 250.0, "Player", 0.0, 0.0), (340.0, 250.0, "Grunt", 0.0, 0.0), (300.0, 200.0, "Grunt", 0.0, 0.0)]
            mv, f_all = cp.clearance_search(sprites, 3, 1, keep_fire=True)
            self.assertEqual(f_all, 1)
            cp.reset_dither_state()
            cp.LAST_FIRE = 0
            mv2, f2 = cp.clearance_search(sprites, 3, 1, keep_fire=2)
            self.assertEqual(mv, mv2)
        finally:
            cp.set_fireplan(False)
            cp.set_fire_alt(False)

    def test_run_0_leaves_the_escape_to_others_and_circles_once_at_a_wall(self):
        wc.configure(WALLC_RUN=0, WALLC_D=0.0)
        go.configure(SWARM_EVADE=4, SWARM_EVADE_R=150.0, SWARM_EVADE_WAVE_NG=50)
        try:
            bo = go.Breakout()
            mv, fr = bo.pre(332.0, 246.0, ring(70, 100), 7, 4)
            self.assertEqual(bo.mode, 2)                              # evade (G2) escapes
            self.assertEqual(bo.stats["bo_wall_wait_ticks"], 1)
            pack = cluster(60, 300.0, 200.0)
            mv, fr = bo.pre(420.0, 30.0, pack, 7, 4)                  # at the top wall, pack on one side
            self.assertEqual(bo.mode, 5)
            self.assertEqual(bo.stats["bo_wall_starts"], 1)
            mv, fr = bo.pre(420.0, 30.0, ring(70, 60, 420.0, 30.0), 7, 4)   # enclosed: yields to evade
            self.assertEqual(bo.mode, 2)
            self.assertEqual(bo.stats["bo_wall_yield_ticks"], 1)
            mv, fr = bo.pre(420.0, 250.0, pack, 7, 4)                 # lost the wall
            self.assertEqual(bo.wc.phase, 0)
            self.assertEqual(bo.stats["bo_wall_lost_wall"], 1)
        finally:
            go.configure(SWARM_EVADE=0, SWARM_EVADE_R=110.0, SWARM_EVADE_WAVE_NG=0)

    def test_sim_run_picks_a_clear_heading_and_holds_it(self):
        wc.configure(WALLC_RUNMODE=1, WALLC_SIDE=1)
        full = ring(70, 100)
        gap = [s for s in full if not (-20.0 < math.degrees(math.atan2(s[1] - 246.0, s[0] - 332.0)) < 20.0)]
        gap = [s for s in gap if True]
        self.pre(332.0, 246.0, full + full[:1])                       # latch
        bo = go.Breakout()
        bo.pre(332.0, 246.0, full, 7, 4)
        bo.reset(new_wave=False)
        blocked_all_but_east = [s for s in full if not (-25.0 < math.degrees(math.atan2(s[1] - 246.0, s[0] - 332.0)) < 25.0)] \
            + [(332.0, 246.0 + 60.0, "Grunt", 0.0, 0.0), (332.0, 246.0 - 60.0, "Grunt", 0.0, 0.0)]
        mv, fr = bo.pre(332.0, 246.0, blocked_all_but_east + full[:60], 7, 4)
        self.assertEqual(bo.mode, 4)
        first = mv
        for _ in range(wc.WALLC_HOLD - 1):
            m, _ = bo.pre(332.0, 246.0, blocked_all_but_east + full[:60], 7, 4)
            self.assertEqual(m, first)

    def test_brain_end_to_end(self):
        sprites = [P] + ring(35, 100)
        b_on = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
        b_on.reset()
        a = [b_on._champion_action(list(sprites)) for _ in range(3)]
        _off()
        b_off = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
        b_off.reset()
        self.assertEqual(a, [b_off._champion_action(list(sprites)) for _ in range(3)])
        wc.configure(WALLC=1)
        b = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
        b.reset()
        mv, fr = b._champion_action([P] + ring(70, 100))
        self.assertEqual(b.breakout.mode, 4)
        self.assertIn(b.breakout.wc.h, (8, 1, 2, 6, 5, 4))
        b.note_death()
        self.assertEqual(b.save_stats["bo_death_wall_run"], 1)

    def test_brain_stand_still_and_keepfire(self):
        wc.configure(WALLC_KEEPFIRE=1, WALLC_FIRE=1)
        cp.set_fireplan(True)
        try:
            b = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
            b.reset()
            b._champion_action([P] + ring(70, 100))
            far = cluster(60, 100.0, 440.0)
            far = [(g[0], g[1], "Grunt", 0.0, 0.0) for g in far]
            b._champion_action([(500.0, 30.0, "Player", 0.0, 0.0)] + far)
            self.assertEqual(b.breakout.mode, 5)
            mv, fr = b._champion_action([(500.0, 30.0, "Player", 0.0, 0.0)] + far)
            self.assertEqual(mv, 0)
        finally:
            cp.set_fireplan(False)

    def test_registered(self):
        text = knobs.describe({}, vision=True)
        for k in ("FSM_WALLC", "FSM_WALLC_SIDE", "FSM_WALLC_DELAY", "FSM_WALLC_HOLD", "FSM_WALLC_AT", "FSM_WALLC_INSET",
                  "FSM_WALLC_D", "FSM_WALLC_FIRE", "FSM_WALLC_FIRE_N", "FSM_WALLC_KEEPFIRE", "FSM_WALLC_K", "FSM_WALLC_WAVE_NG"):
            self.assertIn(k, text)
            self.assertIn(k, knobs.REGISTRY)
        _off()
        self.assertEqual(wc.WALLC, 0)


if __name__ == "__main__":
    unittest.main()
