"""Command-line entry point. Selects an input source, an output method, and the
matching harness from flags (or a JSON config file) with sensible per-mode
defaults, wires them together, and runs.

Two modes:
  xenia     emulator on this PC. Default: memory input + virtual gamepad (the
            wave-138 config). --input yolo switches to vision.
  hardware  real Xbox 360 over an HDMI capture card + serial controller. Vision
            is the only possible input; serial the only output.

Examples:
  # Best emulator bot (memory + vgamepad), play forever:
  python -m robotron_ai --mode xenia --loop

  # Emulator, vision input instead of memory:
  python -m robotron_ai --mode xenia --input yolo --loop

  # Real Xbox: HDMI capture on device 0, serial controller on COM3:
  python -m robotron_ai --mode hardware --device 0 --port COM3

  # Dry-run the wiring with no real devices:
  python -m robotron_ai --mode xenia --simulate --no-start
"""
import argparse
import json
import os
import sys
import traceback

from . import BUILD_ID
from . import brain as brain_mod
from . import console_log
from . import control
from . import harness
from . import perception as perc

_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_WEIGHTS = os.path.join(_PKG_DIR, "weights", "robotron.pt")

# Per-mode preset defaults. Any value left None on the command line (and absent
# from --config) is filled from here.
MODE_PRESETS = {
    "xenia": dict(input="memory", output="vgamepad", source="window"),
    "hardware": dict(input="yolo", output="serial", source="hdmi"),
}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="robotron_ai",
        description="Configurable Robotron 2084 AI player (Xenia emulator or real Xbox).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--mode", choices=["xenia", "hardware"], default="xenia",
                   help="target environment preset")
    p.add_argument("--config", default=None,
                   help="JSON file of defaults (command-line flags still win); a "
                        "\"knobs\" object in it sets engine knobs (see --list-knobs)")
    p.add_argument("--tag", default=None,
                   help="name for this session: goes into the report folder name "
                        "(logs/sessions/<stamp>_<tag>), report.json and the wave log, "
                        "so an A/B is labelled at the source")
    p.add_argument("--sessions-dir", default=None, metavar="DIR",
                   help="where session folders go (default logs/sessions inside the "
                        "package). Point it OUTSIDE the build folder, e.g. "
                        "C:\\robotron_sessions, so sessions survive taking a new build")
    p.add_argument("--no-session-log", action="store_true",
                   help="hardware: write nothing to disk for this run (no session "
                        "folder, report, trace, frames, deep/, HUD wave logs or "
                        "console log; an explicit --hud-log is still written). "
                        "Implies --no-trace and --no-deep-proof")
    p.add_argument("--knob", action="append", default=[], metavar="NAME=VALUE",
                   help="set an engine knob for this run (repeatable), e.g. "
                        "--knob VSEARCH_CLEAR_DANGER=24; --list-knobs shows them")
    p.add_argument("--list-knobs", action="store_true",
                   help="print every engine knob with its default, current value "
                        "and meaning, then exit")

    io = p.add_argument_group("input / output")
    io.add_argument("--input", choices=["memory", "yolo"], default=None,
                    help="perception source (hardware forces yolo)")
    io.add_argument("--output", choices=["vgamepad", "serial"], default=None,
                    help="controller (hardware forces serial)")
    io.add_argument("--source", choices=["window", "hdmi"], default=None,
                    help="frame source for yolo input")
    io.add_argument("--device", default=None,
                    help="HDMI capture device index or path (hdmi source)")
    io.add_argument("--capture-backend", choices=["auto", "msmf", "dshow", "magewell"],
                    default="auto", help="capture API for the card (hdmi); 'magewell' "
                    "talks to a Pro Capture card through Magewell's SDK (pip install "
                    "pymagewell) instead of DirectShow")
    io.add_argument("--magewell-mode", choices=["lowlatency", "normal"], default="lowlatency",
                    help="magewell backend: pull each frame while the card is still "
                         "receiving it (lowlatency) or after it is complete (normal)")
    io.add_argument("--magewell-chunk", type=int, default=64,
                    help="magewell lowlatency: lines per transfer chunk (64, 128, 256)")
    io.add_argument("--capture-fourcc", default=None,
                    help="capture pixel format to request, e.g. MJPG or YUY2")
    io.add_argument("--capture-fps", type=int, default=None,
                    help="capture rate to request from the card, e.g. 60")
    io.add_argument("--capture-res", default=None,
                    help="capture size to request, e.g. 1920x1080 (downscaled "
                         "to 1280x720 for the model)")
    io.add_argument("--probe-capture", action="store_true",
                    help="measure every capture backend/format on --device and "
                         "print the best flags, then exit (no game needed)")
    io.add_argument("--port", default=None,
                    help="serial port for the hardware controller (e.g. COM3)")
    io.add_argument("--baud", type=int, default=9600, help="serial baud rate")
    io.add_argument("--simulate", action="store_true",
                    help="don't open real devices — print output instead (testing)")

    vis = p.add_argument_group("vision (yolo)")
    vis.add_argument("--weights", default=None,
                     help=f"YOLO weights (default: bundled {os.path.basename(DEFAULT_WEIGHTS)})")
    vis.add_argument("--conf", type=float, default=0.30,
                     help="YOLO confidence floor (raised per-class internally). "
                          "0.30 is the validated production setting; note it "
                          "FLOORS the per-class gates, so lower values let the "
                          "hand-tuned per-class table take effect instead")
    vis.add_argument("--track", action="store_true",
                     help="use ByteTrack temporal smoothing instead of per-frame predict")
    vis.add_argument("--player-hold", type=int, default=6,
                     help="max blind frames to hold last player position")
    vis.add_argument("--threaded-eye", action="store_true",
                     help="run capture+inference on a background thread and "
                          "decide on the freshest result (implied by --eye-sync)")
    vis.add_argument("--eye-sync", type=float, default=55.0, metavar="MS",
                     help="eye-synchronised decisions: after MS ms since the "
                          "last decision, decide the moment the next eye "
                          "sample lands (e.g. 55 -> ~14 Hz, vision age 0.82 "
                          "-> 0.51 ticks on the emulator). 0 = fixed clock. "
                          "Default ON since 2026-09-04: deaths/wave -0.10, p=0.005")
    vis.add_argument("--hold-action", type=int, default=4, metavar="N",
                     help="on a blind tick repeat the last stick command for "
                          "up to N ticks instead of going neutral (0 = off). "
                          "Default 4: with eye-sync it was the best arm of the "
                          "2026-09-04 factorial (NET +0.086 vs base -0.086)")
    vis.add_argument("--center-off", default=None,
                     help="manual box-center correction 'dx,dy' in px, added "
                          "to every detection (from offline analysis of the "
                          "telemetry's box_center diagnostic; default none)")
    vis.add_argument("--imgsz", type=int, default=None,
                     help="inference size override (default: model native "
                          "1280). WARNING: 640 measured on hardware round 2 "
                          "breaks classification (player read as Civilian, "
                          "player_visible 0.20) — don't use it; fix speed "
                          "with CUDA torch instead")

    brn = p.add_argument_group("brain")
    brn.add_argument("--hz", type=float, default=15.0,
                     help="decision rate (do not change: planner is tuned for 15)")
    brn.add_argument("--lag-ticks", type=float, default=None,
                     help="entity latency extrapolation in ticks (default: 0.25 memory / 0.7 vision; 0.7 won the 2026-09-06 lead A/B)")
    brn.add_argument("--player-lead", type=float, default=None,
                     help="player forward-prediction ticks "
                          "(default: 0.45 memory / 1.5 vision)")
    brn.add_argument("--fire-alt", dest="fire_alt", action="store_true", default=None,
                     help="fire-direction alternation: when the fire direction "
                          "would repeat and a second killable target is in range, "
                          "fire at it this tick (ROM fires 2 frames after a change "
                          "vs every 8 held: ~2x laser throughput). DEFAULT ON for "
                          "vision since 2026-09-15 (Xenia vision W5-25 deaths/wave "
                          "1.06 -> 0.81; uncapped games W117, W90); this flag "
                          "only matters for memory input")
    brn.add_argument("--no-fire-alt", dest="fire_alt", action="store_false",
                     help="force fire alternation off")
    brn.add_argument("--vel-ema", type=float, default=0.5,
                     help="velocity EMA alpha (1.0 = raw, lower = smoother)")
    brn.add_argument("--no-frame-sync", action="store_true",
                     help="disable 60Hz frame-sync (memory input only)")

    run = p.add_argument_group("run")
    run.add_argument("--games", type=int, default=0,
                     help="hardware --loop: stop cleanly after N completed "
                          "games (0 = run until Ctrl+C)")
    run.add_argument("--loop", action="store_true",
                     help="replay games back-to-back (hardware: auto-restart "
                          "after game over via the vision-guarded navigator)")
    run.add_argument("--no-start", action="store_true",
                     help="xenia: skip menu navigation (game already running)")
    run.add_argument("--start", action="store_true",
                     help="hardware: send a blind start-button sequence first")
    run.add_argument("--menu-start", action="store_true",
                     help="menu nav may press Start before the A presses "
                          "(default OFF: real-hardware round 1 showed Start "
                          "backs out of the console's menus; A alone is safe)")
    run.add_argument("--visualize-plain", action="store_true",
                     help="with --visualize: show the raw feed without "
                          "detection boxes/arrows")
    run.add_argument("--visualize", "--show-overlay", action="store_true",
                     dest="visualize",
                     help="open a live window showing the feed with annotated "
                          "sprite boxes, player, threat vectors, and the chosen "
                          "move/fire (debug/demo). q or close to hide.")
    run.add_argument("--debug", action="store_true", help="verbose per-tick output")
    run.add_argument("--no-hud", action="store_true",
                     help="hardware: disable HUD OCR bookkeeping (score/wave/"
                          "death tracking read off the video feed)")
    run.add_argument("--hud-log", default=None,
                     help="hardware: per-wave JSONL path for HUD bookkeeping "
                          "(default: hud_waves.jsonl in the session folder; "
                          "analysable with robotron/ab_yolo.py --log)")
    run.add_argument("--no-trace", action="store_true",
                     help="hardware: disable the per-tick decision trace and "
                          "death-window frames (on by default; written into "
                          "the session folder — see README)")
    run.add_argument("--trace-dir", default=None,
                     help="hardware: where the trace goes (default: the "
                          "session folder, so one zip carries everything)")
    run.add_argument("--no-deep-proof", action="store_true",
                     help="hardware: don't save the deep/ proof screenshots of "
                          "deep games (score/wave tracking is unaffected)")
    run.add_argument("--death-seconds", type=float, default=4.5, metavar="S",
                     help="hardware trace: seconds of frames kept before each "
                          "HUD death report (default 4.5: the collision is "
                          "~2-3 s before the report; ~40 MB of RAM per second)")
    run.add_argument("--max-deaths", type=int, default=120,
                     help="hardware trace: stop saving death windows after N "
                          "(default 120, ~3.7 MB each; round 15 hit the old "
                          "cap of 60 at game 4 of 10)")
    return p


