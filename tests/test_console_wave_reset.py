"""Console-only fix (round 24): the console loop (harness.play_vision_game) never called brain.reset() on a wave
change or a death, so the per-wave state of default-off knobs (FSM_SWARM_EVADE_WAVE_NG's grunt latch, evade heading
memory, missile-stall history, spare/save-grunt state, wall-leave dwell, anti-dither heading) latched on the first
big wave and stayed for the rest of the game. ChampionBrain.reset_knob_state() clears exactly that state, and
harness.console_knob_resets() calls it from the bookkeeper's debounced wave / death count.

  (a) the swarm gate closes after reset_knob_state(new_wave=True) and stays latched without it (the bug)
  (b) knobs off: calling reset_knob_state at arbitrary ticks never changes a (move, fire) decision
  (c) play_vision_game really calls the hook: wave change -> new_wave=True, death -> new_wave=False, and a real
      brain's latch is cleared through the loop, driven with stub perception / controller / bookkeeper
  (d) the same hook passes the wave to brain.set_wave() for the wave-dependent knobs, and None whenever the wave is
      unknown, contradicted by the latest HUD read (misread, stuck or late bookkeeper) or the game is over

    python -m unittest robotron_ai.tests.test_console_wave_reset -v
"""
import random
import unittest

from .. import brain as brain_mod
from .. import harness
from ..engine import clearance_planner as cp
from ..engine import grunt_open as go
from ..engine import tactics as tk
from ..perception import Observation
from . import test_behaviour_knobs as tb
from . import test_grunt_open as tg
from .test_trace import FakeBookkeeper, FakeController, FakePerception, _frame

P = tg.P


def _brain():
    return brain_mod.ChampionBrain(lag_ticks=0.0, player_lead_ticks=0.0)


class GateResetTest(unittest.TestCase):
    def setUp(self):
        tb._all_off()
        tg._off()
        go.configure(SWARM_EVADE=4, SWARM_EVADE_R=150.0, SWARM_EVADE_MODE=1, SWARM_EVADE_H=8,
                     SWARM_EVADE_WAVE_NG=50)

    def tearDown(self):
        tg._off()
        tb._all_off()

    def _evades(self, b, n):
        b._champion_action([P] + tg.crowd(n))
        return b.breakout.mode == 2

    def test_reset_closes_the_gate_for_the_next_wave(self):
        b = _brain()
        self.assertTrue(self._evades(b, 70))               # wave 9: 70 grunts, the latch sets
        self.assertEqual(b.breakout.wave_max, 70)
        b.reset_knob_state(new_wave=True)                  # what the console loop now does on a wave change
        self.assertEqual(b.breakout.wave_max, 0)
        self.assertFalse(self._evades(b, 35))              # wave 10: an ordinary wave, the evade does not act
        self.assertEqual(b.breakout.wave_max, 35)

    def test_without_the_reset_the_gate_stays_open(self):
        b = _brain()
        self.assertTrue(self._evades(b, 70))
        self.assertTrue(self._evades(b, 35))               # the console bug: the latch from wave 9 is still on
        self.assertEqual(b.breakout.wave_max, 70)

    def test_death_keeps_the_latch_but_clears_the_heading_memory(self):
        b = _brain()
        self.assertTrue(self._evades(b, 70))
        b.breakout.cool, b.breakout.prev = 3, 5
        b.reset_knob_state(new_wave=False)
        self.assertEqual(b.breakout.wave_max, 70)
        self.assertEqual((b.breakout.cool, b.breakout.prev, b.breakout.active), (0, 0, False))
        self.assertTrue(self._evades(b, 40))

    def test_clears_every_knob_owned_object_and_nothing_else(self):
        b = _brain()
        b.vt.velocities([(10.0, 10.0, "Grunt")])
        b.vt.velocities([(14.0, 10.0, "Grunt")])
        b.last_mv = 3
        before = (dict(b.vt.__dict__), b.last_mv, b.coaster.__dict__ if b.coaster is not None else None)
        b.mk.pos.append((1.0, 2.0))
        b.mk.hold = 4
        b.save_used, b.save_locked, b.save_active, b.save_mode_prev = 9.0, True, True, 1
        cp._wall_dwell, cp._wall_leaving, cp.LAST_MV = 7, True, 5
        b.reset_knob_state(new_wave=True)
        self.assertEqual((len(b.mk.pos), b.mk.hold), (0, 0))
        self.assertEqual((b.save_used, b.save_locked, b.save_active, b.save_mode_prev), (0.0, False, False, 0))
        self.assertEqual((cp._wall_dwell, cp._wall_leaving, cp.LAST_MV), (0, False, 0))
        self.assertEqual((b.vt.__dict__, b.last_mv, b.coaster.__dict__ if b.coaster is not None else None), before)


