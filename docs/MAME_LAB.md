# MAME lab: paired A/B on the console stand-in (minastirith)

Verified 2026-11-03 on minastirith (16 cores, no GPU, MAME 0.285). The tooling lives in `tools/mamelab/`; run it with
`~/Code/robotron-rl/.venv-collision/bin/python` (below: `$PY`). Server layout: [MINASTIRITH.md](MINASTIRITH.md).

```bash
cd ~/Code/robotron_ai          # or any checkout/worktree of this repo
PY=~/Code/robotron-rl/.venv-collision/bin/python
$PY tools/mamelab/run_ab.py --help
```

## What there is

| file | role |
|---|---|
| `tools/mamelab/run_ab.py` | runner: N games per arm, 16 workers, one fresh MAME process per game, arm A / arm B envs, shared seeds |
| `tools/mamelab/mame_lab_pkg.py` | lab game loop that calls `robotron_ai.brain.ChampionBrain` (console code), with the console defect model |
| `tools/mamelab/ab_stats.py` | mean wave, d/w, NET, paired B-A difference with 95% bootstrap CI (stdlib only) |
| `tools/mamelab/labpaths.py` | the configurable paths (table below) |
| `tools/mamelab/pin_checkout.sh` | `git archive` a rev into the pinning dir and print the path for `--checkout` |
| `tools/mamelab/startwave.py`, `wave_stats.py`, `startwave_table.py`, `wavestate_compare.py`, `same_games.py` | start-wave episodes: patched server, per-wave statistics, base table, authenticity diff, "same games" check (section "Start-wave episodes") |
| `tools/mamelab/trace_ep.py`, `signature.py`, `abreport.py`, `abtable.py` | opening statistics (2026-12-03), built on the `LAB_TRACE=1` per-tick trace (section "Missile lab"): `signature.py DIR` = deaths in the first 10 s of a life, reversals/s, net displacement at 1 s and 3 s, death position class and killer bearing; `abreport.py DIR` = paired deaths / score / lives economy (score/25000 - deaths) with intervals plus the same opening numbers per arm; `abtable.py STAGE` = one line per setting and wave |
| `tools/mamelab/orbit_report.py` | the grunt-orbit round (2026-12-07): one paired line per start-wave cell (section "Grunt-orbit lab") |
| `tools/mamelab/missile_signatures.py`, `missile_screen.py`, `killer_shift.py` | the cruise-missile round and the tick-scale injection (sections "Missile lab" and "Tick-scale injection") |
| `tools/analyze_collision_mame.py` | validity filter + W5-25 band; shared with `run_collision_mame_fresh.py`, imported by run_ab and ab_stats |
| `~/Code/robotron/mame_lab.py` | the OLD ("legacy") lab loop, driven by `tools/run_collision_mame_fresh.py` |

### Paths and external dependencies

The lab is not self-contained. It needs the MAME gym, the ROM and `/usr/games/mame` (see MINASTIRITH.md) and, for the
dev tree, `mame_score.py` (pkg lab) or the whole set of frozen sources (legacy lab). The dev tree has no git remote and is
**not vendored** here. Each default can be overridden by an environment variable (run_ab also has `--out-root`).

| what | default | override |
|---|---|---|
| MAME gym, ROM, `.venv-collision` | `~/Code/robotron-rl` | `MAMELAB_RL` |
| dev tree (`mame_score.py`; legacy lab sources) | `~/Code/robotron` | `MAMELAB_DEV` |
| results root | `~/Code/robotron_data/mamelab/results` | `MAMELAB_RESULTS` or `--out-root` |
| pinned checkouts | `~/Code/robotron_data/mamelab/ck` | `MAMELAB_CK` or `pin_checkout.sh REV DEST` |
| `--checkout` default | the repo that holds `run_ab.py` | `--checkout PATH` |

Two labs, they are NOT the same decision code:

* `--lab legacy` (= what `tools/run_collision_mame_fresh.py` does): `~/Code/robotron/mame_lab.py` with the dev-tree
  copies of `clearance_planner.py` / `robotron_fsm.py`. It does not import `robotron_ai` at all. Its own `Tracker`
  (identity-stable by memory address, keeps velocity through a dropout), no ProjectileCoaster, no VelocityTracker,
  planner margins 18/10 (not the vision 21/12), FIRE_ALT radius 160 unless set, FIREPLAN forced on. Every vision-path
  default must be passed by hand. Source is frozen into the run dir at start.
* `--lab pkg` (new, default): same MAME gym, same defect model, same LAB_* knobs, but the decision is
  `ChampionBrain(use_coaster=True).decide()` from whatever `robotron_ai` checkout you point at: VelocityTracker,
  ProjectileCoaster, engine/robotron_fsm.py, engine/clearance_planner.py, vision-path pinning (margins 21/12, FIREPLAN
  on, FIRE_ALT on at R=400). Detections are fed as (x, y, name) with 2 px noise and 10% miss rate; no velocities, no ids.
  The first line of every `.out` file prints the brain path and the effective planner settings; check it.

## 0. Pin the code under test (do this, the worktree may be edited while a batch runs)

```bash
CK=$(tools/mamelab/pin_checkout.sh main)        # -> ~/Code/robotron_data/mamelab/ck/main-<sha>/robotron_ai
# which is: git archive --prefix=robotron_ai/ main | tar -x -C <ck>/main-<sha>
```
(a branch, tag or SHA. For a worktree with uncommitted changes pass its path directly; the manifest records
HEAD and a hash of `git diff HEAD`.)

## 1. Knob A/B (same code, arm B has X=Y)

```bash
$PY tools/mamelab/run_ab.py --lab pkg \
  --checkout "$CK" \
  --games 300 --workers 16 --act-frames 8 \
  --prefix myknob_$(date +%m%d) --a-name base --b-name knob \
  --b-env VSEARCH_SOMETHING=1          # arm A = package defaults
```
* `--act-frames 8` = LAB_ACT_FRAMES=8, the console stand-in (default in run_ab.py). 4 = the old standard calibration.
* `--env K=V` applies to both arms, `--a-env` / `--b-env` to one. Allowed prefixes: `LAB_ VSEARCH_ FSM_ ROBOTRON_`
  (`FSM_OVERRIDE_<CONST>=v` overrides an FSM constant). Knob names are in `robotron_ai/knobs.py`.