def resolve_config(argv=None) -> argparse.Namespace:
    """Parse args, layer in --config, apply mode presets, and validate."""
    args = build_parser().parse_args(argv)

    # Layer a JSON config UNDER the command line: only fills values the user
    # didn't set (argparse default None / False).
    if args.config:
        with open(args.config) as f:
            cfg = json.load(f)
        for k, v in cfg.items():
            if hasattr(args, k) and getattr(args, k) in (None, False):
                setattr(args, k, v)

    if args.no_session_log:
        args.no_trace = args.no_deep_proof = True

    preset = MODE_PRESETS[args.mode]
    for k in ("input", "output", "source"):
        if getattr(args, k) is None:
            setattr(args, k, preset[k])

    # ── Validate / force mode invariants ──
    if args.mode == "hardware":
        if args.input == "memory":
            sys.exit("error: --mode hardware has no memory access; use --input yolo")
        # serial + hdmi are the hardware DEFAULTS, but explicit flags win:
        # `--mode hardware --source window --output vgamepad` runs the exact
        # hardware code path (vision loop, HUD bookkeeping, guarded menu nav,
        # telemetry) against the emulator — the end-to-end rehearsal rig.
        if args.output != "serial":
            print(f"[cli] hardware mode with --output {args.output} — "
                  f"HARDWARE-SIM (emulator rehearsal), not a real rig")
        if args.source != "hdmi":
            print(f"[cli] hardware mode with --source {args.source} — "
                  f"HARDWARE-SIM (emulator rehearsal), not a real rig")
    if args.input == "yolo" and args.weights is None:
        args.weights = DEFAULT_WEIGHTS
    if args.output == "serial" and args.port is None:
        args.port = "COM3"
        print(f"[cli] no --port given; defaulting serial to {args.port}")

    # Brain defaults depend on the input path's freshness.
    if args.lag_ticks is None:
        args.lag_ticks = (brain_mod.DEFAULT_LAG_MEMORY if args.input == "memory"
                          else brain_mod.DEFAULT_LAG_VISION)
    args.auto_lead = False
    if args.player_lead is None:
        # Per-path leads (2026-07-29 A/B, 30 games/arm): the vision path's
        # calibrator measures actuation at 2.0 ticks INCLUDING pipeline age,
        # so vision leads 1.5 (max wave 14.6 -> 18.0, p=0.003 vs the old
        # shared 0.45); memory keeps the W158-validated 0.45.
        args.player_lead = (brain_mod.DEFAULT_LEAD_MEMORY if args.input == "memory"
                            else brain_mod.DEFAULT_LEAD_VISION)
        # No explicit --player-lead: REAL hardware rigs refine it live from
        # the measured actuation latency (act in ticks varies with the
        # achieved cadence, so no fixed default fits every rig). Gated to the
        # hdmi source: the window-capture hardware-sim runs on the emulator,
        # whose act=2.0/lead=1.5 is A/B-validated — a noisy early
        # estimate must not override it (seen in rehearsal: early median 1.0).
        args.auto_lead = (args.mode == "hardware" and args.source == "hdmi")
    # Frame-sync only makes sense reading guest memory each tick.
    args.frame_sync = (args.input == "memory") and not args.no_frame_sync
    return args


