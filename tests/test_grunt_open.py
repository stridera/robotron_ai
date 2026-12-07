"""Tests for the grunt-swarm opening knobs (2026-12): FSM_BREAKOUT, FSM_SWARM_EVADE (engine/grunt_open.py)
and VSEARCH_ANTI_DITHER (engine/clearance_planner.py). All three are OFF by default; the golden-hash test in
test_behaviour_knobs.py proves the decisions are bit-identical with them off.

Run from the package's parent directory:
    python -m unittest robotron_ai.tests.test_grunt_open -v

Scenes are in planner pixels (y down), the player at (300, 250). Directions: 1=N 2=NE 3=E 4=SE 5=S 6=SW 7=W 8=NW.
"""
import math
import unittest

from .. import brain as brain_mod
from .. import knobs
from ..engine import clearance_planner as cp
from ..engine import grunt_open as go
from ..engine import robotron_fsm as fsm
from . import test_behaviour_knobs as tb

P = (300.0, 250.0, "Player", 0.0, 0.0)


def ring(n, r, cx=300.0, cy=250.0, skip=None, name="Grunt"):
    """n entities on a circle of radius r around (cx, cy); skip = bearing in degrees (compass, 0 = E, +90 = S) of a
    gap, entities within 25 degrees of it are left out."""
    out = []
    for i in range(n):
        a = 360.0 * i / n
        if skip is not None and min(abs(a - skip), 360.0 - abs(a - skip)) < 25.0:
            continue
        out.append((cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a)), name, 0.0, 0.0))
    return out


def _off():
    go.configure(BREAKOUT=0, BREAKOUT_N=6, BREAKOUT_OCT=5, BREAKOUT_MAX=90, BREAKOUT_FIRE=1, BREAKOUT_AFTER=0,
                 BREAKOUT_REPICKS=3, BREAKOUT_WALL=0, ORBIT=0, ORBIT_R=150.0, ORBIT_K=10, ORBIT_WALL=60.0, ORBIT_GAP=100.0, ORBIT_GAP_KEEP=60.0, ORBIT_WAVE_NG=50, SWARM_EVADE=0, SWARM_EVADE_R=110.0, SWARM_EVADE_STICK=0.4, SWARM_EVADE_FIRE=0, SWARM_EVADE_MODE=0, SWARM_EVADE_H=6, SWARM_EVADE_WAVE_NG=0, SWARM_EVADE_RELEASE=0, BREAKOUT_DEV=1)
    cp.set_anti_dither(0, 12.0, 0)


class GeometryTest(unittest.TestCase):
    def test_runway(self):
        self.assertAlmostEqual(go.runway(300, 250, 7), 290.0)
        self.assertAlmostEqual(go.runway(300, 250, 1), 240.0)
        self.assertAlmostEqual(go.runway(300, 250, 5), 232.0)
        self.assertAlmostEqual(go.runway(12, 250, 7), 2.0)
        self.assertGreater(go.runway(300, 250, 2), 300.0 * 0.7)

    def test_open_lane_costs_less_than_a_blocked_one(self):
        g = [(300 + 100 * math.cos(math.radians(a)), 250 + 100 * math.sin(math.radians(a))) for a in range(0, 360, 15)
             if abs(a - 180) > 25]                       # ring with a gap to the West (heading 7)
        costs = go.corridor_costs(300, 250, g, [])
        self.assertEqual(go.best_heading(costs), 7)
        self.assertLess(costs[7], costs[3])

    def test_hulk_is_a_wall(self):
        g = [(300 + 100 * math.cos(math.radians(a)), 250 + 100 * math.sin(math.radians(a))) for a in range(0, 360, 15)
             if abs(a - 180) > 25]
        costs = go.corridor_costs(300, 250, g, [(220.0, 250.0)])   # a hulk in the western gap
        self.assertNotEqual(go.best_heading(costs), 7)
        self.assertGreater(costs[7], 3.0)

    def test_short_runway_costs(self):
        c_near = go.corridor_cost(30, 250, 7, [], [])
        c_far = go.corridor_cost(300, 250, 7, [], [])
        self.assertGreater(c_near, c_far)
        self.assertEqual(c_far, 0.0)

    def test_swarm_stats_and_rear_fraction(self):
        g = [(s[0], s[1]) for s in ring(12, 100.0)]
        self.assertEqual(go.swarm_stats(300, 250, g), (12, 8))
        self.assertEqual(go.swarm_stats(300, 250, g, 90.0), (0, 0))
        frac, n = go.rear_fraction(300, 250, 3, g, 200.0)
        self.assertEqual(n, 12)
        self.assertAlmostEqual(frac, 0.5, delta=0.1)
        self.assertEqual(go.rear_fraction(300, 250, 3, [(100.0, 250.0)])[0], 1.0)

    def test_lane_grunt(self):
        self.assertTrue(go.lane_grunt(300, 250, 3, [(400.0, 260.0)]))
        self.assertFalse(go.lane_grunt(300, 250, 3, [(400.0, 330.0)]))
        self.assertFalse(go.lane_grunt(300, 250, 3, [(200.0, 250.0)]))


