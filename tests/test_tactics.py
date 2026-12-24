"""Tests for the 2026-12-23 default-off knobs (engine/tactics.py and their planner / FSM / brain wiring):
FSM_ELEC_EXTENTS, FSM_HULK_CLUSTER(_FAM), FSM_FAM_CLUSTER, FSM_ENDGAME_FOCUS, FSM_MIKEY_LAST.

Run from the package's parent directory:
    python -m unittest robotron_ai.tests.test_tactics -v

Scenes are planner pixels (y down), the player is at (300, 250); sprites are (x, y, name, vx, vy).
"""
import unittest

from .. import brain as brain_mod
from .. import knobs
from ..engine import clearance_planner as cp
from ..engine import robotron_fsm as fsm
from ..engine import tactics as tk
from .test_behaviour_knobs import GOLDEN, _all_off, _golden_run

PX, PY = 300.0, 250.0
P = (PX, PY, "Player", 0.0, 0.0)
NAMES = ("ELEC_EXTENTS", "FAM_CLUSTER", "HULK_CLUSTER_FAM", "HULK_CLUSTER_R", "ENDGAME_FOCUS",
         "MIKEY_LAST", "MIKEY_LAST_BRAINS")


def S(x, y, name, vx=0.0, vy=0.0):
    return (float(x), float(y), name, float(vx), float(vy))


class Base(unittest.TestCase):
    def setUp(self):
        _all_off()
        self.saved = {n: getattr(tk, n) for n in NAMES}
        self.hc = cp.HULK_CLUSTER
        self.stats = {}
        self.t = tk.Tactics(self.stats)

    def tearDown(self):
        for n, v in self.saved.items():
            setattr(tk, n, v)
        cp.set_hulk_cluster(self.hc)
        cp.ELEC_EXCESS = fsm.ELEC_EXCESS = fsm.FOCUS = None
        _all_off()

    def up(self, others, wave=None, sel=None):
        return self.t.update(PX, PY, list(others), list(others if sel is None else sel), wave)


class OffByDefault(Base):
    def test_registered_and_off(self):
        for k in ("FSM_ELEC_EXTENTS", "FSM_HULK_CLUSTER", "FSM_HULK_CLUSTER_FAM", "FSM_FAM_CLUSTER",
                  "FSM_ENDGAME_FOCUS", "FSM_MIKEY_LAST"):
            self.assertEqual(knobs.REGISTRY[k][0], "0", k)
        self.assertEqual((tk.ELEC_EXTENTS, tk.FAM_CLUSTER, tk.ENDGAME_FOCUS, tk.MIKEY_LAST, cp.HULK_CLUSTER),
                         (0, 0, 0, 0, 0))
        self.assertFalse(tk.active())
        self.assertIsNone(tk.elec_excess(10))

    def test_golden_run_is_unchanged_with_and_without_a_wave_number(self):
        for use_coaster in (True, False):
            _all_off()
            self.assertEqual(_golden_run(use_coaster), GOLDEN[use_coaster])
        for wave in (None, 5, 10, 25):
            _all_off()
            b = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
            b.set_wave(wave)
            b._champion_action([P, S(340, 250, "Electrode"), S(200, 250, "Mikey"), S(100, 100, "Brain")])
            self.assertEqual(b.save_stats, {})
            self.assertIsNone(cp.ELEC_EXCESS)
            self.assertIsNone(fsm.FOCUS)

    def test_set_wave_unknown(self):
        b = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
        for w in (None, 0, -1):
            b.set_wave(w)
            self.assertIsNone(b.wave)


