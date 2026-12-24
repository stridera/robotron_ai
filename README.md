# robotron_ai

A configurable **Robotron 2084 AI player**. One decision core (an evolved
finite-state machine + a minimal-deviation clearance planner that reached
**wave 158** on memory input and **wave 55** on pure vision) driven by
swappable **input** and **output**, so the *same* bot plays on the **Xenia
emulator** and on **real Xbox 360 hardware**.

```
            INPUT (perception)                 BRAIN                OUTPUT (control)
  ┌─────────────────────────────────┐    ┌──────────────────┐   ┌─────────────────────┐
  │ memory   guest RAM  (Xenia)     │    │ velocity track   │   │ vgamepad  (Xenia)   │
  │ yolo     screen/HDMI + detector ├──▶│ latency predict  ├──▶│ serial    (real HW) │
  └─────────────────────────────────┘    │ FSM + planner    │   └─────────────────────┘
        window capture / HDMI card       └──────────────────┘     move+fire dirs 1..8
```

Everything lands in one **planner pixel space (665×492)** before the brain sees
it, so the input source is completely interchangeable.

---

## 🎮 Super simple: run it on your Xbox, step by step

No experience needed. Follow these in order.

**What you need before starting**
1. An **Xbox 360** with *Robotron: 2084* (the XBLA version), plugged into a TV.
2. An **HDMI capture card** (a little USB box; a cheap ~$15 one works). It
   splits or receives the Xbox's HDMI picture and shows up on the computer
   like a webcam.
3. The **serial controller box** (the custom device that plugs into a wired
   Xbox controller and takes commands over USB). Note which COM port Windows
   gives it (Device Manager → Ports → e.g. "COM3").