class BreakoutTest(unittest.TestCase):
    def setUp(self):
        tb._all_off()
        _off()
        self.b = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)

    def tearDown(self):
        _off()
        tb._all_off()

    def test_off_never_touches_the_decision(self):
        sprites = [P] + ring(12, 100.0, skip=180.0)
        self.b.reset()
        a = self.b._champion_action(list(sprites))
        self.b.reset()
        go.configure(BREAKOUT=0, SWARM_EVADE=0)
        self.assertEqual(self.b._champion_action(list(sprites)), a)
        self.assertEqual(self.b.breakout.stats, {})

    def test_no_trigger_on_a_thin_crowd(self):
        go.configure(BREAKOUT=1)
        self.b.reset()
        self.b._champion_action([P] + ring(4, 100.0))
        self.assertFalse(self.b.breakout.active)

    def test_no_trigger_when_half_the_octants_are_empty(self):
        go.configure(BREAKOUT=1)
        self.b.reset()
        g = [e for e in ring(24, 100.0) if e[0] > 340.0]    # all on the East side: 3 octants
        self.b._champion_action([P] + g)
        self.assertFalse(self.b.breakout.active)

    def test_breakout_heads_for_the_gap_and_commits(self):
        go.configure(BREAKOUT=1)
        self.b.reset()
        sprites = [P] + ring(16, 90.0, skip=180.0)          # gap to the West
        mv, _fr = self.b._champion_action(list(sprites))
        self.assertTrue(self.b.breakout.active)
        self.assertEqual(self.b.breakout.h0, 7)
        self.assertIn(mv, (6, 7, 8))
        # a different scene next tick (the FSM would flee elsewhere): the corridor stays
        sprites2 = [P] + ring(16, 90.0, skip=180.0)
        mv2, _ = self.b._champion_action(sprites2)
        self.assertIn(mv2, (6, 7, 8))
        self.assertEqual(self.b.breakout.h0, 7)

    def test_never_reverses_inside_the_lane(self):
        go.configure(BREAKOUT=1)
        self.b.reset()
        sprites = [P] + ring(16, 90.0, skip=180.0)
        self.b._champion_action(list(sprites))
        h0 = self.b.breakout.h0
        for _ in range(5):
            mv, _ = self.b._champion_action(list(sprites))
            self.assertLessEqual(go._angdist(mv, h0), 1)

    def test_fires_along_the_corridor_when_a_grunt_is_in_it(self):
        go.configure(BREAKOUT=1, BREAKOUT_FIRE=1)
        self.b.reset()
        sprites = [P] + ring(16, 90.0, skip=180.0) + [(180.0, 250.0, "Grunt", 0.0, 0.0)]
        grunts, hulks = go.split(sprites[1:])
        mv, fr = self.b.breakout.pre(300.0, 250.0, sprites[1:], 1, 3)
        self.assertEqual(mv, self.b.breakout.h0)
        self.assertEqual(fr, self.b.breakout.h0)
        go.configure(BREAKOUT_FIRE=0)
        self.b.breakout.reset()
        mv, fr = self.b.breakout.pre(300.0, 250.0, sprites[1:], 1, 3)
        self.assertEqual(fr, 3)

    def test_ends_outside_the_ring_and_cools_down(self):
        go.configure(BREAKOUT=1)
        bo = self.b.breakout
        bo.reset()
        bo.pre(300.0, 250.0, ring(16, 90.0, skip=180.0), 1, 1)
        self.assertTrue(bo.active)
        h0 = bo.h0
        # the player is now far to the west of the pack: nearly all grunts are behind it
        behind = ring(10, 60.0, cx=330.0, cy=250.0)
        bo.pre(200.0, 250.0, behind, 1, 1)
        self.assertFalse(bo.active)
        self.assertEqual(bo.stats.get("bo_end_out"), 1)
        self.assertGreater(bo.cool, 0)
        self.assertEqual(h0, 7)
        # still in cooldown: a new swarm does not restart it at once
        bo.pre(300.0, 250.0, ring(16, 90.0, skip=180.0), 1, 1)
        self.assertFalse(bo.active)

    def test_after_keeps_the_commitment_outside_the_ring(self):
        go.configure(BREAKOUT=1, BREAKOUT_AFTER=1)
        bo = self.b.breakout
        bo.reset()
        bo.pre(300.0, 250.0, ring(16, 90.0, skip=180.0), 1, 1)
        behind = ring(10, 60.0, cx=330.0, cy=250.0)
        mv, fr = bo.pre(200.0, 250.0, behind, 1, 5)
        self.assertTrue(bo.active)
        self.assertTrue(bo.out)
        self.assertEqual(fr, 5)                              # outside the ring the FSM's own fire stands
        far = ring(2, 60.0, cx=600.0, cy=250.0)
        bo.pre(200.0, 250.0, far, 1, 5)
        self.assertFalse(bo.active)                          # fewer than 3 grunts within 250 px

    def test_times_out(self):
        go.configure(BREAKOUT=1, BREAKOUT_MAX=3)
        bo = self.b.breakout
        bo.reset()
        sprites = ring(16, 90.0, skip=180.0)
        for _ in range(6):
            bo.pre(300.0, 250.0, sprites, 1, 1)
        self.assertEqual(bo.stats.get("bo_end_timeout"), 1)

    def test_repick_when_the_runway_ends(self):
        go.configure(BREAKOUT=1)
        bo = self.b.breakout
        bo.reset()
        sprites = ring(16, 90.0, skip=180.0)
        bo.pre(300.0, 250.0, sprites, 1, 1)
        for _ in range(go.REPICK_MIN_TICKS + 1):
            bo.pre(30.0, 250.0, ring(16, 90.0, cx=30.0, skip=None), 1, 1)   # at the west wall, ring all round
        self.assertNotEqual(bo.h0, 7)
        self.assertGreaterEqual(bo.stats.get("bo_repicks", 0), 1)

    def test_post_filters_big_planner_turns(self):
        go.configure(BREAKOUT=1)
        bo = self.b.breakout
        bo.active, bo.h0 = True, 7
        self.assertEqual(bo.post(3), 7)
        self.assertEqual(bo.post(8), 8)
        self.assertEqual(bo.post(7), 7)
        bo.active = False
        self.assertEqual(bo.post(3), 3)

    def test_swarm_evade_moves_toward_the_gap_without_committing(self):
        go.configure(SWARM_EVADE=5)
        bo = self.b.breakout
        bo.reset()
        mv, fr = bo.pre(300.0, 250.0, ring(14, 80.0, skip=0.0), 7, 4)    # gap to the East
        self.assertIn(mv, (2, 3, 4))
        self.assertEqual(fr, 4)
        self.assertFalse(bo.active)
        mv, _ = bo.pre(300.0, 250.0, ring(3, 80.0), 7, 4)                # thin crowd: the FSM move stands
        self.assertEqual(mv, 7)

    def test_sim_costs_prefer_the_gap_and_the_open_side(self):
        scene = ring(14, 80.0, skip=0.0)                     # gap to the East
        costs = go.sim_costs(300.0, 250.0, scene)
        self.assertIn(go.best_heading(costs), (2, 3, 4))
        self.assertGreater(costs[7], costs[3])
        self.assertEqual(set(go.sim_costs(300.0, 250.0, [P])), set(range(1, 9)))      # no threats: all zero
        self.assertEqual(go.sim_costs(300.0, 250.0, [P])[3], 0.0)

    def test_swarm_evade_mode_1_steers_by_the_simulation(self):
        go.configure(SWARM_EVADE=5, SWARM_EVADE_MODE=1)
        bo = self.b.breakout
        bo.reset()
        mv, fr = bo.pre(300.0, 250.0, ring(14, 80.0, skip=0.0), 7, 4)
        self.assertIn(mv, (2, 3, 4))
        self.assertEqual(fr, 4)
        self.assertEqual(bo.mode, 2)

    def test_swarm_evade_fire_along_the_corridor(self):
        go.configure(SWARM_EVADE=5, SWARM_EVADE_FIRE=1)
        bo = self.b.breakout
        bo.reset()
        scene = ring(14, 80.0, skip=0.0) + [(420.0, 250.0, "Grunt", 0.0, 0.0)]     # gap East, one grunt in it
        mv, fr = bo.pre(300.0, 250.0, scene, 7, 4)
        self.assertEqual(fr, mv)
        go.configure(SWARM_EVADE_FIRE=0)
        bo.reset()
        _mv, fr = bo.pre(300.0, 250.0, scene, 7, 4)
        self.assertEqual(fr, 4)

    def test_swarm_evade_stick_keeps_the_last_heading_on_a_tie(self):
        go.configure(SWARM_EVADE=3, SWARM_EVADE_STICK=5.0)
        bo = self.b.breakout
        bo.reset()
        g = ring(8, 80.0)                                   # a full ring: every corridor about equal
        h1, _ = bo.pre(300.0, 250.0, g, 5, 1)
        h2, _ = bo.pre(300.0, 250.0, g, 1, 1)
        self.assertEqual(h1, h2)

    def test_breakout_dev_widens_the_planner_freedom(self):
        go.configure(BREAKOUT=1, BREAKOUT_DEV=2)
        bo = self.b.breakout
        bo.active, bo.h0 = True, 7
        self.assertEqual(bo.post(5), 5)                      # 90 degrees allowed
        self.assertEqual(bo.post(4), 7)                      # 135 degrees not

    def test_registered(self):
        text = knobs.describe({}, vision=True)
        for k in ("FSM_BREAKOUT", "FSM_BREAKOUT_N", "FSM_BREAKOUT_OCT", "FSM_BREAKOUT_MAX", "FSM_BREAKOUT_FIRE",
                  "FSM_BREAKOUT_AFTER", "FSM_BREAKOUT_REPICKS", "FSM_SWARM_EVADE", "FSM_SWARM_EVADE_R", "FSM_SWARM_EVADE_STICK", "FSM_SWARM_EVADE_MODE", "FSM_SWARM_EVADE_H", "FSM_SWARM_EVADE_WAVE_NG", "FSM_SWARM_EVADE_RELEASE", "FSM_SWARM_EVADE_FIRE", "FSM_BREAKOUT_DEV",
                  "VSEARCH_ANTI_DITHER", "VSEARCH_ANTI_DITHER_MARGIN", "VSEARCH_ANTI_DITHER_NG"):
            self.assertIn(k, text)
            self.assertIn(k, knobs.REGISTRY)
        self.assertEqual(go.BREAKOUT, 0)
        self.assertEqual(go.SWARM_EVADE, 0)
        self.assertEqual(cp.ANTI_DITHER, 0)


