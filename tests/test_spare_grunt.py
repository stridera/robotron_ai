"""Tests for FSM_SPARE_GRUNT (engine/spare_grunt.py + its wiring in ChampionBrain), default OFF.

Run from the package's parent directory:
    python -m unittest robotron_ai.tests.test_spare_grunt -v

Scenes are planner pixels (y down), the player is at (300, 250); sprites are (x, y, name, vx, vy).
"""
import unittest

from .. import brain as brain_mod
from .. import knobs
from ..engine import clearance_planner as cp
from ..engine import spare_grunt as sg
from .test_behaviour_knobs import _all_off

PX, PY = 300.0, 250.0
P = (PX, PY, "Player", 0.0, 0.0)


def S(x, y, name):
    return (float(x), float(y), name, 0.0, 0.0)


GRUNT_FAR = S(520, 250, "Grunt")
MOMMY = S(200, 250, "Mommy")
ENF = S(300, 60, "Enforcer")


class Base(unittest.TestCase):
    def setUp(self):
        _all_off()
        self.saved = (sg.SPARE, sg.START, sg.HOLD_CAP_S, sg.PROT_CAP_S, sg.DANGER_R, sg.SPEED)
        sg.SPARE, sg.START, sg.HOLD_CAP_S, sg.PROT_CAP_S, sg.DANGER_R, sg.SPEED = 1, 6, 12.0, 40.0, 45.0, 10.0
        self.stats = {}
        self.m = sg.SpareGrunt(self.stats)

    def tearDown(self):
        sg.SPARE, sg.START, sg.HOLD_CAP_S, sg.PROT_CAP_S, sg.DANGER_R, sg.SPEED = self.saved
        cp.set_fire_exclude(())
        _all_off()

    def up(self, *others):
        return self.m.update(PX, PY, list(others))


class OffByDefault(unittest.TestCase):
    def test_default_off_and_registered(self):
        self.assertEqual(knobs.REGISTRY["FSM_SPARE_GRUNT"][0], "0")
        self.assertEqual(sg.SPARE, 0)
        for k, v in (("FSM_SPARE_START", "6"), ("FSM_SPARE_MAX_S", "12"), ("FSM_SPARE_PROT_S", "40"),
                     ("FSM_SPARE_DANGER_R", "45"), ("FSM_SPARE_SPEED", "10")):
            self.assertEqual(knobs.REGISTRY[k][0], v)

    def test_off_never_touches_the_decision(self):
        _all_off()
        b = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
        b._champion_action([P, GRUNT_FAR, MOMMY])
        self.assertEqual(b.save_stats, {})