class ElectrodeExtents(Base):
    def setUp(self):
        super().setUp()
        tk.ELEC_EXTENTS = 1.0

    def test_shapes_by_wave(self):
        self.assertEqual(tk.elec_excess(10), (9.5, 0.0))       # 18x7: 4 ROM px more on each side in x
        self.assertEqual(tk.elec_excess(40), (9.5, 0.0))
        hx, hy = tk.elec_excess(8)                             # 10x10: half a ROM px in y
        self.assertEqual(hx, 0.0)
        self.assertAlmostEqual(hy, 1.15)
        for w in (None, 1, 5, 9, 11, 25, 39):                  # standard or narrower: nothing
            self.assertIsNone(tk.elec_excess(w), w)

    def test_planner_sees_a_wide_electrode_closer_and_leaves_other_threats_alone(self):
        sprites = [P, S(345, 250, "Electrode"), S(100, 100, "Grunt")]

        def clearances(excess):
            cp.ELEC_EXCESS = excess
            cp.clearance_search(sprites, 3, 3)
            return list(cp.LAST_CLR)
        plain, wide = clearances(None), clearances((9.5, 0.0))
        self.assertLess(wide[2], plain[2])                     # heading E, toward the electrode
        for x, y in zip(clearances((0.0, 0.0)), plain):
            self.assertAlmostEqual(x, y, places=9)
        sprites = [P, S(345, 250, "Hulk")]
        self.assertEqual(clearances((9.5, 0.0)), clearances(None))

    def test_fsm_obstacle_distance(self):
        b = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
        scene = [P, S(355, 250, "Electrode")]                  # 55 px: outside the evolved ADJACENT (50.8)
        b.set_wave(1)
        mv_std, _ = b._champion_action(scene)
        b.set_wave(10)                                         # flee it
        mv_wide, _ = b._champion_action(scene)                 # edge 45 px away
        self.assertEqual(mv_wide, 7)
        self.assertNotEqual(mv_std, 7)

    def test_centre_shift_by_wave(self):
        self.assertEqual(tk.elec_shift(10), (9.5, -2.3))       # 18x7 against 10x9: 4 ROM px right, 1 up
        self.assertEqual(tk.elec_shift(5), (-4.75, 0.0))       # 6x9
        dx, dy = tk.elec_shift(8)                              # 10x10
        self.assertEqual(dx, 0.0)
        self.assertAlmostEqual(dy, 1.15)
        for w in (None, 0, 1, 9, 11, 39):
            self.assertIsNone(tk.elec_shift(w), w)
        tk.ELEC_EXTENTS = 0.0
        self.assertIsNone(tk.elec_shift(10))
        tk.ELEC_EXTENTS = 1.5                                  # k scales the solid part, not the position
        self.assertEqual(tk.elec_shift(10), (9.5, -2.3))

    def _seen(self, wave, centred=False, blind_first=False):
        """The sprites decide() hands the champion for one electrode and one grunt."""
        b = brain_mod.ChampionBrain(lag_ticks=0.7, player_lead_ticks=0.0)
        b.set_wave(wave)
        b.elec_centred = centred
        seen = []
        b._champion_action = lambda sprites: (seen.append(sprites), (3, 3))[1]
        ents = [(400.0, 250.0, "Electrode"), (100.0, 100.0, "Grunt")]
        if blind_first:
            b.blind_tick(ents)
        b.decide((300.0, 250.0), ents)
        b.decide((300.0, 250.0), ents)
        return {s[2]: s for s in seen[-1]}

    def test_decide_moves_only_the_electrode_and_adds_no_velocity(self):
        for blind in (False, True):
            got = self._seen(10, blind_first=blind)
            self.assertEqual(got["Electrode"], (409.5, 247.7, "Electrode", 0.0, 0.0))
            self.assertEqual(got["Grunt"][:2], (100.0, 100.0))

    def test_no_shift_off_unknown_standard_or_already_centred(self):
        plain = (400.0, 250.0, "Electrode", 0.0, 0.0)
        for kw in (dict(wave=None), dict(wave=1), dict(wave=10, centred=True)):
            self.assertEqual(self._seen(**kw)["Electrode"], plain, kw)
        tk.ELEC_EXTENTS = 0.0
        self.assertEqual(self._seen(10)["Electrode"], plain)

    def test_a_wave_becoming_known_leaves_the_tracker_alone(self):
        b = brain_mod.ChampionBrain(lag_ticks=0.7, player_lead_ticks=0.0)
        seen = []
        b._champion_action = lambda sprites: (seen.append(sprites), (3, 3))[1]
        for wave in (None, 10, None, 10):
            b.set_wave(wave)
            b.decide((300.0, 250.0), [(400.0, 250.0, "Electrode")])
        self.assertEqual([s[1][3:] for s in seen], [(0.0, 0.0)] * 4)
        self.assertEqual([s[1][0] for s in seen], [400.0, 409.5, 400.0, 409.5])


