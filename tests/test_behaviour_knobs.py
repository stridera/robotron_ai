"""Tests for the five 2026-11 behaviour knobs (OFF by default, except FSM_FIRE_SKIP_RECEDING
and FSM_FIRE_FALLBACK_REACH which are vision-path defaults, see VisionDefaultsTest):
FSM_HULK_CLOSING, FSM_FIRE_FALLBACK_REACH, FSM_FIRE_SKIP_RECEDING,
VSEARCH_CLEAR_EXTENTS, FSM_SAVE_GRUNT.

Run from the package's parent directory:
    python -m unittest robotron_ai.tests.test_behaviour_knobs -v

Scenes are in planner pixels (y down); the player is at (300, 250). Sprites are
(x, y, name, vx, vy) fed straight to ChampionBrain._champion_action so the
velocities are exact. Directions: 1=N 2=NE 3=E 4=SE 5=S 6=SW 7=W 8=NW.
"""
import hashlib
import random
import unittest

import numpy as np

from .. import brain as brain_mod
from .. import knobs
from ..engine import clearance_planner as cp
from ..engine import robotron_fsm as fsm

P = (300.0, 250.0, "Player", 0.0, 0.0)

# sha256 of the (move, fire) sequence _golden_run() produced on main @ 53e36f3,
# i.e. BEFORE the knobs existed. The knobs off must reproduce it exactly.
GOLDEN = {True: "a87d2453e1c92a3a72c8713b1737b7e5151613d0e6aab5b097811b650bdb7989",
          False: "c5f44c826e6bd20ef88590b27cf7d865066d5202a6fb33c8ee5bac75f0eebac1"}


def _all_off():
    fsm.HULK_CLOSING = fsm.SKIP_RECEDING = False
    fsm.CTX = None
    cp.set_fire_gates(False, False)
    cp.set_fire_exclude(())
    cp.set_clear_extents(0.0)
    brain_mod.FIRE_FALLBACK_REACH = 0.0
    brain_mod.SAVE_GRUNT = 0
    brain_mod.SAVE_EXTRA_KILLABLES = 3
    cp.set_fire_alt(False)
    cp.set_fireplan(False)
    cp.set_margins(18, 10)
    cp.set_tick_scale(1.0)
    cp.set_wall_knobs(h=0, leave=0, proj_w=0.0, least_bad=False)
    brain_mod.FIRE_FALLBACK_AIM = 0
    fsm.SPARK_PERP = False
    fsm.ENF_HUNT = 0.0
    fsm.SPHEROID_FIRE_R = 0.0


def _golden_frames(n=120, seed=11):
    rng = random.Random(seed)
    names = ["Grunt", "Grunt", "Hulk", "Electrode", "EnforcerBullet", "TankShell", "CruiseMissile",
             "Enforcer", "Brain", "Quark", "Mommy", "Daddy", "Prog", "Tank"]
    return [((rng.uniform(30, 630), rng.uniform(30, 460)),
             [(rng.uniform(0, 665), rng.uniform(0, 492), rng.choice(names))
              for _ in range(rng.randint(2, 22))]) for _ in range(n)]


def _golden_run(vision):
    """The vision path now defaults SKIP_RECEDING and FALLBACK_REACH on, so the
    golden pins both to 0 (as `--knob NAME=0` does) to reproduce the pre-knob run."""
    _all_off()
    saved = (brain_mod._USER_PINNED_SKIP_RECEDING, brain_mod._USER_PINNED_FALLBACK_REACH)
    brain_mod._USER_PINNED_SKIP_RECEDING = brain_mod._USER_PINNED_FALLBACK_REACH = True
    try:
        b = brain_mod.ChampionBrain(lag_ticks=0.7, use_coaster=vision, fire_alt=vision)
        out = [b.decide(p, e) for p, e in _golden_frames()]
    finally:
        brain_mod._USER_PINNED_SKIP_RECEDING, brain_mod._USER_PINNED_FALLBACK_REACH = saved
    return hashlib.sha256(repr(out).encode()).hexdigest()


class Base(unittest.TestCase):
    def setUp(self):
        _all_off()
        self.b = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)

    def tearDown(self):
        _all_off()

    def act(self, sprites, **knob):
        """One decision on a fresh brain state with the given knobs set."""
        fsm.HULK_CLOSING = knob.get("hulk", False)
        fsm.SKIP_RECEDING = knob.get("skip", False)
        cp.set_fire_gates(knob.get("hulk", False), knob.get("skip", False))
        brain_mod.FIRE_FALLBACK_REACH = knob.get("reach", 0.0)
        self.b.reset()
        return self.b._champion_action([P] + list(sprites))


class OffIsIdenticalTest(unittest.TestCase):
    def tearDown(self):
        _all_off()

    def test_vision_pipeline_matches_the_pre_knob_golden(self):
        self.assertEqual(_golden_run(True), GOLDEN[True])

    def test_memory_pipeline_matches_the_pre_knob_golden(self):
        self.assertEqual(_golden_run(False), GOLDEN[False])

    def test_defaults_are_off(self):
        self.assertFalse(fsm.HULK_CLOSING)
        self.assertFalse(fsm.SKIP_RECEDING)
        self.assertIsNone(fsm.CTX)
        self.assertFalse(cp.HULK_CLOSING or cp.SKIP_RECEDING)
        self.assertEqual(cp.CLEAR_EXTENTS, 0.0)
        self.assertEqual(brain_mod.FIRE_FALLBACK_REACH, 0.0)
        self.assertEqual(brain_mod.SAVE_GRUNT, 0)
        self.assertEqual((cp.WALL_H, cp.WALL_LEAVE, cp.WALL_PROJ_W, cp.WALL_LEAST_BAD), (0, 0, 0.0, False))
        self.assertEqual((brain_mod.FIRE_FALLBACK_AIM, fsm.SPARK_PERP, fsm.ENF_HUNT, fsm.SPHEROID_FIRE_R),
                         (0, False, 0.0, 0.0))

    def test_registered_and_listed(self):
        text = knobs.describe({}, vision=True)
        for k in ("FSM_HULK_CLOSING", "FSM_FIRE_FALLBACK_REACH", "FSM_FIRE_SKIP_RECEDING",
                  "VSEARCH_CLEAR_EXTENTS", "FSM_SAVE_GRUNT",
                  "VSEARCH_WALL_H", "FSM_WALL_LEAVE", "VSEARCH_WALL_PROJ_W", "VSEARCH_WALL_LEAST_BAD",
                  "FSM_FIRE_FALLBACK_AIM", "FSM_SPARK_PERP", "FSM_ENF_HUNT", "FSM_SPHEROID_FIRE_R"):
            self.assertIn(k, knobs.REGISTRY)
            self.assertEqual(knobs.REGISTRY[k][0], "0")
            self.assertIn(k, text)
        self.assertEqual(knobs.REGISTRY["FSM_SAVE_MAX_S"][0], "12")
        self.assertEqual(brain_mod.SAVE_MAX_S, 12.0)
        self.assertEqual(knobs.REGISTRY["FSM_SAVE_EXTRA"][0], "3")
        self.assertEqual(brain_mod.SAVE_EXTRA_KILLABLES, 3)