def _build_controller(cfg):
    if cfg.output == "vgamepad":
        return control.VgamepadController(simulate=cfg.simulate)
    return control.SerialController(cfg.port, baud=cfg.baud, simulate=cfg.simulate)


def _capture_info(source):
    """What we can cheaply say about a frame source, for the trace's capture
    key. Both MagewellSource (magewell.describe) and HdmiSource build this at
    open time and expose it as .info — HdmiSource's pump thread lives inside
    cv2.VideoCapture.grab()/retrieve() for the life of the source, and
    cv2.VideoCapture is not thread-safe, so its properties must not be read
    again from here."""
    return getattr(source, "info", None)


def _build_perception(cfg):
    if cfg.input == "memory":
        return perc.MemoryPerception()
    # vision
    if cfg.source == "hdmi":
        dev = cfg.device
        if isinstance(dev, str) and dev.isdigit():
            dev = int(dev)
        cap_size = None
        if cfg.capture_res:
            try:
                cw, ch = (int(v) for v in str(cfg.capture_res).lower().split("x"))
                cap_size = (cw, ch)
            except ValueError:
                sys.exit(f"error: --capture-res wants WxH, got {cfg.capture_res!r}")
        if cfg.capture_backend == "magewell":
            from . import magewell
            try:
                source = magewell.MagewellSource(width=1280, height=720, cap_size=cap_size,
                                                 mode=cfg.magewell_mode,
                                                 chunk_lines=cfg.magewell_chunk)
            except (ImportError, RuntimeError) as e:
                sys.exit(f"error: {e}")
        else:
            source = perc.HdmiSource(device=0 if dev is None else dev,
                                     backend=cfg.capture_backend,
                                     fourcc=cfg.capture_fourcc,
                                     fps=cfg.capture_fps, cap_size=cap_size)
    else:
        source = perc.XeniaWindowSource()
    if not os.path.exists(cfg.weights):
        sys.exit(f"error: weights not found: {cfg.weights}")
    print(f"[cli] YOLO weights: {cfg.weights}")
    vp = perc.VisionPerception(source, cfg.weights, conf=cfg.conf,
                               track=cfg.track, max_player_hold=cfg.player_hold,
                               imgsz=cfg.imgsz)
    if cfg.center_off:
        try:
            dx, dy = (float(v) for v in str(cfg.center_off).split(","))
            vp.center_off = (dx, dy)
            print(f"[cli] manual box-center correction: ({dx:+.1f}, {dy:+.1f})")
        except ValueError:
            sys.exit(f"error: --center-off wants 'dx,dy', got {cfg.center_off!r}")
    vp.collect_viz = cfg.visualize        # collect screen boxes for the overlay
    if getattr(cfg, "threaded_eye", False) or getattr(cfg, "eye_sync", 0):
        print("[cli] threaded eye: capture+inference on a background thread"
              + (f", eye-sync floor {cfg.eye_sync:.0f} ms" if cfg.eye_sync else ""))
        return perc.ThreadedVisionPerception(vp)
    return vp