class HulkCluster(Base):
    HULKS = [S(370, 230, "Hulk"), S(370, 270, "Hulk")]

    def veto(self, sprites, mv=3, r=70.0):
        cp.set_hulk_cluster(r)
        return cp.clearance_search(sprites, mv, 3)[0]

    def test_vetoes_a_heading_into_two_hulks(self):
        cp.set_margins(5, 3)                                   # hulks ~73 px off: the FSM heading is "safe"
        cp.HC_STATS.update(veto=0, blocked=0)
        mv = self.veto([P] + self.HULKS)
        self.assertNotIn(mv, (3,))
        self.assertEqual(cp.HC_STATS["veto"], 1)

    def test_one_hulk_or_already_inside_is_left_alone(self):
        cp.set_margins(5, 3)
        self.assertEqual(self.veto([P, self.HULKS[0]]), 3)
        self.assertEqual(self.veto([P, S(330, 230, "Hulk"), S(330, 270, "Hulk")], mv=7), 7)

    def test_family_path(self):
        hulks = [(370.0, 230.0), (370.0, 270.0)]
        self.assertTrue(tk.path_enters_cluster(300, 250, 480, 250, hulks, 70))
        self.assertFalse(tk.path_enters_cluster(300, 250, 120, 250, hulks, 70))
        tk.HULK_CLUSTER_FAM, tk.HULK_CLUSTER_R = 1, 70.0
        behind, free = S(480, 250, "Mommy"), S(100, 250, "Daddy")
        sel, _ = self.up([behind, free] + self.HULKS)
        self.assertNotIn(behind, sel)
        self.assertIn(free, sel)


class FamilyCluster(Base):
    NEAR = S(200, 250, "Mommy")                                          # 100 px west
    GROUP = [S(430, 250, "Daddy"), S(450, 280, "Daddy"), S(450, 220, "Mikey")]   # 130 px east

    def test_prefers_the_group_within_the_ratio(self):
        tk.FAM_CLUSTER = 2
        sel, _ = self.up([self.NEAR] + self.GROUP)
        self.assertEqual(sel, [self.GROUP[0]])
        self.assertEqual(self.stats["tk_fc_redirect"], 1)

    def test_too_far_or_too_small_keeps_the_nearest(self):
        tk.FAM_CLUSTER = 2
        far = [S(x + 100, y, n) for x, y, n, _, _ in self.GROUP]
        sel, _ = self.up([self.NEAR] + far)
        self.assertIn(self.NEAR, sel)
        self.t.reset()
        sel, _ = self.up([self.NEAR] + self.GROUP[:2])
        self.assertIn(self.NEAR, sel)

    def test_hysteresis_and_dropout(self):
        tk.FAM_CLUSTER = 2
        self.up([self.NEAR] + self.GROUP)
        nearer = S(212, 250, "Mommy")                    # 88 px: 130 > 1.5 x 88 but within the keep band
        for _ in range(3):
            sel, _ = self.up([nearer] + self.GROUP)
            self.assertEqual(sel, [self.GROUP[0]])
        sel, _ = self.up([nearer] + self.GROUP[1:])      # the target is missed for a tick: still headed for
        self.assertIn((430.0, 250.0, "Daddy", 0.0, 0.0), sel)
        self.assertNotIn(nearer, sel)

    def test_brain_wave_only_variant(self):
        tk.FAM_CLUSTER = 1
        for wave in (None, 4):
            self.t.reset()
            sel, _ = self.up([self.NEAR] + self.GROUP, wave=wave)
            self.assertIn(self.NEAR, sel)
        self.t.reset()
        sel, _ = self.up([self.NEAR] + self.GROUP, wave=5)
        self.assertEqual(sel, [self.GROUP[0]])


