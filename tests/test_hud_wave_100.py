"""Three-digit waves: the HUD reader, the bookkeeper's safety net and the
deep-game proof frames (round 25).

A console game reached wave 104 while the log said 99 for 175 s. Nothing in
the pipeline reported that the wave line had stopped being accepted, and the
only picture of the stretch was a half-drawn strip.

Strips here are rendered from the shipped wave-font templates (digit cells
11 px apart, right-aligned against the fixed "WAVE" label, as measured on the
real console frames in tests/fixtures/), so the tests need no capture data.

Run from the package's parent directory:
    python -m unittest robotron_ai.tests.test_hud_wave_100 -v
"""
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

import numpy as np

from .. import hud_ocr, telemetry

try:
    import cv2
except ImportError:                                  # pragma: no cover
    cv2 = None

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
CELLS = [560, 571, 582]          # hundreds / tens / ones cell left edges (frame x)
Y0 = 634                         # digit top row (frame y); digits are 12 rows tall
READER = hud_ocr.HudReader()


def _fixture_frame(name):
    """720x1280 black frame carrying a REAL console wave strip crop."""
    strip = cv2.imread(os.path.join(FIX, name))
    fr = np.zeros((720, 1280, 3), np.uint8)
    y0, y1, x0, x1 = hud_ocr.WAVE_STRIP
    fr[y0:y1, x0:x1] = strip[:y1 - y0]
    return fr


def _glyph(d):
    w = 3 if d == 1 else 8
    i = list(READER.wave_labels).index(d)
    g = cv2.resize(READER.wave_templates[i].astype(np.float32), (w, 12),
                   interpolation=cv2.INTER_AREA)
    return g > 0.5


def _render(n, color=(0, 200, 0), last_digit=None):
    """A frame whose wave strip shows `n` (real 'WAVE' label from a console
    crop, digits from the templates). `last_digit`: a boolean 12xW mask to draw
    instead of the true last digit (to simulate damage)."""
    fr = _fixture_frame("wave_strip_w20.png")
    fr[Y0 - 2:Y0 + 14, 540:600] = 0                  # erase the "20"
    s = str(n)
    for k, (ch, cx) in enumerate(zip(s, CELLS[3 - len(s):])):
        g = _glyph(int(ch))
        off = 3 if int(ch) == 1 else 0
        if last_digit is not None and k == len(s) - 1:
            g, off = last_digit, 0
        ys, xs = np.where(g)
        fr[Y0 + ys, cx + off + xs] = color
    return fr