def startup_block(cfg, environ=None):
    """The effective settings of this run, as a few console lines (the
    session's report.json carries the same, but the console never said)."""
    from . import knobs as knobs_mod
    env = os.environ if environ is None else environ
    vision = cfg.input == "yolo"
    sessions = "off" if cfg.no_session_log else (cfg.sessions_dir or "default")
    L = [f"[cli] settings: tag={cfg.tag or '-'} sessions={sessions} "
         f"port={cfg.port or '-'} conf={cfg.conf} eye-sync={cfg.eye_sync:g} ms"]
    if vision and cfg.source == "hdmi":
        cap = cfg.capture_backend + (f"/{cfg.magewell_mode}" if cfg.capture_backend == "magewell" else "")
        L[0] += f" capture={cap} res={cfg.capture_res or 'default'}"
    threaded = bool(vision and (cfg.eye_sync or getattr(cfg, "threaded_eye", False)))
    tick = harness.nominal_tick_s(cfg.hz, cfg.eye_sync if vision else 0.0)
    s = harness.duration_scale(tick)
    d = harness.scaled_durations(s, cfg.lag_ticks, cfg.player_lead, cfg.hold_action,
                                 cfg.player_hold, brain_mod.COASTER_TTL)
    L.append(f"[cli] tick-count durations at the expected {tick * 1e3:.1f} ms tick "
             f"(x{s:.2f} vs the {harness.REF_TICK_S * 1e3:.1f} ms reference; refined live): "
             f"lag={d['lag_ticks']:.2f} lead={d['player_lead']:.2f} hold-action={d['hold_action']} "
             f"player-hold={cfg.player_hold if threaded else d['player_hold']} "
             f"coaster-ttl={d['coaster_ttl']:.1f}"
             + (" (player-hold counts eye frames: not scaled)" if threaded else ""))
    pin = knobs_mod.pinned(env)
    eff = knobs_mod.effective_values(env, vision)
    L.append("[cli] knobs pinned: " + (" ".join(f"{k}={eff.get(k, env.get(k))}" for k in sorted(pin))
                                       if pin else "none"))
    L.append(f"[cli] build: {BUILD_ID}")
    diff = [f"{k}={v}" for k, v in eff.items()
            if v != knobs_mod.REGISTRY.get(k, (None,))[0] and k not in pin]
    if diff:
        L.append("[cli] other non-default effective knobs (vision defaults): " + " ".join(diff))
    return L