* Env pinning rules (brain.py): setting `VSEARCH_CLEAR_DANGER/MARGIN`, `VSEARCH_FIREPLAN`, or `VSEARCH_FIRE_ALT` pins
  it and disables the vision default; e.g. "fire_alt off" = `--a-env VSEARCH_FIRE_ALT=0`. Setting only one of
  DANGER/MARGIN leaves the other at the 18/10 import default and drops BOTH 21/12 pins, so set both.
* Since 2026-11 the package brain's vision defaults also include `FSM_FIRE_SKIP_RECEDING=1` and
  `FSM_FIRE_FALLBACK_REACH=250` (each pinned independently; `=0` turns it off). A default-config arm A therefore
  includes them: old "knob off" baselines now need `--a-env FSM_FIRE_SKIP_RECEDING=0 --a-env FSM_FIRE_FALLBACK_REACH=0`.
* Other `LAB_*` for both arms: `--calibration LAB_DROP=0.05` etc. Defaults: K=1 LEAD=1.5 LAG=0.7 DROP=.10 PDROP=.02 NOISE=2.
* Same trial index = same MAME game seed (`MAME_RL_SEED_BASE`) AND same defect RNG seed in both arms
  (`--independent-defects` to decouple). Arm ports 23000+trial / 25000+trial; do not start two batches at once
  (CPU is the limit; if you must overlap, `--port-base` values must differ by >= 4000: arm B uses base+2000). Replaced invalid games take new trial numbers,
  so ab_stats pairs only on trials valid in both arms.
* Results: `$MAMELAB_RESULTS/<prefix>/` (default `~/Code/robotron_data/mamelab/results/<prefix>/`) : `manifest.json`, `episodes.jsonl` (one line per game: arm, trial, wave,
  score, deaths, steps, seconds), `<prefix>_<arm>_<port>.{out,jsonl,mame.log}`, `summary.json` (project analyzer).
  Stop a batch cleanly: `touch results/<prefix>/STOP` (or SIGTERM the run_ab.py PID); each game's process group is
  killed on exit, so no stray MAME.

## 2. Code A/B (two checkouts, e.g. a branch vs main)

Pin both revs, then the same command with `--checkout A_path --checkout-b B_path` (both `.../robotron_ai` dirs), no `--b-env`:

```bash
A=$(tools/mamelab/pin_checkout.sh main); B=$(tools/mamelab/pin_checkout.sh my-branch)
$PY tools/mamelab/run_ab.py --lab pkg --checkout "$A" --checkout-b "$B" --games 300 --prefix code_$(date +%m%d)
```

## 3. Numbers

```bash
$PY tools/mamelab/ab_stats.py ~/Code/robotron_data/mamelab/results/<prefix> [--json out.json]
```
(plain python3 also works; stdlib only.) Prints per arm: games, mean/median max wave, deaths/wave (W5-25 band), score/wave,
NET = score/25000 - d/w (wave-weighted, same definition as analyze_collision_mame / native_stats), then B-A for
wave, d/w, NET with a paired (resample trials) 95% bootstrap CI and the unpaired CI, plus per-trial win/tie/loss.
Observed: pairing buys almost nothing (A-B per-game wave correlation ~0 +/- 0.1, paired and unpaired CIs coincide),
so the CI width is set by N. The project's own CI (`summary.json comparisons_to_baseline`) is the unpaired one.
Game cap: `--cap-wave 26`, i.e. mean max wave saturates near 26; use natural games for W5-25 questions. Deeper waves are tested with single-wave
episodes (`--start-wave`, section "Start-wave episodes").

## 4. Legacy lab (reproduces the old numbers)

```bash
$PY tools/mamelab/run_ab.py --lab legacy \
  --games 144 --prefix legacy_x --a-name base --b-name firealt --b-env VSEARCH_FIRE_ALT=1
```
(equivalent to the Sept 16 `actlag8_20260916` run: `tools/run_collision_mame_fresh.py --games 144 --workers 12
--candidate-name firealt --candidate-env VSEARCH_FIRE_ALT=1 --calibration LAB_ACT_FRAMES=8 --seed-base 34097429`.)
That script writes to `<repo>/logs/<prefix>` (inside the checkout it is run from) and reads the dev tree, not the package.

## Settings that matter