@unittest.skipIf(cv2 is None, "needs cv2")
class WaveReaderTest(unittest.TestCase):
    def test_one_two_and_three_digit_waves_read(self):
        for n in (9, 10, 99, 100, 101, 110, 199, 255):
            with self.subTest(wave=n):
                self.assertEqual(READER.read(_render(n))['wave'], n)

    def test_every_wave_1_to_255_reads_in_any_colour(self):
        for color in ((0, 200, 0), (255, 255, 255), (200, 40, 40)):
            bad = [n for n in range(1, 256)
                   if READER.read(_render(n, color))['wave'] != n]
            self.assertEqual(bad, [], color)

    def test_real_console_strips(self):
        for name, want in (("wave_strip_w1.png", 1), ("wave_strip_w11.png", 11),
                           ("wave_strip_w15.png", 15), ("wave_strip_w20.png", 20),
                           ("wave_strip_w23.png", 23)):
            with self.subTest(name=name):
                self.assertEqual(
                    READER.read(_fixture_frame(name))['wave'], want)

    def test_damaged_last_digit_reads_none_not_the_prefix(self):
        """The truncation trap: '104' with an unreadable last glyph used to
        read '10' (a plausible, wrong wave)."""
        blob = np.indices((12, 8)).sum(0) % 2 == 0   # checkerboard: no digit (~0.52)
        for n in (104, 128, 255, 24, 11):
            with self.subTest(wave=n):
                self.assertIsNone(
                    READER.read(_render(n, last_digit=blob))['wave'])

    def test_damaged_middle_digit_reads_none(self):
        fr = _render(109)
        # wreck the tens cell ('0'): a checkerboard (matches no digit)
        fr[Y0:Y0 + 12, CELLS[1]:CELLS[1] + 8] = 0
        ys, xs = np.where(np.indices((12, 8)).sum(0) % 2 == 0)
        fr[Y0 + ys, CELLS[1] + xs] = (0, 200, 0)
        self.assertIsNone(READER.read(fr)['wave'])

    def test_label_after_a_clean_number_is_not_a_damaged_digit(self):
        """The 'WAVE' label's first letter is sub-threshold too, but sits
        ~25 px from the last digit: the read must stay valid."""
        self.assertEqual(READER.read(_render(7))['wave'], 7)

    def test_leading_zero_read_is_void(self):
        """'01' cannot be a wave: a dropped hundreds digit of 101."""
        fr = _render(101)
        fr[Y0 - 1:Y0 + 13, CELLS[0] - 2:CELLS[0] + 8] = 0     # drop the '1'
        self.assertIsNone(READER.read(fr)['wave'])

    def test_dim_digits_next_to_a_bright_label(self):
        """Round 25: dim-blue digits beside a bright green label sat under the
        55%-of-strip-peak gate and "40" read as 1. The gate now comes from the
        number's own brightness. Real console crop (JPEG death-window frame)
        plus a synthetic digit colour that the old gate cuts entirely."""
        self.assertEqual(
            READER.read(_fixture_frame("wave_strip_w40_dim_blue.png"))['wave'], 40)
        for n in (40, 7, 58, 104, 255):
            with self.subTest(wave=n):
                self.assertEqual(
                    READER.read(_render(n, color=(130, 30, 40)))['wave'], n)

    def test_bare_zero_is_reported_apart_from_the_wave(self):
        r = READER.read(_render(10))
        self.assertEqual((r['wave'], r['wave_zero']), (10, False))
        fr = _render(10)
        fr[Y0 - 1:Y0 + 13, CELLS[1] - 2:CELLS[1] + 8] = 0       # drop the '1'
        r = READER.read(fr)
        self.assertEqual((r['wave'], r['wave_zero']), (None, True))

    def test_reading_carries_wave_box_spans(self):
        r = READER.read(_render(104))
        self.assertGreaterEqual(len(r['wave_boxes']), 3)
        self.assertLess(r['wave_boxes'][0][0], 570)          # hundreds glyph


def _bk(**kw):
    events = []
    bk = hud_ocr.VisionBookkeeper(
        on_event=lambda kind, **k: events.append((kind, k)), **kw)
    return bk, events


class _Feeder:
    def __init__(self, bk, t=1000.0):
        self.bk, self.t = bk, t

    def feed(self, wave, n=3, score=500000, lives=5, dt=0.2):
        for _ in range(n):
            self.t += dt
            self.bk.feed(dict(score=score, wave=wave, lives=lives, conf=0.95,
                              wave_boxes=[(571, 578), (582, 589)]),
                         t=self.t, player_visible=True)