def _brain(vision, skip_pinned=False, reach_pinned=False, skip_env=False, reach_px=0.0):
    """Construct a brain as brain.py would after import with the given pins.
    A pinned knob keeps the import-time value (skip_env / reach_px), as --knob does."""
    _all_off()
    fsm.SKIP_RECEDING, brain_mod.FIRE_FALLBACK_REACH = skip_env, reach_px
    cp.set_fire_gates(skip_receding=skip_env)
    saved = (brain_mod._USER_PINNED_SKIP_RECEDING, brain_mod._USER_PINNED_FALLBACK_REACH)
    brain_mod._USER_PINNED_SKIP_RECEDING, brain_mod._USER_PINNED_FALLBACK_REACH = skip_pinned, reach_pinned
    try:
        return brain_mod.ChampionBrain(lag_ticks=0.7, use_coaster=vision)
    finally:
        brain_mod._USER_PINNED_SKIP_RECEDING, brain_mod._USER_PINNED_FALLBACK_REACH = saved


class VisionDefaultsTest(unittest.TestCase):
    """FSM_FIRE_SKIP_RECEDING=1 and FSM_FIRE_FALLBACK_REACH=250 are vision defaults;
    each is pinned independently; the memory path keeps both at 0."""

    def tearDown(self):
        _all_off()

    def state(self):
        return (fsm.SKIP_RECEDING, cp.SKIP_RECEDING, brain_mod.FIRE_FALLBACK_REACH)

    def test_vision_default_on(self):
        _brain(True)
        self.assertEqual(self.state(), (True, True, 250.0))

    def test_memory_path_stays_off(self):
        _brain(False)
        self.assertEqual(self.state(), (False, False, 0.0))

    def test_explicit_zero_pin_turns_each_off(self):
        _brain(True, skip_pinned=True, reach_pinned=True)
        self.assertEqual(self.state(), (False, False, 0.0))

    def test_pinning_skip_leaves_reach_on(self):
        _brain(True, skip_pinned=True)
        self.assertEqual(self.state(), (False, False, 250.0))

    def test_pinning_reach_leaves_skip_on(self):
        _brain(True, reach_pinned=True)
        self.assertEqual(self.state(), (True, True, 0.0))

    def test_a_pinned_nonzero_value_is_kept(self):
        _brain(True, reach_pinned=True, reach_px=120.0)
        self.assertEqual(brain_mod.FIRE_FALLBACK_REACH, 120.0)

    def test_knobs_report_the_vision_effective_values(self):
        v = knobs.effective_values({}, vision=True, applied={})
        self.assertEqual((v["FSM_FIRE_SKIP_RECEDING"], v["FSM_FIRE_FALLBACK_REACH"]), ("1", "250"))
        m = knobs.effective_values({}, vision=False, applied={})
        self.assertEqual((m["FSM_FIRE_SKIP_RECEDING"], m["FSM_FIRE_FALLBACK_REACH"]), ("0", "0"))
        text = knobs.describe({}, vision=True)
        for k, val in (("FSM_FIRE_SKIP_RECEDING", "1"), ("FSM_FIRE_FALLBACK_REACH", "250")):
            line = next(l for l in text.splitlines() if l.startswith(k))
            self.assertIn(f" {val} ", line)

    def test_knobs_zero_pin_and_independence(self):
        v = knobs.effective_values({"FSM_FIRE_SKIP_RECEDING": "0"}, vision=True, applied={})
        self.assertEqual((v["FSM_FIRE_SKIP_RECEDING"], v["FSM_FIRE_FALLBACK_REACH"]), ("0", "250"))
        v = knobs.effective_values({"FSM_FIRE_FALLBACK_REACH": "0"}, vision=True, applied={})
        self.assertEqual((v["FSM_FIRE_SKIP_RECEDING"], v["FSM_FIRE_FALLBACK_REACH"]), ("1", "0"))

    def test_pinning_one_does_not_drop_other_vision_defaults(self):
        v = knobs.effective_values({"FSM_FIRE_SKIP_RECEDING": "0"}, vision=True, applied={})
        self.assertEqual((v["VSEARCH_FIREPLAN"], v["VSEARCH_CLEAR_MARGIN"]), ("1", "12"))


class HulkClosingTest(Base):
    GRUNT = (300.0, 190.0, "Grunt", 0.0, 0.0)          # 60 px north: the next target

    def test_off_shoots_the_adjacent_hulk_whichever_way_it_walks(self):
        for vx in (3.0, -3.0):
            self.assertEqual(self.act([(335.0, 250.0, "Hulk", vx, 0.0), self.GRUNT])[1], 3)

    def test_hulk_walking_away_is_skipped_for_the_next_target(self):
        away = (335.0, 250.0, "Hulk", 3.0, 0.0)
        self.assertEqual(self.act([away, self.GRUNT], hulk=True)[1], 1)

    def test_hulk_closing_is_still_shot(self):
        closing = (335.0, 250.0, "Hulk", -3.0, 0.0)
        self.assertEqual(self.act([closing, self.GRUNT], hulk=True)[1], 3)

    def test_hulk_within_25px_is_shot_regardless(self):
        self.assertEqual(self.act([(320.0, 250.0, "Hulk", 3.0, 0.0), self.GRUNT], hulk=True)[1], 3)

    def test_player_walking_away_from_a_still_hulk_counts_as_not_closing(self):
        # relative velocity = hulk minus player: still hulk, player moving west
        self.b.last_mv = 7
        self.b.player_lead_ticks = 0.0
        fsm.HULK_CLOSING = True
        ctx = self.b._fire_context([(335.0, 250.0, "Hulk", 0.0, 0.0, )], 300.0, 250.0)
        self.assertEqual(ctx["closing"], set())
        self.b.last_mv = 3                      # player walking at it: closing
        ctx = self.b._fire_context([(335.0, 250.0, "Hulk", 0.0, 0.0)], 300.0, 250.0)
        self.assertEqual(ctx["closing"], {(335.0, 250.0, "Hulk")})

    def test_nothing_else_to_shoot_means_fire_stay_then_the_move_fallback(self):
        away = (335.0, 250.0, "Hulk", 3.0, 0.0)
        fsm.HULK_CLOSING = True
        fsm.CTX = {"closing": set(), "skip": set()}
        mv, fr = fsm.chooseOutputs([(300.0, 250.0, "Player"), (335.0, 250.0, "Hulk")])
        self.assertEqual(fr, fsm.STAY)

    def test_fireplan_aim_is_gated_too(self):
        cp.set_fireplan(True)
        hulk_away = (330.0, 250.0, "Hulk", 4.0, 0.0)
        sp = [P, hulk_away]
        _, fr_off = cp.clearance_search(sp, 3, 7)
        self.assertEqual(fr_off, 3)                       # FIREPLAN aims at the binding hulk
        cp.set_fire_gates(hulk_closing=True)
        self.assertEqual(cp.clearance_search(sp, 3, 7)[1], 7)   # walking away: FSM's fire kept
        closing = [P, (330.0, 250.0, "Hulk", -4.0, 0.0)]
        self.assertEqual(cp.clearance_search(closing, 3, 7)[1], 3)