class KnobsOffIdenticalTest(unittest.TestCase):
    """Golden-style: with every knob off, the reset method may not move a single decision."""

    def setUp(self):
        tb._all_off()
        tg._off()

    def tearDown(self):
        tg._off()
        tb._all_off()

    @staticmethod
    def _frames(seed=5, waves=6, per_wave=40):
        rng = random.Random(seed)
        names = ["Grunt"] * 6 + ["Hulk", "Electrode", "EnforcerBullet", "TankShell", "CruiseMissile",
                                 "Enforcer", "Brain", "Mommy", "Daddy", "Prog"]
        out = []
        for w in range(waves):
            n_grunts = 70 if w % 3 == 0 else 35           # swarm wave, then ordinary waves
            for _ in range(per_wave):
                ents = [(rng.uniform(0, 665), rng.uniform(0, 492), "Grunt") for _ in range(n_grunts)]
                ents += [(rng.uniform(0, 665), rng.uniform(0, 492), rng.choice(names)) for _ in range(rng.randint(2, 12))]
                out.append(((rng.uniform(30, 630), rng.uniform(30, 460)), ents, w))
        return out

    def _run(self, hook):
        b = brain_mod.ChampionBrain(lag_ticks=0.7, player_lead_ticks=1.5)
        b.reset()
        out = []
        for i, (player, ents, _w) in enumerate(self._frames()):
            if hook:
                if i % 40 == 0 and i:
                    b.reset_knob_state(new_wave=True)
                elif i % 13 == 0:
                    b.reset_knob_state(new_wave=False)
                elif i % 7 == 0:
                    b.reset_knob_state()
            out.append(b.decide(player, ents))
        return out

    def test_knobs_off_decisions_are_identical(self):
        plain, hooked = self._run(False), self._run(True)
        self.assertEqual(len(plain), 240)
        self.assertEqual(plain, hooked)
        self.assertGreater(len(set(plain)), 4)             # not a degenerate run


class _Brain:
    """Records the console loop's calls into the brain."""
    lag_ticks = 0.7
    player_lead_ticks = 1.5
    coaster = None

    def __init__(self):
        self.calls = []

    def decide(self, player, entities):
        return 3, 1

    def blind_tick(self, entities):
        pass

    def reset(self):
        self.calls.append("reset")

    def reset_knob_state(self, new_wave=True):
        self.calls.append(("knob", new_wave))


class _Bk:
    def __init__(self, wave=None, deaths=0):
        self.wave, self.deaths = wave, deaths


class HookFunctionTest(unittest.TestCase):
    def test_first_wave_reading_is_not_a_change(self):
        b, bk = _Brain(), _Bk(wave=1)
        self.assertEqual(harness.console_knob_resets(b, bk, (None, 0)), (1, 0))
        self.assertEqual(b.calls, [])

    def test_wave_change_and_death(self):
        b, bk = _Brain(), _Bk(wave=9)
        prev = (9, 0)
        bk.wave = 10
        prev = harness.console_knob_resets(b, bk, prev)
        bk.deaths = 1
        prev = harness.console_knob_resets(b, bk, prev)
        prev = harness.console_knob_resets(b, bk, prev)    # nothing new
        bk.wave, bk.deaths = 11, 2                         # both in one feed: the wave reset covers the death
        prev = harness.console_knob_resets(b, bk, prev)
        bk.wave = None                                     # an unreadable HUD keeps the last wave
        prev = harness.console_knob_resets(b, bk, prev)
        self.assertEqual(b.calls, [("knob", True), ("knob", False), ("knob", True)])
        self.assertEqual(prev, (11, 2))