def main(argv=None) -> None:
    # Installed before anything prints; _run drops it again when this run
    # keeps no session folder.
    console = console_log.ConsoleLog()
    console.install()
    try:
        _run(argv, console)
    except BaseException as e:
        console.record_exception(e)
        raise
    finally:
        console.close()


def _run(argv, console) -> None:
    cfg = resolve_config(argv)
    if (cfg.mode != "hardware" or cfg.no_session_log or cfg.list_knobs
            or cfg.probe_capture):
        console.close()
    else:
        def _startup_folder():
            from .telemetry import session_dir
            return session_dir(cfg.tag, root=cfg.sessions_dir)
        console.fallback_dir = _startup_folder
    if cfg.list_knobs:
        from . import knobs as knobs_mod
        print(knobs_mod.describe(vision=(cfg.input == "yolo")))
        return
    if cfg.probe_capture:
        # Measurement only: no game, no controller, no model. Prints the
        # ranked capture configurations and the flags to use.
        from . import capture_probe
        dev = cfg.device
        if isinstance(dev, str) and dev.isdigit():
            dev = int(dev)
        capture_probe.probe(0 if dev is None else dev)
        return
    print(f"[cli] mode={cfg.mode} input={cfg.input} output={cfg.output} "
          f"source={cfg.source if cfg.input == 'yolo' else '-'} "
          f"lag={cfg.lag_ticks} lead={cfg.player_lead} "
          f"frame_sync={cfg.frame_sync}")
    print("\n".join(startup_block(cfg)), flush=True)

    brain = brain_mod.ChampionBrain(
        lag_ticks=cfg.lag_ticks, player_lead_ticks=cfg.player_lead,
        vel_ema_alpha=cfg.vel_ema,
        use_coaster=(cfg.input == "yolo"),   # vision only; memory is exact
        debug=cfg.debug, fire_alt=cfg.fire_alt)
    controller = _build_controller(cfg)

    from .visualize import Visualizer
    visualizer = Visualizer(enabled=cfg.visualize)

    try:
        if cfg.mode == "hardware":
            # CPU-inference check: the single biggest perf factor found in
            # hardware round 1 (a CPU-bound rig caps near 7 Hz at imgsz 1280).
            try:
                import torch
                if not torch.cuda.is_available():
                    print("[cli] NOTE: torch has no CUDA — inference runs on "
                          "CPU (~7 Hz ceiling). Fix with BOTH commands, in "
                          "order:  pip uninstall torch torchvision torchaudio"
                          "  THEN  pip install torch torchvision --index-url "
                          "https://download.pytorch.org/whl/cu130 . "
                          "Or run with --hz 6. Do NOT use --imgsz 640: it "
                          "breaks player/civilian classification (measured).")
            except Exception:
                pass
            perception = _build_perception(cfg)
            # Telemetry is always on for hardware (auto-lead reads it): the
            # rig owner just sends back the session folder and it answers the
            # port questions (act latency, cadence, capture pacing,
            # detection/HUD health, geometry) without them needing to know
            # what any of it means. --no-session-log keeps it in memory only.
            from .engine.clearance_planner import DXY
            from .telemetry import HardwareTelemetry, session_dir
            from . import knobs as knobs_mod
            if cfg.tag:
                os.environ.setdefault("ROBOTRON_ARM", cfg.tag)   # wave-log label
            out_dir = session_dir(cfg.tag, root=cfg.sessions_dir) if cfg.sessions_dir else None
            telemetry = HardwareTelemetry(DXY, out_dir=out_dir, tag=cfg.tag,
                                          config=knobs_mod.config_dict(cfg),
                                          knobs=knobs_mod.current_values(vision=True),
                                          write=not cfg.no_session_log,
                                          deep_proof=not cfg.no_deep_proof)
            telemetry.knobs_pinned = sorted(knobs_mod.pinned(os.environ))
            if cfg.no_session_log:
                print("[cli] session logging off (--no-session-log): no session folder")
            else:
                console.attach(telemetry.out)
                print(f"[cli] session folder: {telemetry.out}"
                      + (f"  (tag {cfg.tag})" if cfg.tag else "  (no --tag)"))
            # Rig calibration: a previous run's reversal-measured loop latency
            # is printed for the operator. It is NOT applied to the lead:
            # round 16's console A/B (lead 1.5 vs 2.5) found no effect.
            cal = HardwareTelemetry.load_calibration(telemetry.home)
            if cal:
                print(f"[cli] rig calibration: reversal latency "
                      f"{cal['reversal_median_ticks']} ticks "
                      f"({cal['reversal_samples']} samples, saved "
                      f"{cal['saved_utc']} UTC); emulator reference 2")
            hud_reader = bookkeeper = None
            if not cfg.no_hud:
                from . import hud_ocr
                if os.path.exists(hud_ocr.DEFAULT_FONT):
                    hud_reader = hud_ocr.HudReader()
                    log = cfg.hud_log or (
                        os.path.join(telemetry.out, "hud_waves.jsonl")
                        if telemetry.out else None)

                    def _ev(kind, **kw):
                        telemetry.deep.note_event(kind, **kw)
                        if kind == 'game_over':
                            telemetry.game_over(**kw)
                        if kind == 'wave_end':
                            print(f"[hud] === WAVE {kw['wave']} done ===  "
                                  f"deaths {kw['deaths']}  score +{kw['score']}")
                        elif kind == 'death':
                            print(f"[hud]  ** DIED #{kw['deaths']} **  "
                                  f"W{kw['wave']}")
                        elif kind == 'game_over':
                            # Two death figures on purpose: the HUD tally
                            # misses deaths while the icon row is full, the
                            # life economy (3 + score/25000) cannot.
                            print(f"[hud] GAME OVER  W{kw['wave']} "
                                  f"S{kw['score']} D={kw['deaths']} on the HUD, "
                                  f"{kw.get('lives_bought', '?')} by the life "
                                  f"economy (the true total)")
                        elif kind == 'new_game':
                            print("[hud] new game detected")
                    bookkeeper = hud_ocr.VisionBookkeeper(log_path=log,
                                                          on_event=_ev)
                    print(f"[cli] HUD OCR bookkeeping on — wave log: {log or 'off'}")
                else:
                    print("[cli] no HUD font (weights/hud_font.npz) — "
                          "running without score/wave bookkeeping")
            # Per-tick trace + death windows (2026-09-14): the console has
            # only ever sent back summaries, and the summaries do not
            # explain its W9-12 ceiling. Default ON; lives in the same
            # folder the operator already zips up.
            trace = None
            if not cfg.no_trace:
                from .trace import HardwareTrace
                trace_dir = cfg.trace_dir or telemetry.out
                src = getattr(perception, "source", None)
                trace = HardwareTrace(trace_dir, hz=cfg.hz,
                                      death_before_s=cfg.death_seconds,
                                      max_deaths=cfg.max_deaths,
                                      deaths=(bookkeeper is not None),
                                      capture_info=_capture_info(src),
                                      capture_source=src)
                print(f"[cli] decision trace + death windows -> {trace_dir}"
                      + ("" if bookkeeper is not None else
                         " (no HUD bookkeeping: decisions only)"))
            harness.play_vision_game(brain, perception, controller,
                                     hz=cfg.hz, start_seq=cfg.start, debug=cfg.debug,
                                     visualizer=visualizer,
                                     bookkeeper=bookkeeper, hud_reader=hud_reader,
                                     loop_games=cfg.loop, telemetry=telemetry,
                                     menu_start=cfg.menu_start,
                                     visualize_plain=cfg.visualize_plain,
                                     auto_lead=cfg.auto_lead,
                                     games_limit=cfg.games,
                                     eye_sync_ms=cfg.eye_sync,
                                     hold_action=cfg.hold_action,
                                     trace=trace)
        else:
            # Xenia: memory bookkeeping harness (works for memory OR vision input).
            from .engine.game_state import GameStateReader
            from .engine.xenia_memory import XeniaMemory
            gsr = GameStateReader(XeniaMemory())
            perception = _build_perception(cfg)
            # Memory input has no frame of its own; grab the Xenia window as the
            # overlay backdrop. Vision input reuses the frame YOLO saw.
            backdrop = None
            if cfg.visualize and cfg.input == "memory":
                backdrop = perc.XeniaWindowSource()
            skip_start = cfg.no_start
            while True:
                if not skip_start:
                    harness.wait_for_game_start(controller, gsr)
                w, s, d = harness.play_memory_game(
                    brain, perception, controller, gsr,
                    frame_sync=cfg.frame_sync, hz=cfg.hz,
                    visualizer=visualizer, backdrop=backdrop)
                print(f"[cli] RESULT  wave {w}  score {s}  deaths {d}")
                if not cfg.loop:
                    break
                skip_start = False
                brain.reset()
                perception.reset()
                import time
                time.sleep(2.0)
    except KeyboardInterrupt:
        print("\n[cli] stopped by user")
    except BaseException as e:
        # The hard exit below would swallow the error: say it here.
        if cfg.mode == "hardware":
            if not isinstance(e, SystemExit):
                traceback.print_exc()
            elif isinstance(e.code, str):
                print(e.code, file=sys.stderr)
        raise
    finally:
        controller.close()
        visualizer.close()
        # Hardware round 15: after --games N the process hung. The threaded
        # eye and the HDMI pump are daemon threads, and a daemon thread inside
        # a CUDA inference call at interpreter teardown deadlocks it. Stop
        # them with a bounded join, release the card, then exit hard: every
        # report (telemetry, trace) has already been written by the harness.
        perception = locals().get("perception")
        if perception is not None:
            try:
                if hasattr(perception, "stop"):
                    perception.stop(join=5.0)
                src = getattr(perception, "source", None)
                if src is not None and hasattr(src, "release"):
                    src.release()
            except Exception as e:      # noqa: BLE001
                print(f"[cli] cleanup: {e}")
        if cfg.mode == "hardware":
            console.close()                 # os._exit flushes nothing
            sys.stdout.flush()
            sys.stderr.flush()
            os._exit(0)


if __name__ == "__main__":
    main()