class SkipRecedingTest(Base):
    RECEDING = (380.0, 250.0, "EnforcerBullet", 6.0, 0.0)      # 80 px east, flying away
    APPROACH = (300.0, 170.0, "EnforcerBullet", 0.0, 5.0)      # 80 px north, coming in

    def test_off_shoots_the_nearest_projectile(self):
        self.assertEqual(self.act([self.RECEDING, self.APPROACH])[1], 3)

    def test_receding_spark_skipped_approaching_one_shot(self):
        self.assertEqual(self.act([self.RECEDING, self.APPROACH], skip=True)[1], 1)

    def test_only_a_receding_spark_falls_through_to_the_next_tier(self):
        grunt = (300.0, 330.0, "Grunt", 0.0, 0.0)
        self.assertEqual(self.act([self.RECEDING, grunt])[1], 3)
        self.assertEqual(self.act([self.RECEDING, grunt], skip=True)[1], 5)

    def test_cruise_missile_is_never_skipped(self):
        self.assertFalse(cp.projectile_receding("CruiseMissile", 300, 250, 0, 0, 380, 250, 8, 0))
        missile = (380.0, 250.0, "CruiseMissile", 6.0, 0.0)
        self.assertEqual(self.act([missile, self.APPROACH], skip=True)[1], 3)

    def test_unknown_velocity_is_never_skipped(self):
        self.assertFalse(cp.projectile_receding("EnforcerBullet", 300, 250, 0, 0, 380, 250, 0, 0))

    def test_player_walking_toward_it_keeps_it_a_target(self):
        # shell flies away at 4 px/tick but the player closes at 9.5: not receding
        self.assertTrue(cp.projectile_receding("EnforcerBullet", 300, 250, 0, 0, 380, 250, 4, 0))
        self.assertFalse(cp.projectile_receding("EnforcerBullet", 300, 250, 9.5, 0, 380, 250, 4, 0))
        # flying away faster than the player walks: range still grows but he is walking at it
        self.assertFalse(cp.projectile_receding("EnforcerBullet", 300, 250, 9.5, 0, 380, 250, 12, 0))

    def test_shell_about_to_bounce_back_is_kept(self):
        # far from the wall: gone for good
        self.assertTrue(cp.projectile_receding("TankShell", 300, 250, 0, 0, 340, 250, 25, 0))
        # player and shell both near the east wall: it reflects and comes straight back
        self.assertFalse(cp.projectile_receding("TankShell", 560, 250, 0, 0, 600, 250, 20, 0))
        # the same geometry as a spark does not bounce
        self.assertTrue(cp.projectile_receding("EnforcerBullet", 560, 250, 0, 0, 600, 250, 20, 0))

    def test_fire_alt_does_not_alternate_onto_a_receding_spark(self):
        sp = [P, (360.0, 250.0, "Grunt", 0.0, 0.0), (300.0, 190.0, "EnforcerBullet", 0.0, -8.0)]
        cp.set_fire_alt(True)      # FSM moves west: the player is not walking at the spark
        self.assertEqual([cp.clearance_search(sp, 7, 3)[1] for _ in range(4)], [3, 1, 3, 1])
        cp.set_fire_alt(True)
        cp.set_fire_gates(skip_receding=True)
        self.assertEqual([cp.clearance_search(sp, 7, 3)[1] for _ in range(4)], [3, 3, 3, 3])

    def test_fireplan_does_not_aim_at_a_receding_spark(self):
        cp.set_fireplan(True)
        sp = [P, (330.0, 250.0, "EnforcerBullet", 8.0, 0.0)]
        # the spark is receding but 30 px away: the planner would bind on it only
        # if the player walks into it; the gate keeps the FSM's own fire
        cp.set_fire_gates(skip_receding=True)
        self.assertEqual(cp.clearance_search(sp, 3, 7)[1], 7)


class FallbackReachTest(Base):
    MOMMY = (350.0, 300.0, "Mommy", 0.0, 0.0)          # SE of the player: the move heads there

    def test_off_fires_along_the_move_direction_at_the_civilian(self):
        grunt = (540.0, 250.0, "Grunt", 0.0, 0.0)      # due east, 240 px: beyond the FSM's fire radius
        mv, fr = self.act([self.MOMMY, grunt])
        self.assertEqual((mv, fr), (4, 4))

    def test_lined_up_grunt_is_aimed_at_instead(self):
        grunt = (540.0, 250.0, "Grunt", 0.0, 0.0)
        mv, fr = self.act([self.MOMMY, grunt], reach=250.0)
        self.assertEqual((mv, fr), (4, 3))

    def test_grunt_out_of_reach_or_not_lined_up_keeps_the_old_fallback(self):
        far = (580.0, 250.0, "Grunt", 0.0, 0.0)                          # 280 px
        off_axis = (540.0, 337.0, "Grunt", 0.0, 0.0)                     # ~20 deg off east
        self.assertEqual(self.act([self.MOMMY, far], reach=250.0), (4, 4))
        self.assertEqual(self.act([self.MOMMY, off_axis], reach=250.0), (4, 4))

    def test_shot_is_led_by_the_target_velocity(self):
        # 18 deg off east now, but walking north it crosses the east line in time
        grunt = (540.0, 330.0, "Grunt", 0.0, -15.0)
        self.assertEqual(self.act([self.MOMMY, grunt], reach=300.0)[1], 3)
        still = (540.0, 330.0, "Grunt", 0.0, 0.0)
        self.assertEqual(self.act([self.MOMMY, still], reach=300.0)[1], 4)

    def test_never_aims_at_family_hulks_or_electrodes(self):
        for name in ("Hulk", "Electrode", "Daddy"):
            thing = (540.0, 250.0, name, 0.0, 0.0)
            self.assertEqual(self.act([self.MOMMY, thing], reach=250.0)[1], 4, name)

    def test_nearest_lined_up_target_wins(self):
        near = (460.0, 250.0, "Grunt", 0.0, 0.0)
        far = (300.0, 20.0, "Grunt", 0.0, 0.0)            # due north, 230 px
        brain_mod.FIRE_FALLBACK_REACH = 250.0
        self.assertEqual(self.b._lined_up_fire(300.0, 250.0, [far, near]), 3)


