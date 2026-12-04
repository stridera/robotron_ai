"""Tests for the 2026-12 cruise-missile knobs (all OFF by default; the golden-hash test in
test_behaviour_knobs.py proves off = bit-identical): FSM_MISSILE_LANE_R / _LANE_W, FSM_MISSILE_FIRE_R,
FSM_MISSILE_STALL (+ _N, _R), VSEARCH_W_MISSILE, VSEARCH_THREAT_TICK_FIX.

    python -m unittest robotron_ai.tests.test_missile_knobs -v

Scenes are planner pixels (y down), the player at (300, 250); directions 1=N 2=NE 3=E 4=SE 5=S 6=SW 7=W 8=NW.
"""
import unittest

from .. import brain as brain_mod
from .. import knobs
from ..engine import clearance_planner as cp
from ..engine import missile_knobs as mk
from ..engine import robotron_fsm as fsm
from .test_behaviour_knobs import _all_off

P = (300.0, 250.0, "Player", 0.0, 0.0)


def _missile(x, y, vx=0.0, vy=0.0):
    return (x, y, "CruiseMissile", vx, vy)


def _off():
    _all_off()
    mk.LANE_R, mk.LANE_W, mk.LANE_GAP, mk.LANE_URGENT, mk.LANE_EMPTY = 0.0, 10.0, 0, 0.0, False
    cp.MISSILE_STRAIGHT = 0
    mk.STALL_TICKS, mk.STALL_N, mk.STALL_R = 0, 3, 150.0
    fsm.MISSILE_FIRE_R = 0.0
    cp.MISSILE_W = 1.6
    cp.THREAT_TICK_FIX = False
    cp.FIRE_TICK_FIX = False
    cp.THREAT_SCALE_INJECT = cp.FIRE_SCALE_INJECT = None


class Base(unittest.TestCase):
    def setUp(self):
        _off()
        self.b = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)

    def tearDown(self):
        _off()


class RegistryTest(unittest.TestCase):
    def test_registered_off_by_default(self):
        for k, d in (("FSM_MISSILE_LANE_R", "0"), ("FSM_MISSILE_FIRE_R", "0"), ("FSM_MISSILE_STALL", "0"),
                     ("VSEARCH_THREAT_TICK_FIX", "0"), ("FSM_MISSILE_LANE_W", "10"), ("FSM_MISSILE_STALL_N", "3"),
                     ("FSM_MISSILE_STALL_R", "150"), ("VSEARCH_W_MISSILE", "1.6"), ("FSM_MISSILE_LANE_GAP", "0"),
                     ("FSM_MISSILE_LANE_URGENT", "0"), ("FSM_MISSILE_LANE_EMPTY", "0"), ("VSEARCH_FIRE_TICK_FIX", "0"), ("VSEARCH_PLAYER_STEP_MULT", "1.0"), ("VSEARCH_MISSILE_STRAIGHT", "0")):
            self.assertEqual(knobs.REGISTRY[k][0], d)
        self.assertEqual((mk.LANE_R, mk.STALL_TICKS, fsm.MISSILE_FIRE_R, cp.MISSILE_W, cp.THREAT_TICK_FIX),
                         (0.0, 0, 0.0, 1.6, False))
        self.assertFalse(mk.active())


class LaneGeometryTest(unittest.TestCase):
    def test_lane_codes(self):
        self.assertEqual(mk.lane_code(100, 0, 10), 3)
        self.assertEqual(mk.lane_code(100, 8, 10), 3)
        self.assertEqual(mk.lane_code(100, 100, 10), 4)
        self.assertEqual(mk.lane_code(0, -80, 10), 1)
        self.assertEqual(mk.lane_code(-70, -75, 10), 8)
        self.assertEqual(mk.lane_code(-90, 5, 10), 7)

    def test_between_lanes_is_not_on_one(self):
        self.assertEqual(mk.lane_code(100, 20, 10), 0)         # 20 px off the E lane
        self.assertEqual(mk.lane_code(100, 20, 25), 3)         # a wider lane takes it

    def test_behind_the_lane_origin_never_counts(self):
        # (-100, 0) is on the W lane, not E: the E ray points away from it
        self.assertEqual(mk.lane_code(-100, 0, 10), 7)