class BookkeeperDeepWaveTest(unittest.TestCase):
    def test_goes_98_99_100_101(self):
        bk, ev = _bk()
        f = _Feeder(bk)
        f.feed(97, 3)
        for w in (98, 99, 100, 101):
            f.feed(w, 3)
            self.assertEqual(bk.wave, w)
        self.assertEqual(bk.max_wave, 101)
        self.assertEqual(bk.rejected_waves, {})

    def test_deep_hook_fires_at_90_plus_only(self):
        bk, ev = _bk()
        f = _Feeder(bk)
        for w in range(86, 103):
            f.feed(w, 3)
        deep = [k['wave'] for kind, k in ev if kind == 'deep_wave']
        self.assertEqual(deep, list(range(90, 103)))
        first100 = [k['wave'] for kind, k in ev
                    if kind == 'deep_wave' and k['first100']]
        self.assertEqual(first100, [100])
        starts = [k['wave'] for kind, k in ev if kind == 'wave_start']
        self.assertEqual(starts, list(range(86, 103)))

    def test_rejected_streak_is_counted_logged_and_rate_limited(self):
        with tempfile.TemporaryDirectory() as d:
            bk, ev = _bk(log_path=os.path.join(d, "logs", "hud_waves.jsonl"))
            f = _Feeder(bk)
            f.feed(98, 3)
            f.feed(99, 3)
            out = io.StringIO()
            with redirect_stdout(out):
                f.feed(10, 12)            # the real wave is 100+, read as "10"
            self.assertEqual(bk.wave, 99)                    # not accepted
            self.assertEqual(bk.rejected_waves, {10: 12})
            self.assertEqual(bk.rejected_streaks, {10: 4})
            lines = [l for l in out.getvalue().splitlines() if "REJECTED" in l]
            self.assertEqual(len(lines), 1)                  # rate limited
            self.assertIn("accepted wave 99", lines[0])
            # raw log written (wave >= 90 / rejected), beside the wave log
            raw = os.path.join(d, "logs", "hud_waves_raw.jsonl")
            with open(raw) as fh:
                rows = [json.loads(l) for l in fh]
            rows = [r for r in rows if r.get('event') != 'accepted']
            self.assertTrue(any(r['wave_raw'] == 10 and r['rejected'] for r in rows))
            self.assertTrue(any(r['streak_rejected'] for r in rows))
            self.assertTrue(all(r['src'] == 'hud_raw' for r in rows))
            self.assertEqual(rows[0]['boxes'], [[571, 578], [582, 589]])
            # the wave log itself holds no raw rows
            wl = os.path.join(d, "logs", "hud_waves.jsonl")
            with open(wl) as fh:
                for l in fh:
                    self.assertEqual(json.loads(l)['src'], 'hud_ocr')

    def test_console_line_repeats_after_the_rate_limit(self):
        bk, ev = _bk()
        f = _Feeder(bk)
        f.feed(98, 3)
        out = io.StringIO()
        with redirect_stdout(out):
            f.feed(7, 3)
            f.feed(7, 3, dt=11.0)         # 30+ s later
        self.assertEqual(out.getvalue().count("REJECTED"), 2)

    def test_no_raw_log_below_90_for_accepted_reads(self):
        with tempfile.TemporaryDirectory() as d:
            bk, ev = _bk(log_path=os.path.join(d, "hud_waves.jsonl"))
            f = _Feeder(bk)
            for w in range(10, 20):
                f.feed(w, 3)
            self.assertFalse(os.path.exists(os.path.join(d, "hud_waves_raw.jsonl")))

    def test_below_100_acceptance_window_unchanged(self):
        """+30 forward still resyncs; a backward or equal read never does."""
        bk, ev = _bk()
        f = _Feeder(bk)
        f.feed(20, 3)
        f.feed(50, 3)
        self.assertEqual(bk.wave, 50)
        f.feed(81, 3)                     # +31: refused
        self.assertEqual(bk.wave, 50)
        f.feed(49, 3)                     # backward: refused
        self.assertEqual(bk.wave, 50)


class _Wrap:
    """Feed raw reads to a bookkeeper; reads are what the reader reports."""
    def __init__(self, **kw):
        self.bk, self.ev = _bk(**kw)
        self.f = _Feeder(self.bk)

    def read(self, r, n):
        for _ in range(n):
            self.f.t += 0.2
            self.bk.feed(dict(score=3000000, wave=r, lives=5, conf=0.95),
                         t=self.f.t, player_visible=True)

    def walk(self, reads, n=3):
        out = []
        for r in reads:
            self.read(r, n)
            out.append(self.bk.wave)
        return out


