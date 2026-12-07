"""Hardware telemetry — one sendable folder that answers the port questions.

The rig owner is not the person tuning the bot, so
every empirical unknown of the emulator->hardware port must be answered by a
file they can just send back. This module runs automatically in hardware mode
(negligible cost) and writes logs/hardware_report/:

    report.json   every measurement below, machine-readable
    *.png         a few sample frames (first good frame, a HUD-unreadable
                  frame, a player-blind frame) for eyeballing capture quality
                  and re-deriving geometry offsets

What it measures, and which port question each answers:
  act_ticks          command-change -> vision-observed response latency
                     (median, n). THE number PLAYER_LEAD_TICKS=1.5 depends
                     on; measured exactly like the emulator calibrator, pure
                     vision so it transfers unchanged.
  tick               achieved decision cadence, busy times, overruns, and
                     the kinematic scale k actually applied — is 15 Hz held?
  frames             delivered rate + duplicate-frame fraction (capture
                     cards re-serve frames; duplicates halve the velocity
                     sample rate) + delivered resolution.
  detection          per-class box counts/minute + mean confidence, player-
                     visible fraction, blind-streak histogram — recall
                     proxies without ground truth; compare against the
                     emulator baseline printed in the same schema.
  player_bounds      min/max of player positions in planner space — if the
                     player never reaches the expected arena bounds, the
                     capture geometry (OFFSET/SCALE) is shifted.
  hud                OCR coverage, per-field accuracy proxies (match
                     confidence distribution), glyph x/y extents vs the
                     expected layout — is the HUD where we think it is, and
                     is the capture sharp enough to read it?
  games              per-game summaries from the bookkeeper (wave, score,
                     deaths) — the actual outcomes.
"""
import json
import os
import time
from collections import Counter, deque

import numpy as np

from . import BUILD_ID

_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DIR = os.path.join(_PKG_DIR, "logs", "hardware_report")
SESSIONS_DIR = os.path.join(_PKG_DIR, "logs", "sessions")


def session_dir(tag=None, when=None, root=None):
    """logs/sessions/<YYYYmmdd_HHMM>[_<tag>]: one folder per run, never
    reused, so an operator can keep every session and compare them
    (tools/compare_sessions.py). The tag is whatever --tag said, made safe
    for a folder name."""
    stamp = time.strftime("%Y%m%d_%H%M", time.localtime(when))
    safe = "".join(c if (c.isalnum() or c in "-_") else "_" for c in (tag or "")).strip("_")
    return os.path.join(root or SESSIONS_DIR, stamp + (f"_{safe}" if safe else ""))