class StateMachine(Base):
    def test_starts_protecting_the_farthest_grunt_and_keeps_it_through_dropouts(self):
        near = S(380, 250, "Grunt")
        o = self.up(near, GRUNT_FAR, MOMMY, ENF)
        self.assertEqual(o.mode, 1)
        self.assertEqual(o.keys, ((520.0, 250.0, "Grunt"),))
        for _ in range(sg.GRUNT_TTL):          # the grunt vanishes from the detections: still protected
            o = self.up(near, MOMMY, ENF)
            self.assertEqual(o.mode, 1)
            self.assertEqual(o.keys, ())       # nothing to hide this tick ...
            self.assertEqual(len(o.pos), 2)    # ... but the lane guard still knows where it is (now and 2 ticks on)
        o = self.up(near, S(522, 250, "Grunt"), MOMMY, ENF)   # and it is the SAME grunt when it reappears
        self.assertEqual((o.mode, o.keys), (1, ((522.0, 250.0, "Grunt"),)))
        self.assertEqual(self.stats.get("sp_picks"), 1)

    def test_grunt_gone_for_good_releases_it(self):
        self.up(GRUNT_FAR, MOMMY, ENF)
        for _ in range(sg.GRUNT_TTL + 1):
            o = self.up(MOMMY, ENF)
        self.assertEqual(o.mode, 0)
        self.assertEqual(self.stats.get("sp_grunt_lost"), 1)

    def test_no_civilian_or_too_many_killables_means_no_sparing(self):
        self.assertEqual(self.up(GRUNT_FAR, ENF).mode, 0)                  # nobody to rescue
        crowd = [S(500 + 3 * i, 60 + 40 * i, "Grunt") for i in range(8)]
        self.assertEqual(self.up(*crowd, MOMMY).mode, 0)                   # 8 killables > START
        sg.START = 99
        self.assertEqual(self.up(*crowd, MOMMY).mode, 1)

    def test_civilian_dropout_is_bridged_then_the_grunt_is_released(self):
        self.up(GRUNT_FAR, MOMMY, ENF)
        for _ in range(sg.CIV_TTL):
            self.assertEqual(self.up(GRUNT_FAR, ENF).mode, 1)
        self.assertEqual(self.up(GRUNT_FAR, ENF).mode, 0)
        self.assertEqual(self.stats.get("end_no_civilian"), 1)

    def test_a_civilian_under_the_player_is_rescued_not_remembered(self):
        near = S(PX + 10, PY, "Mommy")
        self.up(GRUNT_FAR, near, S(200, 250, "Daddy"))
        o = self.up(GRUNT_FAR, S(200, 250, "Daddy"))        # the one beside the player vanished = rescued
        self.assertEqual(len(self.m.civs), 1)

    def test_hold_after_a_quiet_spell_and_back_to_protect_when_a_killable_appears(self):
        modes = [self.up(GRUNT_FAR, MOMMY).mode for _ in range(sg.HOLD_DELAY + 1)]
        self.assertEqual(modes[0], 1)
        self.assertEqual(modes[-1], 2)
        self.assertEqual(self.up(GRUNT_FAR, MOMMY, ENF).mode, 1)   # an Enforcer spawns: shoot again at once
        self.assertEqual(self.stats.get("holdend_to_protect"), 1)

    def test_a_hulk_beside_a_civilian_does_not_end_the_hold(self):
        hulk = S(205, 250, "Hulk")
        for _ in range(sg.HOLD_DELAY + 20):
            o = self.up(GRUNT_FAR, MOMMY, S(150, 400, "Daddy"), hulk)
        self.assertEqual(o.mode, 2)
        self.assertNotIn("end_hulk_near_civilian", self.stats)

    def test_hold_is_abandoned_only_when_no_civilian_is_reachable(self):
        hulk = S(205, 250, "Hulk")
        for _ in range(sg.HOLD_DELAY + sg.UNREACH_TICKS + 2):
            o = self.up(GRUNT_FAR, MOMMY, hulk)
        self.assertEqual(o.mode, 0)
        self.assertEqual(self.stats.get("end_unreachable"), 1)
        self.assertEqual(self.up(GRUNT_FAR, MOMMY, hulk).mode, 0)               # and it stays released

    def test_grunt_inside_the_danger_radius_is_released_and_respared_only_when_clear(self):
        self.assertEqual(self.up(S(PX + 100, PY, "Grunt"), MOMMY, ENF).mode, 1)
        self.assertEqual(self.up(S(PX + 80, PY, "Grunt"), MOMMY, ENF).mode, 1)
        self.assertEqual(self.up(S(PX + 60, PY, "Grunt"), MOMMY, ENF).mode, 1)
        self.assertEqual(self.up(S(PX + 40, PY, "Grunt"), MOMMY, ENF).mode, 0)    # inside DANGER_R: shoot it
        self.assertEqual(self.stats.get("end_grunt_close"), 1)
        self.assertEqual(self.up(S(PX + 60, PY, "Grunt"), MOMMY, ENF).mode, 0)    # < REENTER_R: not yet
        self.assertEqual(self.up(S(PX + 100, PY, "Grunt"), MOMMY, ENF).mode, 1)

    def test_a_sped_up_grunt_is_released_for_the_rest_of_the_wave(self):
        x = 450.0
        for i in range(12):
            o = self.up(S(x, 60, "Grunt"), MOMMY, ENF)
            x -= 14.0
            if o.mode == 0:
                break
        self.assertEqual(o.mode, 0)
        self.assertTrue(self.m.locked)
        self.assertEqual(self.stats.get("end_speed"), 1)
        self.assertEqual(self.up(GRUNT_FAR, MOMMY, ENF).mode, 0)                  # locked until reset()
        self.m.reset()
        self.assertEqual(self.up(GRUNT_FAR, MOMMY, ENF).mode, 1)

    def test_a_slow_grunt_is_kept(self):
        x = 520.0
        for _ in range(40):
            o = self.up(S(x, 60, "Grunt"), MOMMY, ENF)
            x -= 4.5
        self.assertEqual(o.mode, 1)

    def test_hold_cap_locks(self):
        sg.HOLD_CAP_S = 1.0
        for _ in range(60):
            o = self.up(GRUNT_FAR, MOMMY)
        self.assertEqual(o.mode, 0)
        self.assertTrue(self.m.locked)
        self.assertEqual(self.stats.get("end_cap_hold"), 1)

    def test_counters(self):
        for _ in range(10):
            self.up(GRUNT_FAR, MOMMY)
        st = self.stats
        self.assertEqual((st["ticks"], st["starts"], st["hold_starts"]), (10, 1, 1))
        self.assertEqual(st["protect"] + st["hold"], 10)