class WrapAwareBookkeeperTest(unittest.TestCase):
    def test_modulo_layout_98_99_0_1_2(self):
        w = _Wrap()
        self.assertEqual(w.walk([97, 98, 99]), [97, 98, 99])
        out = io.StringIO()
        with redirect_stdout(out):
            w.read(0, 6)
        self.assertEqual(w.bk.wave, 100)
        self.assertIn("wave counter wrapped: showing 0, counting 100",
                      out.getvalue())
        self.assertEqual(w.walk([1, 2]), [101, 102])
        self.assertEqual(w.bk.max_wave, 102)
        self.assertEqual(w.bk.offset, 100)

    def test_three_digit_layout_same_result(self):
        w = _Wrap()
        self.assertEqual(w.walk([98, 99, 100, 101, 102]),
                         [98, 99, 100, 101, 102])
        self.assertEqual(w.bk.offset, 0)

    def test_small_reads_ignored_away_from_the_wrap_zone(self):
        for at in (40, 93, 94):
            with self.subTest(wave=at):
                w = _Wrap()
                w.walk([at - 1, at])
                w.read(1, 12)
                w.read(0, 12)
                self.assertEqual(w.bk.wave, at)

    def test_fewer_than_six_wrap_reads_are_ignored(self):
        w = _Wrap()
        w.walk([98, 99])
        w.read(0, 5)
        self.assertEqual(w.bk.wave, 99)
        w.read(99, 1)                        # contradiction resets the streak
        w.read(0, 5)
        self.assertEqual(w.bk.wave, 99)
        w.read(0, 1)
        self.assertEqual(w.bk.wave, 100)

    def test_wrap_streak_broken_by_a_different_small_read(self):
        w = _Wrap()
        w.walk([98, 99])
        w.read(0, 3)
        w.read(2, 3)
        w.read(0, 3)
        self.assertEqual(w.bk.wave, 99)

    def test_wrap_candidate_from_95_and_skipped_waves(self):
        w = _Wrap()
        w.walk([94, 95])
        w.read(3, 6)                         # 96..99 missed: 103
        self.assertEqual(w.bk.wave, 103)

    def test_zero_as_wave_zero_flag_counts_the_same(self):
        w = _Wrap()
        w.walk([98, 99])
        for _ in range(6):
            w.f.t += 0.2
            w.bk.feed(dict(score=3000000, wave=None, wave_zero=True, lives=5,
                           conf=0.9), t=w.f.t, player_visible=True)
        self.assertEqual(w.bk.wave, 100)

    def test_second_wrap_at_199_gives_200(self):
        w = _Wrap()
        w.walk([98, 99])
        w.read(0, 6)
        self.assertEqual(w.bk.wave, 100)
        w.walk(list(range(2, 100, 7)) + [99], n=3)   # 102 .. 199 (+30 window)
        self.assertEqual(w.bk.wave, 199)
        w.read(0, 6)
        self.assertEqual(w.bk.wave, 200)
        self.assertEqual(w.bk.offset, 200)
        w.read(4, 3)
        self.assertEqual(w.bk.wave, 204)

    def test_events_and_raw_log_say_how_each_wave_was_accepted(self):
        with tempfile.TemporaryDirectory() as d:
            w = _Wrap(log_path=os.path.join(d, "hud_waves.jsonl"))
            w.walk([98, 99])
            w.read(0, 6)
            w.walk([1])
            deep = [(k['wave'], k['how'], k['first100']) for kind, k in w.ev
                    if kind == 'deep_wave']
            self.assertEqual(deep, [(98, 'direct', False), (99, 'direct', False),
                                    (100, 'wrap', True), (101, 'offset', False)])
            with open(os.path.join(d, "hud_waves_raw.jsonl")) as fh:
                acc = [json.loads(l) for l in fh]
            acc = [(r['wave_acc'], r['how']) for r in acc
                   if r.get('event') == 'accepted']
            self.assertEqual(acc, [(98, 'direct'), (99, 'direct'),
                                   (100, 'wrap'), (101, 'offset')])

    def test_new_game_after_a_wrap_needs_a_small_score(self):
        w = _Wrap()
        w.walk([98, 99])
        w.read(0, 6)
        w.read(1, 12)                        # wave 101, score 3M: no new game
        self.assertEqual(w.bk.wave, 101)
        self.assertEqual(w.bk.offset, 100)