class LaneFireTest(Base):
    def test_missile_on_a_lane_is_fired_at(self):
        self.assertEqual(mk.lane_fire([P, _missile(400, 254)], 300, 250, 5, r=120), 3)

    def test_unchanged_off_lane_beyond_radius_or_other_names(self):
        self.assertEqual(mk.lane_fire([P, _missile(400, 290)], 300, 250, 5, r=120), 5)     # 40 px off the lane
        self.assertEqual(mk.lane_fire([P, _missile(430, 250)], 300, 250, 5, r=120), 5)     # 130 px away
        self.assertEqual(mk.lane_fire([P, (400, 250, "Grunt", 0.0, 0.0)], 300, 250, 5, r=120), 5)
        self.assertEqual(mk.lane_fire([P], 300, 250, 5, r=120), 5)

    def test_nearest_on_lane_missile_wins(self):
        sp = [P, _missile(410, 250), _missile(300, 190)]       # E at 110 px, N at 60 px
        self.assertEqual(mk.lane_fire(sp, 300, 250, 7, r=120), 1)

    def test_aim_is_led_by_the_missile_velocity(self):
        # 100 px E, drifting south 56 px per tick: the shot arrives 100/56 ticks later, ~100 px south -> SE
        self.assertEqual(mk.lane_fire([P, _missile(400, 250, 0.0, 56.0)], 300, 250, 7, r=120), 4)
        self.assertEqual(mk.lane_fire([P, _missile(400, 250, 0.0, 0.0)], 300, 250, 7, r=120), 3)

    def test_brain_overrides_the_fsm_target_and_remembers_it_for_alternation(self):
        sp = [P, _missile(404, 254, -8.0, 0.0), (300.0, 330.0, "Grunt", 0.0, 0.0)]
        self.b.reset()
        _, fr = self.b._champion_action(sp)
        self.assertEqual(fr, 5)                                # off: the grunt 80 px south
        mk.LANE_R = 120.0
        self.b.reset()
        _, fr = self.b._champion_action(sp)
        self.assertEqual(fr, 3)
        self.assertEqual(cp.LAST_FIRE, 3)

    def test_exempt_from_fire_alternation(self):
        mk.LANE_R = 120.0
        cp.set_fire_alt(True, 400.0)
        sp = [P, _missile(404, 254, -8.0, 0.0), (300.0, 330.0, "Grunt", 0.0, 0.0), (180.0, 250.0, "Grunt", 0.0, 0.0)]
        self.b.reset()
        for _ in range(3):                                     # every tick the lane is fired, never alternated away
            self.assertEqual(self.b._champion_action(sp)[1], 3)

    def test_urgent_hostile_nearby_blocks_the_override(self):
        sp = [P, _missile(404, 254, -8.0, 0.0), (300.0, 330.0, "Grunt", 0.0, 0.0)]
        self.assertEqual(mk.lane_fire(sp, 300, 250, 5, r=120, urgent=0), 3)
        self.assertEqual(mk.lane_fire(sp, 300, 250, 5, r=120, urgent=100), 5)        # grunt 80 px away
        self.assertEqual(mk.lane_fire(sp, 300, 250, 5, r=120, urgent=60), 3)
        hulk = [P, _missile(404, 254, -8.0, 0.0), (300.0, 270.0, "Hulk", 0.0, 0.0)]
        self.assertEqual(mk.lane_fire(hulk, 300, 250, 5, r=120, urgent=100), 3)      # hulks and electrodes are not "urgent"

    def test_gap_lets_the_normal_fire_logic_have_the_ticks_between_overrides(self):
        mk.LANE_R, mk.LANE_GAP = 120.0, 1
        sp = [P, _missile(404, 254, -8.0, 0.0), (300.0, 330.0, "Grunt", 0.0, 0.0)]
        self.b.reset()
        fires = [self.b._champion_action(sp)[1] for _ in range(4)]
        self.assertEqual(fires[0], 3)
        self.assertNotEqual(fires[1], 3)                       # the gap tick: the grunt's lane (or the alternation)
        self.assertEqual(fires[2], 3)
        self.assertEqual(self.b.save_stats["mk_lane_fires"], 2)

    def test_empty_only_replaces_a_shot_that_meets_nothing(self):
        sp = [P, _missile(404, 254, -8.0, 0.0), (300.0, 330.0, "Grunt", 0.0, 0.0), (150.0, 250.0, "Mommy", 0.0, 0.0)]
        self.assertEqual(mk.lane_fire(sp, 300, 250, 5, r=120, empty=True), 5)      # S lane holds the grunt: keep it
        self.assertEqual(mk.lane_fire(sp, 300, 250, 1, r=120, empty=True), 3)      # N lane is empty: take the missile
        self.assertEqual(mk.lane_fire(sp, 300, 250, 7, r=120, empty=True), 3)      # only a civilian on W: not a useful shot
        self.assertEqual(mk.lane_fire(sp, 300, 250, 0, r=120, empty=True), 3)      # no fire at all

    def test_save_hold_still_releases_fire(self):
        mk.LANE_R = 120.0
        brain_mod.SAVE_GRUNT = 1
        sp = [P, _missile(404, 254, -8.0, 0.0), (300.0, 380.0, "Grunt", 0.0, 0.0), (500.0, 250.0, "Mommy", 0.0, 0.0)]
        self.b.reset()
        self.assertEqual(self.b._champion_action(sp)[1], 0)