class VisionLoopHookTest(unittest.TestCase):
    """play_vision_game itself, with stub perception / controller / bookkeeper (no hardware)."""

    def _drive(self, brain, script, hud):
        perception = FakePerception(script)
        controller = FakeController()
        bk = FakeBookkeeper()
        bk.wave = None

        class HudReader:
            def read(self, frame):
                bk.wave, bk.deaths = hud(perception.i)
                return dict(score=0, wave=bk.wave, lives=3, conf=1.0)

        def perceive(state, _p=perception.perceive):
            if perception.i >= len(script):
                raise KeyboardInterrupt
            return _p(state)
        perception.perceive = perceive
        orig = harness.ensure_game_running
        harness.ensure_game_running = lambda *a, **k: True
        try:
            with self.assertRaises(KeyboardInterrupt):
                harness.play_vision_game(brain, perception, controller, hz=15.0, bookkeeper=bk,
                                         hud_reader=HudReader())
        finally:
            harness.ensure_game_running = orig

    def test_loop_calls_the_hook_on_wave_change_and_death(self):
        script = [((100.0, 100.0), [(150.0, 100.0, "Grunt")], _frame(i)) for i in range(30)]
        # the HUD is read every 3rd tick; wave 9 until tick 12, one death at tick 18, wave 10 from tick 24
        hud = lambda i: ((9 if i < 24 else 10), (1 if i >= 18 else 0))   # noqa: E731
        b = _Brain()
        self._drive(b, script, hud)
        self.assertEqual(b.calls, [("knob", False), ("knob", True)])
        self.assertNotIn("reset", b.calls)                 # the full reset (vt / coaster / last_mv) stays out

    def test_loop_clears_a_real_brains_swarm_latch_and_keeps_its_tracker(self):
        tb._all_off()
        tg._off()
        go.configure(SWARM_EVADE=4, SWARM_EVADE_R=150.0, SWARM_EVADE_MODE=1, SWARM_EVADE_H=8,
                     SWARM_EVADE_WAVE_NG=50)
        try:
            b = _brain()
            swarm = [(300.0 + 5 * (k % 40) + 90 * ((k // 40) % 2), 120.0 + 4 * k, "Grunt") for k in range(70)]
            std = swarm[:35]
            script = [((300.0, 250.0), swarm, _frame(i)) for i in range(15)]
            script += [((300.0, 250.0), std, _frame(i)) for i in range(15)]
            seen = []
            real = b.decide

            def decide(player, ents):
                r = real(player, ents)
                seen.append((len(ents), b.breakout.wave_max))
                return r
            b.decide = decide
            self._drive(b, script, lambda i: (9 if i < 18 else 10, 0))   # the HUD lags the scene
            self.assertEqual(seen[0][1], 70)
            self.assertEqual(seen[16][1], 70)              # wave 10 on screen, bookkeeper not yet through
            # the bookkeeper's wave 10 lands on the HUD read at tick 18: the latch restarts from wave 10's 35 grunts
            self.assertEqual(b.breakout.wave_max, 35)
            self.assertTrue(b.vt.__dict__)                 # tracker untouched by the hook
        finally:
            tg._off()
            tb._all_off()


class _WaveBrain(_Brain):
    def set_wave(self, wave):
        self.calls.append(("wave", wave))


class WavePassTest(unittest.TestCase):
    def _wave(self, bk, raw):
        b = _WaveBrain()
        harness.console_knob_resets(b, bk, (bk.wave, bk.deaths), raw)
        self.assertEqual([c[0] for c in b.calls], ["wave"])
        return b.calls[0][1]

    def test_wave_only_when_the_latest_read_agrees(self):
        self.assertEqual(self._wave(_Bk(wave=10), 10), 10)
        self.assertIsNone(self._wave(_Bk(wave=None), None))
        self.assertIsNone(self._wave(_Bk(wave=None), 10))
        self.assertIsNone(self._wave(_Bk(wave=10), None))   # nothing read yet (after a restart)
        self.assertIsNone(self._wave(_Bk(wave=10), 11))     # next wave on screen, bookkeeper not through
        self.assertIsNone(self._wave(_Bk(wave=30), 20))     # accepted a wrong jump / stuck
        self.assertIsNone(self._wave(_Bk(wave=11), 1))      # "11" read as its prefix
        self.assertEqual(self._wave(_Bk(wave=103), 3), 103)     # counter shown modulo 100
        self.assertEqual(self._wave(_Bk(wave=100), 0), 100)

    def test_game_over_is_unknown(self):
        bk = _Bk(wave=20)
        bk.game_over_fired = True
        self.assertIsNone(self._wave(bk, 20))

    def test_wave_follows_the_reset(self):
        b, bk = _WaveBrain(), _Bk(wave=10)
        harness.console_knob_resets(b, bk, (9, 0), 10)
        self.assertEqual(b.calls, [("knob", True), ("wave", 10)])

    def _drive(self, brain, reads, hud, n=30, **kw):
        """play_vision_game with `reads(i)` = the HUD reader's raw wave and `hud(i)` = (bookkeeper wave, game over)."""
        script = [((100.0, 100.0), [(150.0, 100.0, "Electrode")], _frame(i)) for i in range(n)]
        perception = FakePerception(script)
        bk = FakeBookkeeper()
        bk.wave = None

        class HudReader:
            def read(self, frame):
                bk.wave, bk.game_over_fired = hud(perception.i)
                return dict(score=0, wave=reads(perception.i), lives=3, conf=1.0)

        def perceive(state, _p=perception.perceive):
            if perception.i >= len(script):
                raise KeyboardInterrupt
            return _p(state)
        perception.perceive = perceive
        orig = harness.ensure_game_running
        harness.ensure_game_running = lambda *a, **k: True
        try:
            with self.assertRaises(KeyboardInterrupt):
                harness.play_vision_game(brain, perception, FakeController(), hz=15.0, bookkeeper=bk,
                                         hud_reader=HudReader(), **kw)
        finally:
            harness.ensure_game_running = orig

    def _waves(self, b):
        return [c[1] for c in b.calls if c != "reset" and c[0] == "wave"]

    def test_loop_passes_the_wave_and_blanks_keep_it(self):
        b = _WaveBrain()
        # HUD read every 3rd tick: 9 blanks on every other read, then a misread, then 9 again
        reads = lambda i: (1 if 18 <= i < 21 else (None if (i // 3) % 2 else 9))   # noqa: E731
        self._drive(b, reads, lambda i: (9, False))
        w = self._waves(b)
        self.assertIsNone(w[0])                     # the first read is a blank: nothing seen yet
        self.assertEqual(w[1:5], [9, 9, 9, 9])
        self.assertEqual(w.count(None), 3)          # that, the misread and the blank after it
        self.assertEqual(w[-2:], [9, 9])

    def test_loop_restart_forgets_the_wave_until_it_is_read(self):
        b = _WaveBrain()
        reads = lambda i: (20 if i < 12 else None)   # noqa: E731  no wave digit after the game over
        self._drive(b, reads, lambda i: (20, 12 <= i < 15), loop_games=True)
        w = self._waves(b)
        self.assertEqual(w[0], 20)
        self.assertEqual(set(w[w.index(None):]), {None})
        self.assertIn("reset", b.calls)

    def test_loop_real_brain_electrode_shape_needs_a_known_wave(self):
        orig = tk.ELEC_EXTENTS
        tk.ELEC_EXTENTS = 1.0
        try:
            b = _brain()
            seen = []
            real = b.decide

            def decide(player, ents):
                r = real(player, ents)
                seen.append((b.wave, cp.ELEC_EXCESS is not None))
                return r
            b.decide = decide
            reads = lambda i: (10 if i < 18 else 11)   # noqa: E731
            self._drive(b, reads, lambda i: (10 if i < 24 else 11, False))
            self.assertEqual(seen[0], (None, False))        # before the first HUD read
            self.assertIn((10, True), seen)                 # wave 10: the 18x7 electrode
            self.assertEqual(seen[19], (None, False))       # 11 on screen, bookkeeper still says 10
            self.assertEqual(seen[-1], (11, False))         # wave 11: ordinary shape
        finally:
            tk.ELEC_EXTENTS = orig
            cp.ELEC_EXCESS = None


if __name__ == "__main__":
    unittest.main()
