"""Harness — the run loops that tie perception -> brain -> controller together
and manage game lifecycle.

    play_memory_game   Xenia. Rich bookkeeping from guest memory: frame-sync,
                       wave-start blind window, death detection, game-over
                       detection. Works with EITHER memory or vision perception
                       (perception supplies the decision; memory the bookkeeping).
    play_vision_game   Real hardware. Minimal vision-only loop: plan+act when the
                       player is visible, neutral otherwise. No memory access.
    wait_for_game_start  Navigate the Xenia XBLA menus to gameplay.
"""
import time
from collections import deque

from . import coords
from . import hud_ocr
from .engine import clearance_planner as _cp
from .visualize import VizOverlay, dir_name


# ── tick-denominated durations ────────────────────────────────────────────
# The decision tick is ~57.1 ms on the console at the default eye-sync (55 ms
# floor, 17.5 Hz). Every duration the loop counts in TICKS — the entity lag and
# player lead extrapolation, hold-action, the player-box hold, the projectile
# coaster's TTL — was tuned at that tick, so at --eye-sync 40 (~43 ms) they
# shrank ~25% in real time and confounded the test. They are held at their
# 57.1 ms wall-clock length by scaling with REF_TICK_S / tick. (The planner's
# own rescale — set_tick_scale — covers kinematics per step, relative to
# 66.7 ms; it does not touch these.) Exactly 1.0 at the reference tick, so the
# default behaviour is unchanged to the bit.
REF_TICK_S = 0.0571
EYE_SYNC_OVERHEAD_S = 0.0021    # measured: a 55 ms eye-sync floor gives a 57.1 ms tick


def nominal_tick_s(hz, eye_sync_ms=0.0):
    """Expected decision tick before anything is measured."""
    return eye_sync_ms / 1000.0 + EYE_SYNC_OVERHEAD_S if eye_sync_ms > 0 else 1.0 / hz


def duration_scale(tick_s):
    """Factor that keeps a tick-count duration at its reference wall-clock length."""
    s = min(max(REF_TICK_S / float(tick_s), 0.5), 2.0)
    return 1.0 if abs(s - 1.0) < 1e-3 else s


def scale_ticks(value, s, whole=False):
    """`value` ticks at the reference tick -> ticks at scale `s` (whole=True
    rounds, never below 1 unless the feature is off, i.e. value 0)."""
    if s == 1.0 or not value:
        return value
    v = value * s
    return max(1, int(round(v))) if whole else v


def scaled_durations(s, lag, lead, hold_action, player_hold, coaster_ttl=None):
    """The tick-count durations at scale `s` (what the loop applies)."""
    return dict(lag_ticks=scale_ticks(lag, s), player_lead=scale_ticks(lead, s),
                hold_action=scale_ticks(hold_action, s, whole=True),
                player_hold=scale_ticks(player_hold, s, whole=True),
                coaster_ttl=scale_ticks(coaster_ttl, s))