class ClearExtentsTest(unittest.TestCase):
    def tearDown(self):
        _all_off()

    @staticmethod
    def _T(name_xy, extents=None):
        tx = np.array([p[0] for p in name_xy]); ty = np.array([p[1] for p in name_xy])
        z = np.zeros(len(name_xy))
        T = (tx, ty, z, z, np.ones(len(name_xy)), np.zeros(len(name_xy), dtype=bool), z,
             np.zeros(len(name_xy), dtype=bool))
        return T + extents if extents else T

    def _clr(self, hulk_at, k, d=5):
        _all_off()
        cp.set_clear_extents(k)
        hx, hy = cp._half_extent(cp._ROM_SIZE["Hulk"])
        ext = (np.array([hx]), np.array([hy])) if k > 0 else None
        return cp._heading_clearance(300.0, 250.0, self._T([hulk_at], ext), d, 1)

    def test_zero_is_centre_to_centre(self):
        self.assertAlmostEqual(self._clr((400.0, 259.2), 0.0), np.hypot(100.0, 0.0), places=6)

    def test_extents_reduce_clearance_in_proportion_to_k(self):
        base = self._clr((400.0, 259.2), 0.0)
        half = self._clr((400.0, 259.2), 0.5)
        full = self._clr((400.0, 259.2), 1.0)
        self.assertLess(half, base)
        self.assertLess(full, half)
        self.assertAlmostEqual(base - full, 2 * (base - half), places=6)

    def test_extent_is_anisotropic_hulk_plus_player_along_the_line(self):
        # player steps south to y=259.2; hulk due east: x half-sizes apply
        hx, _ = cp._half_extent(cp._ROM_SIZE["Hulk"])
        px_, _ = cp._half_extent(cp._ROM_PLAYER)
        d = np.hypot(100.0, 259.2 - 259.2)
        self.assertAlmostEqual(self._clr((400.0, 259.2), 1.0), d - (hx + px_), places=6)
        # hulk due south of the stepped player: y half-sizes (taller than wide in planner px)
        _, hy = cp._half_extent(cp._ROM_SIZE["Hulk"])
        _, py_ = cp._half_extent(cp._ROM_PLAYER)
        self.assertAlmostEqual(self._clr((300.0, 359.2), 1.0), 100.0 - (hy + py_), places=6)

    def test_overlapping_boxes_clamp_at_zero(self):
        self.assertEqual(self._clr((310.0, 259.2), 1.0), 0.0)

    def test_electrode_uses_the_widest_frame(self):
        self.assertEqual(cp._ROM_SIZE["Electrode"], (10, 9))

    def test_extents_change_planner_decisions_only_when_on(self):
        rng = random.Random(5)
        scenes = []
        for _ in range(300):
            sp = [(rng.uniform(100, 560), rng.uniform(100, 400), "Player", 0.0, 0.0)]
            for _ in range(rng.randint(2, 8)):
                sp.append((sp[0][0] + rng.uniform(-90, 90), sp[0][1] + rng.uniform(-90, 90),
                           rng.choice(["Hulk", "Grunt", "Electrode", "EnforcerBullet"]),
                           rng.uniform(-8, 8), rng.uniform(-8, 8)))
            scenes.append((sp, rng.randint(1, 8), rng.randint(1, 8)))
        _all_off()
        base = [cp.clearance_search(*sc) for sc in scenes]
        self.assertEqual(base, [cp._clearance_search_impl(*sc) for sc in scenes])
        cp.set_clear_extents(1.0)
        on = [cp.clearance_search(*sc) for sc in scenes]
        self.assertGreater(sum(a != b for a, b in zip(base, on)), 10)
        cp.set_clear_extents(0.0)
        self.assertEqual(base, [cp.clearance_search(*sc) for sc in scenes])


class SaveGruntTest(Base):
    MOMMY = (150.0, 350.0, "Mommy", 0.0, 0.0)
    FAR_GRUNT = (550.0, 100.0, "Grunt", 0.0, 0.0)

    def setUp(self):
        super().setUp()
        brain_mod.SAVE_GRUNT = 1
        self.saved_max = brain_mod.SAVE_MAX_S

    def tearDown(self):
        brain_mod.SAVE_MAX_S = self.saved_max
        super().tearDown()

    def tick(self, sprites, dt=0.07):
        """dt is ignored: the cap counts ticks (game time), never wall time."""
        return self.b._champion_action([P] + list(sprites))

    def test_off_the_bot_shoots_the_last_grunt(self):
        brain_mod.SAVE_GRUNT = 0
        self.assertGreaterEqual(self.tick([self.MOMMY, self.FAR_GRUNT])[1], 1)

    def test_one_grunt_and_a_civilian_holds_fire_and_rescues(self):
        mv, fr = self.tick([self.MOMMY, self.FAR_GRUNT])
        self.assertEqual(fr, 0)
        self.assertIn(mv, (5, 6, 7))                      # toward the civilian (SW of the player)
        self.assertTrue(self.b.save_active)

    def test_nothing_fires_even_with_fire_alt_and_fireplan_on(self):
        cp.set_fire_alt(True)
        cp.set_fireplan(True)
        for _ in range(4):
            self.assertEqual(self.tick([self.MOMMY, self.FAR_GRUNT, (330.0, 250.0, "Electrode", 0, 0)])[1], 0)

    def test_grunt_within_45px_ends_save_mode_and_is_shot(self):
        self.tick([self.MOMMY, self.FAR_GRUNT])
        mv, fr = self.tick([self.MOMMY, (335.0, 250.0, "Grunt", 0.0, 0.0)])     # 35 px east
        self.assertEqual(fr, 3)
        self.assertFalse(self.b.save_active)

    def test_reentry_needs_the_grunt_beyond_60px(self):
        self.tick([self.MOMMY, self.FAR_GRUNT])
        self.tick([self.MOMMY, (335.0, 250.0, "Grunt", 0.0, 0.0)])               # exit
        self.assertEqual(self.tick([self.MOMMY, (355.0, 250.0, "Grunt", 0.0, 0.0)])[1], 3)   # 55 px: still shooting
        self.assertEqual(self.tick([self.MOMMY, (370.0, 250.0, "Grunt", 0.0, 0.0)])[1], 0)   # 70 px: save again

    def test_no_civilian_means_normal_killing(self):
        self.assertGreaterEqual(self.tick([self.FAR_GRUNT])[1], 1)
        self.assertFalse(self.b.save_active)

    def test_brains_and_progs_disable_it(self):
        for name in ("Brain", "Prog"):
            fr = self.tick([self.MOMMY, self.FAR_GRUNT, (500.0, 400.0, name, 0.0, 0.0)])[1]
            self.assertGreaterEqual(fr, 1, name)

    def test_hulk_near_the_civilian_ends_it(self):
        fr = self.tick([self.MOMMY, self.FAR_GRUNT, (200.0, 380.0, "Hulk", 0.0, 0.0)])[1]   # ~58 px from Mommy
        self.assertGreaterEqual(fr, 1)
        fr = self.tick([self.MOMMY, self.FAR_GRUNT, (500.0, 450.0, "Hulk", 0.0, 0.0)])[1]   # far from her
        self.assertEqual(fr, 0)

    def _holds_before_cap(self, n=400):
        fires = [self.tick([self.MOMMY, self.FAR_GRUNT])[1] for _ in range(n)]
        return fires.index(next(f for f in fires if f >= 1)), fires

    def test_times_out_after_12_game_seconds_of_ticks_and_stays_out_until_reset(self):
        # 12 s at the 57.1 ms reference tick = 210.2 ticks; the first save tick counts 0
        first_shot, fires = self._holds_before_cap()
        self.assertTrue(209 <= first_shot <= 213, first_shot)
        self.assertTrue(self.b.save_locked)
        self.assertGreaterEqual(fires[-1], 1)
        self.b.reset()                                    # next wave
        self.assertEqual(self.tick([self.MOMMY, self.FAR_GRUNT])[1], 0)

    def test_the_cap_is_game_time_not_wall_time(self):
        import time as _t
        real = _t.monotonic
        _t.monotonic = lambda: 1e6 + 1000.0 * len(self.b.save_stats)   # a wall clock running wild
        try:
            first_shot, _ = self._holds_before_cap()
        finally:
            _t.monotonic = real
        self.assertTrue(209 <= first_shot <= 213, first_shot)

    def test_cap_scales_with_the_tick_and_is_a_knob(self):
        self.b.save_tick_scale = 0.5                      # ticks twice as long (114 ms): half as many fit in 12 s
        first_shot, _ = self._holds_before_cap()
        self.assertTrue(103 <= first_shot <= 107, first_shot)
        self.b.reset()
        self.b.save_tick_scale = 1.0
        brain_mod.SAVE_MAX_S = 6.0
        first_shot, _ = self._holds_before_cap()
        self.assertTrue(103 <= first_shot <= 107, first_shot)

    def test_stats_count_modes_and_why_it_ended(self):
        for _ in range(3):
            self.tick([self.MOMMY, self.FAR_GRUNT])
        self.tick([self.MOMMY, (335.0, 250.0, "Grunt", 0.0, 0.0)])        # grunt on top of the player
        st = self.b.save_stats
        self.assertEqual((st["starts"], st["hold"], st["end_grunt_close"]), (1, 3, 1))
        self.tick([self.FAR_GRUNT])
        self.tick([self.MOMMY, self.FAR_GRUNT])
        self.tick([self.FAR_GRUNT])
        self.assertEqual(st["end_no_civilian"], 1)
        self.assertEqual(st["ticks"], 7)

    CROWD = [(560.0, 60.0, "Grunt", 0.0, 0.0), (80.0, 60.0, "Grunt", 0.0, 0.0), (600.0, 400.0, "Grunt", 0.0, 0.0),
             (80.0, 430.0, "Grunt", 0.0, 0.0), (330.0, 30.0, "Grunt", 0.0, 0.0), (330.0, 470.0, "Grunt", 0.0, 0.0)]

    def test_extra_default_waits_for_few_killables_and_99_protects_early(self):
        self.assertEqual(self.tick([self.MOMMY] + self.CROWD)[1], self.tick([self.MOMMY] + self.CROWD)[1])
        self.assertFalse(self.b.save_active)                    # 6 grunts > 1 + 3: normal killing
        self.assertEqual(self.b.save_stats.get("end_too_many_killables", 0), 0)
        brain_mod.SAVE_EXTRA_KILLABLES = 99
        self.b.reset()
        self.tick([self.MOMMY] + self.CROWD)
        self.assertTrue(self.b.save_active)
        self.assertEqual(self.b.save_stats["protect"], 1)       # protect, not hold: other grunts are still shot
        self.assertEqual(len(cp.FIRE_EXCLUDE), 1)               # one spared grunt (N = 1): the farthest

    def test_early_protect_only_counts_hold_time_toward_the_cap(self):
        brain_mod.SAVE_EXTRA_KILLABLES = 99
        for _ in range(400):                                    # far past 12 s of protect
            self.tick([self.MOMMY] + self.CROWD)
        self.assertFalse(self.b.save_locked)
        self.assertEqual(self.b.save_stats.get("hold", 0), 0)
        first_shot, _ = self._holds_before_cap()                # now the hold stage: ~210 ticks to the cap
        self.assertTrue(209 <= first_shot <= 213, first_shot)
        st = self.b.save_stats
        self.assertEqual(st["hold_starts"], 1)
        self.assertEqual(st["holdend_cap"], 1)

    def test_hold_stats_count_how_hold_ended(self):
        for _ in range(3):
            self.tick([self.MOMMY, self.FAR_GRUNT])
        self.tick([self.MOMMY, (335.0, 250.0, "Grunt", 0.0, 0.0)])
        st = self.b.save_stats
        self.assertEqual((st["hold_starts"], st["holdend_grunt_close"]), (1, 1))

    def test_protect_stage_spares_the_farthest_grunt_but_shoots_the_rest(self):
        near, far = (420.0, 250.0, "Grunt", 0.0, 0.0), (300.0, 40.0, "Grunt", 0.0, 0.0)
        mv, fr = self.tick([self.MOMMY, near, far])
        self.assertEqual(fr, 3)                           # the near one is shot
        self.assertEqual(cp.FIRE_EXCLUDE, {(300.0, 40.0, "Grunt")})
        self.assertTrue(self.b.save_active)
        # the near one dies: only the spared grunt is left -> hold
        self.assertEqual(self.tick([self.MOMMY, far])[1], 0)

    def test_too_many_killables_means_no_protection(self):
        grunts = [(400.0 + 10 * i, 250.0, "Grunt", 0.0, 0.0) for i in range(5)]    # 5 > N+3
        fr = self.tick([self.MOMMY] + grunts)[1]
        self.assertGreaterEqual(fr, 1)
        self.assertEqual(cp.FIRE_EXCLUDE, frozenset())

    def test_protected_grunt_is_not_a_fire_alt_or_fireplan_or_fallback_target(self):
        key = (300.0, 190.0, "Grunt")
        cp.set_fire_exclude([key])
        sp = [P, (360.0, 250.0, "Grunt", 0.0, 0.0), (300.0, 190.0, "Grunt", 0.0, 0.0)]
        cp.set_fire_alt(True)
        self.assertEqual([cp.clearance_search(sp, 1, 3)[1] for _ in range(4)], [3, 3, 3, 3])
        brain_mod.FIRE_FALLBACK_REACH = 250.0
        self.assertEqual(self.b._lined_up_fire(300.0, 250.0, sp[2:], protected={key}), 0)
        self.assertEqual(self.b._lined_up_fire(300.0, 250.0, sp[2:]), 1)