class EndgameFocus(Base):
    def setUp(self):
        super().setUp()
        tk.ENDGAME_FOCUS = 6

    def test_hunts_the_spawner_and_hides_far_civilians(self):
        civ, quark = S(100, 250, "Mommy"), S(560, 250, "Quark")
        sel, focus = self.up([civ, quark, S(500, 100, "Grunt")])
        self.assertEqual(focus, (560.0, 250.0))
        self.assertNotIn(civ, sel)
        close = S(320, 250, "Daddy")
        sel, _ = self.up([close, quark])
        self.assertIn(close, sel)

    def test_not_with_many_civilians_many_killables_or_no_target(self):
        civs = [S(100, 100 + 60 * i, "Mommy") for i in range(3)]
        self.assertIsNone(self.up(civs + [S(560, 250, "Quark")])[1])
        self.t.reset()
        self.assertIsNone(self.up([S(560, 40 + 40 * i, "Grunt") for i in range(7)] + [S(560, 450, "Brain")])[1])
        self.t.reset()
        self.assertIsNone(self.up([S(560, 250, "Grunt")])[1])

    def test_fsm_walks_to_the_focus(self):
        b = brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)
        b.set_wave(7)
        mv, fr = b._champion_action([P, S(60, 250, "Mommy"), S(560, 250, "Brain")])
        self.assertEqual((mv, fr), (3, 3))


class MikeyLast(Base):
    MOMMIES = [S(100, 100, "Mommy"), S(120, 400, "Mommy"), S(150, 200, "Mommy")]

    def setUp(self):
        super().setUp()
        tk.MIKEY_LAST, tk.MIKEY_LAST_BRAINS = 1, 1

    def brains(self, tx, ty, t):
        """Four brains stepping one px per axis (in planner px) toward (tx, ty)."""
        out = []
        for bx, by in ((500, 80), (520, 420), (60, 440), (600, 250), (250, 450), (30, 250)):
            walk = lambda a, b: a + max(-2.4 * t, min(2.4 * t, b - a))     # noqa: E731
            out.append(S(walk(bx, tx), walk(by, ty), "Brain"))
        return out

    def test_lone_mikey_is_left_until_the_others_are_collected(self):
        mikey = S(350, 250, "Mikey")
        for t in range(10):
            sel, _ = self.up([mikey] + self.MOMMIES + self.brains(350, 250, t), wave=5)
        self.assertNotIn(mikey, sel)
        self.assertIsNotNone(self.t.marked)
        self.assertEqual(self.stats["tk_ml_marked"], 1)
        for t in range(10, 20):
            sel, _ = self.up([mikey] + self.brains(350, 250, t), wave=5)
        self.assertIn(mikey, sel)                              # only one left

    def test_the_mikey_the_brains_walk_to(self):
        a, b = S(350, 250, "Mikey"), S(100, 60, "Mikey")
        for t in range(30):
            sel, _ = self.up([a, b] + self.brains(100, 60, t), wave=15)
        self.assertEqual((self.t.marked.x, self.t.marked.y), (100.0, 60.0))
        self.assertNotIn(b, sel)
        self.assertIn(a, sel)

    def test_gone_mikey_ends_it_for_the_wave(self):
        mikey = S(350, 250, "Mikey")
        for t in range(10):
            self.up([mikey] + self.MOMMIES + self.brains(350, 250, t), wave=5)
        for t in range(10, 10 + tk.FAM_TTL + 2):
            self.up(self.MOMMIES + self.brains(350, 250, t), wave=5)
        self.assertTrue(self.t.marked_done)
        other = S(400, 100, "Mikey")
        sel, _ = self.up([other] + self.MOMMIES + self.brains(400, 100, 30), wave=5)
        self.assertIn(other, sel)

    def test_off_on_other_waves_unknown_wave_and_without_brains(self):
        mikey = S(350, 250, "Mikey")
        for wave in (None, 4, 7):
            self.t.reset()
            sel, _ = self.up([mikey] + self.MOMMIES + self.brains(350, 250, 0), wave=wave)
            self.assertIn(mikey, sel)
        self.t.reset()
        sel, _ = self.up([mikey] + self.MOMMIES, wave=5)
        self.assertIn(mikey, sel)


class LabShapeTable(Base):
    def test_lab_copy_of_the_shape_table_matches(self):
        import os
        import re
        src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "tools", "mamelab", "mame_lab_pkg.py"), encoding="utf-8").read()
        m = re.search(r"ELEC_SHAPE = (\(\(.*\)\))", src)
        self.assertEqual(eval(m.group(1)), tk.ELEC_SHAPE)
        # the lab's own shift (LAB_ELEC_CENTRE=1) stands in for the brain's: never both
        self.assertIn("brain.elec_centred = ELEC_CENTRE", src)


if __name__ == "__main__":
    unittest.main()