class MissileFireTierTest(Base):
    def test_off_a_missile_beyond_104px_is_not_shot_by_the_fsm(self):
        self.assertEqual(fsm.chooseOutputs([(300, 250, "Player"), (430, 250, "CruiseMissile")]), [0, 0])

    def test_wider_tier_shoots_it(self):
        fsm.MISSILE_FIRE_R = 150.0
        self.assertEqual(fsm.chooseOutputs([(300, 250, "Player"), (430, 250, "CruiseMissile")])[1], 3)
        self.assertEqual(fsm.chooseOutputs([(300, 250, "Player"), (470, 250, "CruiseMissile")])[1], 0)   # 170 px

    def test_other_projectiles_are_not_widened(self):
        fsm.MISSILE_FIRE_R = 150.0
        self.assertEqual(fsm.chooseOutputs([(300, 250, "Player"), (430, 250, "EnforcerBullet")])[1], 0)

    def test_a_closer_projectile_tier_target_keeps_priority(self):
        fsm.MISSILE_FIRE_R = 150.0
        out = fsm.chooseOutputs([(300, 250, "Player"), (430, 250, "CruiseMissile"), (300, 330, "EnforcerBullet")])
        self.assertEqual(out[1], 5)


class StallTest(Base):
    DXY = cp.DXY
    BOUNDS = (cp.PX_MIN, cp.PX_MAX, cp.PY_MIN, cp.PY_MAX)

    def swarm(self, n=3, x=380.0):
        return [P] + [_missile(x, 250.0 + 10 * i) for i in range(n)]

    def stalled_state(self, xy=(300.0, 250.0)):
        st = mk.StallState()
        for _ in range(9):
            st.push(xy)
        return st

    def clr(self, free=(2, 4)):
        return [50.0 if d in free else 5.0 for d in range(1, 9)]

    def test_commits_to_the_best_free_heading_then_holds_then_releases(self):
        st = self.stalled_state()
        out = st.adjust(self.swarm(), 300.0, 250.0, 7, self.clr((3, 4)), 21.0, self.DXY, self.BOUNDS, ticks=3)
        self.assertEqual(out, 4)                               # diagonal beats the equally clear E
        self.assertEqual(st.adjust(self.swarm(), 301.0, 251.0, 7, self.clr((3, 4)), 21.0, self.DXY, self.BOUNDS), 4)
        self.assertEqual(st.adjust(self.swarm(), 302.0, 252.0, 7, self.clr((3, 4)), 21.0, self.DXY, self.BOUNDS), 4)
        # commitment over (and the bot is "stalled" only by the history, which we refill moving): back to the planner
        st2 = mk.StallState()
        self.assertEqual(st2.adjust(self.swarm(), 302.0, 252.0, 7, self.clr((3, 4)), 21.0, self.DXY, self.BOUNDS), 7)

    def test_commitment_ends_early_when_the_heading_stops_being_free(self):
        st = self.stalled_state()
        st.adjust(self.swarm(), 300.0, 250.0, 7, self.clr((4,)), 21.0, self.DXY, self.BOUNDS, ticks=3)
        out = st.adjust(self.swarm(), 301.0, 251.0, 7, self.clr(()), 21.0, self.DXY, self.BOUNDS)
        self.assertEqual(out, 7)
        self.assertEqual((st.hold, st.stats["released"]), (0, 1))

    def test_not_stalled_when_it_moved(self):
        st = mk.StallState()
        for i in range(9):
            st.push((300.0 + 6 * i, 250.0))                    # 48 px in 8 ticks
        self.assertEqual(st.adjust(self.swarm(), 348.0, 250.0, 7, self.clr(), 21.0, self.DXY, self.BOUNDS), 7)

    def test_needs_the_history_before_it_can_call_a_stall(self):
        st = mk.StallState()
        for _ in range(5):
            st.push((300.0, 250.0))
        self.assertEqual(st.adjust(self.swarm(), 300.0, 250.0, 7, self.clr(), 21.0, self.DXY, self.BOUNDS), 7)

    def test_needs_three_missiles_with_the_nearest_within_150px(self):
        st = self.stalled_state()
        self.assertEqual(st.adjust(self.swarm(n=2), 300.0, 250.0, 7, self.clr(), 21.0, self.DXY, self.BOUNDS), 7)
        self.assertEqual(st.adjust(self.swarm(n=3, x=470.0), 300.0, 250.0, 7, self.clr(), 21.0, self.DXY, self.BOUNDS), 7)
        self.assertEqual(st.adjust(self.swarm(n=3, x=430.0), 300.0, 250.0, 7, self.clr(), 21.0, self.DXY, self.BOUNDS), 2)

    def test_no_free_heading_leaves_the_move_alone(self):
        st = self.stalled_state()
        self.assertEqual(st.adjust(self.swarm(), 300.0, 250.0, 7, self.clr(()), 21.0, self.DXY, self.BOUNDS), 7)
        self.assertEqual(st.stats["no_free"], 1)

    def test_a_heading_into_the_wall_is_not_free(self):
        st = self.stalled_state((640.0, 250.0))
        near = [P, _missile(560, 250), _missile(560, 270), _missile(560, 230)]
        out = st.adjust(near, 640.0, 250.0, 7, self.clr((2, 3, 4)), 21.0, self.DXY, self.BOUNDS)
        self.assertEqual(out, 7)                               # NE, E and SE all run into the right wall (655) within 3 steps
        out = st.adjust(near, 640.0, 250.0, 7, self.clr((2, 8)), 21.0, self.DXY, self.BOUNDS)
        self.assertEqual(out, 8)

    def test_no_threats_no_action_and_reset_clears(self):
        st = self.stalled_state()
        self.assertEqual(st.adjust(self.swarm(), 300.0, 250.0, 7, None, 21.0, self.DXY, self.BOUNDS), 7)
        st.hold, st.heading = 2, 4
        st.reset()
        self.assertEqual((st.hold, len(st.pos)), (0, 0))

    def test_brain_end_to_end(self):
        """Nine ticks standing still in a missile swarm, then the knob commits to a heading."""
        mk.STALL_TICKS = 3
        b = self.b
        b.reset()
        sprites = [P, _missile(380, 250), _missile(380, 270), _missile(380, 230)]
        moves = []
        for _ in range(12):
            b.decide((300.0, 250.0), [(s[0], s[1], s[2]) for s in sprites[1:]])
            moves.append(b.last_mv)
        self.assertEqual(len(b.mk.pos), 9)
        self.assertGreaterEqual(b.mk.stats["stalls"], 1)

    def test_brain_reset_clears_the_history(self):
        mk.STALL_TICKS = 3
        self.b.decide((300.0, 250.0), [])
        self.assertEqual(len(self.b.mk.pos), 1)
        self.b.reset()
        self.assertEqual(len(self.b.mk.pos), 0)

    def test_off_nothing_is_recorded(self):
        self.b.decide((300.0, 250.0), [])
        self.assertEqual(len(self.b.mk.pos), 0)