* **ACT 8 vs ACT 4** (`--act-frames`, = `LAB_ACT_FRAMES`, frames of actuation delay; 4 frames = one 15 Hz tick). The default
  is 8, the "console stand-in" calibration inherited from the legacy lab. For the package lab, ACT 8 is harsher than the
  console (fire_alt off 8.2 W vs the console's ~12 W) and ACT 4 matches the console's wave numbers (10.7 W without,
  16.8 W with fire_alt vs the console's ~12 and 16-17.5). Use `--act-frames 4` when you want absolute levels near the
  console's; paired knob effects agree at both. Details under "Facts established" below.
* **Port spacing**: arm A uses ports `port-base + trial`, arm B `port-base + 2000 + trial` (default base 23000). Two
  batches running at once need `--port-base` values at least 4000 apart (e.g. 23000 and 27000), or the ports collide.
  Prefer not to overlap at all: CPU is the limit.
* **`LAB_FRAMESKIP=4`**: frames per decision (4 = 15 Hz). `mame_lab_pkg.py` asserts it: the package brain is tuned in 15 Hz
  ticks, so do not set another value for `--lab pkg`. (The legacy lab accepts 2 = 30 Hz and scales its tick.)
* **Wave-26 cap** (`--cap-wave 26`): a game ends at wave 26, so the mean max wave saturates near 26. The analysis band is
  W5-25. Natural games answer W5-25 questions only; for later waves use `--start-wave` episodes (section "Start-wave episodes"),
  where the cap is off by default.
* **Throughput**: about 1,400 games/hour on 16 workers (~24-28 s per game). 300 games/arm = 600 games takes about 30-40 min
  including the ~5% invalid-game replacements and the tail. Run nothing else CPU-heavy meanwhile.

## Wall time

Measured: 96 games (48/arm) at 16 workers = 2.5-4 min wall (~24-28 s per game, tail-bound), ~1,400-1,500 games/h.
300 games/arm = 600 games: about 25-30 min (pkg lab ~25, legacy ~30). Allow 30-40 min with the 5% invalid replacements
and the tail. Do not run anything else CPU-heavy meanwhile.

## Wall-death instrument (2026-11-13)

`mame_lab_pkg.py` also writes `<stem>.jsonl.walllog` per game (`tools/mamelab/wallstats.py`): one `death` record per death
(wave, player x/y, wall distance and nearest wall L/R/T/B, corner flag, dwell = consecutive in-play ticks within 50 px of a wall
before the death, the 3 nearest non-family entities with distances) and one `game` record with per-wave in-play ticks and ticks
within 50 px. Wall distance is `trace_report._wall_distance` (min(x, 665-x, y, 492-y)), near = <= 50 px. `ab_stats.py` prints a
"wall" block when walllogs exist: wall exposure share, wall-death share, deaths per 1,000 ticks wall vs interior, wall and
interior deaths per wave (band waves), A and B with paired B-A bootstrap CI, plus median dwell and nearest-threat guesses.
The instrument draws no random numbers and does not touch the brain: games are bit-identical with or without it.

## Statistical power (from the above)

N=48/arm gives NET CI half-width ~0.08, wave CI half-width ~1.5-3. N=300/arm: NET about +/-0.03, wave about +/-1.

## Facts established 2026-11-03

* Determinism: same code + same seed-base + same env gives bit-identical games (A=B null test: 6/6 identical episodes;
  re-running arm A in two batches gave 13.06 waves / 1.181 d/w both times). So all A/B difference comes from the knob; use a
  new `--seed-base` for a fresh sample, and keep it fixed to replicate.
* Calibration (all 48/arm, seed-base 34097429):
  legacy lab ACT 8: base 12.50 W / 1.285 d/w, fire_alt(R160) 19.44 W / 1.131, NET delta +0.150
  (old actlag8 run, 144/arm: 13.02 / 1.281, 19.42 / 1.152, +0.146).
  pkg lab ACT 8: fire_alt off 8.21 W / 1.387, package default 13.06 W / 1.181, NET delta +0.176 [+0.10, +0.26].
  pkg lab ACT 4: fire_alt off 10.69 W / 1.315, package default 16.75 W / 1.157, NET delta +0.181 [+0.12, +0.24].
  Console (rounds 14-16): ~12 W without, 16-17.5 W with fire_alt, d/w 1.04-1.33. So the package-brain lab at ACT 4 sits on
  the console's wave numbers, the legacy lab needs ACT 8 for the same; the package lab at ACT 8 is harsher than the console.
  Which ACT is "the console" for the pkg lab is therefore not settled; the legacy lab's ACT 8 calibration was fitted to a
  different tracker. Re-fit before trusting absolute levels; paired knob effects (sign, rough size) agree across all of them.
  Since 2026-12-03 the single-wave base cells (below) also favour ACT 4: it is closer to the console's deaths per wave on every
  wave measured. Natural ACT 4 games average about 19 waves, NET -0.066.
* Planner margins sanity on pkg lab ACT 8: 21/12 (vision pin) vs 18/10 gives 13.06 vs 11.75 W, NET -0.068 [-0.12, -0.02] for 18/10.

## Save-mode counters and rescues per wave (2026-11-27)

* `ab_stats.py` prints `rescues/w` per arm (rescue-bonus score events per band wave; `analyze_collision_mame.load` now
  carries `r`).
* `ChampionBrain.save_stats` (FSM_SAVE_GRUNT bookkeeping; never read by a decision) is written per game into the
  walllog as one `kind: "save"` record (the delta over that game) and `ab_stats.py` prints a "save mode" block per arm:
  share of decision ticks in protect and in hold, number of entries and their mean length, how save mode ended
  (`no_civilian`, `no_grunt`, `too_many_killables`, `brain_prog`, `hulk_near_civilian`, `grunt_close`, `cap`, `reset`),
  hold entries and how hold ended (`to_protect` = the killable count rose again). Arms without save mode print nothing.
* `FSM_SAVE_MAX_S` / `FSM_SAVE_EXTRA` are env knobs like the others (`--b-env FSM_SAVE_GRUNT=1 --b-env FSM_SAVE_EXTRA=99`).
* Gondor recipe (verified 2026-11-26, results bit-identical to minastirith): `~/robotron_wall_1113/labv/bin/python` with
  `MAMELAB_RL=~/robotron_wall_1113/rl MAMELAB_DEV=~/robotron_wall_1113/dev`, 24 workers. Its unit tests need cv2, which only
  `~/robotron_nov26/testv` has. An `--a-from` arm rsynced between hosts has symlinks to the other host's base paths:
  re-point `<arm>/w1/<prefix>_base_*` before running `ab_stats.py` on the other machine.
* 2026-11-26 sanity: 20 base games (seed base 20261113, ACT 8) of the new code on both hosts were identical to each other
  and to the Nov 13 base arm for every trial (wave, score, deaths, steps), so that 300-game base was reused for the
  whole Nov 26-27 screen (`results/nov26/act8_s1/<arm>/w1`).


## Start-wave episodes (2026-12-03)

Natural lab games rarely get past wave 20, so waves 29/39 and the deep brain waves could not be tested. `run_ab.py` (and
`mame_lab_pkg.py`) now take:

| flag | meaning |
|---|---|
| `--start-wave N` | the first played wave is N (>= 2); enemy counts and every per-wave difficulty variable are the ROM's own for wave N |
| `--start-lives K` | header `lives` ($BDEC, spare men) while playing the first wave; default = the game's own (2). Use `9` to make deaths per wave practically uncensored |
| `--start-lives-dist JSON` | instead of K: lives drawn per trial from `{lives: weight}` (string or file), e.g. what natural games hold on that wave |
| `--max-waves K` | end the episode when K waves are completed after the first played wave, or on game over. `--start-wave 19 --max-waves 1` = "wave 19 until cleared or dead" |
| `--dump-wave-state` | per game `<stem>.wavestate`: RAM block $BDE4-$BE71 and entity counts at each wave start (authenticity checks) |

`--cap-wave` defaults to 0 (off) with `--start-wave`. Per-wave rows in `<stem>.jsonl` get `cleared`, `ticks` (decision ticks on the
wave, 15 per game second) and `lives0` (header lives at the first in-play tick) when `--start-wave` or `--max-waves` is used; without
those flags the output files are byte-for-byte what they were. Episode mode skips the project summary (W5-25 band); read it with
`wave_stats.py`. `completed_games` is told not to reject short or zero-score episodes (a one-wave episode can be both).

```bash
$PY tools/mamelab/wave_stats.py <results dir> [--waves 19] [--console ~/robotron_box/analysis_base4/out/console_perwave.json]
```
Per wave and arm: games, deaths per wave with a 95% bootstrap interval (games resampled), share cleared, mean game seconds, top 3
killers (nearest non-family entity at each death, from the walllog); with two arms the paired A-B deaths-per-game difference with
a bootstrap interval. `startwave_table.py` builds the markdown table of the base runs; `same_games.py` compares two result
dirs game by game (the "bit-identical" check); `wavestate_compare.py` is the authenticity diff.

Paired single-wave A/B (copy this; seed base 20261203 is the one the base numbers use):
```bash
CK=$(tools/mamelab/pin_checkout.sh main)
$PY tools/mamelab/run_ab.py --lab pkg --checkout "$CK" --games 300 --workers 6 --act-frames 8 --seed-base 20261203 \
  --prefix w19_myknob --a-name base --b-name knob --b-env FSM_SOMETHING=1 \
  --start-wave 19 --start-lives 9 --max-waves 1 --port-base 40000
$PY tools/mamelab/wave_stats.py ~/Code/robotron_data/mamelab/results/w19_myknob
```
(use `--only-a` once, then `--a-from <that dir>` for later arm Bs; a start-wave A must be rerun with the same flags). An episode takes
2-10 s, so 300 per arm is minutes, not half an hour. Pick ports away from other batches (arm B = base + 2000).

### What is poked, and why it is the ROM's own wave N

The MAME gym only knows the wave-1 boot state. `startwave.py` writes a patched copy of `robotron_server.lua` (exact string
substitution; it refuses to patch a changed original) into a temp file per game; `mame_lab_pkg.py` points `mame_bridge.LUA_SCRIPT`
at it. Without `--start-wave`/`--dump-wave-state` the original server is used untouched. After `reset` (wave 1, in play) the patched
server waits for 20 consecutive frames with `game_state` $9859 = 0 and wave $BDED = 1, then writes, in one frame:

* `$BDED` (wave) = N-1; `$BDEC` (spare men) = K if asked;
* `$BE68 $BE6E $BE6F $BE70 $BE71 $ED` = 0 (live grunts, brains, spheroids, quarks, tanks, enforcers: the six terms the wave-clear
  task `$2A73` adds up);
* `$BDE8-$BDEB` (score needed for the next extra man, 4 BCD bytes) = score + a random 25..25,000 points. A natural game reaches
  wave N at a random place between two 25,000-point thresholds; a poked one sits at score ~0, which would otherwise make in-wave
  bonus men rarer than natural.

The ROM's wave-clear task (`$2A8D`, every 15 frames) then sees no enemies and runs its normal code: `INC $BDED` (-> N), `INC` men,
`JSR $2B7C` (INITIALISE_SETTINGS_AND_OBJECT_COUNTS: looks up the 12 difficulty variables and 10 object counts for wave N, with the
"wave > 40: subtract 20" rule, into the snapshot $BDEE-$BE03), frees all objects, then the normal wave start (`$27A3`, `BEGIN_WAVE`
`$2826` copies the snapshot to $BE5C-$BE71 and spawns). The server replies to the reset the first frame `$BDED` = N, so the lab
sees the wave transition exactly as it sees a natural one. Nothing about wave N's contents is written by the lab.

### Authenticity evidence

*No new flag*: the first 10 seeds of the stored Nov 13 base arm (seed base 20261113, ACT 8) rerun with the new code and none of the new
flags (original server): game line, per-wave rows and walllogs identical to the stored files for 10/10 trials (`same_games.py --strict`);
with the patched server and `--dump-wave-state` on, 100/100 trials are identical too.

*RAM*: 100 natural games (seed base 20261113, ACT 8, dumps at every wave change and at the first in-play tick) against 300 poked
episodes each for waves 9 and 19 (`wavestate_compare.py`, files under `results/dec03/startwave/auth/`). The 22-cell snapshot
$BDEE-$BE03 (12 difficulty variables, object counts) is identical in every sample, natural and poked; the live copy $BE5C-$BE71
and the entity counts by type at the first in-play tick match too (only the family counters can differ, a human already dead on the
first tick, in both groups). Both equal the ROM tables read straight from the disassembly (difficulty tables $2C20 + 43k, count tables
$2E24...), so the match is not just poked-equals-poked. Difference by history only: score, next-extra-man threshold, lives (below).

*Statistics* (ACT 8, 300 episodes, `--start-lives-dist` = the header lives natural base games hold on that wave): wave 9 poked
1.60 deaths [1.48, 1.70], cleared 81%, killers Grunt 53% / EnforcerBullet 39% vs natural (255 games) 1.58 [1.47, 1.69], 83%, Grunt 52% /
EnforcerBullet 42%; wave 19 poked 2.11 [1.97, 2.24], cleared 58%, Grunt 65% vs natural (53 games) 1.91 [1.62, 2.21], 57%, Grunt 71%.
With one fixed lives value instead of the natural mix the numbers were 1.82 (4 lives) and 2.14 (3 lives): the natural mix holds
1 or 2 spare men in 32% (wave 9) and 45% (wave 19) of games and a game cannot die more often than it has men, so deaths per
wave depend on lives; match the mix when comparing with natural numbers, use `--start-lives 9` to compare arms.

### What depends on history, not on the wave number (ROM check, `robomame.asm`)

* **Lives** (the only adaptive difficulty that touches these waves). `$2B7C`: the CMOS difficulty here is 3 (`$CC14`, "easier than
  recommended 5"), and in that case waves 5-13 use the *easier* difficulty column unless the player has >= 3 men after the wave-clear
  man (`INC $BDEC` at `$2A9A`, i.e. header lives >= 2 while playing the previous wave); from wave 14 on the normal column is always used.
  Seen in the dumps: wave 9 with header lives 1 gets grunt delay 17, hulk speed 7, ... instead of 15, 6, ... in both natural and poked
  games. Waves 9, 19, 29... otherwise differ not at all; a poked wave 9 with `--start-lives 1` is the "easy" wave 9, with `>= 2` the normal one.
* "Bozo mode" (`$2B0B`) only touches waves 1-4. Within a wave the grunt speed ramps up as grunts die (`$2AC7`); that is wave play, not history.
* Score: extra man every 25,000 points (CMOS `$CC00`), handled above. Score does not otherwise change difficulty.
* The wave-start safe rectangle freezes at the wave-6 size from wave 10 on (`$3903`); the same for natural and poked.

### Base arm, single-wave episodes (default bot, no knobs; 2026-12-03)

300 episodes per cell, `--start-wave N --start-lives 9 --max-waves 1`, seed base 20261203, results in
`~/Code/robotron_data/mamelab/results/dec03/startwave/base/act{8,4}/w<N>` (table: `base/TABLE.md`, `PROGRESS.md` beside it). Deaths per wave
with 95% bootstrap interval; console = `analysis_base4/out/console_perwave.json` (100 console games, reconstructed deaths per wave,
games that reached the wave in brackets; the console games hold whatever lives they have, so it is censored by lives, the lab cell is not).
Seconds = game seconds from the wave start to its end (death animations included). Killers = nearest non-family entity at each death (ACT 4 shown; ACT 8 is the same top 3 within a few points).

| wave | ACT 8 deaths/wave | ACT 4 deaths/wave | console (n) | cleared ACT 8 / 4 | mean s ACT 8 / 4 | top 3 killers (ACT 4) |
|---|---|---|---|---|---|---|
| 9 | 1.75 [1.64, 1.86] | 1.49 [1.37, 1.60] | 1.21 (100) | 99% / 100% | 25 / 23 | Grunt 49%, EnforcerBullet 41%, Hulk 6% |
| 19 | 2.64 [2.49, 2.79] | 2.26 [2.12, 2.40] | 1.39 (99) | 100% / 100% | 29 / 28 | Grunt 61%, EnforcerBullet 30%, Hulk 5% |
| 29 | 3.47 [3.32, 3.63] | 2.95 [2.79, 3.12] | 1.81 (89) | 100% / 100% | 35 / 33 | Grunt 66%, EnforcerBullet 21%, Hulk 4% |
| 39 | 4.06 [3.88, 4.24] | 3.68 [3.51, 3.86] | 2.47 (53) | 99% / 100% | 39 / 38 | Grunt 67%, EnforcerBullet 18%, Hulk 8% |
| 25 | 1.90 [1.82, 1.99] | 1.60 [1.51, 1.69] | 1.37 (95) | 100% / 100% | 33 / 32 | CruiseMissile 63%, Grunt 12%, EnforcerBullet 11% |
| 30 | 2.24 [2.14, 2.34] | 1.81 [1.73, 1.90] | 1.49 (84) | 100% / 100% | 35 / 33 | CruiseMissile 60%, Grunt 17%, Electrode 6% |
| 35 | 2.97 [2.87, 3.08] | 2.50 [2.40, 2.60] | 1.82 (70) | 100% / 100% | 40 / 38 | CruiseMissile 55%, Grunt 21%, TankShell 5% |
| 40 | 3.06 [2.96, 3.16] | 2.72 [2.61, 2.82] | 2.20 (41) | 100% / 100% | 42 / 40 | CruiseMissile 52%, Grunt 29%, Hulk 4% |

Both ACT settings are 1.2-1.9 times the console's deaths per wave on these waves. ACT 4 is closer (mean ratio 1.37, RMS gap 0.75
deaths against 1.60 and 1.12 for ACT 8) and its shape across the eight waves is as good (Pearson 0.92 against 0.90), so ACT 4 tracks the console better here,
as it does for the wave numbers of natural games (above). Grunt-swarm waves (9, 19, 29, 39) are grunt deaths (47-67%), the brain waves
(25, 30, 35, 40) are cruise-missile deaths (52-64% at ACT 4). Deaths per wave rise with depth in both groups, the swarm waves faster.
Two caveats the table cannot remove: only waves 9 and 19 have a natural lab counterpart to check against (above), and the console
numbers are censored by lives while these are not.

### Caveats

* The lab (env.step) ends a game when the header lives reaches 0, which is the *start* of the last life: a default game plays 2 lives
  (header 2) not 3. This predates the start-wave work, is the same for natural and poked games, and is why `--start-lives` counts header
  lives. Console games play all of their lives.
* Episodes start with score ~0, the player's weapons/rescue chain fresh, and the bot's tracker empty, as at any wave change.
* One-wave episodes cannot show anything that needs several waves (e.g. lives gained on earlier waves); that is the point.
* Deaths per wave are conditional on lives: 9 header lives make censoring negligible for these waves; the natural-mix runs above are the
  comparison with natural lab games.


## Missile lab (2026-12-03)

Tools added for the cruise-missile round (`WHAT_WE_TRIED.md`, "The Dec 3-4 round"):

* `LAB_TRACE=1` (`--a-env LAB_TRACE=1` / `--b-env`): `mame_lab_pkg.py` writes `<stem>.jsonl.trace` through `trace_ep.py` (the same
  implementation serves the opening tools above): one `"t"` line per in-play tick (step, wave, player xy, the move/fire the brain chose, the opening
  statistics, plus `sc` = score and `e` = all entities `[name, x, y]` in integer pixels) and a `"d"` line at each death. `missile_signatures.py` converts these
  lines to its per-tick form. It only reads state.
* `missile_signatures.py DIR [DIR ...] --arm base`: the console's missile death signatures on those traces (missile share of deaths, stalled-before-death
  share, per-tick hazard stalled against moving, on-lane fire share, shots that meet nothing, wall share), console figures printed beside them.
* `missile_screen.py DIR [DIR ...]`: paired one-wave screen summary (deaths, missile deaths, score, rescues, lives economy = score / 25000 - deaths, each with a
  95% bootstrap interval); only trials valid in both arms count, so a reused 300-episode arm A is cut to the B trials.
* `run_ab.py --b-port-offset N`: arm B's port = port base + N + trial (default N = 2000), so several B arms can share one reused A (their ports must differ; a reused A needs the
  stored cell's port base).
* Brain counters for the missile knobs land in the walllog `save` record (`mk_lane_fires`, `mk_stalls`, `mk_committed_ticks`, `mk_released`, `mk_no_free`).

Gondor recipe (used for all runs; verified bit-identical to minastirith): venv `~/robotron_wall_1113/labv/bin/python`, `MAMELAB_RL=~/robotron_wall_1113/rl`
(`mame_gym` identical to minastirith's by md5), `MAMELAB_DEV=~/robotron_wall_1113/dev`, a `pin_checkout.sh` export rsynced to `~/robotron_dec03/ck/`. Parity:
20 seeds of the W30 ACT 4 base cell (seed base 20261203) rerun on gondor matched the stored minastirith episodes 20/20 (`same_games.py --strict`, game line, per-wave
rows, walllogs). A knob-less B arm of the final code reproduced the stored base cells exactly (60 episodes on W30 and W40, paired difference 0.000).

## Tick-scale injection (2026-12-03)

The lab runs at k = 1 (one decision per nominal 66.7 ms tick); the console decides every 57-58 ms (k = 0.85-0.87). The lab cannot run the console's tick, but it can run the
console's error: two lab-only switches reproduce the unit mistakes at a chosen factor. `mame_lab_pkg.py` copies the env vars onto the planner module
(`cpl.THREAT_SCALE_INJECT`, `cpl.FIRE_SCALE_INJECT`); the bot reads them only when set, so the golden hash and every run without them are unchanged.

* `LAB_THREAT_SCALE_INJECT=f`: the planner multiplies tracked threat velocities by f (the console does this with f = k). Use as `--b-env "LAB_THREAT_SCALE_INJECT=0.864"`.
* `LAB_FIRE_SCALE_INJECT=f`: the fire side (`_alternate_fire` threat velocity, `_player_vel` division, laser-lead flight time) uses f where the console uses k.
* The two are independent. The operator fixes are `VSEARCH_THREAT_TICK_FIX=1` and `VSEARCH_FIRE_TICK_FIX=1`; they override an injection.
* Console ratios: `analysis_base4/tickscale_measure.py SESSION_DIR` (minastirith).
* Paired runs: `run_ab.py --a-from <stored base> --b-port-offset N --b-env ...`; `killer_shift.py DIR [--band 5 25] [--per-wave]` shows which killers change.

## Save-a-grunt v2 counters (2026-12-03)

`FSM_SPARE_GRUNT=1` (engine/spare_grunt.py, knobs `FSM_SPARE_START/_MAX_S/_PROT_S/_DANGER_R/_SPEED/_AVOID_R`) writes into the same
`save_stats` dict, so the "save mode" block of `ab_stats.py` works unchanged (protect/hold share of ticks, entries, ends,
`holdend_*`). Extra counters (read them with a sum over the walllog `kind: "save"` records, e.g.
`results/dec03/savegrunt/diagsum.py DIR`): `sp_picks`, `sp_waves_engaged`, `sp_laneblock` (a shot was refused because its lane
passed the grunt), `sp_grunt_lost`, `sp_grunt_gap_N` (grunt unseen N ticks then found again), `sp_holdlen_*`, `sp_spd_{a,b,c}_NN`
(windowed grunt speed histogram by age), `sp_touch_m{0,1,2}` (a civilian vanished beside the player, by save mode: a rescue
proxy), `sp_hold_civ_start`, `death_mode{0,1,2}` (save mode at the last decision before a death; hook `brain.note_death()` called
from `mame_lab_pkg.py`), `death_after_<reason>` (death within 20 ticks of a release), `death_spare_wave`.
`FSM_SPARE_LOG=/path/prefix` writes one JSON line per lost grunt (last 16 ticks of context) to `prefix.<pid>`.
Old-knob diagnostics: `FSM_SAVE_DIAG=1` adds `dg_*` counters to `FSM_SAVE_GRUNT` (dropouts, identity switches, lanes through the
protected grunt by fire path). Sanity: `FSM_SPARE_GRUNT=1 FSM_SPARE_START=0` never spares and is bit-identical to base.

## Grunt-orbit lab (2026-12-07)

Tools for the round that tested the operator's grunt-wave opening (`WHAT_WE_TRIED.md`, "The Dec 7 round"). All of it only reads state or sits behind default-off knobs; with every new knob off the lab is bit-identical to the stored base cells (re-proved on 893 start-wave episodes).

* `tools/mamelab/orbit_report.py DIR [DIR ...] [--counters] [--hulk]`: one line per start-wave cell, paired over the trials both arms played (arm 0 = base, arm 1 = the knob arm; stdlib only): deaths per episode of both arms,
  deaths A-B (positive = fewer with the knob arm) and economy B-A (score / 25000 - deaths) with 95% bootstrap intervals, rescues per episode and B-A, time to clear (seconds = decision ticks / 15, B-A over the episodes cleared in both)
  and the cleared share. `--counters` adds the `bo_*` mechanism counters of the knob arm (sums over episodes, the number of episodes with a nonzero orbit or breakout start, orbit ticks, how often the planner overrode the orbit move,
  flips and hand-backs). `--hulk` adds the share of fire ticks whose first lane object is a Hulk (needs `LAB_TRACE=1` traces).
* Trace field `fh` in `trace_ep.py` (`LAB_TRACE=1`): per tick, -1 no fire, 1 the first thing in the fire lane is a Hulk, 0 otherwise. In the base cells Hulks are first in the lane on 6.6% (W19) and 8.1% (W29) of fire ticks.
  The trace's `mode` field has a new value 3 for the orbit.
* Knobs (default off, `knobs.py`): `FSM_ORBIT` (+ `_R`, `_K`, `_WALL`, `_GAP`, `_GAP_KEEP`, `_WAVE_NG`), `FSM_BREAKOUT_WALL`, `FSM_BREAKOUT_FIRE=2` (the planner keeps the lane aim during the wall escape: `keep_fire` in `clearance_search`),
  and the existing `FSM_HULK_NOFIRE`, `VSEARCH_FIREPLAN_HULK_R`. FIREPLAN and FIRE_ALT, both on in the lab, otherwise override a lane aim, which is why the escape needs `keep_fire`.
* Run layout: base cells traced with `LAB_TRACE=1` (seed 20261203, ACT 4, 300 episodes on W19 / W29 / W39), then B-only batches against them (`run_ab.py --a-from`, `--b-port-offset`); results in `results/dec07/gruntorbit/` (`PROGRESS.md`, `arms.sh`, `*_table.txt`).

## Wall-circuit lab (2026-12-13)

* `tools/mamelab/opening_measures.py LABEL=DIR[:ARM] ... [--first N] [--human] [--bymode]`: the opening measures of the human video study (`human_metrics.py` is an unmodified copy of the study's `metrics.py`) on lab traces: first life of an episode, from the first full-grunt tick to the first death or 10 s. Adds fire-direction changes per second and a "lives lost" table (position class, wall distance, seconds since spawn, killers, trace mode). `--human` prints the human reference rows.
* Knobs (default off, `knobs.py`, `engine/wall_circuit.py`): `FSM_WALLC` (+ `_SIDE`, `_DELAY`, `_HOLD`, `_AT`, `_INSET`, `_D`, `_FIRE`, `_FIRE_N`, `_KEEPFIRE`, `_DEV`, `_DEV_B`, `_RUN`, `_GAP`, `_GAP_KEEP`, `_RUNMODE`, `_H`, `_STATIC`, `_VG`, `_K`, `_WAVE_NG`). Phase 1 runs to the top or bottom wall, phase 2 circles it away from the herd centroid; `_RUN=0` leaves the escape to `FSM_SWARM_EVADE`. All state lives in `Breakout.reset(new_wave)`. Trace `mode` 4 = wall run, 5 = wall circuit; counters `bo_wall_*`.
* Result: the circuit after G2's escape is safe but adds nothing over G2; the committed human-like run dies in the open field within about 2.4 s. See `results/dec13/gruntwall/PROGRESS.md`.

## Herd rollout lab (2026-12-13)

* `engine/herd_model.py` (expected-motion model of the grunt herd, validated by `tools/mamelab/herd_validate.py DIR... [--kp]`: position error of predicted vs tracked grunts along the bot's real path, density and contact prediction) and `engine/herd_rollout.py` (beam search over macro-moves with the herd, the laser and the player simulated per node), reached through `FSM_WALLC=1 FSM_WALLC_RUN=2` (rollout until the player is at a wall with the pack on one side, then the circuit; back to the rollout when enclosed) or `RUN=3` (rollout all wave while grunts > K). Knobs `FSM_ROLLOUT_*` (default off, `knobs.py`); `FSM_ROLLOUT_AGE=N` hands the escape to the stock FSM / swarm evade (RUN=0 behaviour) after N ticks. `tools/mamelab/rollout_bench.py DIR` times the planner on real lab scenes (run it pinned: `taskset -c N`).
* Measured in the lab: a grunt's move probability per tick depends on the KILLS so far (0.05 with none, 0.22 after 6-9, 0.27 after 10-14, then ~0.29), not on the wave age; the laser removes the nearest lane grunt within 3 ticks 54% of the time at 0-60 px and 31% at 60-120 px. Results: `results/dec13/gruntrollout/PROGRESS.md`.

## Electrode centres, Mikey diagnostic and split-host pairing (2026-12-23)

* **The lab reports top-left corners.** Positions come from the object's blitter destination, so a sprite's position is its
  top-left corner. So, in effect, does the console: the detector's box centre sits a fixed distance from the sprite's left
  edge and top whatever the sprite's size (measured below), not at the sprite's centre. Ordinary sprites are close enough in
  size for this not to matter much between them. It does for the electrodes of waves 10, 20, ... (18x7 ROM px against 10x9):
  both lab and console report them 4 ROM px left of where an ordinary electrode would be relative to its picture (checked on
  300 wave-10 episodes: at deaths with an electrode as the only nearby object, signed `electrode.x - player.x` runs from -18
  to 0 ROM px, i.e. the picture extends to the right of the reported point).
* **`LAB_ELEC_CENTRE=0` (default) is the console stand-in.** `LAB_ELEC_CENTRE=1` shifts electrode detections as a detector
  with centred boxes would report them (wave 10x: +4, -1 ROM px; wave x5: -2, 0; wave x8: 0, +0.5); the brain then does not
  shift them again (`brain.elec_centred`). The Dec 23 knob runs used 1 on both arms. An earlier version of this note asked
  for that in any test of `FSM_ELEC_EXTENTS`; that was wrong.
* `LAB_MIKEY_DIAG=1` (start-wave runs): counts whether the Mikey that `FSM_MIKEY_LAST` marked is the object in the first
  family-list slot (`$B354`), in the walllog `save` record (`tk_ml_diag_right / _wrong / _gone`). Reads only.
* `tools/mamelab/mame_lab_pkg.py` now calls `brain.set_wave()` with the RAM wave number before each decision.
* Arm B of a pair can run alone on another host: trial seeds depend on the trial number only, so a knob arm run with
  `--only-a --a-env KNOB --port-base <base+2000>` under its own arm name pairs with a `--only-a` base run by trial.

### Results of the five target-choice knobs (2026-12-23)

`--act-frames 4`, `LAB_ELEC_CENTRE=1`, arm minus base, paired, 95% bootstrap. Screens: one-wave episodes, 300 per wave,
pooled over the knob's waves, seed base 20261223, NET = score / 25000 - deaths per episode. Whole games: W5-25 band,
about 900 per arm against a common base of 1,200, seed base 20261224. Fresh: seed base 77001223, about 900 per arm.
The plan said 1,200 whole games per arm; they were trimmed to 900 to limit wall time (half-width about 0.015 NET).

| knob (value) | screen NET | whole NET | fresh NET | fresh, or whole where not rerun: deaths/w, rescues/w, mean max wave |
|---|---|---|---|---|
| `FSM_ELEC_EXTENTS=1` | +0.016 [-0.052, +0.085] | -0.000 [-0.014, +0.014] | not run | +0.005, +0.03, -0.42 |
| `FSM_HULK_CLUSTER=70` | +0.046 [-0.025, +0.117] | not run | not run | |
| `FSM_HULK_CLUSTER=70 FSM_HULK_CLUSTER_FAM=1` | +0.073 [-0.002, +0.151] | +0.032 [+0.017, +0.047] | +0.009 [-0.006, +0.024] | -0.019 [-0.032, -0.006], -0.05, +0.30 |
| `FSM_FAM_CLUSTER=1` / `=2` | +0.029 / +0.039 | `=2`: -0.001 [-0.016, +0.014] | not run | +0.010, +0.05, -0.02 |
| `FSM_ENDGAME_FOCUS=6` / `=12` | +0.022 / +0.004 | `=6`: +0.004 [-0.011, +0.021] | -0.017 [-0.031, -0.002] | -0.021, -0.30, -0.56 |
| `FSM_MIKEY_LAST=1` (`_BRAINS` 1 / 5) | -0.010 / -0.013 | 1: +0.006 [-0.006, +0.018] | +0.003 [-0.009, +0.015] | -0.004, +0.01, +0.10 |

No arm was confirmed on that pass; all five stay default off. Parity (all off against the previous build): 20 of 20 natural games
identical, and 20 of 20 with `LAB_ELEC_CENTRE=1`. History and reading: `WHAT_WE_TRIED.md`, "The Dec 23 round".
The `FSM_ELEC_EXTENTS` row tested the wrong thing (centred electrode positions, and a knob that only widened them); see
"Electrode knob under the console's anchoring" below.

### Deciding run for the hulk knob (2026-12-23/24)

`FSM_HULK_CLUSTER=70 FSM_HULK_CLUSTER_FAM=1` against base, whole games, `--act-frames 4`, `LAB_ELEC_CENTRE=1`, unused seed
bases 515200001 (minastirith) and 626300003 (gondor), 1,010 games per arm on each; plan written before the run, no
extensions. The estimate pools this run with the earlier fresh-seed run (77001223); the whole-game run that selected the
arm (20261224) is left out. Bootstrap resamples pairs within each run.

| arm - base | fresh (892) | deciding (2,011) | estimate, pooled (2,903) |
|---|---|---|---|
| NET / wave | +0.009 [-0.006, +0.024] | +0.028 [+0.017, +0.039] | +0.022 [+0.013, +0.031] |
| deaths / wave | -0.019 [-0.032, -0.006] | -0.032 [-0.041, -0.023] | -0.028 [-0.035, -0.021] |
| rescues / wave | -0.05 [-0.12, +0.02] | +0.00 [-0.04, +0.05] | -0.01 [-0.05, +0.02] |
| score / wave | -237 [-457, -21] | -106 [-255, +47] | -145 [-267, -23] |
| score / game | +3,200 [-12,000, +17,900] | +19,800 [+9,900, +30,000] | +14,700 [+6,400, +22,900] |
| mean max wave | +0.30 [-0.28, +0.86] | +0.96 [+0.57, +1.36] | +0.76 [+0.44, +1.08] |

ACT 8 check (seed base 737400007, 608 pairs, reported separately; every other run here was ACT 4): NET -0.000
[-0.017, +0.016], deaths/wave -0.002 [-0.019, +0.014], rescues/wave +0.01 [-0.08, +0.10], mean max wave +0.17
[-0.36, +0.73] (base NET -0.241, deaths 1.19, wave 13.1). No harm; the ACT 4 gain does not show at this setting. (The first
ACT 8 job was killed by the shell's time limit and rerun from the start with the same seeds; the 947 games both finished
are identical.)

### Console checks for these knobs (2026-12-24)

* **Wave number.** `harness.console_knob_resets` now calls `brain.set_wave()` on every HUD read: the bookkeeper's wave while
  the latest wave digit read agrees with it (modulo 100) and no game over is showing, else None (knobs off). It is cleared on
  a restart. Tests: `tests/test_console_wave_reset.py`.
* **Replay** (hulk knob off and on over 308,894 logged ticks of `20261223_0809_final` and `20261215_0742_base6`, teacher
  forced): move differs on 4.8% of ticks (10.7% near a hulk pair, 0.74% elsewhere), fire on 1.4%; no extra reversals or
  stands. Brain time per tick on an idle host: median 0.84 ms off,
  0.92 on, p99 1.50 / 1.65, none over 57 ms (39,015 ticks).
* **Electrodes and box anchoring on real pixels.** Sprites found by their pixels on waves 10-50 and 90, boxes matched one
  to one: the detector (`weights/robotron.pt`) boxes 817 of 818 18x7 electrodes, confidence about 1. (An earlier version of
  this note said 60%: a matching error, which accepted a box only within half the sprite's height.) The box is anchored to
  the sprite's left edge and top, not its centre: box centre - left edge is 10.2 px (1280x720 frame) for the 18x7 and for
  ordinary electrodes, 5 to 10 px for the other classes with clean blobs (sprite widths 15 to 35 px), and box centre - top
  at mid screen is 18.2 to 18.5 px for electrodes, grunts, hulks, family, enforcers, tanks, brains and the player. So the
  wide electrode's box sits 10.8 px = 4 ROM px left of an ordinary one's relative to its picture, as in the lab.
* **Height-dependent vertical offset.** The box centre drifts up by 0.030 px for each px further down the screen (about +8
  to -7 px top to bottom against its mid-screen place), for every class and the player (-0.029 to -0.031; 277 to 3,402
  boxes a class). Between nearby objects it therefore cancels except for 3% of their vertical separation; against the fixed
  walls it does not. Enforcer bullets are the exception (45 boxes: no drift, and 13 px higher relative to their sprite than
  the others at mid screen). Reported only; nothing changed.

### Electrode knob under the console's anchoring (2026-12-24)

`FSM_ELEC_EXTENTS` now also moves this wave's electrodes to their centre (half the size difference from 10x9: +4, -1 ROM
px on waves x0, -2 on x5, +0.5 down on x8), then treats the part beyond 10x9 as solid. `FSM_ELEC_EXTENTS=1` against base,
`LAB_ELEC_CENTRE=0` on both, `--act-frames 4`, unused seeds, plan written before the run, one arm, no extensions. Knobs off
is identical to the previous build (20 of 20 natural games with `LAB_ELEC_CENTRE` 0, and 20 of 20 with 1).

| arm - base | one-wave episodes, W10/20/30/40 (7,993 pairs) | whole games, W5-25 (903 pairs) |
|---|---|---|
| NET / wave | +0.012 [-0.015, +0.039] | -0.006 [-0.020, +0.009] |
| deaths | -0.029 [-0.052, -0.006] an episode (base 1.85) | +0.005 [-0.008, +0.018] a wave (base 1.10) |
| electrode deaths | -0.037 [-0.044, -0.030] an episode (0.078 to 0.042) | -0.068 [-0.122, -0.014] a game (0.36 to 0.29) |
| rescues | -0.09 [-0.17, -0.02] an episode | +0.02 [-0.04, +0.09] a wave |
| mean max wave | | -0.18 [-0.71, +0.35] |

NET by wave: W10 -0.033 [-0.080, +0.017], W20 +0.009 [-0.043, +0.058], W30 +0.030 [-0.024, +0.083], W40 +0.044
[-0.015, +0.103] (2,000 pairs each). The knob does what it is for (electrode deaths on these waves fall by almost half), but
they are about 4% of the deaths there and no NET gain is established. Stays default off. An electrode death here is a death
whose nearest non-family entity is an electrode, measured between top-left corners, so some collisions with a wide
electrode are probably counted under another enemy.