def crowd(n, r=100.0):
    """n grunts spread on circles around (300, 250), the nearest ring at r (so some are within 150 px)."""
    out = []
    for i in range(n):
        a = 360.0 * i / n
        rr = r + 6.0 * (i % 40)
        out.append((300.0 + rr * math.cos(math.radians(a)), 250.0 + rr * math.sin(math.radians(a)), "Grunt", 0.0, 0.0))
    return out


class WaveGateTest(unittest.TestCase):
    def setUp(self):
        tb._all_off()
        _off()
        go.configure(SWARM_EVADE=4, SWARM_EVADE_R=150.0, SWARM_EVADE_WAVE_NG=50)
        self.bo = go.Breakout()

    def tearDown(self):
        _off()
        tb._all_off()

    def acts(self, n):
        mv, _fr = self.bo.pre(300.0, 250.0, crowd(n), 7, 4)
        return self.bo.mode == 2

    def test_standard_wave_never_evades(self):
        for _ in range(5):
            self.assertFalse(self.acts(35))
        self.assertGreater(self.bo.stats.get("bo_evade_gated_ticks", 0), 0)
        self.assertEqual(self.bo.stats.get("bo_evade_ticks", 0), 0)

    def test_swarm_wave_evades_and_the_latch_holds_while_grunts_die(self):
        self.assertTrue(self.acts(70))
        for n in (60, 45, 30, 12):                        # killed down well below the gate: still a swarm wave
            self.assertTrue(self.acts(n), n)
        self.assertEqual(self.bo.wave_max, 70)

    def test_latch_survives_deaths_and_respawns(self):
        self.acts(70)
        self.bo.reset(new_wave=False)                     # a death within the wave
        self.assertEqual(self.bo.wave_max, 70)
        self.assertTrue(self.acts(40))                    # the respawn has fewer grunts: still gated open
        for _ in range(3):
            self.acts(0)                                  # empty ticks of a death animation change nothing
        self.bo.reset(new_wave=False)
        self.assertTrue(self.acts(40))
        self.assertEqual(self.bo.wave_max, 70)

    def test_new_wave_resets_the_latch(self):
        self.acts(70)
        self.bo.reset(new_wave=True)                      # the harness: wave change
        self.assertEqual(self.bo.wave_max, 0)
        self.assertFalse(self.acts(35))                   # the next wave starts with 35 grunts: a standard wave
        self.assertEqual(self.bo.wave_max, 35)
        self.bo.reset()                                   # a plain reset() counts as a new wave
        self.assertTrue(self.acts(72))                    # and the one after is a swarm again
        self.assertEqual(self.bo.wave_max, 72)

    def test_brain_reset_passes_the_flag(self):
        b = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
        b._champion_action([P] + crowd(70))
        self.assertEqual(b.breakout.wave_max, 70)
        b.reset(new_wave=False)
        self.assertEqual(b.breakout.wave_max, 70)
        b.reset()
        self.assertEqual(b.breakout.wave_max, 0)

    def test_gate_off_is_the_old_behaviour(self):
        go.configure(SWARM_EVADE_WAVE_NG=0)
        bo = go.Breakout()
        mv, _ = bo.pre(300.0, 250.0, crowd(35), 7, 4)
        self.assertEqual(bo.mode, 2)
        self.assertEqual(bo.wave_max, 0)                  # no tracking at all

    def test_release_returns_the_end_of_the_wave_to_the_fsm(self):
        go.configure(SWARM_EVADE_RELEASE=10)
        self.assertTrue(self.acts(70))
        self.assertTrue(self.acts(11))
        mv, fr = self.bo.pre(300.0, 250.0, crowd(10), 7, 4)
        self.assertEqual((mv, fr, self.bo.mode), (7, 4, 0))
        self.assertEqual(self.bo.stats.get("bo_evade_released_ticks"), 1)
        mv, fr = self.bo.pre(300.0, 250.0, crowd(6), 7, 4)
        self.assertEqual((mv, fr, self.bo.mode), (7, 4, 0))

    def test_brain_end_to_end_gate_leaves_a_standard_wave_untouched(self):
        sprites = [P] + crowd(35)
        b_on = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
        b_on.reset()
        a = [b_on._champion_action(list(sprites)) for _ in range(3)]
        go.configure(SWARM_EVADE=0, SWARM_EVADE_WAVE_NG=0)
        b_off = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
        b_off.reset()
        b = [b_off._champion_action(list(sprites)) for _ in range(3)]
        self.assertEqual(a, b)