# ── wall knobs (VSEARCH_WALL_H, FSM_WALL_LEAVE, VSEARCH_WALL_PROJ_W, VSEARCH_WALL_LEAST_BAD) ──
def _scene(cx, cy, *threats):
    return [(cx, cy, "Player", 0.0, 0.0)] + list(threats)


def _ring(cx, cy, r, n=8):
    import math
    return [(cx + r * math.cos(2 * math.pi * i / n + 0.3), cy + r * math.sin(2 * math.pi * i / n + 0.3),
             "EnforcerBullet", 0.0, 0.0) for i in range(n)]


class WallKnobsTest(unittest.TestCase):
    """Wall = trace_report._wall_distance on the 665x492 field, near = <= 50 px."""

    def setUp(self):
        _all_off()
        cp.set_margins(21, 12)

    def tearDown(self):
        _all_off()

    def test_wall_distance_and_inward_heading(self):
        self.assertEqual(cp.wall_distance(30, 250), 30)
        self.assertEqual(cp.wall_distance(300, 480), 12)
        for xy, want in (((30, 250), 3), ((640, 250), 7), ((300, 30), 5), ((300, 470), 1),
                         ((30, 30), 4), ((30, 470), 2), ((640, 30), 6), ((640, 470), 8),
                         ((60, 250), 3), ((330, 60), 5)):
            self.assertEqual(cp.inward_heading(*xy), want, xy)

    # K1 -------------------------------------------------------------------
    def _horizons(self, sprites, **knob):
        cp.set_wall_knobs(**knob)
        seen = []
        real = cp._heading_clearance

        def spy(px, py, T, d, H, *a, **k):
            seen.append(H)
            return real(px, py, T, d, H, *a, **k)
        cp._heading_clearance = spy
        try:
            cp.clearance_search(sprites, 3, 1)
        finally:
            cp._heading_clearance = real
        return set(seen)

    def test_wall_h_longer_horizon_only_near_wall_with_projectile_within_200(self):
        spark = (30 + 150, 250.0, "EnforcerBullet", -9.0, 0.0)
        self.assertEqual(self._horizons(_scene(30, 250, spark), h=0), {6})
        self.assertEqual(self._horizons(_scene(30, 250, spark), h=10), {10})
        self.assertEqual(self._horizons(_scene(30, 250, spark), h=14), {14})
        for name in ("TankShell", "CruiseMissile"):
            self.assertEqual(self._horizons(_scene(30, 250, (180.0, 250.0, name, -9.0, 0.0)), h=10), {10})
        self.assertEqual(self._horizons(_scene(300, 250, (450.0, 250.0, "EnforcerBullet", -9.0, 0.0)), h=10), {6})
        self.assertEqual(self._horizons(_scene(30, 250, (260.0, 250.0, "EnforcerBullet", -9.0, 0.0)), h=10), {6})
        self.assertEqual(self._horizons(_scene(30, 250, (150.0, 250.0, "Grunt", 0.0, 0.0)), h=10), {6})
        self.assertEqual(self._horizons(_scene(70, 250, (150.0, 250.0, "EnforcerBullet", 0.0, 0.0)), h=10), {6})

    def test_wall_h_changes_the_decision_only_near_the_wall(self):
        for cx, want in ((30.0, 2), (300.0, 3)):
            sc = _scene(cx, 250, (cx + 150, 250.0, "EnforcerBullet", -9.0, 0.0))
            cp.set_wall_knobs(h=0)
            self.assertEqual(cp.clearance_search(sc, 3, 1)[0], 3)      # 6 ticks: the pass-through looks safe
            cp.set_wall_knobs(h=10)
            self.assertEqual(cp.clearance_search(sc, 3, 1)[0], want)   # 10 ticks sees the head-on

    # K2 -------------------------------------------------------------------
    GRUNT_FAR = (330.0, 246.0, "Grunt", 0.0, 0.0)

    def _walk(self, positions, mv=1, extra=(), leave=3):
        cp.set_wall_knobs(leave=leave)
        return [cp.clearance_search(_scene(x, y, self.GRUNT_FAR, *extra), mv, 1)[0] for x, y in positions]

    def test_leave_engages_after_n_consecutive_ticks_and_goes_inward(self):
        out = self._walk([(30, 250)] * 6)
        self.assertEqual(out, [1, 1, 1, 3, 3, 3])              # dwell 4 > 3 -> east, away from the left wall

    def test_leave_off_never_overrides(self):
        self.assertEqual(self._walk([(30, 250)] * 8, leave=0), [1] * 8)

    def test_leave_inward_directions_per_wall_and_corner(self):
        for xy, want in (((30, 250), 3), ((640, 250), 7), ((300, 30), 5), ((300, 470), 1),
                         ((30, 30), 4), ((30, 470), 2), ((640, 30), 6), ((640, 470), 8)):
            mv = 8 if want != 8 else 4
            self.assertEqual(self._walk([xy] * 3, mv=mv, leave=2)[-1], want, xy)

    def test_leave_dwell_must_be_consecutive(self):
        out = self._walk([(30, 250), (30, 250), (200, 250), (30, 250), (30, 250), (200, 250)])
        self.assertEqual(out, [1] * 6)

    def test_leave_hysteresis_until_90px(self):
        out = self._walk([(30, 250)] * 4 + [(60, 250), (85, 250), (95, 250), (30, 250)])
        self.assertEqual(out, [1, 1, 1, 3, 3, 3, 1, 1])        # inward at 60 and 85, released beyond 90

    def test_leave_resets_with_brain_reset(self):
        self._walk([(30, 250)] * 4)
        self.assertTrue(cp._wall_leaving)
        brain_mod.ChampionBrain(lag_ticks=0.0).reset()
        self.assertFalse(cp._wall_leaving)
        self.assertEqual(cp._wall_dwell, 0)

    def test_leave_not_while_family_within_60px(self):
        mommy = (60.0, 250.0, "Mommy", 0.0, 0.0)
        self.assertEqual(self._walk([(30, 250)] * 6, extra=(mommy,)), [1] * 6)
        far = (130.0, 250.0, "Mommy", 0.0, 0.0)
        self.assertEqual(self._walk([(30, 250)] * 5, extra=(far,))[-1], 3)

    def test_leave_keeps_the_fsm_move_when_the_inward_heading_is_not_safe(self):
        block = (60.0, 250.0, "Grunt", 0.0, 0.0)               # just east of the player
        on = self._walk([(30, 250)] * 6, extra=(block,))
        off = self._walk([(30, 250)] * 6, extra=(block,), leave=0)
        self.assertEqual(on, off)                              # exactly today's behaviour

    def test_leave_interior_never_triggers(self):
        self.assertEqual(self._walk([(300, 250)] * 8), [1] * 8)

    # K3 -------------------------------------------------------------------
    def _T(self, x, y):
        return tuple(np.array(a) for a in ([x], [y], [0.0], [0.0], [1.8], [False], [0.0], [False]))

    def test_proj_w_scales_projectile_clearance_at_near_wall_steps_only(self):
        T = self._T(180.0, 250.0)
        mask = np.array([True])
        base = cp._heading_clearance(30.0, 250.0, T, 3, 6)
        cp.set_wall_knobs(proj_w=0.5)
        near = cp._heading_clearance(30.0, 250.0, T, 3, 6, proj=mask)
        self.assertLess(near, base)
        # interior player: no step within 50 px of a wall, identical to off
        self.assertEqual(cp._heading_clearance(300.0, 250.0, self._T(450.0, 250.0), 3, 6, proj=mask),
                         cp._heading_clearance(300.0, 250.0, self._T(450.0, 250.0), 3, 6))
        # a non-projectile threat is never scaled
        self.assertEqual(cp._heading_clearance(30.0, 250.0, T, 3, 6, proj=np.array([False])), base)

    def test_proj_w_factor_is_exactly_one_minus_w(self):
        T = self._T(30.0, 100.0)                               # beside the wall, heading N hugs it
        base = cp._heading_clearance(30.0, 250.0, T, 5, 1)
        cp.set_wall_knobs(proj_w=0.25)
        self.assertAlmostEqual(cp._heading_clearance(30.0, 250.0, T, 5, 1, proj=np.array([True])),
                               0.75 * base)

    def test_proj_w_flips_a_wall_decision_not_an_interior_or_grunt_one(self):
        def mv(cx, name):
            return cp.clearance_search(_scene(cx, 250, (cx + 40, 150.0, name, 0.0, 0.0)), 1, 1)[0]
        self.assertEqual(mv(30.0, "EnforcerBullet"), 1)
        cp.set_wall_knobs(proj_w=0.5)
        self.assertNotEqual(mv(30.0, "EnforcerBullet"), 1)
        self.assertEqual(mv(30.0, "Grunt"), 1)
        self.assertEqual(mv(300.0, "EnforcerBullet"), 1)

    # K4 -------------------------------------------------------------------
    def test_wall_least_bad_only_near_a_wall_when_nothing_clears_the_margin(self):
        for cx, on_mv in ((30.0, 4), (300.0, 1)):
            sc = _scene(cx, 250, *_ring(cx, 250, 32))
            cp.set_wall_knobs(least_bad=False)
            self.assertEqual(cp.clearance_search(sc, 1, 1)[0], 1)
            cp.set_wall_knobs(least_bad=True)
            self.assertEqual(cp.clearance_search(sc, 1, 1)[0], on_mv)

    def test_wall_least_bad_does_nothing_when_a_candidate_clears(self):
        sc = _scene(30, 250, (30.0, 200.0, "EnforcerBullet", 0.0, 0.0))
        a = cp.clearance_search(sc, 1, 1)
        cp.set_wall_knobs(least_bad=True)
        self.assertEqual(cp.clearance_search(sc, 1, 1), a)