class ActEstimator:
    """Actuation latency from command history + vision, ported from the
    emulator's LatencyCalibrator (measured a rock-stable 2.0 ticks there):
    when the commanded move direction changes, count decision ticks until the
    observed player velocity aligns with the new command."""
    ALIGN = 0.7
    SPEED = 1.5

    def __init__(self, dxy):
        self.dxy = dxy
        self.prev_p = None
        self.samples = deque(maxlen=600)
        self._evt = None
        self._last_mv = None

    def tick(self, mv, player_xy):
        import math
        vv = None
        if player_xy is not None and self.prev_p is not None:
            vv = (player_xy[0] - self.prev_p[0], player_xy[1] - self.prev_p[1])
        if self._evt is not None:
            n, ux, uy, cmd = self._evt
            if mv != cmd or n > 8:
                self._evt = None
            elif vv is not None:
                sp = math.hypot(*vv)
                if sp > self.SPEED and (vv[0] * ux + vv[1] * uy) / sp > self.ALIGN:
                    self.samples.append(float(n))
                    self._evt = None
                else:
                    self._evt = (n + 1, ux, uy, cmd)
            else:
                self._evt = (n + 1, ux, uy, cmd)
        if self._evt is None and mv != self._last_mv and mv in self.dxy:
            import math
            d = self.dxy[mv]
            if d[0] or d[1]:
                mag = math.hypot(d[0], d[1])
                self._evt = (1, d[0] / mag, d[1] / mag, mv)
        self._last_mv = mv
        self.prev_p = player_xy

    def stats(self):
        if not self.samples:
            return dict(median=None, n=0)
        s = sorted(self.samples)
        return dict(median=s[len(s) // 2], n=len(s),
                    p90=s[int(len(s) * 0.9)])


class ReversalEstimator:
    """Command-to-screen loop latency from 180-degree move reversals, in
    decision ticks (hardware round 15). The ActEstimator above counts any
    command change and accepts a 45-degree turn as 'responded' at once, so
    it read 1.0 on the console while the console's true loop was 3-4 ticks;
    the emulator reads 2. A reversal is unambiguous: after a heading held
    HOLD ticks flips to its opposite, count ticks until the observed player
    velocity aligns (> 0.7) with the new heading. Events where the command
    changes again before alignment are discarded. Same definition as
    trace_report.reversal_latency, so live and offline numbers agree."""
    HOLD = 3
    MAX_K = 6
    ALIGN = 0.7
    SPEED = 1.5
    OPP = {1: 5, 5: 1, 3: 7, 7: 3, 2: 6, 6: 2, 4: 8, 8: 4}

    def __init__(self, dxy):
        self.dxy = dxy
        self.hist = deque(maxlen=self.HOLD + 1)   # recent (mv, player)
        self.samples = deque(maxlen=200)
        self.unresolved = 0
        self._evt = None                          # (k, ux, uy, cmd)

    def tick(self, mv, player_xy):
        import math
        prev = self.hist[-1] if self.hist else None
        if self._evt is not None:
            k, ux, uy, cmd = self._evt
            if mv != cmd:
                self._evt = None
            else:
                if prev is not None and prev[1] is not None and player_xy is not None:
                    vx = player_xy[0] - prev[1][0]
                    vy = player_xy[1] - prev[1][1]
                    sp = math.hypot(vx, vy)
                    if sp > self.SPEED and (vx * ux + vy * uy) / sp > self.ALIGN:
                        self.samples.append(k)
                        self._evt = None
                if self._evt is not None:
                    if k >= self.MAX_K:
                        self.unresolved += 1
                        self._evt = None
                    else:
                        self._evt = (k + 1, ux, uy, cmd)
        if (self._evt is None and prev is not None and len(self.hist) == self.HOLD + 1
                and mv in self.OPP and self.OPP[mv] == prev[0]
                and all(h[0] == prev[0] for h in self.hist)):
            d = self.dxy.get(mv)
            if d and (d[0] or d[1]):
                mag = math.hypot(d[0], d[1])
                self._evt = (0, d[0] / mag, d[1] / mag, mv)
                # alignment may already show on THIS tick's velocity (k=0)
                if prev[1] is not None and player_xy is not None:
                    vx = player_xy[0] - prev[1][0]
                    vy = player_xy[1] - prev[1][1]
                    sp = math.hypot(vx, vy)
                    if sp > self.SPEED and (vx * d[0] / mag + vy * d[1] / mag) / sp > self.ALIGN:
                        self.samples.append(0)
                        self._evt = None
                    else:
                        self._evt = (1, d[0] / mag, d[1] / mag, mv)
                else:
                    self._evt = (1, d[0] / mag, d[1] / mag, mv)
        self.hist.append((mv, player_xy))

    def stats(self):
        if not self.samples:
            return dict(median=None, n=0, unresolved=self.unresolved)
        s = sorted(self.samples)
        hist = {}
        for k in s:
            hist[str(k)] = hist.get(str(k), 0) + 1
        return dict(median=s[len(s) // 2], n=len(s), p90=s[int(len(s) * 0.9)],
                    unresolved=self.unresolved, histogram=hist)


class HardwareTelemetry:
    """Collects everything; call the hooks from the vision loop, then
    finalize() (also safe on Ctrl+C via the harness's finally)."""

    SAMPLE_FRAMES = {"first_good": None, "hud_unreadable": None,
                     "player_blind": None}

    def __init__(self, dxy, out_dir=None, tag=None, config=None, knobs=None):
        """`out_dir` None = a fresh per-session folder (see session_dir), so
        sessions never overwrite each other; `tag` names it and is written
        into the report; `config` (the effective CLI settings) and `knobs`
        (the engine environment knobs) go into report.json so a folder says
        exactly what produced it."""
        self.tag = tag
        self.config = config
        self.knobs = knobs
        self.home = DEFAULT_DIR                 # rig calibration lives here
        self.out = out_dir or session_dir(tag)
        os.makedirs(self.out, exist_ok=True)
        self.t0 = time.time()
        self.act = ActEstimator(dxy)
        self.reversal = ReversalEstimator(dxy)
        self.cls_counts = Counter()
        self.cls_conf = Counter()
        self.ticks = 0
        self.player_seen = 0
        self.blind_streak = 0
        self.blind_hist = Counter()
        self.px_min = [1e9, 1e9]
        self.px_max = [-1e9, -1e9]
        self.frames = 0
        self.dup_frames = 0
        self._last_frame_sig = None
        self.hud_reads = 0
        self.hud_valid = 0
        self.hud_conf = []
        self.games = []
        self._frames_saved = dict.fromkeys(self.SAMPLE_FRAMES, False)
        self._finalized = False
        self._last_save = time.time()

    # ── hooks ──────────────────────────────────────────────────────────
    def frame(self, frame):
        """Every captured frame (cheap: 8x8 downsample signature)."""
        if frame is None:
            return
        self.frames += 1
        sig = frame[::90, ::160].astype(np.int32).sum(axis=2)
        if self._last_frame_sig is not None and \
                np.array_equal(sig, self._last_frame_sig):
            self.dup_frames += 1
        self._last_frame_sig = sig
        # True change test (round 12): the 64-point signature above cannot
        # tell two gameplay frames apart when nothing moved across those 64
        # pixels — on a mostly-black arena that is often — so it overstated
        # duplicates. This compares 64x36 area-averaged thumbnails.
        import cv2
        tiny = cv2.resize(frame, (64, 36), interpolation=cv2.INTER_AREA)
        prev = getattr(self, "_last_tiny", None)
        if prev is not None and cv2.absdiff(tiny, prev).max() <= 8:
            self.stale_frames = getattr(self, "stale_frames", 0) + 1
        self._last_tiny = tiny

    def tick(self, mv, player_xy, viz_boxes, frame):
        self.ticks += 1
        self.act.tick(mv, player_xy)
        self.reversal.tick(mv, player_xy)
        if player_xy is not None:
            self.player_seen += 1
            if self.blind_streak:
                self.blind_hist[min(self.blind_streak, 20)] += 1
                self.blind_streak = 0
            self.px_min = [min(self.px_min[0], player_xy[0]),
                           min(self.px_min[1], player_xy[1])]
            self.px_max = [max(self.px_max[0], player_xy[0]),
                           max(self.px_max[1], player_xy[1])]
            self._save_frame("first_good", frame)
        else:
            self.blind_streak += 1
            if self.blind_streak == 3:
                self._save_frame("player_blind", frame)
        for b in viz_boxes or []:
            self.cls_counts[b[4]] += 1
        # Autosave: a hard kill or power loss on the rig must not lose the
        # report (finalize() only runs on a clean exit).
        if time.time() - self._last_save > 60:
            self._last_save = time.time()
            try:
                with open(os.path.join(self.out, "report.json"), "w") as f:
                    json.dump(self.report(), f, indent=1)
            except OSError:
                pass

    def hud(self, reading, frame):
        self.hud_reads += 1
        if reading['score'] is not None or reading['wave'] is not None:
            self.hud_valid += 1
            if reading['conf']:
                self.hud_conf.append(round(float(reading['conf']), 3))
        elif self.hud_reads > 50:
            self._save_frame("hud_unreadable", frame)
        # Wave-read failures WITH a good score read are the interesting
        # class (round 4: single-digit waves unreadable on one rig, cause
        # undiagnosable without the pixels). Keep a rotating set — but only
        # frames where the wave strip actually CONTAINS ink: score-ok +
        # wave-None is usually just the HUD flash phase or the wave-intro
        # sweep (wave line legitimately absent), and in round 8 those
        # benign blanks filled all six slots while the one genuinely
        # unreadable display (wave 8's) never got captured.
        if reading['score'] is not None and reading['wave'] is None:
            try:
                from .hud_ocr import WAVE_STRIP
                wy0, wy1, wx0, wx1 = WAVE_STRIP
                if int(frame[wy0:wy1, wx0:wx1, :].max()) < 60:
                    return                       # strip is blank — benign
            except Exception:
                pass
            now = time.time()
            if now - getattr(self, '_wf_t', 0) > 60:
                self._wf_t = now
                # 6 rotating slots, not 3: with 3, late-game failures
                # overwrote the early ones and the wave-8 fail frames we
                # needed never survived a session (hardware round 7).
                self._wf_i = getattr(self, '_wf_i', 0) % 6 + 1
                try:
                    import cv2
                    cv2.imwrite(os.path.join(
                        self.out, f"wave_fail_{self._wf_i}.png"), frame)
                except Exception:
                    pass

    def periodic_frame(self, frame):
        """Rolling gameplay frames (~90s apart, keep 6): the raw material
        for fixing rig-specific perception offline."""
        now = time.time()
        if frame is None or now - getattr(self, '_pf_t', 0) < 90:
            return
        self._pf_t = now
        self._pf_i = getattr(self, '_pf_i', 0) % 6 + 1
        try:
            import cv2
            cv2.imwrite(os.path.join(self.out, f"frame_{self._pf_i}.png"),
                        frame)
        except Exception:
            pass

    def game_over(self, **kw):
        self.games.append({k: kw.get(k) for k in
                           ("game", "wave", "score", "deaths", "lives_bought")})

    # ── output ─────────────────────────────────────────────────────────
    def _save_frame(self, key, frame):
        if frame is None or self._frames_saved.get(key):
            return
        self._frames_saved[key] = True
        try:
            import cv2
            cv2.imwrite(os.path.join(self.out, f"{key}.png"), frame)
        except Exception:
            pass

    def report(self):
        el = max(time.time() - self.t0, 1e-6)
        hc = sorted(self.hud_conf)
        return {
            "schema": "robotron_ai.hardware_report.v1",
            "started_utc": time.strftime("%Y-%m-%d %H:%M:%S",
                                         time.gmtime(self.t0)),
            "elapsed_s": round(el, 1),
            "tag": self.tag,
            "config": self.config,
            "knobs": self.knobs,
            "knobs_pinned": getattr(self, "knobs_pinned", None),
            "build_id": BUILD_ID,
            "act_ticks": self.act.stats(),
            "reversal_ticks": self.reversal.stats(),
            "frames": {
                "delivered_hz": round(self.frames / el, 2),
                "duplicate_frac": round(self.dup_frames / max(self.frames, 1), 4),
                # loop ticks whose frame did not change vs the previous tick
                # (full-frame test — the number to trust from round 12 on)
                "stale_frac": round(getattr(self, "stale_frames", 0)
                                    / max(self.frames, 1), 4),
                "capture": getattr(self, "capture_stats", None),
            },
            "detection": {
                "player_visible_frac": round(self.player_seen / max(self.ticks, 1), 4),
                "blind_streaks": dict(sorted(self.blind_hist.items())),
                "boxes_per_min": {k: round(v / (el / 60), 1)
                                  for k, v in sorted(self.cls_counts.items())},
            },
            "player_bounds_planner_px": {
                "min": [round(v, 1) for v in self.px_min],
                "max": [round(v, 1) for v in self.px_max],
                "expected": [[0, 0], [665, 492]],
            },
            "hud": {
                "coverage": round(self.hud_valid / max(self.hud_reads, 1), 4),
                "conf_p10": hc[int(len(hc) * 0.1)] if hc else None,
                "conf_p50": hc[len(hc) // 2] if hc else None,
            },
            "games": self.games,
            "ticks": self.ticks,
        }

    CALIBRATION = "rig_calibration.json"

    def save_calibration(self, player_lead=None):
        """Persist the reversal-based loop latency so the next run on this rig
        starts from it instead of re-measuring (round 15: ~3 reversal samples
        per console game, so a fresh run needs most of a session to settle)."""
        st = self.reversal.stats()
        if not st.get('n'):
            return None
        cal = dict(schema="robotron_ai.rig_calibration.v1",
                   saved_utc=time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()),
                   reversal_median_ticks=st['median'], reversal_samples=st['n'],
                   reversal_histogram=st.get('histogram'),
                   player_lead=player_lead)
        # Into this session's folder (so the package carries it) and into
        # the rig's home folder (so the next session finds it).
        for d in {self.out, self.home}:
            try:
                os.makedirs(d, exist_ok=True)
                with open(os.path.join(d, self.CALIBRATION), "w") as f:
                    json.dump(cal, f, indent=1)
            except OSError:
                pass
        return cal

    @staticmethod
    def load_calibration(out_dir):
        try:
            with open(os.path.join(out_dir, HardwareTelemetry.CALIBRATION)) as f:
                cal = json.load(f)
            if cal.get("reversal_samples", 0) >= 12 and cal.get("reversal_median_ticks") is not None:
                return cal
        except (OSError, ValueError):
            pass
        return None

    def finalize(self, tick_stats=None, center_off=None, capture_stats=None,
                 player_lead=None, decision_trace=None):
        if self._finalized:
            return
        self._finalized = True
        self.save_calibration(player_lead)
        if capture_stats:
            self.capture_stats = capture_stats
        rep = self.report()
        if tick_stats:
            rep["tick"] = tick_stats
        if decision_trace:
            rep["decision_trace"] = decision_trace    # incl. truncated / error
        if center_off is not None:
            rep["box_center_offset_px"] = [round(v, 2) for v in center_off]
        path = os.path.join(self.out, "report.json")
        try:
            with open(path, "w") as f:
                json.dump(rep, f, indent=1)
            print(f"\n[telemetry] report written to {self.out}")
            print("[telemetry] >>> send that whole folder back for analysis <<<")
        except OSError as e:
            print(f"[telemetry] could not write report: {e}")