class OrbitTest(unittest.TestCase):
    """FSM_ORBIT (orbit phase) and FSM_BREAKOUT_WALL / FSM_BREAKOUT_FIRE=2 (wall escape) of the Dec 7 round."""

    def setUp(self):
        tb._all_off()
        _off()
        go.configure(ORBIT=1)
        self.bo = go.Breakout()

    def tearDown(self):
        _off()
        tb._all_off()
        cp.set_fireplan(False)
        cp.set_fire_alt(False)

    def herd(self, n=60, cx=150.0, cy=250.0):
        return ring(n, 30.0, cx, cy)

    def test_max_gap_and_heading(self):
        self.assertLess(go.max_gap(300, 250, [(g[0], g[1]) for g in ring(40, 100)]), 20.0)
        self.assertGreater(go.max_gap(300, 250, [(g[0], g[1]) for g in self.herd()]), 300.0)
        self.assertEqual(go.max_gap(300, 250, []), 360.0)
        self.assertEqual([go.vec_heading(*v) for v in ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))],
                         [3, 4, 5, 6, 7, 8, 1, 2])

    def test_desired_is_tangent_with_a_radial_pull_to_the_standoff(self):
        g = [(g_[0], g_[1]) for g_ in self.herd()]
        dx, dy = go.orbit_desired(300.0, 250.0, g, +1)           # centroid 150 px West: on the standoff radius
        self.assertAlmostEqual(dx, 0.0, places=1)
        self.assertGreater(dy, 0.9)                              # East of the herd, direction +1: South (y down)
        dx, dy = go.orbit_desired(300.0, 250.0, g, -1)
        self.assertLess(dy, -0.9)
        dx, dy = go.orbit_desired(220.0, 250.0, g, +1)           # 70 px from the centroid: pushed outward (East)
        self.assertGreater(dx, 0.3)
        dx, dy = go.orbit_desired(450.0, 250.0, g, +1)           # 300 px: pulled in (West)
        self.assertLess(dx, -0.3)

    def test_walls_push_inward(self):
        g = [(g_[0], g_[1]) for g_ in self.herd(cx=300.0, cy=150.0)]
        dx0, dy0 = go.orbit_desired(450.0, 150.0, g, +1, wall_m=0.0)
        dx1, dy1 = go.orbit_desired(640.0, 150.0, g, +1)         # 15 px from the East wall
        self.assertLess(dx1, dx0 - 0.5)

    def test_does_not_start_inside_the_ring_and_starts_outside(self):
        mv, fr = self.bo.pre(300.0, 250.0, ring(70, 100), 7, 4)
        self.assertEqual((mv, fr, self.bo.mode), (7, 4, 0))
        self.assertEqual(self.bo.stats.get("bo_orbit_pre_ticks"), 1)
        mv, fr = self.bo.pre(300.0, 250.0, self.herd(70), 7, 4)
        self.assertEqual(self.bo.mode, 3)
        self.assertEqual(mv, 5)                                   # tangent South
        self.assertEqual(fr, 4)                                   # fire is the FSM's
        self.assertEqual(self.bo.stats["bo_orbit_starts"], 1)
        self.assertEqual(self.bo.stats["bo_orbit_ticks"], 1)

    def test_standard_wave_never_orbits(self):
        for _ in range(5):
            self.bo.pre(300.0, 250.0, self.herd(35), 7, 4)
            self.assertEqual(self.bo.mode, 0)
        self.assertNotIn("bo_orbit_starts", self.bo.stats)

    def test_holds_the_direction_and_flips_only_when_blocked(self):
        h = self.herd(60, cx=200.0, cy=300.0)
        for _ in range(5):
            self.bo.pre(350.0, 300.0, h, 7, 4)
        self.assertEqual(self.bo.orb_dir, 1)
        self.assertNotIn("bo_orbit_flips", self.bo.stats)
        bo = go.Breakout()
        hw = self.herd(60, cx=200.0, cy=455.0)                    # player 27 px from the South wall, tangent runs into it
        mv, _ = bo.pre(350.0, 455.0, hw, 7, 4)
        self.assertEqual(bo.stats["bo_orbit_flips"], 1)
        self.assertEqual(bo.orb_dir, -1)
        self.assertEqual(mv, 1)                                   # North, away from the wall
        bo.pre(350.0, 455.0, hw, 7, 4)
        self.assertEqual(bo.stats["bo_orbit_flips"], 1)           # no second flip within ORBIT_FLIP_MIN ticks

    def test_hulk_in_the_lane_blocks(self):
        self.assertTrue(go.orbit_blocked(300.0, 250.0, 5, [(300.0, 310.0)]))
        self.assertFalse(go.orbit_blocked(300.0, 250.0, 5, [(300.0, 410.0)]))
        self.assertFalse(go.orbit_blocked(300.0, 250.0, 5, [(380.0, 300.0)]))
        self.assertTrue(go.orbit_blocked(300.0, 470.0, 5, []))

    def test_yields_to_the_escape_when_enclosed_again(self):
        self.bo.pre(300.0, 250.0, self.herd(70), 7, 4)
        self.assertEqual(self.bo.mode, 3)
        mv, fr = self.bo.pre(300.0, 250.0, ring(70, 100), 7, 4)
        self.assertEqual((mv, self.bo.mode), (7, 0))
        self.assertEqual(self.bo.stats["bo_orbit_enclosed_ticks"], 1)
        self.assertTrue(self.bo.orb)
        self.bo.pre(300.0, 250.0, self.herd(70), 7, 4)
        self.assertEqual(self.bo.mode, 3)
        self.assertEqual(self.bo.stats["bo_orbit_starts"], 1)

    def test_hands_back_at_k_grunts_for_the_rest_of_the_wave(self):
        self.bo.pre(300.0, 250.0, self.herd(70), 7, 4)
        for _ in range(go.ORBIT_HANDBACK_TICKS):
            self.bo.pre(300.0, 250.0, self.herd(10), 7, 4)
            self.assertEqual(self.bo.mode, 0)
        self.assertEqual(self.bo.stats["bo_orbit_handbacks"], 1)
        self.assertTrue(self.bo.orb_done)
        self.bo.pre(300.0, 250.0, self.herd(30), 7, 4)
        self.assertEqual(self.bo.mode, 0)                         # no restart this wave
        self.bo.reset(new_wave=False)                             # a death in the wave: still handed back
        self.assertTrue(self.bo.orb_done)
        self.bo.reset(new_wave=True)
        self.bo.pre(300.0, 250.0, self.herd(70), 7, 4)
        self.assertEqual(self.bo.mode, 3)

    def test_a_short_dip_in_the_count_does_not_hand_back(self):
        self.bo.pre(300.0, 250.0, self.herd(70), 7, 4)
        for _ in range(3):
            self.bo.pre(300.0, 250.0, [], 7, 4)                   # death animation: empty list
        self.assertFalse(self.bo.orb_done)
        self.bo.pre(300.0, 250.0, self.herd(60), 7, 4)
        self.assertEqual(self.bo.mode, 3)

    def test_post_counts_planner_overrides_and_keeps_the_move(self):
        mv, _ = self.bo.pre(300.0, 250.0, self.herd(70), 7, 4)
        self.assertEqual(self.bo.post(mv), mv)
        self.assertNotIn("bo_orbit_planner_override", self.bo.stats)
        self.assertEqual(self.bo.post(1), 1)
        self.assertEqual(self.bo.stats["bo_orbit_planner_override"], 1)

    def test_death_classes(self):
        self.bo.pre(300.0, 250.0, ring(70, 100), 7, 4)
        self.bo.death()
        self.bo.pre(300.0, 250.0, self.herd(70), 7, 4)
        self.bo.death()
        self.bo.reset(new_wave=False)
        self.assertEqual(self.bo.stats["bo_death_before_orbit"], 1)
        self.assertEqual(self.bo.stats["bo_death_orbit"], 1)
        self.bo.orb_done = True
        self.bo.death()
        self.assertEqual(self.bo.stats["bo_death_after_handback"], 1)

    def test_brain_wiring_and_off_identity_on_a_standard_wave(self):
        sprites = [P] + crowd(35)
        b_on = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
        b_on.reset()
        a = [b_on._champion_action(list(sprites)) for _ in range(3)]
        go.configure(ORBIT=0)
        b_off = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
        b_off.reset()
        b = [b_off._champion_action(list(sprites)) for _ in range(3)]
        self.assertEqual(a, b)

    def test_brain_orbits_a_swarm_wave_and_note_death_counts(self):
        sprites = [P] + [(g[0], g[1], "Grunt", 0.0, 0.0) for g in self.herd(70)]
        b = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
        b.reset()
        b._champion_action(list(sprites))
        self.assertEqual(b.breakout.mode, 3)
        self.assertEqual(b.save_stats["bo_orbit_starts"], 1)
        b.note_death()
        self.assertEqual(b.save_stats["bo_death_orbit"], 1)

    # ── wall escape (arm C) ──
    def test_wall_cost_has_no_runway_penalty(self):
        c_pen = go.corridor_cost(30, 250, 7, [], [])
        c_wall = go.corridor_cost(30, 250, 7, [], [], wall=True)
        self.assertGreater(c_pen, 2.0)
        self.assertLess(c_wall, 0.2)
        self.assertLess(go.corridor_cost(300, 250, 5, [], [], wall=True), go.corridor_cost(300, 250, 3, [], [], wall=True))

    def test_wall_escape_gated_unconditional_fire_and_ends_at_the_wall(self):
        go.configure(BREAKOUT=1, BREAKOUT_WALL=1, BREAKOUT_FIRE=2, ORBIT=0)
        bo = go.Breakout()
        gap_ring = ring(70, 100, skip=0.0)                       # gap to the East
        mv, fr = bo.pre(300.0, 250.0, ring(35, 100, skip=0.0), 7, 2)
        self.assertEqual(bo.mode, 0)                              # a standard wave: gate closed
        mv, fr = bo.pre(300.0, 250.0, gap_ring, 7, 2)
        self.assertEqual(bo.mode, 1)
        self.assertEqual(mv, 3)
        self.assertEqual(fr, 3)                                   # fires along the heading although no grunt is in the lane
        go.configure(BREAKOUT_FIRE=1)
        bo1 = go.Breakout()
        bo1.pre(300.0, 250.0, gap_ring, 7, 2)
        mv, fr = bo1.pre(300.0, 250.0, gap_ring, 7, 2)
        self.assertEqual(fr, 2)                                   # FIRE=1 leaves the FSM's aim
        go.configure(BREAKOUT_FIRE=2)
        mv, fr = bo.pre(630.0, 250.0, gap_ring, 7, 2)             # 25 px from the East wall: the escape has arrived
        self.assertFalse(bo.active)
        self.assertEqual(bo.stats.get("bo_end_wall"), 1)

    def test_keep_fire_survives_the_planner(self):
        cp.set_fireplan(True)
        cp.set_fire_alt(True, 400.0)
        sprites = [P, (340.0, 250.0, "Grunt", 0.0, 0.0), (300.0, 200.0, "Grunt", 0.0, 0.0), (350.0, 300.0, "Grunt", 0.0, 0.0)]
        cp.FIRE_CHANGES.update(fireplan=0, alt=0)
        mv, fr = cp.clearance_search(sprites, 3, 1, keep_fire=True)
        self.assertEqual(fr, 1)
        mv2, fr2 = cp.clearance_search(sprites, 3, 1)
        self.assertEqual(mv, mv2)                                 # the move is the planner's either way

    def test_registered(self):
        text = knobs.describe({}, vision=True)
        for k in ("FSM_ORBIT", "FSM_ORBIT_R", "FSM_ORBIT_K", "FSM_ORBIT_WALL", "FSM_ORBIT_GAP", "FSM_ORBIT_GAP_KEEP",
                  "FSM_ORBIT_WAVE_NG", "FSM_BREAKOUT_WALL"):
            self.assertIn(k, text)
            self.assertIn(k, knobs.REGISTRY)
        _off()
        self.assertEqual((go.ORBIT, go.BREAKOUT_WALL), (0, 0))
        for k in ("FSM_ORBIT", "FSM_ORBIT_K", "FSM_BREAKOUT_WALL"):
            self.assertEqual(knobs.REGISTRY[k][0] in ("0", "10"), True)