class FallbackAimTest(Base):
    """FSM_FIRE_FALLBACK_AIM: only the last step (fire along the move direction) changes."""
    MOMMY = (350.0, 300.0, "Mommy", 0.0, 0.0)          # SE of the player: the move heads there
    SW_GRUNT = (150.0, 480.0, "Grunt", 0.0, 0.0)       # 275 px, SW by the 8-way bins, beyond every FSM fire radius

    def aim(self, sprites, mode, reach=0.0):
        brain_mod.FIRE_FALLBACK_AIM = mode
        return self.act(sprites, reach=reach)

    def test_off_still_fires_along_the_move_direction(self):
        self.assertEqual(self.aim([self.MOMMY, self.SW_GRUNT], 0), (4, 4))

    def test_mode_1_aims_at_the_nearest_target_any_range(self):
        self.assertEqual(self.aim([self.MOMMY, self.SW_GRUNT], 1), (4, 6))
        far = (300.0, 20.0, "Grunt", 0.0, 0.0)                        # 230 px due north
        self.assertEqual(self.aim([self.MOMMY, far], 1)[1], 1)

    def test_mode_1_takes_the_nearest_even_when_badly_aligned(self):
        near_off = (500.0, 360.0, "Grunt", 0.0, 0.0)                  # 228 px, ~29 deg below east (SE bin, 16 deg off it)
        far_on = (560.0, 250.0, "Grunt", 0.0, 0.0)                    # due east, 260 px
        self.assertEqual(self.aim([self.MOMMY, near_off, far_on], 1)[1], 4)
        self.assertEqual(self.aim([self.MOMMY, near_off, far_on], 2)[1], 3)

    def test_mode_2_prefers_the_best_aligned_within_400_px_else_the_nearest(self):
        near_off = (500.0, 360.0, "Grunt", 0.0, 0.0)
        on_axis = (600.0, 250.0, "Grunt", 0.0, 0.0)                   # due east, 300 px
        self.assertEqual(self.aim([self.MOMMY, near_off, on_axis], 2)[1], 3)
        on_axis_far = (780.0, 250.0, "Grunt", 0.0, 0.0)       # 480 px: outside the 400 px window
        self.assertEqual(self.aim([self.MOMMY, near_off, on_axis_far], 2)[1], 4)
        self.assertEqual(self.aim([self.MOMMY, on_axis_far], 2)[1], 3)   # nothing within 400: the nearest

    def test_mode_2_tie_in_alignment_goes_to_the_nearer(self):
        a = (530.0, 250.0, "Grunt", 0.0, 0.0)                         # due east, 230 px
        b = (300.0, 10.0, "Grunt", 0.0, 0.0)                          # due north, 240 px
        self.assertEqual(self.aim([self.MOMMY, b, a], 2)[1], 3)

    def test_lead_correction_applies(self):
        mover = (540.0, 370.0, "Grunt", 0.0, -15.0)                   # walking north: crosses the east line in time
        self.assertEqual(self.aim([self.MOMMY, mover], 1)[1], 3)
        still = (540.0, 370.0, "Grunt", 0.0, 0.0)
        self.assertEqual(self.aim([self.MOMMY, still], 1)[1], 4)

    def test_never_family_hulk_electrode_or_nothing_on_screen_keeps_the_old_fire(self):
        for name in ("Hulk", "Electrode", "Daddy"):
            thing = (150.0, 480.0, name, 0.0, 0.0)
            self.assertEqual(self.aim([self.MOMMY, thing], 1)[1], 4, name)
            self.assertEqual(self.aim([self.MOMMY, thing], 2)[1], 4, name)
        self.assertEqual(self.aim([self.MOMMY], 2)[1], 4)

    def test_a_target_the_fsm_would_shoot_is_untouched(self):
        grunt = (300.0, 150.0, "Grunt", 0.0, 0.0)                     # 100 px north: the FSM fires at it
        self.assertEqual(self.aim([self.MOMMY, grunt], 0)[1], self.aim([self.MOMMY, grunt], 1)[1])

    def test_the_lined_up_fallback_still_comes_first(self):
        lined = (540.0, 250.0, "Grunt", 0.0, 0.0)                     # due east, 240 px
        self.assertEqual(self.aim([self.MOMMY, lined, self.SW_GRUNT], 1, reach=250.0)[1], 3)
        self.assertEqual(self.aim([self.MOMMY, self.SW_GRUNT], 1, reach=250.0)[1], 6)

    def test_save_grunt_hold_and_protected_grunts_bypass_it(self):
        brain_mod.SAVE_GRUNT = 1
        brain_mod.FIRE_FALLBACK_AIM = 1
        self.b.reset()
        mommy = (150.0, 350.0, "Mommy", 0.0, 0.0)
        far = (550.0, 100.0, "Grunt", 0.0, 0.0)
        self.assertEqual(self.b._champion_action([P, mommy, far])[1], 0)       # hold: fire released
        # two grunts: the farther is protected (never aimed at), the nearer is the only candidate
        self.b.reset()
        g_near = (150.0, 480.0, "Grunt", 0.0, 0.0)
        g_far = (600.0, 40.0, "Grunt", 0.0, 0.0)
        mv, fr = self.b._champion_action([P, mommy, g_near, g_far])
        self.assertEqual(fr, 6)

    def test_fire_alt_still_alternates_on_a_repeat(self):
        cp.set_fire_alt(True, 400.0)
        brain_mod.FIRE_FALLBACK_AIM = 1
        sc = [P, self.MOMMY, self.SW_GRUNT, (680.0, 250.0, "Grunt", 0.0, 0.0)]
        self.b.reset()
        first = self.b._champion_action(sc)[1]
        second = self.b._champion_action(sc)[1]
        self.assertEqual(first, 6)
        self.assertNotEqual(second, first)                             # FIRE_ALT swaps to the other target