class TickClock:
    """Deadline-scheduled decision clock with measured-rate feedback
    (ported from the dev tree, 2026-07-28 — measured 15.0 Hz with 0 overruns
    in 3600 ticks vs the old open-loop tail sleep's silent drift).

    Two jobs:
      1. GUARANTEE the cadence: schedule against an absolute deadline, so a
         slow tick is followed by a short sleep instead of permanent debt.
         On an overrun, RESYNC rather than pay back — every kinematic
         constant assumes THIS step covers one tick of game time; a 107 ms
         tick followed by a 27 ms catch-up averages right and is wrong twice.
      2. ADAPT when the cadence can't be held (real-hardware path: HDMI
         capture + serial cost more than the emulator): feed the measured
         period into clearance_planner.set_tick_scale(), which rescales the
         per-step kinematics. A settled rolling MEDIAN drives this — an EMA
         chases the GPU-warmup transient and oscillates.
    """
    SPIN = 0.001            # burn the last ms in a spin (sleep granularity)
    ADAPT_DEADBAND = 0.08
    ADAPT_WINDOW = 90
    ADAPT_WARMUP = 60
    ADAPT_EVERY = 45
    WARN_EVERY = 10.0

    def __init__(self, hz: float = 15.0, adapt: bool = True):
        self.period = 1.0 / hz
        self.nominal = 1.0 / 15.0     # the planner's calibration cadence
        self.adapt = adapt
        self.next = None
        self.last = None
        self.n = 0
        self.n_over = 0
        self.periods = deque(maxlen=900)
        self._warned = 0.0
        self._applied = 1.0
        self.ref_scale = 1.0          # tick-count duration scale (duration_scale)
        self._last_adapt = 0
        if adapt:
            _cp.set_tick_scale(1.0)   # fresh clock -> start from nominal

    def wait(self):
        """Call at the END of each tick body: sleeps to the deadline."""
        now = time.perf_counter()
        if self.next is None:
            self.last = now
            self.next = now + self.period
            return
        if now < self.next:
            rem = self.next - now
            if rem > self.SPIN:
                time.sleep(rem - self.SPIN)
            while time.perf_counter() < self.next:
                pass
            self.next += self.period
        else:
            self.n_over += 1
            behind = now - self.next                 # BEFORE resync (the old
            self.next = now + self.period            # order always printed -0)
            if time.time() - self._warned > self.WARN_EVERY:
                self._warned = time.time()
                print(f"[tick] OVERRUN {behind * 1e3:.0f} ms "
                      f"({self.n_over}/{self.n + 1} ticks over)", flush=True)
            # Standing advisory: if EVERY tick overruns, the requested rate is
            # simply not achievable on this machine (usually CPU inference).
            # The planner auto-rescales so play stays correct, but a matched
            # --hz removes the churn.
            if self.n_over == self.n + 1 and self.n_over == 150:
                ach = 1.0 / (sum(self.periods) / len(self.periods))
                print(f"[tick] NOTE: every tick overruns — this machine "
                      f"achieves ~{ach:.0f} Hz, not the requested "
                      f"{1.0 / self.period:.0f}. Play is auto-rescaled and "
                      f"correct; pass --hz {ach:.0f} to stop this churn, or "
                      f"speed up inference (install CUDA torch).",
                      flush=True)
        self._finish()

    def mark(self):
        """Eye-synchronised ticks: the loop already waited for a fresh eye
        sample, so record the period and adapt WITHOUT sleeping or counting
        an overrun."""
        if self.last is None:
            self.last = time.perf_counter()
            self.next = self.last
            return
        self._finish()

    def _finish(self):
        t = time.perf_counter()
        self.periods.append(t - self.last)
        self.last = t
        self.n += 1
        if (self.adapt and self.n >= self.ADAPT_WARMUP
                and self.n - self._last_adapt >= self.ADAPT_EVERY):
            self._last_adapt = self.n
            recent = sorted(list(self.periods)[-self.ADAPT_WINDOW:])
            k = recent[len(recent) // 2] / self.nominal
            rs = duration_scale(recent[len(recent) // 2])
            if abs(rs - self.ref_scale) > self.ADAPT_DEADBAND:
                self.ref_scale = rs
            if abs(k - self._applied) > self.ADAPT_DEADBAND:
                self._applied = _cp.set_tick_scale(k)
                print(f"[tick] sustained cadence {1.0 / (k * self.nominal):.1f} Hz "
                      f"— rescaling planner kinematics x{self._applied:.2f}",
                      flush=True)

    def stats(self):
        """Achieved cadence for the telemetry report."""
        if not self.periods:
            return {}
        s = sorted(self.periods)
        import statistics
        return {'hz': round(1.0 / statistics.mean(s), 2),
                'p90_ms': round(s[int(len(s) * 0.9)] * 1e3, 1),
                'overruns': self.n_over, 'ticks': self.n,
                'k_applied': round(self._applied, 3)}


# ── Overlay builders (screen-pixel space) ───────────────────────────────────
def _render_memory(viz, perception, backdrop, state, mv, fr, deaths, neutral):
    """Draw the overlay for the Xenia path. Uses the YOLO frame+boxes when the
    input is vision, otherwise a Xenia-window backdrop with boxes from RAM."""
    if getattr(perception, "collect_viz", False):
        frame = perception.last_frame
        boxes = perception.last_boxes or []
        ppx = perception.last_player_px
    else:
        frame = backdrop.read() if backdrop is not None else None
        boxes = [(*coords.game_to_pixel(e.gx, e.gy), e.w, e.h, e.label)
                 for e in state.entities]
        ppx = (None if (state.player_gx == 0 and state.player_gy == 0)
               else coords.game_to_pixel(state.player_gx, state.player_gy))
    lives = state.lives if state.lives < 100 else '-'
    action = "NEUTRAL" if neutral else f"mv {dir_name(mv)}  fire {dir_name(fr)}"
    hud = [f"W{state.wave}   S{state.score}   L{lives}",
           f"deaths {deaths}    {action}"]
    viz.render(frame, VizOverlay(entities=boxes, player=ppx,
                                 move_dir=mv, fire_dir=fr, hud=hud))


def _render_vision(viz, perception, mv, fr, blind, plain=False):
    """Draw the overlay for the hardware path (vision only). plain=True
    shows the raw feed without boxes/arrows (--visualize-plain)."""
    if plain:
        viz.render(perception.last_frame, VizOverlay(entities=[], player=None,
                                                     move_dir=0, fire_dir=0,
                                                     hud=[]))
        return
    boxes = perception.last_boxes or []
    hud = [f"mv {dir_name(mv)}   fire {dir_name(fr)}",
           f"entities {len(boxes)}",
           (f"BLIND {blind}" if blind else "tracking")]
    viz.render(perception.last_frame,
               VizOverlay(entities=boxes, player=perception.last_player_px,
                          move_dir=mv, fire_dir=fr, hud=hud))


# ── Xenia menu navigation ───────────────────────────────────────────────────
def _focus_xenia_window() -> None:
    """Best-effort: bring the Xenia window to the foreground so it receives
    XInput. No-op if win32gui isn't available."""
    try:
        import win32gui
        hwnd = win32gui.FindWindow(None, None)  # placeholder; enumerate instead

        def _cb(h, acc):
            if win32gui.IsWindowVisible(h) and "xenia" in win32gui.GetWindowText(h).lower():
                acc.append(h)
        found = []
        win32gui.EnumWindows(_cb, found)
        if found:
            win32gui.SetForegroundWindow(found[0])
    except Exception:
        pass


def _olc_advancing(gsr, wait: float = 0.15) -> bool:
    """True if the 60Hz outer-loop counter is advancing (game actually running)."""
    try:
        s1 = gsr.read(wait_new_frame=False)
        if s1 is None or s1.wave == 0:
            return False
        olc1 = s1.outer_loop_count
        time.sleep(wait)
        s2 = gsr.read(wait_new_frame=False)
        return s2 is not None and s2.outer_loop_count > olc1
    except Exception:
        return False


def wait_for_game_start(controller, gsr, attempts: int = 20) -> None:
    """Exit the attract/game-over screen and press A until gameplay is confirmed
    (wave > 0 and the outer-loop counter advancing)."""
    print("[harness] navigating menus...")
    _focus_xenia_window()
    time.sleep(0.5)
    controller.press_start()          # exit attract / game-over
    time.sleep(1.5)
    for _ in range(attempts):
        s = gsr.read(wait_new_frame=False)
        if s is not None and s.wave > 0 and _olc_advancing(gsr):
            print(f"[harness] gameplay confirmed (wave {s.wave})")
            return
        controller.press_a()
        time.sleep(1.0)
    print("[harness] WARNING: could not confirm gameplay - proceeding anyway")


# ── Xenia game loop (memory bookkeeping) ────────────────────────────────────
def play_memory_game(brain, perception, controller, gsr, *,
                     frame_sync: bool = True, hz: float = 15.0,
                     visualizer=None, backdrop=None):
    """Play one game with full memory-based bookkeeping. Returns
    (max_wave, max_score, deaths). `perception` supplies the decision input;
    it may read the same GameState (memory) or capture the screen (vision)."""
    clock = TickClock(hz=hz)
    prev_wave = 0
    prev_lives = 0xFFFFFFFF
    prev_player_pos = (0, 0)
    prev_player_on_field = False
    was_ever_in_game = False
    deaths = 0
    frozen_frames = 0
    ffff_ticks = 0
    suppress_death_frames = 0
    wave_blind_until = 0.0
    last_wave_change = 0.0
    wave_reposition_guard_until = 0.0
    wave_entities_seen = False
    last_valid_entities = []
    max_wave = 0
    max_score = 0

    while True:
        if frame_sync:
            # Phase-lock to the 60Hz frame counter: spin until it ticks over, then
            # read immediately (clean post-update window, deterministic ~1-frame
            # staleness). Bounded spin (~72ms) falls back to a plain read if the
            # counter stalls (paused/menu).
            base = gsr.peek_frame_counter()
            spins = 0
            while base is not None and spins < 120:
                c = gsr.peek_frame_counter()
                if c is None or c != base:
                    break
                spins += 1
                time.sleep(0.0006)
            state = gsr.read(wait_new_frame=False)
        else:
            state = gsr.read(wait_new_frame=False)

        if state is None:
            clock.wait()
            continue

        max_wave = max(max_wave, state.wave)
        max_score = max(max_score, state.score)
        if state.wave > 0:
            was_ever_in_game = True

        # ── Wave-start blind window (JIT accumulator warmup) ──
        # Patches state.entities only; vision perception ignores it harmlessly.
        if time.time() < wave_blind_until:
            if last_valid_entities:
                state.entities = last_valid_entities
        elif not wave_entities_seen:
            if len(state.entities) >= 8:
                wave_entities_seen = True
                last_valid_entities = state.entities
            elif last_valid_entities:
                state.entities = last_valid_entities
        elif len(state.entities) >= 4:
            last_valid_entities = state.entities

        # ── Game-over: lives -> 0xFFFFFFFF persisting ~3 s ──
        # lives == 0 means LAST LIFE, and the counter reads -1 transiently during
        # death freezes, so only quit when the -1 read PERSISTS.
        if (was_ever_in_game and state.lives == 0xFFFFFFFF and prev_lives < 100):
            ffff_ticks += 1
            if ffff_ticks > 45:                      # 3 s at 15 Hz
                print(f"\n[harness] GAME OVER (lives)  W{prev_wave} S{max_score} D={deaths}")
                controller.neutral()
                return max_wave, max_score, deaths
        else:
            ffff_ticks = 0

        # ── Game-over: frozen 7 s outside transitions ──
        cur_pos = (state.player_gx, state.player_gy)
        if (cur_pos == prev_player_pos and cur_pos != (0, 0)
                and suppress_death_frames == 0
                and time.time() >= last_wave_change + 6.0):
            frozen_frames += 1
            if frozen_frames > 105:                  # 7 s at 15 Hz
                print(f"\n[harness] GAME OVER (frozen)  W{prev_wave} S{max_score} D={deaths}")
                controller.neutral()
                return max_wave, max_score, deaths
        else:
            frozen_frames = 0

        # ── Wave change ──
        if state.wave != prev_wave:
            suppress_death_frames = 10
            wave_blind_until = time.time() + 0.35
            last_wave_change = time.time()
            wave_reposition_guard_until = time.time() + 1.4
            last_valid_entities = []
            wave_entities_seen = False
            frozen_frames = 0
            brain.reset()
            perception.reset()
            print(f"[harness] === WAVE {state.wave} ===  S{state.score}")
            prev_wave = state.wave

        # ── Death detection ──
        player_on_field = cur_pos != (0, 0)
        died = False
        if suppress_death_frames > 0:
            suppress_death_frames -= 1
        else:
            if not player_on_field and prev_player_on_field:
                died = True                          # pos -> (0,0): real death
            elif (was_ever_in_game and prev_player_pos != (0, 0) and player_on_field
                  and time.time() >= wave_reposition_guard_until):
                dx = state.player_gx - prev_player_pos[0]
                dy = state.player_gy - prev_player_pos[1]
                if dx * dx + dy * dy > 400:          # teleport = respawn/reposition
                    died = True
        if died:
            deaths += 1
            suppress_death_frames = 5
            brain.reset(new_wave=False)           # same wave: FSM_SWARM_EVADE_WAVE_NG keeps its grunt latch
            perception.reset()
            print(f"[harness]  ** DIED #{deaths} **  W{state.wave} S{state.score}")
        prev_player_pos = cur_pos
        prev_player_on_field = player_on_field
        if suppress_death_frames == 0 and state.lives < 100:
            prev_lives = state.lives

        # ── Decide & act ──
        cur_mv = cur_fr = 0
        neutral = suppress_death_frames > 0 or not player_on_field
        if neutral:
            controller.neutral()
        else:
            obs = perception.perceive(state)
            if obs.player is None:                   # blind this tick
                # Keep tracking alive on the enemies we DID see, or every
                # track resumes a tick stale with a halved velocity.
                if obs.entities:
                    brain.blind_tick(obs.entities)
                controller.neutral()
                neutral = True
            else:
                cur_mv, cur_fr = brain.decide(obs.player, obs.entities)
                controller.move_shoot(cur_mv, cur_fr)

        # ── Visualize (after acting, so it never delays actuation) ──
        if visualizer is not None and visualizer.enabled:
            _render_memory(visualizer, perception, backdrop, state,
                           cur_mv, cur_fr, deaths, neutral)

        clock.wait()


# ── Hardware menu navigation (vision-guarded) ───────────────────────────────
def _sense_in_game(perception, hud_reader, seconds=3.0, hz=5.0):
    """True only if a valid HUD read (score or wave) and a detected player
    have each been seen within the window (not necessarily the same frame —
    the HUD flashes). The attract demo passes this — by design: it is real
    gameplay footage, and latching onto it self-corrects through the
    game-over retry cycle.

    History: this used to require the arena BORDER row, because early menu
    screens faked digit reads (title art '2084'/'1982') and even a player
    box (demo thumbnail on the achievements screen). Round 6 removed the
    border entirely (operator directive): some waves draw no border, and
    the border watchdog it fed threw away every game at wave 9. The menu
    digit-art that motivated it is now killed upstream instead — the mod-25
    score gate (2084 % 25 != 0) and letter-negative templates reject those
    reads at the OCR layer."""
    saw_player = saw_hud = False
    t_end = time.time() + seconds
    while time.time() < t_end:
        obs = perception.perceive(None)
        if obs is not None and obs.player is not None:
            saw_player = True
        frame = getattr(perception, "last_frame", None)
        if frame is not None:
            if hud_ocr.is_attract_demo(frame):
                # The attract demo passes score/player checks (it is real
                # gameplay footage); its green spotlight vignette is the one
                # thing a real game never draws. Treat it as NOT-in-game so the
                # A-press ladder keeps trying and escalates to the escape
                # sequence, instead of the bot ticking against the demo.
                saw_player = saw_hud = False
                time.sleep(1.0 / hz)
                continue
            r = hud_reader.read(frame)
            if r['score'] is not None or r['wave'] is not None:
                saw_hud = True
        if saw_player and saw_hud:
            return True
        time.sleep(1.0 / hz)
    return False


def ensure_game_running(perception, hud_reader, controller,
                        attempts: int = 8, use_start: bool = False,
                        after_game_over: bool = False,
                        escape_first: bool = False) -> bool:
    """Get a game running by pressing A — no blocking pre-sense.

    Why blind-A is CORRECT here (two live lessons, one per direction):
      * Hardware round 1: pressing START on the real console's shell backs
        out of menus / lands in settings — so Start and B/Back are never
        sent (`use_start` re-enables Start for rigs that need it).
      * A "don't press while a game is visible" guard is UNSATISFIABLE and
        unnecessary: Robotron's attract mode plays a real gameplay demo with
        a real HUD and player sprite, indistinguishable per-frame from our
        own game — the guard locked onto the attract screen forever (seen
        live). And with an A-only policy there is nothing to guard: A does
        NOTHING during gameplay (fire is the right stick), resumes from
        pause, advances attract, and is 'One Player Start' on the chooser.
        There is no screen on the A-path where pressing A hurts.

    Sensing (HUD readable / player detected) is used only to STOP pressing
    and report; a false confirmation from the attract demo self-corrects,
    because the demo ends, the bookkeeper times out, and --loop calls this
    again — retry-until-real converges where refuse-to-press stuck.

    `escape_first`: last-resort ladder for a rig somehow stuck in a shell
    menu (only reachable if presses outside the A-path happened — e.g. an
    operator's stray input). B backs out one level, UP x5 walks to the top
    of any list, then the normal A presses run. Never used on the first
    recovery attempt: B is 'Exit Game' on some screens, so it is earned
    only by repeated failure of the safe path."""
    # HARDWARE-SIM only (no-op when no Xenia window exists): Xenia ignores
    # XInput while unfocused, so on the emulator rehearsal the A presses
    # below reached nothing and the attract demo passed the in-game sense
    # (seen live 2026-09-04: two smoke runs "played" the demo for 20 min).
    _focus_xenia_window()
    if escape_first:
        print("[harness] recovery escalation: B (back out), UP x5, then A")
        controller.press_b()
        time.sleep(1.2)
        for _ in range(5):
            controller.move_shoot(1, 0)      # stick up = menu cursor up
            time.sleep(0.2)
            controller.neutral()
            time.sleep(0.35)
    if use_start or after_game_over:
        # After a CONFIRMED game over: Start once (skips/confirms the
        # high-score NAME ENTRY, which otherwise wants 17 A presses) plus a
        # few fire-stick-up nudges (operator request — helps the entry
        # cursor along; harmless on every other screen). Safe here: the
        # game is over, so the pause-menu hazard is absent.
        print("[harness] game over — Start + fire-up nudges to clear the "
              "name-entry screen")
        controller.press_start()
        time.sleep(1.0)
        for _ in range(3):
            controller.move_shoot(0, 1)      # fire stick up
            time.sleep(0.15)
            controller.neutral()
            time.sleep(0.3)
        time.sleep(0.6)
    print("[harness] pressing A until a game is on (A is a no-op in-game)")
    # At least 3 presses before trusting the sense: on a fresh boot the first
    # A only dismisses the XBLA title layer, and the attract story screen
    # behind it passes _sense_in_game (hulk sprite reads as a player, the
    # "00" digits as a score) — the ladder then stopped after ONE press and
    # sat on the attract loop for 20 minutes (hardware-sim, 2026-09-04, twice).
    # A is a no-op during gameplay, so the extra presses cost nothing.
    min_presses = 3
    for i in range(attempts):
        controller.press_a()
        time.sleep(1.0)
        if i + 1 < min_presses:
            continue
        if _sense_in_game(perception, hud_reader, seconds=2.0):
            print("[harness] gameplay (or attract demo) visible — playing; "
                  "if this was the demo, the game-over cycle retries")
            return True
    print("[harness] WARNING: nothing game-like visible after "
          f"{attempts} A presses — check the TV/capture; will keep playing "
          "if a game appears")
    return False


def auto_lead_target(median_ticks, from_reversal):
    """Player forward-prediction (ticks) from a measured loop latency.

    Reversal estimator (round 15): the emulator's reversals show at +2 and its
    validated lead is 1.5, so lead = reversal - 0.5; the console's +3 gives
    2.5. Legacy change-based estimator: lead = act + 0.5 (round 12 rule,
    since that estimator understates by ~half a tick). Clamped to [0.5, 3.5]."""
    if from_reversal:
        return min(max(float(median_ticks) - 0.5, 0.5), 3.5)
    return min(max(float(median_ticks) + 0.5, 0.5), 2.5)


class TickDurations:
    """Applies the tick-count durations at a given duration_scale to the brain
    (lag, lead, coaster TTL), the hold-action count and, on the un-threaded
    eye, the player-box hold. With the threaded eye (eye-sync) the player-box
    hold counts EYE frames, whose rate eye-sync does not change, so it is left
    alone. An auto-lead value was measured in ticks of the live cadence, so
    once it has set the lead the lead is not scaled again."""

    def __init__(self, brain, perception, hold_action):
        self.brain, self.perception = brain, perception
        coaster = getattr(brain, 'coaster', None)
        self.base = dict(lag=brain.lag_ticks, lead=brain.player_lead_ticks,
                         hold=hold_action,
                         ttl=None if coaster is None else coaster.ttl,
                         phold=None if hasattr(perception, 'wait_new')
                         else getattr(perception, 'max_player_hold', None))
        self.scale = 1.0
        self.hold_action = hold_action
        self.lead_auto = False

    def apply(self, s):
        """True if anything changed."""
        if s == self.scale:
            return False
        self.scale, b = s, self.base
        self.brain.save_tick_scale = s          # FSM_SAVE_GRUNT cap counts game time
        d = scaled_durations(s, b['lag'], b['lead'], b['hold'], b['phold'], b['ttl'])
        self.brain.lag_ticks = d['lag_ticks']
        if not self.lead_auto:
            self.brain.player_lead_ticks = d['player_lead']
        if b['ttl'] is not None:
            self.brain.coaster.ttl = d['coaster_ttl']
        self.hold_action = d['hold_action']
        if b['phold'] is not None:
            self.perception.max_player_hold = d['player_hold']
        return True

    def describe(self):
        b = self.brain
        return (f"lag {b.lag_ticks:.2f} lead {b.player_lead_ticks:.2f} "
                f"hold-action {self.hold_action}"
                + (f" player-hold {self.perception.max_player_hold}"
                   if self.base['phold'] is not None else "")
                + ("" if self.base['ttl'] is None else
                   f" coaster-ttl {b.coaster.ttl:.1f}"))


# ── Hardware game loop (vision only, no memory) ─────────────────────────────
def console_knob_resets(brain, bookkeeper, prev, raw=None):
    """Per-wave / per-death reset of the default-off knobs' state on the console path, which (unlike the lab's
    play_memory_game) never calls brain.reset() mid-game. `prev` = (wave, deaths) as of the last call, (None, 0)
    at the start; returns the new pair. A change of the bookkeeper's debounced wave from a known value ->
    brain.reset_knob_state(new_wave=True); a rise of its death count (the 'death' event) on the same wave ->
    new_wave=False. Only knob-owned state is touched (never the velocity tracker / coaster / last_mv).

    The wave also goes to brain.set_wave() for the wave-dependent knobs (engine/tactics.py), but only while it is
    trustworthy: `raw` = the last wave number the HUD reader actually saw (None = none yet in this game) must
    agree with the debounced wave (mod 100, the console counter wraps) and no game over may be showing. Anything
    else is None, which leaves those knobs off."""
    wave, deaths = bookkeeper.wave, bookkeeper.deaths
    pwave, pdeaths = prev
    if pwave is not None and wave is not None and wave != pwave:
        brain.reset_knob_state(new_wave=True)
    elif deaths > pdeaths:
        brain.reset_knob_state(new_wave=False)
    set_wave = getattr(brain, "set_wave", None)
    if set_wave is not None:
        known = (wave is not None and raw is not None and raw % 100 == wave % 100
                 and not getattr(bookkeeper, "game_over_fired", False))
        set_wave(wave if known else None)
    return (wave if wave is not None else pwave), deaths


def play_vision_game(brain, perception, controller, *, hz: float = 15.0,
                     start_seq: bool = False, debug: bool = False,
                     visualizer=None, bookkeeper=None, hud_reader=None,
                     loop_games: bool = False, telemetry=None,
                     menu_start: bool = False, visualize_plain: bool = False,
                     auto_lead: bool = False, games_limit: int = 0,
                     eye_sync_ms: float = 0.0, hold_action: int = 0,
                     trace=None):
    """Minimal loop for real hardware. Runs until interrupted (Ctrl+C). Plans and
    acts whenever the player is visible; goes neutral when it isn't.

    `trace` (trace.HardwareTrace, optional): per-tick decision records and
    death-window frames, fed AFTER the command is sent so recording never
    delays actuation. It reads the bookkeeper's deaths/game-over flags to
    know when to save a window.

    Game state comes from HUD OCR when a font is available (hud_reader +
    bookkeeper): score/wave/lives are read off the video feed each tick, giving
    wave lines in the console, death detection via the lives icons, and a wave
    log robotron/ab_yolo.py can analyse — the same bookkeeping the emulator
    gets from guest RAM, minus nothing the tuning loop needs."""
    clock = TickClock(hz=hz)
    # Tick-count durations at the expected tick (the measured one refines it).
    durations = TickDurations(brain, perception, hold_action)
    clock.ref_scale = duration_scale(nominal_tick_s(
        hz, eye_sync_ms if hasattr(perception, "wait_new") else 0.0))
    durations.apply(clock.ref_scale)
    if hud_reader is not None:
        # Vision-guarded navigation: senses before pressing anything. Runs
        # even without --start — it's a no-op when a game is already on.
        ensure_game_running(perception, hud_reader, controller,
                            use_start=menu_start)
    elif start_seq:
        # No HUD font -> the old blind sequence, only on explicit request.
        print("[harness] BLIND start sequence (no HUD font to sense with) — "
              "Start, then A x4. Don't use this while a game is running: "
              "Start pauses and A presses navigate the pause menu.")
        controller.press_start()
        time.sleep(1.5)
        for _ in range(4):
            controller.press_a()
            time.sleep(1.0)
    print(f"[harness] vision loop running at {hz:.0f} Hz - Ctrl+C to stop")
    blind = 0
    last_cmd = None     # last (move, fire) sent (hold-action)
    hud_every = max(1, int(hz / 5))     # OCR ~5x/s is plenty for bookkeeping
    n = 0
    games_done = 0
    prev_go = False
    nav_fails = 0       # consecutive failed recoveries -> escalate to escape
    knob_prev = (None, 0)   # bookkeeper (wave, deaths) at the last console_knob_resets
    hud_raw = None          # last wave number the HUD reader saw (it blinks: None reads keep it)
    trace_summary = None
    try:
        while True:
            n += 1
            if clock.ref_scale != durations.scale and durations.apply(clock.ref_scale):
                print(f"[tick] decision tick ~{REF_TICK_S / clock.ref_scale * 1e3:.0f} ms "
                      f"- tick-count durations x{clock.ref_scale:.2f}: "
                      f"{durations.describe()}", flush=True)
            # AUTO-LEAD (hardware round 2): the actuation latency in TICKS
            # depends on the cadence this rig actually achieves (200 ms is 2
            # ticks at 10 Hz but 3 at 15), so a fixed default is only right
            # at one cadence. The act estimator measures it live from pure
            # vision; feed it back, exactly like the emulator's autocal.
            if (auto_lead and telemetry is not None and n % 300 == 0):
                # Round 16 (2026-09-16): a console A/B of the player lead,
                # 1.5 (round 15) vs 2.5 (round 16, from the reversal
                # estimator's 3-tick loop), showed no difference in deaths
                # per wave in any band (20 games vs 10), matching the MAME
                # latency lab's finding that a forward prediction does not
                # compensate actuation lag. So auto-lead keeps the validated
                # legacy rule; the reversal estimator is reported and
                # persisted as the rig's loop-latency DIAGNOSTIC only.
                rst = dict(n=0, median=None)
                st = telemetry.act.stats()
                if st['n'] >= 60 and st['median'] is not None:
                    # Stability gate: apply only when two consecutive checks
                    # agree (the median is whole-tick quantized, so one noisy
                    # early estimate can swing the lead by a full tick).
                    prev = getattr(play_vision_game, '_lead_prev', None)
                    play_vision_game._lead_prev = st['median']
                    if prev == st['median']:
                        # lead = act + 0.5, NOT act - 0.5. The old rule
                        # assumed the whole-tick-quantized median overstates
                        # the latency by half a tick; the MAME lab (2026-09-03,
                        # 40 games/arm, one tick of injected actuation lag)
                        # measured the opposite: lead 0.5 recovered NOTHING
                        # over no lead (NET -0.098 vs -0.091), lead 1.5 was
                        # the optimum (+0.068), 2.0+ over-shoots. The operator's
                        # rig measures act = 1.0 tick, so the old rule set 0.5
                        # every session — ~0.17 lives/wave left on the table —
                        # while the emulator's validated 1.5 fits act + 0.5.
                        want = auto_lead_target(st['median'], st is rst)
                        if abs(want - brain.player_lead_ticks) >= 0.25:
                            print(f"[brain] auto-lead: measured act "
                                  f"{st['median']:.1f} ticks (n={st['n']}) "
                                  f"-> player-lead {want:.2f} (was "
                                  f"{brain.player_lead_ticks:.2f})")
                            brain.player_lead_ticks = want
                            durations.lead_auto = True
            obs = perception.perceive(None)
            frame = getattr(perception, "last_frame", None)
            if telemetry is not None:
                telemetry.frame(frame)
                telemetry.periodic_frame(frame)
            if (hud_reader is not None and bookkeeper is not None
                    and n % hud_every == 0 and frame is not None):
                r = hud_reader.read(frame)
                bookkeeper.feed(r, player_visible=(obs.player is not None))
                if r.get("wave") is not None:
                    hud_raw = r["wave"]
                elif r.get("wave_zero"):
                    hud_raw = 0
                knob_prev = console_knob_resets(brain, bookkeeper, knob_prev, hud_raw)
                if telemetry is not None:
                    telemetry.hud(r, frame)
                # Deaths need no input (the game respawns automatically; the
                # bookkeeper counts them from the lives icons). GAME OVER is
                # the only state needing action: restart via the same vision-
                # guarded navigator, which presses nothing until the HUD has
                # been gone for a full sensing window. There is NO separate
                # mid-game watchdog any more: rounds 5 and 6 both proved the
                # watchdog itself was the thing throwing games away (border
                # missing on wave 9; score OCR blind past 100k), while the
                # menu-stuck state it guarded against is only reachable
                # through button presses this loop no longer makes. If a
                # menu is somehow reached anyway, the game-over path fires
                # (no HUD, no player) and recovery ESCALATES on repeated
                # failure below.
                # --games N: count completed games, exit cleanly at the limit
                # (telemetry still written by the finally block).
                if bookkeeper.game_over_fired and not prev_go:
                    # A real game over needs every life lost, so a "game" that
                    # ends with ZERO deaths was the attract demo (seen on the
                    # hardware-sim 2026-09-06: W1-4, 0 deaths, counted as a
                    # completed game and satisfied --games 1). Don't count it;
                    # the restart path below presses A again.
                    if bookkeeper.deaths == 0:
                        print(f"[harness] attract demo ended (W{bookkeeper.max_wave}, "
                              f"0 deaths) — not a game; restarting")
                    else:
                        games_done += 1
                        if games_limit and games_done >= games_limit:
                            print(f"[harness] {games_done} games completed "
                                  f"(--games {games_limit}) — stopping")
                            return
                prev_go = bookkeeper.game_over_fired
                if bookkeeper.game_over_fired and loop_games:
                    controller.neutral()
                    brain.reset()
                    hud_raw = None          # the next game's wave is unknown until it is read
                    getattr(brain, "set_wave", lambda w: None)(None)
                    perception.reset()
                    ok = ensure_game_running(
                        perception, hud_reader, controller,
                        use_start=menu_start,
                        after_game_over=(nav_fails == 0),
                        escape_first=(nav_fails >= 2))
                    nav_fails = 0 if ok else nav_fails + 1
                    # Re-anchor the clock: navigation legitimately blocks for
                    # ~30s, and without this every restart printed a bogus
                    # 29,000 ms OVERRUN.
                    clock.next = None
            cur_mv = cur_fr = 0
            held = False
            if obs.player is None:
                blind += 1
                if obs.entities:
                    brain.blind_tick(obs.entities)   # keep tracks ageing
                if (durations.hold_action and last_cmd is not None
                        and blind <= durations.hold_action):
                    # Hold-action: keep the last command through a blink
                    # instead of snapping to a standstill.
                    controller.move_shoot(*last_cmd)
                    cur_mv, cur_fr = last_cmd
                    held = True
                else:
                    controller.neutral()
            else:
                blind = 0
                cur_mv, cur_fr = brain.decide(obs.player, obs.entities)
                controller.move_shoot(cur_mv, cur_fr)
                last_cmd = (cur_mv, cur_fr)
                if debug:
                    print(f"[vision] p=({obs.player[0]:.0f},{obs.player[1]:.0f}) "
                          f"n={len(obs.entities)} mv={cur_mv} fr={cur_fr}")
            if telemetry is not None:
                telemetry.tick(cur_mv, obs.player,
                               getattr(perception, "last_boxes", None), frame)
            if trace is not None:
                try:
                    trace.tick(frame=frame, obs=obs, move=cur_mv, fire=cur_fr,
                               blind=blind, held=held, bookkeeper=bookkeeper,
                               sampled_at=getattr(perception, "latest_t", None),
                               seq=getattr(perception, "seq", None), brain=brain)
                except Exception as e:      # noqa: BLE001 — a recorder bug must
                    trace_errors = getattr(play_vision_game, '_trace_errors', 0) + 1
                    play_vision_game._trace_errors = trace_errors
                    if trace_errors <= 3:   # never end a console run
                        print(f"[trace] tick error (recording continues): {e}",
                              flush=True)
                    if trace_errors == 50:
                        print("[trace] too many errors — trace disabled for "
                              "this run", flush=True)
                        trace = None
            if visualizer is not None and visualizer.enabled:
                _render_vision(visualizer, perception, cur_mv, cur_fr, blind,
                               plain=visualize_plain)
            if eye_sync_ms > 0 and hasattr(perception, "wait_new"):
                # Eye-synchronised decision: wait out a cadence floor, then
                # decide the moment the NEXT eye sample lands (the snapshot is
                # ~1 ms old instead of a mean half-eye-period). Measured on the
                # emulator: vision age 0.82 -> 0.51 ticks at ~14 Hz.
                floor = (clock.last if clock.last is not None else time.perf_counter()) \
                    + eye_sync_ms / 1000.0
                rem = floor - time.perf_counter()
                if rem > 0:
                    time.sleep(rem)
                perception.wait_new(perception.seq, timeout=0.08)
                clock.mark()
            else:
                clock.wait()
    finally:
        # Ctrl+C included: the operator's report must survive any exit.
        if trace is not None:
            try:
                s = trace.close()
                d = s.get('decisions') or {}
                trace_summary = {k: d.get(k) for k in
                                 ('ticks', 'written', 'truncated', 'truncated_at_tick', 'error')}
                r = s.get('deaths') or {}
                print(f"[trace] {d.get('written', 0)} decision ticks, "
                      f"{r.get('events', 0)} death windows "
                      f"({r.get('written_frames', 0)} frames) written",
                      flush=True)
            except Exception as e:      # noqa: BLE001 — never mask the report
                print(f"[trace] close failed: {e}", flush=True)
        if telemetry is not None:
            src = getattr(perception, 'source', None)
            cap_stats = src.stats() if hasattr(src, 'stats') else None
            telemetry.finalize(tick_stats=clock.stats(),
                               center_off=getattr(perception,
                                                  'center_measured', None),
                               capture_stats=cap_stats,
                               player_lead=getattr(brain, 'player_lead_ticks', None),
                               decision_trace=trace_summary)