class AntiDitherTest(unittest.TestCase):
    def setUp(self):
        tb._all_off()
        _off()
        self.b = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
        self.b.reset()

    def tearDown(self):
        _off()
        tb._all_off()

    def clr(self, **over):
        c = [100.0] * 8
        for k, v in over.items():
            c[int(k[1:]) - 1] = v
        return c

    def test_off_by_default_and_state_is_untouched(self):
        self.assertEqual(cp.ANTI_DITHER, 0)
        self.b._champion_action([P, (400.0, 250.0, "Grunt", 0.0, 0.0)])
        self.assertEqual(cp.LAST_MV, 0)

    def test_blocks_a_reversal_when_the_old_heading_is_safe(self):
        cp.set_anti_dither(3)
        cp.LAST_MV = 3
        out = cp._anti_dither(300.0, 250.0, 7, self.clr(), [], [], [])
        self.assertEqual(out, 3)

    def test_allows_a_reversal_when_the_old_heading_is_dangerous(self):
        cp.set_anti_dither(3)
        cp.LAST_MV = 3
        self.assertEqual(cp._anti_dither(300.0, 250.0, 7, self.clr(h3=5.0), [], [], []), 7)

    def test_allows_a_reversal_that_beats_the_old_heading_by_the_margin(self):
        cp.set_anti_dither(3, margin=12.0)
        cp.LAST_MV = 3
        self.assertEqual(cp._anti_dither(300.0, 250.0, 7, self.clr(h3=30.0, h7=60.0), [], [], []), 7)
        self.assertEqual(cp._anti_dither(300.0, 250.0, 7, self.clr(h3=30.0, h7=35.0), [], [], []), 3)

    def test_small_turns_pass_at_k3_and_quarter_turns_are_blocked_at_k2(self):
        cp.set_anti_dither(3)
        cp.LAST_MV = 3
        self.assertEqual(cp._anti_dither(300.0, 250.0, 5, self.clr(), [], [], []), 5)   # 90 degrees
        cp.set_anti_dither(2)
        cp.LAST_MV = 3
        self.assertEqual(cp._anti_dither(300.0, 250.0, 5, self.clr(), [], [], []), 3)
        self.assertEqual(cp._anti_dither(300.0, 250.0, 4, self.clr(), [], [], []), 4)   # 45 degrees

    def test_no_hold_into_the_border(self):
        cp.set_anti_dither(3)
        cp.LAST_MV = 3
        self.assertEqual(cp._anti_dither(640.0, 250.0, 7, self.clr(), [], [], []), 7)

    def test_swarm_gate(self):
        cp.set_anti_dither(3, ng=4)
        cp.LAST_MV = 3
        few = ([(350.0, 250.0)] * 2, [(0.0, 0.0)] * 2, ["Grunt"] * 2)
        xs, ys, nm = [350.0] * 5, [250.0] * 5, ["Grunt"] * 5
        self.assertEqual(cp._anti_dither(300.0, 250.0, 7, self.clr(), few[0] and [350.0] * 2, [250.0] * 2, ["Grunt"] * 2), 7)
        self.assertEqual(cp._anti_dither(300.0, 250.0, 7, self.clr(), xs, ys, nm), 3)

    def test_last_heading_is_recorded_and_reset(self):
        cp.set_anti_dither(3)
        mv, _ = cp.clearance_search([P, (400.0, 250.0, "Grunt", 0.0, 0.0)], 1, 1)
        self.assertEqual(cp.LAST_MV, mv)
        self.b.reset()
        self.assertEqual(cp.LAST_MV, 0)

    def test_dithering_fsm_is_held_on_a_heading_end_to_end(self):
        """The FSM alternates E / W every tick; with nothing dangerous the filter keeps the first heading."""
        cp.set_anti_dither(3, margin=500.0)
        sprites = [P, (480.0, 250.0, "Grunt", 0.0, 0.0)]
        seq = []
        for fsm_mv in (3, 7, 3, 7, 3, 7):
            mv, _ = cp.clearance_search(sprites, fsm_mv, 3)
            seq.append(mv)
        self.assertEqual(seq, [3] * 6)
        cp.set_anti_dither(0)
        cp.reset_dither_state()
        seq = [cp.clearance_search(sprites, m, 3)[0] for m in (3, 7, 3, 7)]
        self.assertEqual(seq, [3, 7, 3, 7])


if __name__ == "__main__":
    unittest.main()