def _fsm_run(objs, ctx=None, **attrs):
    """One FSM decision with module attributes set for the call (and restored)."""
    P_ = (300.0, 250.0, "Player")
    old = {k: getattr(fsm, k) for k in attrs}
    for k, v in attrs.items():
        setattr(fsm, k, v)
    fsm.CTX = ctx
    try:
        return fsm.chooseOutputs([P_] + list(objs))
    finally:
        for k, v in old.items():
            setattr(fsm, k, v)
        fsm.CTX = None


class SparkPerpTest(Base):
    def run_fsm(self, spark, vel, on=True, player=None, **extra):
        ctx = {'vel': {spark: vel}} if vel is not None else {'vel': {}}
        objs = [spark] + list(extra.get("objs", ()))
        if player is not None:
            fsm_player = player
            old = fsm.chooseOutputs
            fsm.SPARK_PERP, fsm.CTX = on, ctx
            try:
                return old([fsm_player] + objs)
            finally:
                fsm.SPARK_PERP, fsm.CTX = False, None
        return _fsm_run(objs, ctx, SPARK_PERP=on)

    SPARK = (330.0, 262.0, "EnforcerBullet")                  # east of the player, 12 px below its row

    def test_off_flees_straight_away(self):
        self.assertEqual(self.run_fsm(self.SPARK, (-9.0, 0.0), on=False)[0], 7)

    def test_adjacent_spark_flees_perpendicular_on_the_players_side_of_its_line(self):
        self.assertEqual(self.run_fsm(self.SPARK, (-9.0, 0.0))[0], 1)       # player above the line: north
        above = (330.0, 238.0, "EnforcerBullet")
        self.assertEqual(self.run_fsm(above, (-9.0, 0.0))[0], 5)            # player below it: south
        diag = (330.0, 280.0, "EnforcerBullet")                             # heading NW along a diagonal-ish line
        d = self.run_fsm(diag, (-6.0, -6.0))[0]
        self.assertIn(d, (2, 6))                                            # perpendicular to a NW path = NE / SW

    def test_the_close_move_tier_uses_it_too(self):
        spark = (354.0, 262.0, "EnforcerBullet")                            # 55 px: past ADJACENT, inside CLOSE_MOVE
        self.assertEqual(self.run_fsm(spark, (-9.0, 0.0), on=False)[0], 7)
        self.assertEqual(self.run_fsm(spark, (-9.0, 0.0))[0], 1)

    def test_receding_unknown_or_zero_velocity_keeps_flee_away(self):
        for vel in ((9.0, 0.0), (0.0, 0.0), (0.2, 0.1), None):
            self.assertEqual(self.run_fsm(self.SPARK, vel)[0], 7, vel)

    def test_only_enforcer_sparks(self):
        shell = (330.0, 262.0, "TankShell")
        self.assertEqual(_fsm_run([shell], {'vel': {shell: (-9.0, 0.0)}}, SPARK_PERP=True)[0], 7)

    def test_on_the_line_picks_the_side_with_more_room(self):
        spark = (330.0, 60.0, "EnforcerBullet")
        out = self.run_fsm(spark, (-9.0, 0.0), player=(300.0, 60.0, "Player"))
        self.assertEqual(out[0], 5)                                         # near the top wall: go down
        spark = (330.0, 440.0, "EnforcerBullet")
        out = self.run_fsm(spark, (-9.0, 0.0), player=(300.0, 440.0, "Player"))
        self.assertEqual(out[0], 1)

    def test_fire_is_unchanged(self):
        self.assertEqual(self.run_fsm(self.SPARK, (-9.0, 0.0))[1], self.run_fsm(self.SPARK, (-9.0, 0.0), on=False)[1])

    def test_brain_hands_the_fsm_the_spark_velocity(self):
        fsm.SPARK_PERP = True
        self.b.reset()
        self.b._champion_action([P, (330.0, 262.0, "EnforcerBullet", -9.0, 0.0), (330.0, 262.0, "Grunt", 1.0, 1.0)])
        self.assertEqual(fsm.CTX['vel'], {(330.0, 262.0, "EnforcerBullet"): (-9.0, 0.0)})
        fsm.SPARK_PERP = False
        self.b._champion_action([P, (330.0, 262.0, "EnforcerBullet", -9.0, 0.0)])
        self.assertIsNone(fsm.CTX)                                          # nothing needs the context any more