class Steering(Base):
    def test_tour_heads_for_the_nearest_civilian(self):
        mv, ok = sg.tour_move(PX, PY, [(200, 250), (600, 250)], [], [], (520, 250))
        self.assertTrue(ok)
        self.assertEqual(mv, 7)                                   # west

    def test_tour_goes_first_to_the_civilian_a_hulk_is_closing_on(self):
        civs = [(380, 250), (250, 420)]                           # the east one is nearer
        mv, _ = sg.tour_move(PX, PY, civs, [(250, 360)], [], None)
        self.assertIn(mv, (4, 5, 6))                              # south: toward the threatened civilian

    def test_tour_keeps_clear_of_the_grunt(self):
        mv, _ = sg.tour_move(PX, PY, [(PX + 80, PY)], [], [], (PX + 40, PY - 90))
        self.assertNotIn(mv, (1, 2, 8))                           # not toward the grunt

    def test_unreachable_when_every_civilian_has_a_hulk_on_it(self):
        self.assertEqual(sg.tour_move(PX, PY, [(200, 250)], [(205, 250)], [], None), (0, False))


class FireGuard(Base):
    def test_lane_through_the_grunt_is_blocked(self):
        self.assertTrue(sg.lane_hits(PX, PY, 3, [(520, 258)]))
        self.assertFalse(sg.lane_hits(PX, PY, 7, [(520, 258)]))
        self.assertFalse(sg.lane_hits(PX, PY, 3, [(520, 300)]))

    def test_guard_swaps_in_a_clear_lined_up_target_or_releases_fire(self):
        prot = [(520, 250)]
        fr, blk = sg.guard_fire(PX, PY, 3, prot, [(520, 250), (300, 60)])   # east is through the grunt; Enforcer is north
        self.assertEqual((fr, blk), (1, True))
        fr, blk = sg.guard_fire(PX, PY, 3, prot, [(520, 250), (400, 90)])   # nothing lined up elsewhere
        self.assertEqual((fr, blk), (0, True))
        self.assertEqual(sg.guard_fire(PX, PY, 7, prot, []), (7, False))


class BrainWiring(Base):
    def setUp(self):
        super().setUp()
        self.b = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)

    def tick(self, *others):
        return self.b._champion_action([P] + list(others))

    def test_no_fire_path_may_shoot_through_the_protected_grunt(self):
        cp.set_fire_alt(True, 400.0)
        cp.set_fireplan(True)
        brain_mod.FIRE_FALLBACK_REACH = 250.0
        brain_mod.FIRE_FALLBACK_AIM = 1
        scenes = [
            [GRUNT_FAR, S(420, 250, "Enforcer"), MOMMY],            # an enemy in front of the grunt, same lane
            [GRUNT_FAR, S(560, 250, "Enforcer"), MOMMY],            # an enemy behind it
            [GRUNT_FAR, S(300, 120, "Enforcer"), S(300, 90, "Tank"), MOMMY],
            [GRUNT_FAR, MOMMY, S(250, 250, "Hulk"), S(300, 100, "Enforcer")],
        ]
        for scene in scenes:
            self.b.reset()
            for _ in range(8):
                mv, fr = self.tick(*scene)
                if fr:
                    self.assertFalse(sg.lane_hits(PX, PY, fr, [(520, 250)]), (scene, mv, fr))
            self.assertEqual(self.b.spare.mode, 1)

    def test_hold_releases_fire_and_walks_to_the_civilian(self):
        for _ in range(sg.HOLD_DELAY + 2):
            mv, fr = self.tick(GRUNT_FAR, MOMMY)
        self.assertEqual(self.b.spare.mode, 2)
        self.assertEqual(fr, 0)
        self.assertIn(mv, (6, 7, 8))                                # west, toward the civilian

    def test_the_old_knob_still_works_and_new_wins_when_both_are_set(self):
        sg.SPARE = 0
        brain_mod.SAVE_GRUNT = 1
        self.tick(GRUNT_FAR, MOMMY)
        self.assertEqual(self.b.save_stats.get("ticks"), 1)
        self.assertEqual(self.b.spare.mode, 0)
        sg.SPARE = 1
        self.tick(GRUNT_FAR, MOMMY)
        self.assertEqual(self.b.save_stats.get("ticks"), 2)         # the new machine counts into the same dict
        self.assertEqual(self.b.spare.mode, 1)

    def test_avoid_r_flees_a_close_spared_grunt_like_any_grunt(self):
        scene = [S(PX + 90, PY, "Grunt"), S(300, 60, "Enforcer"), S(PX, PY + 200, "Mommy")]
        sg.AVOID_R = 130.0
        try:
            mv_on, _ = self.tick(*scene)
        finally:
            sg.AVOID_R = 0.0
        self.assertEqual(self.b.spare.mode, 1)
        self.assertIn("sp_avoid_moves", self.b.save_stats)
        self.assertNotIn(mv_on, (2, 3, 4))                       # never toward the grunt in the east

    def test_reset_clears_the_track(self):
        self.tick(GRUNT_FAR, MOMMY)
        self.assertIsNotNone(self.b.spare.pos)
        self.b.reset()
        self.assertIsNone(self.b.spare.pos)


if __name__ == "__main__":
    unittest.main()