def _frame(v=0):
    return np.full((72, 128, 3), v, np.uint8)


class DeepProofTest(unittest.TestCase):
    def _setup(self, max_files=None):
        self.saved = []
        self.now = [100.0]
        self.deep = telemetry.DeepProof(
            "/nowhere", writer=lambda p, fr: self.saved.append(os.path.basename(p)),
            clock=lambda: self.now[0], max_files=max_files)
        bk, ev = _bk()
        bk.on_event = lambda kind, **kw: self.deep.note_event(kind, **kw)
        return bk, _Feeder(bk)

    def _tick(self, bk, dt, valid=True):
        self.now[0] += dt
        self.deep.on_frame(_frame(int(self.now[0]) % 200),
                           dict(wave=bk.wave, score=1) if valid else
                           dict(wave=None, score=None))

    def test_nothing_saved_below_wave_90(self):
        bk, f = self._setup()
        for w in range(60, 90):
            f.feed(w, 3)
            self._tick(bk, 3.0)
        self.assertEqual(self.saved, [])

    def test_wave_frame_two_seconds_in_and_first100(self):
        bk, f = self._setup()
        f.feed(98, 3)
        f.feed(99, 3, score=2677300)
        self._tick(bk, 1.0)
        self.assertEqual(self.saved, [])                      # too early
        self._tick(bk, 2.0)
        self.assertEqual(len(self.saved), 2)                  # 98 and 99 due
        f.feed(100, 3, score=2690000)
        self._tick(bk, 0.1)                                   # accepted frame
        self.assertTrue(any(n.endswith("_first100.png") and "_w100_" in n
                            for n in self.saved), self.saved)
        self._tick(bk, 3.0)
        self.assertTrue(any("_w100_s2690000_wave.png" in n for n in self.saved))
        n = len(self.saved)
        f.feed(101, 3)
        self._tick(bk, 3.0)
        self.assertEqual(sum("first100" in x for x in self.saved), 1)
        self.assertEqual(len(self.saved), n + 1)
        self.assertTrue(all(x.startswith(bk.game_id) for x in self.saved))

    def test_game_over_saves_final_for_deep_games_only(self):
        for last, expect in ((104, True), (80, True), (79, False)):
            with self.subTest(last=last):
                bk, f = self._setup()
                for w in range(last - 2, last + 1):
                    f.feed(w, 3)
                    self._tick(bk, 0.5)
                    self._tick(bk, 0.5)
                self._tick(bk, 3.0)                  # flush due wave frames
                self.saved.clear()
                self.deep.note_event('game_over', game=bk.game_id, wave=last,
                                     score=2710350, deaths=9, lives_bought=100)
                self._tick(bk, 12.0, valid=False)
                kinds = sorted(n.rsplit("_", 1)[1] for n in self.saved)
                self.assertEqual(kinds, ["final.png", "gameover.png"] if expect else [])
                if expect:
                    self.assertTrue(all(f"_w{last:03d}_s2710350_" in n
                                        for n in self.saved))

    def test_cap(self):
        bk, f = self._setup(max_files=3)
        for w in range(90, 100):
            f.feed(w, 3)
            self._tick(bk, 3.0)
        self.assertEqual(len(self.saved), 3)
        self.assertGreater(self.deep.dropped, 0)

    @unittest.skipIf(cv2 is None, "needs cv2")
    def test_async_writer_writes_png_and_never_blocks(self):
        with tempfile.TemporaryDirectory() as d:
            deep = telemetry.DeepProof(d, clock=lambda: 1.0)
            deep.note_event('deep_wave', game="g1", wave=100, score=5,
                            first100=True)
            deep.on_frame(_frame(9))
            deep.close()
            p = os.path.join(d, "deep", "g1_w100_s5_first100.png")
            self.assertTrue(os.path.exists(p))
            self.assertEqual(cv2.imread(p).shape, (72, 128, 3))
            self.assertEqual(deep.stats()['saved'], 1)


if __name__ == "__main__":
    unittest.main()