class EnfHuntTest(Base):
    ENF = (500.0, 250.0, "Enforcer")                          # 200 px east
    MOMMY_FAR = (100.0, 250.0, "Mommy")                       # 200 px west: beyond the close-rescue radius

    def test_off_rescue_seek_walks_to_the_far_civilian(self):
        self.assertEqual(_fsm_run([self.ENF, self.MOMMY_FAR])[0], 7)

    def test_on_approaches_the_enforcer_before_the_long_range_rescue_and_fires(self):
        self.assertEqual(_fsm_run([self.ENF, self.MOMMY_FAR], ENF_HUNT=90.0), [3, 3])

    def test_stops_at_the_standoff(self):
        enf = (380.0, 250.0, "Enforcer")                      # 80 px
        self.assertEqual(_fsm_run([enf, self.MOMMY_FAR], ENF_HUNT=90.0)[0], 0)
        self.assertEqual(_fsm_run([enf, self.MOMMY_FAR], ENF_HUNT=60.0)[0], 3)
        enf140 = (420.0, 250.0, "Enforcer")                   # 120 px: inside 140, outside 90
        self.assertEqual(_fsm_run([enf140, self.MOMMY_FAR], ENF_HUNT=140.0)[0], 0)
        self.assertEqual(_fsm_run([enf140, self.MOMMY_FAR], ENF_HUNT=90.0)[0], 3)

    def test_a_close_family_member_or_a_flee_tier_wins(self):
        mommy_close = (230.0, 250.0, "Mommy")                  # 70 px: inside the close-rescue radius
        self.assertEqual(_fsm_run([self.ENF, mommy_close], ENF_HUNT=90.0)[0], 7)
        close_enf = (330.0, 250.0, "Enforcer")                 # 30 px: flee
        self.assertEqual(_fsm_run([close_enf, self.MOMMY_FAR], ENF_HUNT=90.0)[0], 7)
        spark = (340.0, 250.0, "EnforcerBullet")
        self.assertEqual(_fsm_run([self.ENF, spark], ENF_HUNT=90.0)[0], 7)

    def test_only_enforcers_not_tanks_and_the_nearest_one(self):
        tank = (500.0, 250.0, "Tank")
        self.assertEqual(_fsm_run([tank, self.MOMMY_FAR], ENF_HUNT=90.0)[0], 7)
        far_enf = (300.0, 450.0, "Enforcer")                   # 200 px south; the east one is nearer
        near_enf = (300.0, 400.0, "Enforcer")                  # 150 px south
        self.assertEqual(_fsm_run([far_enf, near_enf, self.MOMMY_FAR], ENF_HUNT=90.0)[0], 5)


class SpheroidFireTest(Base):
    def test_off_no_shot_beyond_the_chase_radius(self):
        s = (550.0, 250.0, "Sphereoid")                        # 250 px
        self.assertEqual(_fsm_run([s])[1], 0)

    def test_on_fires_out_to_the_radius_and_no_further(self):
        s = (550.0, 250.0, "Sphereoid")
        self.assertEqual(_fsm_run([s], SPHEROID_FIRE_R=300.0)[1], 3)
        far = (700.0, 250.0, "Sphereoid")                      # 400 px
        self.assertEqual(_fsm_run([far], SPHEROID_FIRE_R=300.0)[1], 0)
        self.assertEqual(_fsm_run([far], SPHEROID_FIRE_R=450.0)[1], 3)

    def test_quarks_unchanged(self):
        q = (550.0, 250.0, "Quark")
        self.assertEqual(_fsm_run([q], SPHEROID_FIRE_R=450.0)[1], 0)

    def test_it_keeps_the_tier_order(self):
        s = (550.0, 250.0, "Sphereoid")
        enf = (300.0, 150.0, "Enforcer")                       # 100 px north, priority tier is after the chase tier
        self.assertEqual(_fsm_run([s, enf])[1], 1)
        self.assertEqual(_fsm_run([s, enf], SPHEROID_FIRE_R=300.0)[1], 3)
        close_proj = (300.0, 200.0, "EnforcerBullet")          # projectile tier is above: still first
        self.assertEqual(_fsm_run([s, close_proj], SPHEROID_FIRE_R=300.0)[1], 1)

    def test_within_the_chase_radius_nothing_changes(self):
        s = (380.0, 250.0, "Sphereoid")
        self.assertEqual(_fsm_run([s]), _fsm_run([s], SPHEROID_FIRE_R=300.0))


if __name__ == "__main__":
    unittest.main()