class ModelKnobsTest(Base):
    def test_missile_weight_scales_the_modelled_danger(self):
        w0 = cp._classify_threat("CruiseMissile", 8.0, 0.0)[0]
        cp.MISSILE_W = 2.4
        self.assertEqual((w0, cp._classify_threat("CruiseMissile", 8.0, 0.0)[0]), (1.6, 2.4))

    def test_tick_fix_changes_nothing_at_scale_one_and_speeds_threats_below_it(self):
        sp = [P, _missile(400, 250, -10.0, 0.0), (300.0, 150.0, "Grunt", 0.0, 0.0)]
        out = {}
        for k in (1.0, 0.86):
            cp.set_tick_scale(k)
            for fix in (False, True):
                cp.THREAT_TICK_FIX = fix
                cp._clearance_search_impl(sp, 3, 3)
                out[(k, fix)] = list(cp.LAST_CLR)
        cp.set_tick_scale(1.0)
        self.assertEqual(out[(1.0, False)], out[(1.0, True)])
        self.assertNotEqual(out[(0.86, False)], out[(0.86, True)])
        # at k < 1 the fix makes the chasing missile faster -> running away from it (W) is less clear than before
        self.assertLess(out[(0.86, True)][6], out[(0.86, False)][6])

    def test_straight_missile_flies_on_before_it_chases(self):
        # missile 100 px E moving N at 10 px/tick; the player runs E past it. Chasing, it veers toward the player;
        # straight, it keeps going north, so the planner sees more clearance on the heading that crosses its path.
        sp = [P, _missile(400, 250, 0.0, -10.0)]
        cp._clearance_search_impl(sp, 3, 3)
        base = list(cp.LAST_CLR)
        cp.MISSILE_STRAIGHT = 4
        cp._clearance_search_impl(sp, 3, 3)
        self.assertNotEqual(base, list(cp.LAST_CLR))
        cp.MISSILE_STRAIGHT = 0
        cp._clearance_search_impl(sp, 3, 3)
        self.assertEqual(base, list(cp.LAST_CLR))                       # off is off

    def test_straight_ignores_missiles_without_a_velocity_estimate(self):
        sp = [P, _missile(400, 250, 0.0, 0.0)]
        cp._clearance_search_impl(sp, 3, 3)
        base = list(cp.LAST_CLR)
        cp.MISSILE_STRAIGHT = 4
        cp._clearance_search_impl(sp, 3, 3)
        self.assertEqual(base, list(cp.LAST_CLR))

    def test_threat_injection_commits_the_console_error_in_a_k1_lab(self):
        sp = [P, _missile(400, 250, -10.0, 0.0), (300.0, 150.0, "Grunt", 0.0, 0.0)]
        cp._clearance_search_impl(sp, 3, 3)
        base = list(cp.LAST_CLR)
        cp.THREAT_SCALE_INJECT = 0.864                         # lab k = 1: threats x 0.864 against a correct player
        cp._clearance_search_impl(sp, 3, 3)
        inj = list(cp.LAST_CLR)
        self.assertNotEqual(base, inj)
        cp.set_tick_scale(0.864)                                # the same sim as the real console error at k = 0.864 ...
        cp.THREAT_SCALE_INJECT = None
        cp._clearance_search_impl(sp, 3, 3)
        self.assertEqual(len(cp.LAST_CLR), 8)
        cp.set_tick_scale(1.0)
        cp.THREAT_SCALE_INJECT = 1.0                            # injection 1.0 = off
        cp._clearance_search_impl(sp, 3, 3)
        self.assertEqual(base, list(cp.LAST_CLR))

    def test_injection_is_overridden_by_the_fix(self):
        sp = [P, _missile(400, 250, -10.0, 0.0)]
        cp._clearance_search_impl(sp, 3, 3)
        base = list(cp.LAST_CLR)
        cp.THREAT_SCALE_INJECT = 0.7
        cp.THREAT_TICK_FIX = True
        cp._clearance_search_impl(sp, 3, 3)
        self.assertEqual(base, list(cp.LAST_CLR))

    def test_fire_side_units(self):
        b = self.b
        b.last_mv = 3
        cp.set_tick_scale(0.864)
        try:
            vx_today = b._player_vel()[0]                      # px per NOMINAL tick: DXY / k
            self.assertAlmostEqual(vx_today, 9.5, places=6)
            cp.FIRE_TICK_FIX = True
            self.assertAlmostEqual(b._player_vel()[0], 9.5 * 0.864, places=6)     # per decision tick
            self.assertAlmostEqual(b._laser_ppt(), brain_mod.LASER_PX_PER_TICK * 0.864)
            self.assertEqual(cp.fire_k(), 1.0)
        finally:
            cp.set_tick_scale(1.0)
        cp.FIRE_TICK_FIX = False
        self.assertEqual(b._laser_ppt(), brain_mod.LASER_PX_PER_TICK)
        cp.FIRE_SCALE_INJECT = 0.864                            # lab k = 1: console-like errors
        self.assertAlmostEqual(b._player_vel()[0], 9.5 / 0.864, places=6)
        self.assertAlmostEqual(b._laser_ppt(), brain_mod.LASER_PX_PER_TICK / 0.864)

    def test_player_step_mult_applies_only_when_the_scale_adapts(self):
        self.assertEqual(cp.PLAYER_STEP_MULT, 1.0)
        base = cp.DXY[3][0]
        cp.PLAYER_STEP_MULT = 1.08
        try:
            cp.set_tick_scale(1.0)
            self.assertEqual(cp.DXY[3][0], base)               # k = 1 (the lab): untouched
            cp.set_tick_scale(0.864)
            self.assertAlmostEqual(cp.DXY[3][0], 9.5 * 0.864 * 1.08, places=6)
        finally:
            cp.PLAYER_STEP_MULT = 1.0
            cp.set_tick_scale(0.5)
            cp.set_tick_scale(1.0)
        self.assertAlmostEqual(cp.DXY[3][0], 9.5, places=6)

    def test_last_clr_is_none_without_threats(self):
        cp._clearance_search_impl([P], 3, 3)
        self.assertIsNone(cp.LAST_CLR)


if __name__ == "__main__":
    unittest.main()