4. A **Windows PC** with an NVIDIA graphics card (recommended) and
   [Python 3.10 or newer](https://www.python.org/downloads/) installed —
   during install, tick the box that says **"Add Python to PATH."**

**Step 1 — Download the code**
- Go to the GitHub page for this project.
- Click the green **`<> Code`** button → **Download ZIP**.
- Right-click the downloaded file → **Extract All…** → put it somewhere easy,
  like `C:\robotron`.

**Step 2 — Install (one time only)**
- Open the extracted folder, click in the address bar of the window, type
  `cmd`, and press Enter. A black window opens in the right place.
- Copy-paste these two lines, pressing Enter after each. The second one
  downloads a few GB and takes a while — that's normal:

```bash
python -m venv .venv
.venv\Scripts\pip install -r robotron_ai\requirements.txt
```

**Step 3 — Plug things in**
- HDMI capture card → PC (and Xbox video going into it).
- Serial controller box → PC, and its controller plug → Xbox player-1 port.
- Turn on the Xbox and start Robotron so you can see the game on screen.

**Step 4 — Let the bot play**
- In that same black window, paste:

```bash
.venv\Scripts\python -m robotron_ai --mode hardware --device 0 --port COM3
```

- Change `COM3` to your serial port from Device Manager. If you get a black
  or wrong picture, try `--device 1` or `--device 2` (some capture cards show
  up more than once).
- The bot starts the game itself (it presses A, which is safe on every
  screen). You can also just start a game yourself — extra A presses do
  nothing during play.
- **If a message about CPU inference appears** (no CUDA): install the GPU
  version of PyTorch — run BOTH commands, in order (the uninstall matters;
  pip won't replace the CPU version otherwise):
  `.venv\Scripts\pip uninstall torch torchvision torchaudio`
  `.venv\Scripts\pip install torch torchvision --index-url https://download.pytorch.org/whl/cu130`
  (Don't use `--imgsz 640` — it makes the bot misread the player as a
  civilian and freeze.)

**What you should expect**
- The first start takes ~30-60 seconds (the vision model warms up). Then the
  player will start dodging, shooting, and rescuing the family on its own,
  15 decisions per second.
- It plays *well*. On the emulator it now typically reaches **wave 40+** and
  its record is **wave 198** (2026-09-15, after the fire-alternation change
  below). It will still die eventually; that's Robotron.
- Want to watch what it's "seeing"? Add `--visualize` to the command — a
  window opens showing every enemy it detects and the direction it chose.
- To stop it: click the black window and press **Ctrl+C**.

**If something goes wrong**
| Problem | Fix |
|---|---|
| `python` is not recognized | Reinstall Python, tick **Add to PATH** |
| Picture is black / a desktop | Wrong capture device — try `--device 1`, `2`… |
| `cannot open COM3` | Wrong port — check Device Manager → Ports |
| Bot doesn't move | Is the game actually running? Is the controller box plugged into port 1? Try `--visualize` to see if it sees the player |
| It's slow / stuttery | Close other heavy programs; a laptop without an NVIDIA GPU will struggle |

**One more thing — send back the report.** While it plays, the bot writes a
diagnostics folder at `robotron_ai\logs\sessions\<date>_<time>\`: a small
`report.json`, the console text (`console_output.txt`), a few screenshots, and (since round 15) a per-tick record of
everything it saw and did plus the frames around every death. When you're
done playing, **zip that folder and send it back** — it answers the
calibration questions (control latency, capture quality, timing) and shows
exactly what killed the bot each time, so the next version can be tuned for
your exact setup. You don't need to read or understand it. The folder is a
few hundred MB after five games (about 4 MB per death); if that is a
problem, `--death-seconds 2` halves it and `--no-trace` turns it off.

That's the whole thing. Everything below is detail for people who want to
tinker.

---

## Two ways to run it

| | **Xenia (emulator)** | **Real Xbox 360 hardware** |
|---|---|---|
| Input | `memory` (best) or `yolo` | `yolo` (HDMI capture — only option) |
| Output | `vgamepad` (virtual pad) | `serial` (custom controller device) |
| Game state | read from guest RAM | none — vision only |
| Use case | development, best scores | play the real console |

Best results on record: **memory** input W158 / S4,468,300; **vision** input
W55 with repeated full clears (W40+ = every unique wave pattern beaten; the
XBLA wave loop repeats 20-40 after that).

---

## Install

Windows, Python 3.10+.

```powershell
python -m venv .venv
.venv\Scripts\pip install -r robotron_ai\requirements.txt
```

Notes:
- **vgamepad** needs the free **ViGEmBus** driver installed (one-time) for the
  virtual pad to appear to Xenia.
- **ultralytics** pulls in PyTorch; the first `yolo` run compiles kernels and is
  slow to start, then runs at full rate.
- A trained detector ships at `robotron_ai/weights/robotron.pt` (the production
  `yolo6` model) — no training needed to use the vision path.

---

## Quickstart — Xenia (emulator)

1. Launch the custom **JIT-hook** `xenia_canary.exe` with the Robotron ROM (the
   memory path needs the hooked build; vision works with any build).
2. Run the bot — it navigates the menus itself and plays:

```powershell
# Best config: memory input + virtual gamepad, replay games forever
.venv\Scripts\python -m robotron_ai --mode xenia --loop
```

Vision input instead of memory (same emulator, YOLO drives decisions; memory is
still used only for score/death bookkeeping):

```powershell
.venv\Scripts\python -m robotron_ai --mode xenia --input yolo --loop
```

If the game is already in progress, add `--no-start` to skip menu navigation.

---

## Quickstart — real Xbox 360 hardware

See the **super simple** section above. Short version:

```powershell
# HDMI capture on device 0, serial controller on COM3
.venv\Scripts\python -m robotron_ai --mode hardware --device 0 --port COM3
```

There is no memory access on real hardware, so the bot runs purely from vision:
it plans and acts whenever it can see the player, and goes neutral when it
can't. Start the game yourself, or pass `--start` to have it blindly press
Start + A a few times first. Stop with `Ctrl+C`.

Score, wave, deaths and game-over are still tracked — read **off the video
feed** by HUD OCR (template matching against the game's own bitmap fonts,
auto-harvested on the emulator with memory ground truth and shipped at
`weights/hud_font.npz`). Validated against guest RAM live: wave 93% coverage /
99% accuracy, score ~90% per-frame with monotonic guards on top. You get live
wave lines in the console and a per-wave JSONL (`--hud-log`) in the same
shape the emulator harness writes, so `robotron/ab_yolo.py --log <file>` can
analyse and A/B hardware runs exactly like emulator runs. `--no-hud`
disables it. Deaths are counted from the lives-icon row dropping (nothing
else — a detector losing sight of the player is never treated as a death).
Known limit: the lives-icon row caps at 8 icons, so deaths from a 9+ life
bank don't register — rare outside marathon emulator runs.

---

## Configuration

Every flag has a sensible per-mode default; you usually only need `--mode` (plus
`--device`/`--port` on hardware).

| Flag | Default | Purpose |
|------|---------|---------|
| `--mode {xenia,hardware}` | `xenia` | Environment preset |
| `--input {memory,yolo}` | mode preset | Perception source (hardware forces `yolo`) |
| `--output {vgamepad,serial}` | mode preset | Controller (hardware forces `serial`) |
| `--source {window,hdmi}` | mode preset | Frame source for `yolo` input |
| `--device N` | `0` | HDMI capture device index/path |
| `--probe-capture` | off | Measure every capture backend/format on `--device`, print the best flags, exit |
| `--fire-alt` / `--no-fire-alt` | on for vision | Fire-direction alternation (see below); on by default for vision since 2026-09-15 |
| `--no-trace` | off | Hardware: don't write the per-tick decision trace and death-window frames (see below) |
| `--no-deep-proof` | off | Hardware: don't save the `deep/` proof screenshots of deep games. Score/wave tracking, game-over detection and `--games` are unaffected |
| `--no-session-log` | off | Hardware: write nothing to disk for the run — no session folder, `report.json`, trace, frames, `deep/`, HUD wave logs, `console_output.txt` or rig calibration. The console printout and `--games` work as usual. Implies `--no-trace` and `--no-deep-proof`. An explicit `--hud-log` is still written |
| `--trace-dir DIR` | session folder | Hardware: where the trace goes |
| `--death-seconds S` | `4.5` | Hardware: seconds of frames kept before each HUD death report (the collision is ~2-3 s before it) |
| `--max-deaths N` | `120` | Hardware: stop saving death windows after N (a ten-game console session now has ~320 deaths, so the trace keeps the first 120) |
| `--capture-backend {auto,msmf,dshow,magewell}` | `auto` | Capture API for the card. `magewell` talks to a Pro Capture card through Magewell's SDK (`pip install pymagewell`), which has a low-latency mode DirectShow cannot reach; `--capture-fourcc`/`--capture-fps` do not apply to it |
| `--magewell-mode {lowlatency,normal}` | `lowlatency` | `magewell` backend: pull each frame while the card is still receiving it, or after it is complete |
| `--magewell-chunk N` | `64` | `magewell` lowlatency: lines per transfer chunk (64, 128, 256) |
| `--capture-fourcc FMT` | card default | Pixel format to request (`MJPG`, `YUY2`) |
| `--capture-fps N` | card default | Capture rate to request (e.g. `60`) |
| `--capture-res WxH` | `1280x720` | Size to request from the card (downscaled to 1280x720) |
| `--port COMx` | `COM3` | Serial port for the hardware controller |
| `--baud N` | `9600` | Serial baud rate |
| `--weights PATH` | bundled `robotron.pt` | YOLO detector weights |
| `--conf F` | `0.30` | YOLO confidence floor (floors the per-class gates) |
| `--track` | off | ByteTrack temporal smoothing vs per-frame predict |
| `--player-hold N` | `6` | Max blind frames to hold the last player position |
| `--hz F` | `15` | Decision rate — **leave at 15**; if the host can't hold it, the planner auto-rescales its kinematics to the measured cadence |
| `--lag-ticks F` | `0.25` mem / `0.7` vis | Entity latency extrapolation. Vision default raised 0.3 → 0.7 on 2026-09-06: the exact-state diagnostic showed the planner acted on entities ~1/3 tick behind the truth; A/B 0.2 / 0.7 / 1.2 gave NET lives/wave +0.01 / +0.155 / +0.08 and mean max wave 25.4 / 38.1 / 31.1 (p=0.001), record W58 |
| `--player-lead F` | `0.45` mem / `1.5` vis | Player forward-prediction ticks (vision 1.5 validated: maxW 14.6→18.0, p=0.003). On real hardware the auto-lead measures the actuation latency and sets lead = act + 0.5 ticks (MAME lab, 2026-09-03: at 1 tick of lag, 1.5 is optimal and 0.5 recovers nothing) |
| `--vel-ema F` | `0.5` | Velocity EMA smoothing (1.0 = raw) |
| `--no-frame-sync` | off | Disable 60 Hz frame-sync (memory input only) |
| `--loop` | off | Xenia: replay games back-to-back |
| `--no-start` | off | Xenia: skip menu navigation |
| `--start` | off | Hardware: blind start-button sequence first (rarely needed — menu nav is automatic) |
| `--menu-start` | off | Let menu nav press Start (default A-only: real-console Start backs out of menus) |
| `--imgsz N` | model native (1280) | Inference size; `640` = ~3-4x faster on CPU rigs |
| `--visualize-plain` | off | With `--visualize`: raw feed, no boxes/arrows |
| `--no-hud` | off | Hardware: disable HUD OCR score/wave/death tracking |
| `--threaded-eye` | off | Capture+inference on a background thread; decisions use the freshest result |
| `--eye-sync MS` | `55` | Eye-synchronised decisions: after MS ms, decide the moment the next eye sample lands (~14 Hz; vision age 0.82 → 0.51 ticks on the emulator). On by default since the 2026-09-04 factorial: deaths/wave 1.10 vs 1.20 (p=0.005). `--eye-sync 0` restores the fixed 15 Hz clock |
| `--hold-action N` | `4` | On a blind tick repeat the last stick command for up to N ticks instead of stopping. Flat alone, but eye-sync + hold-action 4 was the best arm of the factorial (NET lives/wave +0.086 vs −0.086 base, 14/20 games reached the W26 cap vs 6/20). `--hold-action 0` disables |
| `--hud-log PATH` | `hud_waves.jsonl` in the session folder | Hardware: per-wave JSONL from HUD OCR (ab_yolo-compatible). Each session has its own file; name a fixed path to keep one file that accumulates across runs |
| `--visualize` / `--show-overlay` | off | Live annotated overlay window (see below) |
| `--simulate` | off | Don't open real devices — print output (testing) |
| `--debug` | off | Verbose per-tick output |
| `--config FILE` | — | JSON of defaults; command-line flags still win. A `"knobs"` object in it sets engine knobs |
| `--tag NAME` | — | Hardware: names the session; goes into the folder name (`logs/sessions/<stamp>_<tag>`), `report.json` and the wave log, so an A/B is labelled at the source |
| `--sessions-dir DIR` | `logs/sessions` | Hardware: where session folders go. Point it outside the build folder (e.g. `C:\robotron_sessions`) so sessions survive taking a new build |
| `--knob NAME=VALUE` | — | Set an engine knob (planner / FSM constant) for this run; repeatable. Beats the config file's `"knobs"` block |
| `--list-knobs` | — | Print every engine knob with its default, the value in force and its meaning, then exit |

Vision-path behaviour applied automatically (each individually A/B-validated;
override with the matching env var only if you're experimenting):
- **Fire alternation** (`VSEARCH_FIRE_ALT`, radius `VSEARCH_FIRE_ALT_R`
  400 px): the game fires a laser 2 frames after the fire direction changes
  and only every 8 frames while it is held, so when the bot would repeat its
  fire direction and a second killable target is in range, it fires at that
  one this tick instead. Double laser throughput at no cost to the primary
  target. The largest measured effect in the project: deaths/wave down
  25-35% at every stage of a proxy -> exact-state -> real-vision ladder,
  vision record W60 -> W198 (`docs/FIRE_ALT_EXPERIMENT.md`).
- **Fire-at-the-binding-threat** (`VSEARCH_FIREPLAN`): shoot the launcher
  that's boxing you in — close-fired sparks arrive faster than any dodge can
  react, so killing the source is the only defence. The single biggest vision
  win (deaths/wave 1.20 vs 1.38, max wave 21.9 vs 17.5).
- **Fire-target gating** (`FSM_FIRE_SKIP_RECEDING=1`, `FSM_FIRE_FALLBACK_REACH=250`;
  default on for vision since 2026-11, memory keeps 0): skip sparks / shells
  flying away, and with no FSM target aim at the nearest lined-up killable
  instead of along the move direction. MAME lab NET +0.023 [+0.009,+0.037]
  (900 games). Off with `--knob FSM_FIRE_SKIP_RECEDING=0` /
  `--knob FSM_FIRE_FALLBACK_REACH=0`; each pins independently.
- **Widened planner margins** (`VSEARCH_CLEAR_DANGER/MARGIN` 21/12): absorbs
  vision tracking noise; memory keeps 18/10.
- **Projectile track-and-coast**: fast projectiles are tracked and coasted
  through detector misses. (Coasting *all* classes was tried and measured
  worse — phantom threats make the bot timid and starve the rescue economy.)
- **Deadline tick clock**: the loop holds a true 15 Hz; if your machine
  can't, it rescales the planner's per-step kinematics to the real cadence
  instead of silently mispredicting (this is what makes slower hardware rigs
  behave correctly).

### Rig calibration (hardware, automatic)

The report's `reversal_ticks` is the rig's command-to-screen loop latency
measured from 180-degree move reversals (emulator: 2 ticks; the operator's console in
rounds 15-16: 3-4). It is saved to `logs/hardware_report/rig_calibration.json`
and printed at the next start as a diagnostic. It is deliberately NOT used to
set the player's forward prediction: round 16 A/B'd lead 1.5 vs 2.5 on the
console and found no difference, matching the MAME latency lab (a forward
prediction restores position, not reaction time). The older `act_ticks`
estimator drives the legacy auto-lead rule but is not trusted as a latency
measurement: it counts a 45-degree turn as an instant response and read 1.0
on a rig whose true loop was 3.

### Measuring the controller chain by itself

`python -m robotron_ai.tools.measure_control_latency --port COM3` times the
path serial byte -> Arduino -> optoisolators -> adapters -> Windows controller
state, with the adapter's USB output plugged into the PC instead of the
console. The bot's reversal latency is end to end; subtracting this number
from it leaves the render/output/capture side. A direct wired pad is under
10 ms; anything above ~60 ms means the adapters carry the delay. Measured on
the operator's rig 2026-09-16: 19.5 or 39.5 ms, never between (the adapter
chain polls at 50 Hz), so ~30 ms over a direct pad.

### Measuring the capture chain by itself

`python -m robotron_ai.tools.measure_capture_latency --list`, then
`... --monitor N --device 0 --capture-backend dshow --capture-fourcc MJPG --capture-res 1920x1080`
with a spare HDMI cable from the PC's video card into the capture card
(Windows shows the card as monitor N). The tool opens a full-screen window on
that monitor and watches it two ways at once: through the card with the bot's
own OpenCV flags, and through a screen read of the same monitor, which is
where the emulator's window capture reads. It reports both halves of frame
age.

On a Magewell Pro Capture card the tool can also read through Magewell's SDK
(`--capture-backend magewell --magewell-mode lowlatency` or `normal`, after
`pip install pymagewell`), which is the only way to reach the card's
low-latency mode; run it, the `normal` mode and the DirectShow line above
back to back and compare the `hdmi - screen` figures. See `magewell.py` for
what the mode does and why DirectShow cannot do it.

**Latency.** The window flips black/white at random moments and each flip is
timed down both paths. The difference is what the console picture pays on the
video side over the emulator path: scan-out, the card, the decode, driver
buffering. Measured on the operator's rig 2026-09-16 at MJPG 1920x1080:
37.5 ms, about 2.25 frames.

**Freshness.** The window then animates moving shapes with a large centred
beacon that takes the next of twelve colours on every painted frame, and both
paths count frames that actually changed. The shapes are painted at the
monitor's own refresh rate, which is printed and is the hard ceiling on how
many distinct pictures the HDMI link can carry. The screen read establishes
that the source really was saturating that ceiling, and the ratio then says
whether the card is repeating frames or the source never produced one. Mean frame age adds about
`1/(2*unique_hz)` on top of the latency, which is 10 ms at 50 unique frames/s
and 54 ms at 9, so a mode can be lower-latency and much staler at once.
Always read the two together.

Each probe reduces its view to a fixed-size centre patch before the change
test, so the comparison does not depend on capture resolution. `--probe-capture`
(below) does not: its change test samples a fixed pixel grid, which is 144
points at 1080p and only 64 at 720p, so its cross-resolution ranking
understates 720p by roughly that factor.

**Reading a run that happened on someone else's machine.** Both measurement
tools print an environment block first and the capture tool also writes
`capture_report_<stamp>.json`; send the console output and that file together.
Between them they carry everything needed to tell a real result from a broken
setup:

| printed | why it decides whether the numbers mean anything |
|---|---|
| monitor mode: size, **refresh rate**, bit depth | the refresh rate is the ceiling on distinct pictures a second, so it sets what "60 unique/s" can even mean |
| adapter and **monitor name from the EDID** | a capture card names itself here, so it confirms `--monitor` points at the card and not at a desk display |
| DPI awareness | if this is not per-monitor, a full-screen window on a scaled display silently fails to cover the monitor |
| **desktop locked** | a locked or secure desktop shows no window and freezes every screen read; the whole run is void and it is not otherwise obvious |
| window asked-for vs actual rect | the direct check that the probes are looking at the test pattern |
| capture **requested vs reported** size and format | the card can refuse a size; and the reported format is a DirectShow *converted* buffer (`RGB24`, `0xe436eb7d`), so it cannot confirm a `--capture-fourcc` request took effect |
| frames painted vs target, and the achieved rate | if the animation could not keep up, the source was the limit and the card's figure means nothing |
| black/white calibration levels | a black that is not near 0 or a white not near 255 means the probe is seeing something other than the window |
| every per-flip number | so a bimodal spread, which reveals a polling interval, is visible rather than hidden behind a median |

### Decision trace and death windows (hardware, on by default)

Fourteen hardware rounds sent back only `report.json` and a few screenshots.
That fixed the scoreboard reader and the capture flags, but could not say
why the console plays waves 9-12 while the emulator plays wave 30 with the
same code (2026-09-14: at equal waves the console loses lives ~1.5-1.8x as
fast, with identical score income, and none of the summary numbers differ).
So the hardware loop now records, into the session's folder
(`logs/sessions/<stamp>_<tag>`, one per run, never overwritten; the rig
calibration alone stays in `logs/hardware_report/` so the next run finds it):

- `decisions.jsonl.gz` (gzip; older sessions have plain `decisions.jsonl`, the readers take either) — one line per decision tick: timestamps, the player and
  every entity in planner pixels, the projectile tracks the brain coasted,
  the command sent, blind/held flags, and the scoreboard's view (score,
  wave, lives, deaths, game id). Recording happens after the command is sent,
  so it never delays actuation. Cap is 4 GB uncompressed (a 20-game session is ~320 MB);
  if it is ever hit, the console warns and `trace_summary.json` / `report.json` say `truncated`.
- `deaths/<game>_dNN_wWW/` — for each death the scoreboard reports, the
  previous 4.5 s of frames plus 1 s after, as JPEGs with an index
  (`index.jsonl`: per-frame time, player, command, HUD state) and
  `event.json`. The collision itself is ~2-3 s before the HUD report (the
  scene freezes for the death animation, blanks, re-forms, then the lives
  icons update), which is why the window is that long. ~190 MB of RAM for
  the ring, ~4 MB of disk per death, at most `--max-deaths` windows.
- `trace_summary.json` — counts, bytes, and any recording error.
- `console_output.txt` — everything the bot printed (stdout and stderr,
  including the lines before the folder was made, and the traceback if it
  crashed). Messages that native libraries write directly to the console are
  not in it. A run that fails during startup still leaves a folder with this file.
- `hud_waves.jsonl` — one row per wave read off the HUD (unless `--hud-log`
  names another path).
- `deep/` (round 25) — full-resolution PNG proof that a game went deep, so a
  wave-100 game is never again known only from a log line. One frame ~2.5 s
  into every newly accepted wave >= 90, the frame on which a wave >= 100 is
  first accepted (`_first100`), and for any game that reached wave 80+ the
  last frame with a readable HUD (`_final`) and the frame at game over
  (`_gameover`). Named `<game>_w<wave>_s<score>_<kind>.png`; at most 400 files per
  session; written by a background thread, so it cannot stall the decision loop.
  `--no-deep-proof` turns these screenshots off.
  Next to the wave log, `hud_waves_raw.jsonl` holds the raw, un-debounced wave
  reads (with the x-span of every glyph in the wave strip) whenever the accepted
  wave is >= 90 or a read was refused, and the console prints
  `[hud] REJECTED wave read N` when three agreeing reads are refused
  as out of window (once per 30 s).
  The console may show the wave modulo 100 after 99 (wave 100 as "0", 103 as
  "3"); from wave 95 up the bookkeeper therefore accepts six agreeing small
  reads (0-5) as a wrap (`[hud] wave counter wrapped: showing R, counting W`)
  and reads later small values as hundreds-offset + read. A three-digit
  layout is accepted directly as before. `hud_waves_raw.jsonl` marks each
  accepted wave deep in the game as `direct`, `wrap` or `offset`.

Analyse a returned folder with:

```
.venv\Scripts\python -m robotron_ai.trace_report robotron_ai\logs\sessions\<folder> --waves 40
```

and compare two or more sessions (pooled by tag, baseline first, with
confidence intervals and the knobs that differed) with:

```
.venv\Scripts\python -m robotron_ai.tools.compare_sessions logs\sessions\*_base logs\sessions\*_candidate
```

It prints loop cadence and blind/held fractions; the player's speed along
held axis commands against the calibrated 142 px/s (a slow game, weak
stick, or wrong arena scale all show here); how many ticks a 180-degree
move reversal takes to show on screen; per-game and per-wave deaths and
score with the lives the score bought (so the HUD's miss rate is visible);
and for every death the collision tick, the nearest lethal entity and its
distance (or UNSEEN when nothing lethal was within 45 px), wall distance,
coasting ghost tracks, and the commands sent just before. The same tool
reads the emulator's production game folders, so the emulator's numbers are
the reference (STATE_OF_PLAY.md section 0 has them).

### Capture card tuning (`--probe-capture`)

The bot can only react to frames that actually arrive. A capture card left on
its default mode can quietly deliver far fewer *unique* frames than the
15 Hz decision loop consumes (one real rig: 15.0 Hz loop, but 44% of frames
were duplicates — the bot saw ~8 fresh images a second). Which backend and
pixel format is fastest depends on the card, so measure it once:

```
.venv\Scripts\python -m robotron_ai --mode hardware --probe-capture --device 0
```

Leave the console on a moving picture (a game or the attract mode). It tries
every backend × format × rate × size combination for a few seconds each
(~2-3 minutes), prints them ranked by unique frames/s, and ends with the
exact `--capture-*` flags to add to your normal command. You want 15+ unique
frames/s; 30+ means every decision tick sees a brand-new frame.

In `report.json`, `frames.capture` then shows what the card delivered during
the session (`pump_hz`, and `pump_changed_hz` for frames that actually
differed from the previous one), and `frames.stale_frac` the share of
decision ticks whose frame had not changed since the previous tick — the
number to watch. (`duplicate_frac` is an older, coarser test kept for
comparison with earlier reports; it overstates duplicates on Robotron's
mostly-black arena.)

### Game start, the attract demo, and game counting

The harness starts and restarts games by pressing A (a no-op during play) and
sensing gameplay on the video. Two things it handles that a naive loop gets wrong:

- **The attract demo.** After a fresh boot or a game over the title cycles into
  a self-playing demo that is real gameplay footage, so it passes the score and
  player checks. The bot used to play against it forever. It is recognised by
  the demo's dim green spotlight vignette across the arena (a real game is a
  black background with bright, saturated sprites) and treated as not-in-game,
  so the A-press ladder keeps trying and escalates to the escape sequence. Same
  rendering over HDMI, so this holds on the console.
- **One game over per game.** A game over is emitted once per game id. Without
  that, the restart briefly re-read the lingering game-over screen and fired a
  second identical game over, double-counting games so `--games N` stopped
  early and the report carried a duplicate. A game over with zero deaths is the
  demo ending, not a game, and is not counted.

`--games N` therefore counts real completed games only.

### Config file

Put common settings in a JSON file instead of flags. Command-line flags override
it; the file overrides only the built-in defaults.

```json
{
  "mode": "hardware",
  "device": 1,
  "port": "COM5",
  "conf": 0.30,
  "visualize": true
}
```

```powershell
.venv\Scripts\python -m robotron_ai --config myrig.json
```

A `"knobs"` object in the file sets engine knobs (planner and FSM constants)
for the run, the same as `--knob NAME=VALUE` on the command line:

```json
{"mode": "hardware", "port": "COM4", "capture_res": "1280x720",
 "knobs": {"VSEARCH_CLEAR_DANGER": "24", "VSEARCH_CLEAR_MARGIN": "14"}}
```

### Tuning it yourself

Every setting that changes play is either a flag in the table above or an
engine knob (`--list-knobs` shows them all with the value in force and what
they mean). Run each arm with a `--tag`, ten games at a time, alternating
arms across sessions, and judge with `tools/compare_sessions.py`. The
protocol, the traps, and an ordered list of what is worth trying on the
console are in [docs/CONSOLE_HANDOFF.md](docs/CONSOLE_HANDOFF.md); what has
already been measured and closed is in STATE_OF_PLAY.md section 5g.

### Live visualization (`--visualize`)

See what the bot sees, in real time. Adds a window showing the game feed with:

- **Entity boxes + labels**, colour-coded by type (threats warm, civilians green,
  electrodes yellow);
- the **player** (cyan ring);
- **threat vectors** — thin red lines to the nearest few non-civilians;
- the chosen **move** (green arrow) and **fire** (orange arrow) directions;
- a **HUD**: wave / score / lives / deaths / current action.

```powershell
# Emulator, memory bot, with the overlay:
.venv\Scripts\python -m robotron_ai --mode xenia --visualize --loop

# Real hardware, watch the YOLO detections live:
.venv\Scripts\python -m robotron_ai --mode hardware --device 0 --port COM3 --visualize
```

Works in both modes. On the memory path it grabs the Xenia window as the backdrop
and draws boxes from guest RAM; on the vision path it draws the YOLO detections on
the exact frame the detector ran on. Rendering happens *after* each action, so it
never delays the bot. Press **q** or close the window to hide it — the bot keeps
playing. (Needs a desktop session; harmless to leave off for headless runs.)

### Dry run (no hardware, no emulator)

```powershell
.venv\Scripts\python -m robotron_ai --mode xenia --simulate --no-start
```

`--simulate` makes the controllers print their output instead of driving a real
device — handy to sanity-check wiring and the decision loop.

---

## Serial protocol (real hardware)

The controller device receives **one byte per update**:

```
  bit  7 6 5 4 | 3 2 1 0
       └─move──┘ └─fire──┘        each nibble = bitmask  UP=1 DOWN=2 RIGHT=4 LEFT=8
```

`byte = (move_mask << 4) | fire_mask`. Menu buttons are their own bytes:
`START = 0xC0`, `BACK = 0x30`, `A = 0x02`. Direction indices 1..8 are compass
N, NE, E, SE, S, SW, W, NW — the exact order the FSM emits, so no remapping is
needed on either side.

---

## Layout

```
robotron_ai/
  cli.py          entry point — config, mode presets, wiring   (python -m robotron_ai)
  brain.py        ChampionBrain: velocity + latency + FSM + clearance planner
  perception.py   MemoryPerception, VisionPerception, frame sources (window / HDMI)
  control.py      Controller ABC, VgamepadController, SerialController
  harness.py      TickClock + memory game loop (Xenia) + vision loop (hardware) + menu nav
  visualize.py    live annotated overlay window (--visualize)
  hud_ocr.py      HUD OCR: score/wave/lives off the video feed + bookkeeping
  knobs.py        engine knob registry: --knob / config "knobs" -> environment before the engine loads; --list-knobs
  magewell.py     capture through Magewell's SDK (--capture-backend magewell), the card's low-latency mode
  console_log.py  copy of the console into <session>/console_output.txt
  telemetry.py    hardware report: per-session folders (logs/sessions/<stamp>_<tag>), report.json, rig calibration
  trace.py        per-tick decision trace + death windows;  trace_report.py reads a session folder
  tools/          measurement and analysis: capture/control latency, compare_sessions (A/B verdicts), pad tools
  coords.py       coordinate transforms (game <-> screen px <-> planner px)
  weights/        bundled YOLO detector (robotron.pt — yolo6) + HUD font (hud_font.npz)
  engine/         the proven, tuned libraries (readers, FSM, planner) — not rewritten
  docs/           game internals (enemy model, Xenia memory, disassembly pointer) + archived research
  WHAT_WE_TRIED.md  every idea tried so far and what happened (read before proposing changes)
  STATE_OF_PLAY.md  engineering state: shipping config, experiment ledgers, open directions
  docs/CONSOLE_HANDOFF.md  running experiments on the console yourself: protocol, knobs, what to try
```

The `engine/` modules are the byte-for-byte MAME-parity readers, the evolved
FSM, and the clearance planner. The orchestration layer wraps them; it never
reimplements their logic.

History and design notes: [WHAT_WE_TRIED.md](WHAT_WE_TRIED.md) (plain-English
ledger of every change tried), [STATE_OF_PLAY.md](STATE_OF_PLAY.md) (the
engineering version), and [docs/](docs/README.md) (game internals).

---

## Troubleshooting

- **`could not find process xenia_canary.exe`** — Xenia isn't running, or you're
  using `--input memory` without the emulator. Start Xenia (memory path needs the
  JIT-hook build), or use `--input yolo`.
- **`[vgamepad] unavailable`** — install the ViGEmBus driver; the bot falls back
  to printing output so you can still test.
- **`[serial] cannot open COMx`** — wrong port or device not plugged in; check
  Device Manager. The bot simulates output so you can verify decisions.
- **HDMI device won't open** — try a different `--device` index (0, 1, 2…). Some
  cards expose multiple nodes.
- **Vision misses enemies** — the per-class gates already favour recall on the
  deadly classes; effective recall near the player measures 0.96-0.98 with
  tracking. If your capture looks different from Xenia output (odd scaler,
  cropping), fix the capture first — retraining is almost never the answer.
- **`[tick] OVERRUN` / cadence warnings** — the machine can't hold 15 Hz. The
  planner auto-rescales so play stays correct, but a GPU-less laptop will be
  noticeably weaker.
