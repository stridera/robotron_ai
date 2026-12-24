# Robotron 2084 bot — state of play (updated 2026-12-15)

A single-page orientation for anyone (or any fresh context) picking this up.
Facts only; every number below comes from a logged run. The complete history of
every attempt since March 2026, written for non-engineers, is
[WHAT_WE_TRIED.md](WHAT_WE_TRIED.md). This file is self-contained: it no longer
depends on Claude's project-memory notes (their content is folded into the two
docs; see section 8).

## 00. 2026-12-13: where things stand after round 25

This section is current; sections 00a and below are dated history and keep their dates (00a is the Dec 7 version of this section; its tables of closed ideas and the lab capabilities are still accurate and are not repeated here).
The experiment-by-experiment record of the last three rounds is in [WHAT_WE_TRIED.md](WHAT_WE_TRIED.md), "The Dec 3-4 round", "The Dec 7 round" and "The Dec 13 round"; the operator's instructions are in
the round 23 notes, the round 24 notes and the round 25 notes.

**GOAL MET.** The bot passed wave 100 on the real Xbox 360, video only, no knobs (`base5` game of 2026-12-13; confirmed by Strider 2026-12-15). One such game was the finish line. The final wave, 104, comes from the trace count below. The next step is to repeat it.

**Status.** The typical console game has not moved: median wave 39 over the 100 earlier base games and 40 in the `base5` session; mean 41.7 over those 100 games. What changed is the top end. Three of the 60 games played Dec 10-13
(all without `--visualize`) reached wave 80 or more, against one of the 160 before (Fisher p = 0.06), and one `base5` game went past wave 100 (W104 by the trace count, no picture; below). Whether this is luck, `--visualize` off or the rig's state
cannot be separated with this data; the knobs and the build are ruled out as the cause because the no-knob session did as well. Swarm evasion was tested properly on the console this round and is closed (net zero). The hardware latency budget is spent (rounds 15-20, below).
Since November every planner or targeting knob screened in the MAME lab has lost or tied.

**Build.** `r27-20261223` (not yet committed): `r26-20261215` plus the session-folder logging changes (`console_output.txt`, `--no-session-log`, `--no-deep-proof`), five default-off target-choice knobs (`engine/tactics.py`) and the HUD wave number passed to the brain; plain play is unchanged. The one knob that held up in the lab is `FSM_HULK_CLUSTER=70 FSM_HULK_CLUSTER_FAM=1` (NET +0.022 [+0.013, +0.031] a wave at ACT 4, -0.000 [-0.017, +0.016] at ACT 8, [Dec 23 round](WHAT_WE_TRIED.md#dec23-hulk)); it has not run on the console.

**Previous build.** `r26-20261215` (on `main` since 2026-12-15; = `r25-20261213` plus the two Dec 13 lab branches, all default-off, so plain play is unchanged): the console prints `[cli] build: r26-20261215` under `knobs pinned:` and writes `build_id` to `report.json`.
Changes against r24: the wave reader and bookkeeper only (below), the safety-net logging, and the `deep/` proof frames. No change under `engine/` or in `brain.py`; the golden-hash test is untouched; 414 unit tests pass
(`~/robotron_box/.venv/bin/python -m unittest discover -s robotron_ai/tests -t .`, run from the parent of a directory named `robotron_ai`). The sessions of this round ran on `r24-20261207` (from `C:\robotronai26`).

**Console results (the operator's rig, Magewell low-latency capture, direct-wired pad; build 4998ba9 for the base sessions, ae64433 for Dec 4-7, r24-20261207 for Dec 10-13).**

| batch | games | mean wave | median | best |
|---|---|---|---|---|
| base, all current defaults (Nov 12 .. Nov 28) | 100 | 41.7 | 39 | 80 |
| `tickfix`, Dec 4 + Dec 6 (closed, section 00a) | 40 | 37.1 | | 79 |
| `swarm`, Dec 7 (latch bug, section 00a) | 20 | 33.1 | | 72 |
| `swarm2`, Dec 10 (`FSM_SWARM_EVADE=4 _R=150 _MODE=1 _H=8 _WAVE_NG=50`) | 20 | 48.3 | 43.5 | 89 (also an 88) |
| `swarm2`, Dec 12 | 20 | 41.1 | 39.5 | 60 |
| `swarm2`, pooled | 40 | 44.7 | | 89 |
| `base5`, Dec 13, no knobs | 20 | 46.0 (45.8 as logged) | 40 | 104 (logged 99) |

`base5` final waves as logged: 28 29 34 35 36 37 38 39 40 40 40 41 43 45 50 55 59 60 67 and 99 (the wave-104 game). All three Dec 10-13 sessions: knobs and build line confirmed in the console text and `report.json`, no warnings.
Differences in mean wave, game bootstrap, as logged: `base5` - base +4.0 [-2.7, +12.0] (p = 0.22); `swarm2` - base +3.0 [-2.3, +8.7] (p = 0.24); `swarm2` - `base5` -1.0 [-9.6, +7.1] (p = 0.82); all 60 no-visualize games - base +3.3 [-1.3, +8.0] (p = 0.15).
Reaching wave 40: 57% against 41% (+16 points [0, +32], p = 0.07). Games reaching wave 80+: 3 of 60 against 1 of 160 (Fisher p = 0.06). **Conclusion: no established change in the typical game; a fatter tail that may be luck.**
Console comparisons are judged on the mean wave and on mechanism counts, not on NET (the Dec 7 correction, section 00a).
Data arrives through Box (`robotron-box-pull`, files land in `~/robotron_box/`; Strider triggers pulls, there is no timer).

**The wave-104 game (`base5` game id `1a2707c22c3`).** The logged wave held 99 for about 175 s (140,325 points, about 12 deaths in that row). Counting wave starts from the trace independently of the HUD (at least 17 ticks with 0-2 enemy boxes, then a full new set; the family reset as a second signal;
validated on waves 90-99 of the same game, where it finds exactly 10 starts) gives five more waves after 99, matching the ROM cycle in order: 100 brain wave (26 brains, 29 family), 101 ordinary, 102 tank/hulk wave, 103 ordinary, 104 tank/hulk wave.
Scores at wave starts: 99 at 2,570,025; 100 at 2,592,050; 101 at 2,646,225; 102 at 2,657,525; 103 at 2,677,300; 104 at 2,693,900; game over at 2,710,350, 2311 s into the game. Confidence from the trace alone was about 90%; that the game passed wave 100 was confirmed 2026-12-15. There is no image proof (the 120-death picture cap was spent by game 19;
the one frame saved in the stretch, `wave_fail_2.png` at true wave 103, shows a single half-drawn glyph). No other game of 220 shows unaccounted wave starts. This is the first console game past wave 100: knobs off, `--visualize` off.
- **Cause (probable).** The Xbox 360 display appears to show the wave number modulo 100: in a public Xbox 360 run to wave 100 the number is two glyphs wide through wave 99 and one glyph wide after, never three, and all six `wave_fail` frames show one glyph in the ones cell.
  Not conclusive (no readable "0" seen). The old reader dropped a 0 and the forward-only bookkeeper ignored the small values 1-4 as backward.
- **Fix (`3b8b5a5`, `a11d9e9`, `BUILD_ID` `r25-20261213`).** (1) The reader no longer returns a truncated prefix when a glyph is below threshold (returns `None`). (2) The ink threshold comes from the digit area (x < 605), not the whole strip, which the bright WAVE label dominated:
  over all 79,796 saved console frames with a known wave, 89 reads changed, 87 to the true value, 0 away from it, 2 other (half-drawn intro frames: one 1 to None, one None to 7 on a wave-9 frame); score and lives reads unchanged.
  (3) A wrap-aware bookkeeper: from an accepted wave % 100 of 95 or more, six agreeing reads of 0-5 count as a wrap into the next hundred and later small reads are offset; true three-digit reads are still accepted directly; a "1" after a wrap counts as a new game only if the score is under 10,000;
  console line `[hud] wave counter wrapped: showing R, counting W`. (4) Safety net: rejected reads counted, `[hud] REJECTED wave read` (rate-limited), raw reads in `hud_waves_raw.jsonl` when the accepted wave is 90+ or a read is rejected.
  (5) Proof frames in `<session>/deep/`: 2.5 s into each accepted wave of 90+, the first accepted wave of 100+, and the final and game-over frames of games reaching 80; at most 400 per session; `deep_frames` in `report.json` (README, session folder).
  **The three-digit and wrap behaviour is NOT yet verified on capture-card pixels;** the next deep console game will settle it.

**Swarm evasion on the console: closed, net zero, stays default off.** The latch fix (`bdc52b9`) worked: replaying the logged frames with console resets, the latch was set on 0 of 440,760 ordinary and brain-wave ticks; evasion acted on 47-52% of digit-9 ticks;
no wave above 40 opens the gate wrongly; rescues on ordinary waves 11-40 are back to 4.28 against 4.32 for base. The pre-declared test on digit-9 waves (11+), `swarm2` (127 waves) against base (290), per wave:
deaths -0.12 [-0.30, +0.07]; grunt deaths -0.32 [-0.48, -0.14]; points -2,817 [-4,214, -1,390]; rescues -1.18 [-1.55, -0.78]; net men +0.00 [-0.19, +0.20]. Against `base5`: deaths +0.02, rescues -1.74, net men -0.22 [-0.62, +0.22].
Saved grunt deaths are paid back in rescues, as in the lab.

**Rig.** The fast-capture state (decision tick about 61 ms against 57 ms) is not caused by `--visualize`: the Dec 7 session, with visualize on, was already in it, and `swarm2` of Dec 12 stepped in and out of it within the session. The operator reports no updates, settings or hardware changes.
The planner's tick scale k is a snapshot with a sticky deadband: on Dec 12 `k_applied` was 0.919 while the true tick median gave about 0.87 (the planner about 5% off all session). Not fixed; the tick-fix result (section 00a) says play is insensitive at that size.

**Video study: what strong players do on a grunt wave (new capability).** The earlier request for a `--simulate --tag human` session was based on a wrong assumption and is withdrawn.
Expert sources (web guides and the ROM): go to a wall, run straight orthogonal lines, circle the playfield to bunch the grunts, fire back at the pack. ROM: grunts step 4 px in x and y at once (about 1.41x faster diagonally); step delay x0.875 per grunt killed (the herd is at top speed after about 8-10 kills);
at most 4 player shots; the fire direction must be held for 2 polls.
- **The repo's detector reads clean gameplay video** at 720p or better when mapped to the console layout: grunt counts at wave start 60 / 69 / 76 / 80 against the true 60 / 70 / 75 / 80; the player is found on 79-92% of ticks. One filter was needed: drop Player boxes outside the arena (the HUD digit is sometimes boxed as a Player).
  It cannot read phone or camera recordings of a screen or 320x240 footage; 480p needs manual help. Tools and outputs: `~/robotron_box/video_study/` (`scripts/`, `out/table_main.md`).
- **19 grunt-wave openings by strong players measured (16 on waves 19+), against the bot:** on a wall at 5 s 80-100% against 52%; ticks within 50 px of a wall 36-52% against 9%; net displacement in the first 3 s about 190 px against 90; distance to the grunt centroid at 5 s about 250 px against 166;
  angular travel after 5 s about 165 deg against 93; kills per second 5-6 against 7.9; fire-direction changes about 5 per second (inferred) against 16.5 commanded; lost a man within 10 s 0% (clean video, probably a highlights reel) / 44% against 79%.
  Humans do NOT head for the emptiest sector (29-38% of headings against 25% by chance). Caveats: small n, one source probably curated, deaths inferred.

**Two lab arms built from the video measurements, both lost or tied (Dec 13; start-wave episodes W9/19/29/39, ACT 4, 300 per cell, seed 20261203, fresh seed 20261204; deaths saved = base minus arm, positive is better). Reference: G2 plus the hulk no-fire knobs saves +0.23 / +0.21 / +0.34 on W19/29/39 and 0.00 on W9. Details: WHAT_WE_TRIED.md, "Wall circuit" and "Herd rollout planner".**
- **Wall circuit** (`lab/grunt-wall`, head `ac32ace`, `engine/wall_circuit.py`, knobs `FSM_WALLC*`): run to the wall then circle the herd, W0: -0.10 / -0.23 / -0.57 [-0.86, -0.28] on W19/29/39. The circuit itself is safe (16 circuit deaths per 100 episodes against 110 in G2's escape ticks); the run to the wall is the blocker:
  run-phase deaths are in the open field about 183 px from the wall, 2.4 s after the spawn, with a grunt in front in 71%, and the clearance planner vetoes 47-54% of the run ticks. A human-shaped run (W13, net 263 px in 3 s, net/path 0.74) loses 2.3-3.4 deaths a wave. With G2's escape first, then the circuit (W15): +0.29 / +0.18 / +0.42, fresh seed +0.16 / +0.26 / +0.40, paired against G2 +0.04 / -0.05 / +0.03 (no difference), natural ACT 4 (327 pairs) NET -0.0015 [-0.0070, +0.0037].
  Steady fire changes nothing; suppressing FIREPLAN costs 0.8-1.0 deaths.
- **Herd rollout planner** (`lab/grunt-rollout`, head `4b64382`, on top of `lab/grunt-wall`; `engine/herd_model.py`, `engine/herd_rollout.py`, knobs `FSM_ROLLOUT_*`): a herd model from the ROM grunt rule predicts positions to 11 px median / 26 px p90 at +30 ticks (static assumption 40 / 67) and costs 2.2-2.5 ms median a decision (max 3.4 ms, one core), so it fits the console budget.
  Move probability per tick is kill-driven (0.05 with no kills, 0.22 after 6-9, about 0.29 after 15+), with no time ramp. R19 (G2's escape with the rollout for the first 40 ticks, then the circuit): +0.17 / +0.39 / +0.26 / +0.32 on W9/19/29/39, paired against G2 +0.17 / +0.12 / +0.05 / -0.06 (only W9 clear), natural ACT 4 NET +0.0014 [-0.0038, +0.0065]; rescues 0.54-0.67 lower. R12 (rollout for the whole wave) fails W9 (-0.01).
  Why it stops: in 35 of 40 run-phase deaths the model saw no unavoidable contact because it credited the laser with a kill that had not arrived (lab laser, stock fire: 54% of nearest in-lane targets at 0-60 px gone after 3 ticks, 56% at 60-120 px); slower or shorter kill credit did not help (-0.15 to +0.09); after the hand-back 76% of deaths are enforcer bullets at about 11 s.
- **Branches.** Both merged to main default-off on 2026-12-15 with `BUILD_ID` `r26-20261215` (knobs-off identity proved: 40/40 W19 and 39/39 W39 on the wall branch, 40/40 and 40/40 on the rollout branch; 433 and 452 unit tests pass).
- **Overall.** Five different grunt-wave openings (breakout, swarm evasion G2, orbit, wall circuit, herd rollout) all end at the same place: 0.2-0.4 deaths saved per grunt wave, paid for in rescues, null over whole games, and net zero on the console for G2.
  The grunt-wave opening line is closed for now; the binding limit is firepower in the opening seconds, not prediction or path choice. **Not worth doing next:** another opening, planner or path-shape variant for the grunt waves, and a console test of either lab arm. Plain `base6` sessions are optional (below).

**Next: pass wave 100 again (the round 25 notes).** Right profile signed in, default game settings, as many games as possible (`--games 40`, about 16 min a game). Odds per game: 1 of 220 console games so far; a constant-hazard fit to the waves past 40 gives 1 in 99 (60 no-visualize games) to 1 in 142 (all 220). `swarm2` does not differ from plain play in the tail (80+: 2 of 40 against 1 of 20). Plain sessions: no knobs, no `--visualize`, tag `base6`, build `r26-20261215` (`r25-20261213` plays the same; check the `[cli] build:` line), extracted into a fresh `C:\robotronai27`. Aims: a documented game past wave 100
(`deep/` frames, the `[hud] wave counter wrapped` line if the screen goes back to 0) and whether the deeper tail repeats or was luck. The `human` session is withdrawn.

**Closed since Dec 7.** Swarm evasion on the console (above). The `--simulate --tag human` recording (withdrawn). The tick fix, the operator's wall-escape/orbit opening and the hulk no-fire knob stay closed as in section 00a. The grunt-wave opening line (wall circuit, herd rollout) is closed for now (above).
**Open ideas, not tried.** (1) Firepower in the opening seconds of a grunt wave (the one limit the five openings share; no idea yet for raising it past the game's own fire rate). (2) Grunt deaths on the deep brain waves (grunts are 12-29% of deaths on W25-W40 in the lab; the missile knobs did not address them).
(3) Why the tail got fatter (luck, `--visualize` off, rig state): only more plain sessions can say.

## 00a. 2026-12-07: where things stood after round 24 (dated history)

This is the Dec 7 version of section 00. The Dec 3-4 and Dec 7 rounds are recorded here; where it names the next console test, that test was run Dec 10-13 (section 00).

**Status.** The console sits at a mean wave of about 41.7 (100 base games, record W80), deaths per wave 1.068, NET -0.056 (it buys about one life a wave and loses
slightly more than one). The hardware latency budget is spent (rounds 15-20, below). Since November every planner or targeting knob screened
in the MAME lab has lost or tied, except gated swarm evasion (real on single waves, NET-neutral in the lab). The tick-scale fix was tested on the console this
round and is closed: it works as built and changes nothing. The first console session of swarm evasion did not test it, because of a console-only bug (below), fixed in `bdc52b9`.
The operator's own opening for the grunt waves was built and lost in the lab in the bot's hands.

**Build.** `main` ae64433 (4998ba9 plus four merged lab branches: start-wave tooling, grunt-opening knobs, missile knobs with the tick-scale fixes, spare-a-grunt v2) plus
the `lab/grunt-orbit` branch (orbit phase and wall escape knobs, hulk-lane trace field, `orbit_report.py`) and `bdc52b9` (console knob-state resets, `BUILD_ID`), merged at c7e3685.
**On `main` since 2026-12-09.** Build id `r24-20261207`: the console prints `[cli] build: r24-20261207` under `knobs pinned:` and writes `build_id` to `report.json`.
383 tests pass (`~/robotron_box/.venv/bin/python -m unittest discover -s robotron_ai/tests -t .`, run from the parent of a directory named `robotron_ai`; the lab venv lacks cv2 and shows 6 false failures in `test_trace`);
`tests/test_behaviour_knobs.py` is unchanged and the knobs-off identity was re-proved on 893 start-wave episodes. The knob registry (90 knobs after Dec 3-4) gained the orbit and wall-escape knobs.

**Console results (build 4998ba9 for the base sessions, ae64433 for the Dec 4-7 sessions; the operator's rig, Magewell low-latency capture, direct-wired pad).**

| batch | games | mean wave | best | deaths/wave | NET |
|---|---|---|---|---|---|
| Nov 12 (earlier build) | 60 | 42.0 | 80 | | -0.056 |
| `base4`, Nov 27 + Nov 28 (20 games each: 42.2 and 40.5) | 40 | 41.4 | 79 | 1.072 | -0.057 |
| base, all current defaults | 100 | 41.7 (95% 39.2-44.3) | 80 | 1.068 | -0.056 |
| `tickfix`, Dec 4 | 20 | 42.8 | 79 | 1.061 | -0.053 |
| `tickfix`, Dec 6 (same command) | 20 | 31.4 | 56 | 1.048 | -0.074 |
| `tickfix`, pooled | 40 | 37.1 | | | against base: -0.006 [-0.015, +0.002] |
| `swarm`, Dec 7 (latch bug, see below) | 20 | 33.1 | 72 | 0.983 | -0.072 |

All three Dec sessions: knobs confirmed pinned in the console text, no warnings or reconnects.
The Nov 12 and `base4` means differ by -0.6 waves (p = 0.82) and the rig health fields are the same: no drift, and the new-knob build with knobs off plays like the old one.
Data arrives through Box (`robotron-box-pull`, files land in `~/robotron_box/`; Strider triggers pulls, there is no timer); the base analysis is in `~/robotron_box/analysis_base4/`.

**Correction to the Dec 4 version of this section: console NET is not independent of the mean wave.** That version said a 20-game session's NET "hardly moves", that 40 against 60 games
"resolves about 0.01 NET but only about 7 waves", and that console comparisons are judged on NET. That is wrong. The console starts with 3 men and grants one per 25,000 points, so the men lost at game over
are 3 + floor(score / 25,000) (checked on 160 of 160 games); a session's NET is (mean fractional men - 3) / mean wave, and over 8 sessions the correlation of NET with 1 / mean wave is -0.98 (fit: NET = -2.34 / mean wave).
Console NET and mean wave have the same resolution; 40 games against our 100 cannot show a change smaller than about five waves. **Console comparisons are judged on the mean wave and on mechanism counts** (deaths by killer, by wave type,
rescues per wave), not on NET. NET stays valid for lab start-wave episodes, where the number of lives is fixed and it is independent of the mean wave.

**Where the lives go** (100 console games, waves 11+; per-wave deaths are reconstructed because the lives display caps at 8 icons, 38% of waves interpolated; HUD-only counts agree):

| waves | deaths/wave | NET per wave | notes |
|---|---|---|---|
| ending in 9 (grunt swarms, 70-80 grunts, no electrodes) | **1.81** | **-0.89** | grunts 64% of deaths; 29 of 100 games end on one; 79% of starts lose a life within 10 s (57% on wave 9, 83-92% on 19+), 92% of those at the centre, about 7 reversals/s, net displacement 22-33% of path length |
| brain waves (ending in 0 or 5) | 1.45-1.59 | +0.27 to +0.36 | cruise missiles 53% of deaths; about 10 rescues a wave pay for it |
| all other waves | about 1.1 | about -0.26 | |

Bringing the waves ending in 9 to the other digits' NET would return about 215 lives per 100 games: a static upper bound.

**Round 24 results (numbers and mechanisms in WHAT_WE_TRIED.md, "The Dec 7 round").**

- **Tick fix (`VSEARCH_THREAT_TICK_FIX=1 VSEARCH_FIRE_TICK_FIX=1 VSEARCH_PLAYER_STEP_MULT=1.08): closed, no gain, stays default off.** Pooled 40 games: mean wave 37.1 against base 41.7, -4.6 [-9.6, +0.7], p = 0.06; NET -0.006 [-0.015, +0.002].
  Verified engaged by replaying the logged frames: with the knobs on the planner matches the console's moves on 96.9% / 93.3% of ticks in the two sessions (knobs off 86.9% / 84.9%); the planner's threat step over the real step
  is now 0.996-1.002 for missiles and shells (was 0.855-0.871); the choice differs from knobs-off on about 15% of ticks. No behavioural gain: projectile deaths per wave unchanged against the two `base4` sessions
  (missile 0.125 to 0.125, spark 0.254 to 0.241, shell 0.142 to 0.148), no earlier reaction distance. Measured player step multiplier 1.079 (Dec 4) and 1.061 (Dec 6).
- **The `swarm` session (`FSM_SWARM_EVADE=4 _R=150 _MODE=1 _H=8 _WAVE_NG=50`) did not test gated swarm evasion.** Mean wave 33.1 (best 72, deaths/wave 0.983, points/wave 22,785 against 25,297 base, NET -0.072); mean wave against base -8.6 [-15.4, -1.3].
  Bug: on the console `play_vision_game` never called `brain.reset` on a wave change or a death (the lab loop does), so the `_WAVE_NG` latch (`wave_max` in `engine/grunt_open.py`) set on wave 9 and stayed set for the rest of every game.
  Replay: latch set on 100% of ticks on waves 10-40; evasion acted on 15.5% of ticks on ordinary waves 11-40 and 13.5% on brain waves (should be 0%); on ticks where the stuck and the correctly gated replays differ,
  the console matched the stuck one 83.7% against 6.7%. Consequence: rescues per wave 4.75 against 5.25-5.42 in all seven other sessions; the score deficit is almost all rescue points (-2,530 a wave) and little kill points (-126 a wave).
  On waves ending in 9, where the gate is open anyway, it worked as designed: grunt deaths 0.50 against 1.15 per wave, deaths per wave 1.56 against 1.81 (-0.25 [-0.55, +0.07], 42 waves).
- **Fix: commit `bdc52b9`.** `ChampionBrain.reset_knob_state(new_wave)` resets only the state owned by default-off knobs; `harness.console_knob_resets` calls it after `bookkeeper.feed` on a debounced wave change (`new_wave=True`)
  and on a death (`new_wave=False`, which keeps the latch). The velocity tracker, projectile coaster and `last_mv` are deliberately NOT reset on the console (stock console play has never reset them, and knobs-off decisions read them).
  Same commit: `BUILD_ID`. **Lesson:** the lab harness and the console harness differ in their reset calls, so any knob with per-wave or per-life state must keep that state where `reset_knob_state` clears it;
  a knob that is clean in the lab is not thereby clean on the console.
- **The operator's opening, in the lab** (start-wave W19 / W29 / W39, ACT 4, 300 episodes per cell, branch `lab/grunt-orbit`; results in `results/dec07/gruntorbit/`): A0 = hulk no-fire (`FSM_HULK_NOFIRE=1 VSEARCH_FIREPLAN_HULK_R=0`) alone: deaths saved +0.05 / +0.13 / +0.10 (all intervals include 0),
  fresh seed +0.02 / +0.06 / +0.01; natural ACT 4, 327 paired games, NET -0.0047 [-0.0106, +0.0008]: no effect (hulks are first in the fire lane on 6.6% of fire ticks on W19, 8.1% on W29). A = G2 + hulk knobs: deaths saved
  +0.23 [+0.04, +0.43] / +0.21 [-0.02, +0.45] / +0.34 [+0.07, +0.61]; fresh seed +0.20 / +0.24 / +0.43, all significant; economy +0.09 / +0.15 / +0.37; natural ACT 4, 326 paired games, NET -0.0003 [-0.0062, +0.0058]: the same as G2 alone.
  B150 / B200 = orbit phase after the ring exit at 150 / 200 px standoff on top of A: against base deaths saved -0.03 / -0.08 / -0.04 and +0.12 / -0.01 / +0.02; worse than A by 0.23 / 0.32 / 0.41 and 0.09 / 0.24 / 0.36 deaths per wave;
  rescues -0.7 to -0.9 per wave; the planner overrode the orbit move on 51-58% of orbit ticks. C = escape to the nearest empty wall with unconditional lane fire (`keep_fire`, FIRE_ALT / FIREPLAN suppressed): -1.95 / -2.57 / -2.62 deaths per wave
  (more deaths), 10-29% of episodes did not clear, clear time +7 to +8 s, about 1.8 deaths per episode inside the breakout itself. Lost.
- **Rig note.** The bot's tick p50 stepped from 57.5 to 60.5 ms and the trace capture rate from about 115 to about 125 per second at game 15 of the Dec 6 session; all of Dec 7 ran in that state. It does not explain the short Dec 6 session
  (games 1-14 were already short: mean wave 30.6 against 33.5 for games 15-20). Cause unknown; the operator was asked.

**Closed in earlier rounds (all default OFF in the code; numbers in WHAT_WE_TRIED.md).**

| idea | result |
|---|---|
| `FSM_BREAKOUT` (commit to the least blocked corridor on a swarm) | 0.31 to 0.99 MORE deaths per wave |
| `VSEARCH_ANTI_DITHER` | flat (+0.04 / +0.06 fewer deaths) |
| ungated `FSM_SWARM_EVADE` | saves 0.24-0.34 deaths/wave on W19/29/39 but natural-game NET -0.018 [-0.042, +0.007] (acts on 14% of ticks) |
| spare-a-grunt v2 (`FSM_SPARE_*`, `engine/spare_grunt.py`) | NET -0.014 [-0.039, +0.009] (danger 90 px, start 3), -0.018 [-0.042, +0.005] (start 2), -0.040 [-0.064, -0.016] (45 px); holds in 6-10% of waves, about 0.65 rescues each, at most about +0.01 NET |
| missile knobs (`FSM_MISSILE_LANE_R` and friends, `FSM_MISSILE_FIRE_R`, `FSM_MISSILE_STALL`, `VSEARCH_W_MISSILE`, `VSEARCH_MISSILE_STRAIGHT`) | 15 mini-screen arms all worse on W30; full screens: lane 160 + empty-only economy -0.03 to -0.19 per episode (W35 significant), missile weight 1.2 -0.04 to +0.09, none significant; missile deaths stay about 1.0 per episode while the override takes shots from grunts and progs |
| tick-scale fix (`VSEARCH_THREAT_TICK_FIX`, `_FIRE_TICK_FIX`, `_PLAYER_STEP_MULT`) | console Dec 4 + Dec 6: engaged, no gain, see above |
| orbit (`FSM_ORBIT`), wall escape (`FSM_BREAKOUT_WALL`, `FSM_BREAKOUT_FIRE=2`), hulk no-fire as a grunt-wave opening | see above (Dec 7) |
| Nov 13 and Nov 26 screens (walls, fallback aim, spark sidestep, enforcer hunt, sphereoid fire, save-a-grunt v1) | 7 arms on Nov 13 and 12 on Nov 26, none better than base (section 5g) |

**Real but small: gated swarm evasion, setting G2** = `FSM_SWARM_EVADE=4 FSM_SWARM_EVADE_R=150 FSM_SWARM_EVADE_MODE=1 FSM_SWARM_EVADE_H=8 FSM_SWARM_EVADE_WAVE_NG=50`
(acts only on a wave whose grunt count peaked at 50+; bit-identical to base on W23 and W30). On confirmation seeds (ACT 4) it saves +0.19 / +0.26 / +0.35 deaths per wave on W19 / W29 / W39
(all intervals exclude zero; economy +0.09 / +0.16 / +0.29). Whole lab games: ACT 8, 300 games, NET -0.004 [-0.023, +0.016]; ACT 4, 746 paired games, NET -0.0011 [-0.0045, +0.0024],
deaths per wave -0.0082 [-0.0145, -0.0017], deaths on waves ending in 9 1.703 -> 1.621. The saved lives are paid back in rescues and kills. Default off. It has not yet been tested on the console
(the Dec 7 session ran with a stuck latch).

**Next console test (the round 24 notes).** The operator downloads `main` into a fresh `C:\robotronai26` (build `r24-20261207`; check the `[cli] build:` line). (1) One `base5` session, no knobs: checks the rig after two short sessions in a row.
(2) Two `swarm2` sessions, the same five swarm knobs as above: judged on deaths and points on the waves ending in 9 against the 290 base waves of that kind, because the expected effect (a quarter of a man per grunt wave, partly given back in rescues,
one or two waves over a game) is below what 40 games resolve in the mean wave. If only two sessions: `base5` and one `swarm2`. (3) Optional: a `--simulate` session tagged `human`, where a person plays by hand and the trace records the player position and the enemies'
(15 Hz), to measure what the player does in the first ten seconds of waves 9, 19 and 29; untried with a person playing, so it may misbehave.

**Open ideas, not tried.** (1) An opening for the grunt waves built from a recording of how a person plays them (the described plan was built and lost; the recording would show what the description leaves out). (2) Grunt deaths on the deep brain waves
(grunts are 12-29% of deaths on W25-W40 in the lab, rising with depth; the missile knobs did not address them). (3) G2 together with the tick fix: not planned, since the tick fix is closed.

**Lab capabilities (docs/MAME_LAB.md).**
- Single-wave episodes: `--start-wave N`, `--start-lives K`, `--start-lives-dist`, `--max-waves K`, `tools/mamelab/wave_stats.py`. The lab pokes the ROM's wave counter so the game builds wave N itself; the
  RAM block that defines the wave is identical to naturally reached waves 9 and 19, and deaths per wave poked against natural are 1.60 against 1.58 (W9) and 2.11 against 1.91 (W19). Deep waves (W29, W39 and the deep brain waves)
  can now be tested, in minutes per 300 episodes. What the lab still cannot do is run the console's 57 ms decision tick (k = 1 only), which is why the tick error was injected.
  It also differs from the console in its reset calls (the Dec 7 bug): a knob with per-wave state needs a console-path check, not only a lab one.
- Base cells (9 lives, 300 episodes, seed base 20261203), deaths per wave ACT 8 / ACT 4: W9 1.75/1.49, W19 2.64/2.26, W29 3.47/2.95, W39 4.06/3.68, W25 1.90/1.60, W30 2.24/1.81, W35 2.97/2.50, W40 3.06/2.72.
  ACT 4 tracks the console better (natural ACT 4 lab games average about 19 waves, NET -0.066).
- The lab ends a game when the header lives reach 0, so a default lab game plays 2 lives, not 3; CMOS difficulty is 3.
- Instruments: `LAB_TRACE=1` per-tick trace (field `fh`: first object in the fire lane is a Hulk), opening statistics (`signature.py`, `abreport.py`), `orbit_report.py` (paired per-cell report for the grunt-orbit round),
  missile signatures, tick-scale injection (`LAB_THREAT_SCALE_INJECT`, `LAB_FIRE_SCALE_INJECT`), spare-a-grunt counters, orbit / wall-escape counters (`bo_*`).

## 0a. 2026-09-14/15: fire alternation — waves 117, 90 and 198 on real vision

**The mechanism (from the ROM).** Robotron's fire task (robomame.asm
`$31B9`-`$3235`) fires a laser 2 frames after the fire direction is set or
changed and every 8 frames while it is held; a change clears the count. At our
4-frame decision tick, alternating between two live targets every tick fires
every 4 frames: double laser throughput, with the primary target still hit
every 8 frames. The XBLA game runs the same 6809 bytes, so it transfers.
Implemented as `VSEARCH_FIRE_ALT` in both planners; **default ON for the
vision path since 2026-09-15 (radius 400 px)**, off for memory input,
`--fire-alt` / `--no-fire-alt` on the CLI, env pin wins for A/B purity.

**The confirmation ladder, all in one night** (full record with per-game
numbers in [docs/FIRE_ALT_EXPERIMENT.md](docs/FIRE_ALT_EXPERIMENT.md)):

| stage | games/arm | deaths/wave base -> fire_alt | delta (95% CI) |
|---|---:|---|---|
| MAME proxy screen (cal_d10) | ~131 | 1.127 -> 0.844 | NET +0.309 [+0.266, +0.353] |
| MAME fresh-seed, fresh-process confirmation (LAB_LAG 0.7) | 576 | 1.097 -> 0.828 | NET +0.311 [+0.289, +0.333] |
| radius sweep 100 / 160 / 250 / 400 / unlimited | 144 | — | NET +0.20 / +0.31 / +0.34 / +0.38 / +0.37 |
| Xenia exact state, W25-40, W40 cap | 8 | 1.217 -> 0.758 | +0.46, p < 0.001 |
| Xenia exact state, W5-25 | 8 | 0.780 -> 0.429 | +0.35, p < 0.001 |
| **Xenia real vision, shipping config, W5-25** | 12 | 1.063 -> 0.806 | +0.257 [+0.132, +0.387] |
| **Xenia real vision, W25-40** | 12 | 1.328 -> 1.104 | +0.225 [+0.094, +0.396] |
| Xenia real vision, uncapped, R=400 | 3 | max wave 31 / 16 / 31 vs **117 / 90 / 198** | — |

Income and rescues per wave are unchanged at every stage; the gain is faster
killing. In the real-vision 12/arm run ten of twelve fire_alt games reached the
W40 cap against one of twelve baseline games. Uncapped, the three fire_alt
games reached W117 (3.14M), W90 (2.47M) and **W198 (5.42M, 193 deaths)**,
running 1.02-1.24 deaths/wave above W40 against ~1.1 lives bought per wave:
break-even to slightly positive, the regime the memory-input champion rides to
W100-158. The vision bot's previous record was W60; W198 is the deepest any
bot in this project has reached on any input.

Everything else screened in the same queue lost: discounted 10-step horizon
−0.137, act-lag + age-advance −0.109, and the re-screens of max-clearance
−0.154 and wall repulsion −0.208 on the corrected proxy (closing the
section-5 caveat).

**What this changes in the picture.** Section 6's verdict ("at the ceiling
for this architecture at this latency") assumed the laser rate was fixed. It
was not: the bot had been throwing away half its shots by holding the stick.
The age analysis still stands, but the late band is no longer a bleed. Next:
more uncapped real-vision games for a depth distribution, the console
(round 15 ships with this on), and a 30 Hz fire-stick dither in the
controller layer (a change every 2 frames would fire at the ROM's minimum
interval; the 4-laser cap will bind sooner, so it needs its own screen).

**Operational gotchas from the night:** the Xenia focus guard aborts on a
locked desktop; PowerShell 5.1's `Get-Date -UFormat %s` is seven hours early
(never use it for `--since`); a custom `ROBOTRON_WAVE_LOG` hides the W40 cap
from `ab_yolo`'s emulator-restart check; MAME `.venv` is a dead symlink, use
`.venv-collision`.

## 0. 2026-09-14: the weekend screens, console round 14, and the console instrument

**The weekend (GPT Astra, Sept 12-14, unattended Xenia).** Twelve isolated
opt-in changes were screened at 8-12 games/arm on production Xenia, W25 cap,
oracle-audited NET (timing normalisation, HUD-driven death/wave tracker resets,
fresh-player, neutral-lead, player-bounds, unique velocity matching, static
electrodes, closest-pair coasting, spark birth velocity, player command
history, confirmed-only ghosts). None produced a confirmed gain. The strongest,
confirmed-only projectile ghosts (a coasted track needs a second sighting
before it is kept), read NET +0.186 CI [+0.031, +0.335] at 12/arm and
**−0.026 CI [−0.185, +0.130] on an independent 9/arm replication**; not
promoted. Two MAME screens (two-step turning paths, collision sub-steps) also
lost. Full record: [docs/archive/weekend_20260912/](docs/archive/weekend_20260912/)
(reports) and `logs/weekend_20260912/` in the main checkout (artifacts).
Reviewed 2026-09-15: the twelve opt-in knobs and the weekend automation were
not merged (all null; preserved verbatim on branch `weekend-20260912-raw`);
the fresh-process MAME runner (`tools/run_collision_mame_fresh.py`) was kept
and is what the fire-alternation confirmation ran on.

**Console round 15 (the operator, Sept 15, ten games, fire alternation on, trace on) —
the diagnosis.** Waves 20, 16, 9, 21, 13, 17, 20, 18, 19, 22 (mean 17.5 vs 12
in round 14). The trace's reversal test answers the question section 0 was
written to ask: on the console a move reversal shows on screen **3 ticks
later in 61% of cases and 4 in 26%**, against 2 ticks in 92% on the
emulator. One to two ticks (70-130 ms) of extra loop latency. The controller
box (Arduino Uno, 9600 baud, no debounce or delay, optoisolators as button
presses) is not it; the candidates are the two X-Arcade adapters between the
optos and the console, and the MJPG capture path; round 16's YUY2 session
splits them. Ruled
out by the same trace: player speed (ratio 1.03, controller and scale
correct), eye stalls (sample age 1-3 ms, no gaps), blindness (24%, the same
as the emulator's 19-21%). Consequences visible in the data: the bot flips
heading every tick under the latency (an electrode death shows E, SW, E, SW,
SW, SE in the last six commands), and 32% of deaths have no visible killer
at the collision tick (18% on the emulator), most with a coasted projectile
track nearby. Per band the console runs ~1.5x the emulator's alternation
death rate (W5-9 1.04 vs 0.64, W10-16 1.16 vs 0.79, W17-22 1.33 vs 0.88) at
10-15% lower income. The legacy actuation estimator read 1.0 tick on the
console (a 45-degree turn counts as an instant response), so auto-lead had
set the player lead to 1.5 where the reversal rule gives 2.5. Fixed
2026-09-16: `ReversalEstimator` in telemetry (same definition as the offline
analysis; reproduces the console's 3 and the emulator's 2), auto-lead =
reversal − 0.5, persisted per rig in `rig_calibration.json`; the exit hang
after `--games N` (a daemon inference thread at interpreter teardown) is
fixed; the death-window cap is 120. Round 16 runs with `--player-lead 2.5`
pinned, and optionally a second session with `--capture-fourcc YUY2` to test
whether the compressed capture path carries the delay.

**Console round 16 (the operator, Sept 16, two ten-game sessions, player lead pinned
2.5; second session `--capture-fourcc YUY2`).** MJPG: waves 11, 14, 28, 12,
13, 9, 9, 19, 22, 23 (mean 16.0, console record W28). YUY2: 19, 20, 13, 19,
17, 22, 9, 13, 13, 17 (mean 16.2). Deaths/wave by band vs round 15 (lead 1.5):
W5-9 1.04 -> 1.00 / 0.86, W10-16 1.16 -> 1.05 / 1.22, W17-22 1.33 -> 1.42 /
1.67: **the corrected lead changed nothing**, as the MAME latency lab found in
July (a forward prediction restores the player's position, not the lost
reaction time). Reversal latency with YUY2: +3 in 64%, +4 in 9% (MJPG 57% /
29%), same 54 unique frames/s: **the capture format is not the delay** (caveat:
OpenCV's DirectShow backend reports the converted RGB24 subtype in both logs,
so the switch itself is unverified). Unseen-killer share 30-33%, wall share
34-38%, the same as round 15. Verdict: the extra 1-2 ticks sit in the control
chain (two X-Arcade adapters) or the console's own output, and the bot cannot
compensate them. Round 17 reverts the lead to the legacy auto rule (the
reversal estimator stays as the rig diagnostic; `rig_calibration.json` is
printed, not applied), counts the final game-over death (the operator's catch: the
last life drops no icon, so every game was one death short), and proposes the
hardware test: optoisolators directly on a wired 360 pad's D-pad and A/B/X/Y
contacts, judged by the reversal count in the next trace.

**Controller chain measured in isolation (the operator, Sept 16, adapter USB into the
PC, `tools/measure_control_latency.py`, 39 trials):** press and release land
at ~19.5 or ~39.5 ms, never between, median 39 ms: the X-Arcade adapter chain
polls at 50 Hz. Against a wired pad's 4-8 ms that is ~30 ms, about half a
tick, so the adapters carry only the smaller part of the console's extra 1-2
ticks; the larger part is the console's input-to-output pipeline plus the
capture card's frame latency. The console already outputs 720p (the card is
asked for 1080p and upscales). Next test (free, a spare HDMI cable):
`tools/measure_capture_latency.py`, GPU HDMI into the card, flashes a
full-screen window and times it through the card and through a screen read
at once; the difference is the video side's cost over the emulator path,
and it compares MJPG/YUY2 and 1080p/720p on the PC in minutes. The
direct-pad wiring is second.

**Capture chain measured in isolation (the operator, Sept 16, GPU HDMI into the
Magewell, `tools/measure_capture_latency.py`, MJPG 1920x1080, 40 flips):**
screen read 4 ms, card 41 ms median (p10 36, p90 52), difference **37.5 ms**
(~2.25 frames: scan-out, one frame in card/driver, decode); the card runs a
steady 60 fps. Adapters ~30 + capture ~38 = ~68 ms, just over one tick,
matching the reversal count (3 ticks in most cases, 4 in a quarter). The
console's own pipeline is no slower than the emulator's. **The MAME proxy at
one extra tick of actuation delay (`LAB_ACT_FRAMES=8`, 144/arm, Sept 16)
reproduces the console:** baseline 1.281 d/w, mean max wave 13.0 (console
round 14: 12); fire_alt 1.152 d/w, mean max wave 19.4 (console rounds 15-16:
16-17.5; console fire_alt d/w 1.04-1.33 by band); NET +0.146 [+0.107,
+0.186] against +0.311 at the standard calibration, i.e. the console's
smaller lift too. At two extra ticks (`LAB_ACT_FRAMES=12`, 144/arm):
baseline 1.443 d/w, mean max wave 8.0; fire_alt 1.339 d/w, 11.1 waves; NET
+0.120 [+0.076, +0.164]. The console (16-17.5 waves with fire_alt) sits
between the two levels, nearer one extra tick, as the 68 ms sum predicts;
each extra tick costs ~40% of depth. So there is a console stand-in on the
desk at 12-16 games in parallel (`--calibration LAB_ACT_FRAMES=8`).

**Capture settings settled (the operator, 2026-09-18, loopback with both halves
measured).** The first pass measured latency only and 720p was rejected on the
old `--probe-capture` table (MJPG 1080p 50.0 unique/s against 22.2 and below
at 720p). That table is an artifact: its change test is `frame[::90,::160]`, a
FIXED PIXEL GRID, which is 144 sample points at 1080p but only 64 at 720p
(ratio 2.25) and the observed 50.0/22.2 is 2.252. `measure_capture_latency`
now measures freshness too, with a resolution-fair test, and the rejection is
reversed:

| setting | video-side latency | card unique/s | share of the 59/s offered |
|---|---:|---:|---:|
| MJPG 1920x1080 (shipped rounds 1-17) | 41.9 ms | 54.1 | 92% |
| **MJPG 1280x720** | **35.9 ms** | **54.9** | **93%** |
| YUY2 1280x720 | 35.2 ms | 54.5 | 92% |

Freshness is identical across all three, so **720p costs nothing and saves
~6 ms**. MJPG and YUY2 at 720p are within noise of each other and the card
reports the same converted RGB24 buffer for both, so the format request is
still unconfirmable and not worth pursuing; MJPG is the known-good choice.
On the console the gain should be at least this large: the loopback fed the
card 1080p so its 720p row included a downscale, while the console outputs
720p natively, making 720p capture a pass-through and removing the
upscale-then-downscale round trip the bot pays today. Run validity was clean
on all three: window covered the monitor exactly, paint rate 59.0/s against a
59 Hz link, screen probe sampling at 164.9/s for 2.8x margin, source measured
at 59.1 unique/s.

**So the ~72 ms of addressable excess splits into two fixes**, both now
bench-measured: the direct-wired pad (~30 ms; since 2026-09-18 the Uno and
optos are soldered straight onto a wired VOYEE 360 pad, 9 ms against 39,
[[project-direct-wired-360-pad]]) and `--capture-res 1280x720` (~6 ms, free).
Round 18 takes both, judged by the reversal count.

**Console round 18 (the operator, 2026-09-22, ten games, direct-wired pad on COM4 +
`--capture-res 1280x720`, everything else the round-17 build): the console
nearly doubled.** Waves 37, 29, 38, 32, 39, 36, 29, 11, 29, 18: mean **29.8**,
median 30.5, console record **W39**, against 16.0-17.5 in rounds 15-16 (thirty
prior games mean 16.6; Welch t = 4.4). Seven of ten games beat the old record
of 28. Both changes were bench-measured beforehand, and the pad was re-measured
on the operator's rig the same evening with `measure_control_latency`: press and
release 11.4 ms median, p10-p90 11.2-11.7, forty trials with no polling
staircase (the adapters gave 19.5/39.5). Two caveats on that run. The tool as
shipped labels bit 3 "A" while `control.py` defines the low nibble as
Y, A, B, X, so it drove the X line and the pad correctly reported X: a label
error in the tool, not a wiring fault (the corrected byte order sits in
uncommitted work in the main checkout alongside the pad firmware; both need
pushing). And the loop ran at 17.5 Hz (the 720p decode is lighter; rounds
15-16 ran 15.0-17.0), so tick counts are not exactly comparable across
rounds; the trace's reversal count should be read in milliseconds.

**Where round 18 sits by the life economy.** Score per wave 25,020, i.e. one
life bought per wave; deaths 1.08 per wave by the economy (322 lives bought
and lost over 298 waves), so the bot bleeds ~0.08 lives a wave and its three
starting lives last ~37 waves, which is the 29-39 cluster. The emulator runs
~0.8 deaths a wave in the same bands. Wave 100 needs the bleed under 0.03.

**The HUD death tally undercounts badly in deep games (the operator's catch).** It
saw 225 of the 322 deaths; games 1, 4 and 5 logged 17/40, 14/34 and 19/42.
Mechanism: the icon row shows at most ~8 men, and from wave ~9 the bot has
banked more than that, so a death drops nothing visible. The gaps in the log
are exactly the stretches with a full row (game 1: no deaths logged W9-28,
then 15 in W29-37 as the bank ran down). The near-complete games (game 7:
32 of 33) confirm the 25k extra-man rule on the console. Since this build the
GAME OVER line and the telemetry carry both figures (`D=17 on the HUD, 40 by
the life economy`), the trace report flags the shortfall per game, and the
per-wave deaths in deep games are to be read as lower bounds. The 120
death-window cap was hit (as it was in every round-16 session), so the
trace's death windows are the first 120 only.

**The round-18 trace (folder received 2026-09-22 evening): the loop is
~55 ms behind the emulator, down from ~100.** Reversal response +3 ticks in
92% (+2 5%, +4 3%; rounds 15-16 were +3 in 57-64% and +4 in 9-29%), but the
tick is 57.1 ms now, so in milliseconds, which is the only fair unit across
rigs (`trace_report` prints both since this build): response **seen by 171 ms,
not yet at 111 ms** (median; p10-p90 163-178). The emulator on the same
measure (two Sept-13 Xenia production traces, 66.7 ms ticks) reads seen by
117, not yet at 50. Rounds 15-16 were ~3.3 ticks of ~63 ms, i.e. seen by
~205-215 ms. So round 18 recovered ~40 ms and ~55 ms remain, which is the
two paths already measured on the bench: the capture card's ~36 ms (720p
loopback) and the pad's 11 ms USB report interval. Nothing else is left in
the budget; the console's own pipeline is the emulator's. Everything else in
the trace matches the emulator or improved: player speed ratio 1.029, blind
22.7% (emulator 19-21%), eye never stalls (pump 59.9 fps, 55.9 changed/s,
93% of frames fresh, as the loopback said), HUD coverage 93%, killer UNSEEN
27% (rounds 15-16: 30-33%; emulator 18%), wall 37% (emulator 52%), killers
UNSEEN 59, enforcer bullet 49, grunt 36, tank shell 27, cruise missile 17.
HUD deaths per wave (lower bounds, see above) by band: W5-9 0.58, W10-16
0.61, W17-22 0.76, against 1.00-1.04 / 1.05-1.22 / 1.42-1.67 in rounds 15-16
and the emulator's 0.64 / 0.79 / 0.88. Within those bands the console now
dies at the emulator's rate; the remaining depth gap is income (25.0k per
wave against the emulator's 27-28k, i.e. 1.0 lives bought per wave against
1.1) plus the deep-wave bleed. Round 19 is ten more games on the same build
for a second sample; the next lever after that is either the ~55 ms (a
lower-latency capture card is the only hardware piece left) or the income.

**The capture card's own low-latency mode (built 2026-09-22, unmeasured).**
The operator's card is a Magewell Pro Capture HDMI (11040), already a top-tier PCIe
card; no card replaces it usefully. What it has that we never used is a
low-latency mode reachable only through Magewell's SDK (there is no driver
checkbox on this model): the host pulls a frame in 64-line chunks while the
card is still receiving it, and Magewell's own 1080p60 figures are 32.0 ms
normal against 17.7 ms in that mode. Our 36 ms at 720p is the normal figure
plus conversion, so ~15 of the remaining ~55 ms should be there. New
`magewell.py` (`--capture-backend magewell`, modes `lowlatency`/`normal`)
captures through `pymagewell` (MIT, bundles LibMWCapture.dll; `pip install
pymagewell`), asks the card for 1280x720 BGR24 directly so there is no MJPG
decode or resize on the PC, and corrects one thing in pymagewell: its
low-latency path transfers the last *complete* frame (`iNewestBufferedFullFrame`)
where Magewell's recipe says the frame *being received* (`iNewestBuffering`),
without which the partial notification gains nothing. The loopback tool has
the same backend (`--capture-backend magewell --magewell-mode lowlatency|normal`)
so the three paths compare in one sitting. No card on Strider's PC: the
plumbing is tested against pymagewell's mock device only; the latency claim
is the operator's loopback to make or break.

**Console bench, 2026-09-23 (the operator, the low-latency loopback measured): the
card's own cost is 16.9 ms and no card beats it.** The same three loopback
runs as before (720p on a Windows monitor into the card), now with the tool
reading the card's clock: `hdmi` median 33.7 ms in the SDK's low-latency mode,
46.8 normal, 37.4 DirectShow MJPG; `hdmi - screen` 29.6 / 41.9 / 33.1. The new
CARD-ONLY line, first line of the frame at the card to Python holding it,
entirely on the device clock: **16.9 ms low-latency (p10-p90 16.9-17.0, n=40)
against 28.1 normal** (its scan-out 16.6 flat, the rest the whole-frame DMA
the low-latency mode overlaps). 16.9 is one 60 Hz scan-out plus 0.2 ms: the
floor for any card that hands over complete frames, so the "lower-latency
card" branch is closed. The remaining 12.7 ms of `hdmi - screen` on the bench
is the PC compositor holding the flip until the next refresh, which the
Xbox 360 (720p straight into the card, one cable) does not pay; the bench's
36 ms was never the console's number. Trial 1 of every earlier run was invalid
(calibration left the window white and the first flip was to white; fixed in
f3e8d31), which is where the 2-10 ms first readings and the negative minimum
came from. Kept fraction 92-93% and unique 54-55/s in all three modes, so the
frame loss is source-side, unchanged.

**Console round 19 (the operator, 2026-09-23, ten games, round-18 build plus
`--capture-backend magewell --magewell-mode lowlatency`): mean 38.1, record
W52.** Waves 35, 44, 52, 40, 35, 41, 19, 22, 51, 42: mean **38.1**, median
40.5, two games past W50, against 29.8 / W39 in round 18 and 16-17.5 before.
Score per wave 25.7k (round 18: 25.0k), so the gain is survival, not income,
which is what a latency cut should look like. The trace (`capture` key now in
`trace_summary.json`: magewell-sdk, lowlatency, signal LOCKED 1280x720
59.95, pump 59.94 Hz, 56.25 changed/s = 94% fresh) ran 141,302 ticks at
57.1 ms, blind 22.2%, HUD coverage 94%, killer UNSEEN 31% (75), grunt 47,
enforcer bullet 43, tank shell 32, cruise missile 18; wall 37%. HUD deaths
254 against far more by the economy (game 3: 26 on the HUD, 58 bought), as
expected in deep games.

**The reversal figure did not move, and that is the instrument, not the
loop.** `trace_report` prints "seen by 167 ms, not yet at 110" (round 18:
171 / 111), but those are the sample times of the frames on either side of
the response, i.e. the tick grid; a change smaller than the 57 ms tick cannot
move them. The tick split did move: response at **+2 ticks in 39% of clean
reversals (round 18: 5%)**, +3 in 61%. Under a uniform-phase model that is a
shift of about 15 ms, the card's 11 ms plus the MJPG decode that is gone. The
same quantisation applies to the emulator's "117 / 50" (66.7 ms ticks), so
the console-to-emulator gap has never been measured to better than ~50 ms;
the next `trace_report` should print a phase-corrected estimate from the
split and be run over the Xenia traces again. Caveat: 30 of the 66 clean
reversals were unresolved (no movement in the new direction within six
ticks). They are spread over all eight directions (not the pad), a third sit
next to a HUD-logged death and the HUD misses about half of deep-game deaths,
and the rest are players already stationary at the command; none is a slow
response, so the 39% is not biased by them. Round 18 did not record its
unresolved count; re-running the current report on that folder is the check.

**Budget after round 19.** Card 16.9, pad 11.4, and the 360's own present
pipeline (a vsynced port holds each frame one to two refreshes, 17-33 ms,
plus an input read once per frame) is the rest of whatever the true gap is.
None of that is removable from outside. The levers left are the income
(25.7k a wave against the emulator's 27-28k) and playing with the latency
rather than against it; partial-frame consumption on the Magewell (acting
before the last chunk lands) is the only card-side saving left and is worth
at most a few ms.

**Console round 20 (the operator, 2026-09-24, ten games, the round-19 build and
flags): mean 40.5, record W64; the level is confirmed.** Waves 22, 51, 49,
40, 33, 49, 64, 31, 32, 34: mean **40.5**, median 37, **W64** the console
record. Against round 19 (38.1) Welch t = 0.46: the same run twice. The
twenty games at this latency average 39.3 against round 18's 29.8 (t ~2.4),
so the low-latency backend moved the console by about ten waves, and the
rounds 15-16 to round 20 series reads 16.6, 29.8, 39.3. Score per wave 25.4k
(round 19: 25.7k, round 18: 25.0k). Trace: 149,228 ticks at 57.2 ms, blind
22.2%, held 3.3%, capture magewell-sdk lowlatency LOCKED 1280x720 59.95,
pump 59.94 / 56.29 changed. Deaths 288 on the HUD, 435 by the economy
(game 7: 37 on the HUD, 71 bought). Killers: enforcer bullet 59 (now the
top), grunt 47, tank shell 35, cruise missile 25, UNSEEN 27% (74; round 19:
31%); near wall **46%** (round 19: 37%). Reversal split +2 in 25%, +3 in
67% (+0 5%, +4/+5 4%), unresolved 33/90; pooled with round 19 the +2 share
is ~30% against round 18's 5%, so the ~15 ms held. The operator deletes each build
and its output before taking the next, so the round-18 folder cannot be
re-run for its unresolved count; two rounds at 37-45% unresolved on the same
build say it is the game (death freezes, players already stationary), not a
regression, and from this build the report prints a phase-corrected
estimate (mean of the per-event frame brackets, error = bracket width /
sqrt(12n)) so a sub-tick change shows without the split: **round 20 ~121 ms
(±2, n=57), round 19 ~119 (±3, n=36)**; round 18's split (5/92/3) puts it at
~138 on the same estimator, so the backend is worth ~18 ms on the loop. The
emulator's Xenia traces have not been run through the estimator yet; its
"117 / 50" brackets ~83 if every response is at +2, so the honest gap is
~35-40 ms until that is done.

**What the life economy says about rounds 18-20, and why the next lever is
not latency.** Deaths per wave by the economy: round 18 1.08, round 19 1.10,
round 20 1.07. Lives bought per wave (score / 25k): 0.98, 1.03, 1.02. The
console sits at break-even: each wave it buys one life and loses one, and a
game ends when the three starting lives have leaked out at the difference,
which is 0.05-0.10 a wave, i.e. 30-60 waves, which is exactly the spread of
the last thirty games (11 to 64). The latency cut did not change the death
rate measurably; it moved the margin by a few hundredths, which at
break-even is ten waves. The emulator runs the same income at 27-28k (1.1
bought) and 0.8 deaths a wave, a margin of +0.3, which is why it banks men
and reaches W100-200. Wave 100 on the console needs the margin at -0.03 or
better: either +2.5k a wave of income, or 0.1 fewer deaths a wave. Nothing
in the hardware budget (card 17, pad 11, the 360's own pipeline) is left to
convert into either; the killer table (enforcer bullets and near-wall deaths
rising as the games go deeper, UNSEEN steady at 27-31%) is where the deaths
are, and income is the other half.
**Handoff to the console operator (2026-09-30).** Strider is done testing
on the console machine; sessions are run and judged there, Strider analyses
on request and makes code changes on request. Built for that: `--tag` and
`--sessions-dir` (per-session folders `<dir>/<stamp>_<tag>`, default
`logs/sessions`; pointed outside the build folder they survive the operator's
build-and-delete habit; the tag is in `report.json` and the wave log;
rig calibration stays in `logs/hardware_report`), `--knob NAME=VALUE`
and a config `"knobs"` block (applied in `__main__` BEFORE the engine is
imported, since the engine reads its knobs at import; `knobs.py` is the
registry and `--list-knobs` prints defaults, the value in force on the
vision path following brain.py's pinning rules, and the meaning),
`report.json` now carries the effective config, knobs and pinned list, and
`tools/compare_sessions.py` pools sessions by tag and gives per-arm mean /
median max wave, economy deaths per wave, points per wave, NET, and per
comparison the mean-wave and NET differences with bootstrap 95% intervals,
Welch p, and the knobs that differed. `docs/CONSOLE_HANDOFF.md` is the
protocol (tag, ten games an arm, alternate arms, one change, judge with the
tool, NET men per wave as the number that must move) and the ordered
candidate list with priors, all aimed at the break-even margin now that the
hardware budget is spent: `--lag-ticks` 1.0 / 1.3 (entity lead tuned on a
fresher picture); margins 24/14 (uncertainty grows with latency; enforcer
bullets and near-wall deaths are the growing killers); `--eye-sync 40`;
`FSM_BRAIN_RESCUE_MULT` 1.3 for the income half; fire-alt radius 250;
`--conf` 0.25 / 0.35. Not recommended: player lead, imgsz 640, anything on
the capture side, the 5g closed list. `compare_sessions --trace` prints the
phase-corrected loop latency alongside the bracket figures.

**Console round 14 (the operator, Sept 11, five games, current shipping config):**
W9, W9, W22, W9, W11 — the same band as rounds 12-13 (W12/9/12/9/9), while
the emulator went from a W13.5 mean to ~W30 with the same code. Per wave,
with the same HUD bookkeeping on both rigs (HUD deaths undercount true deaths
by ~12%; the emulator column is 135 weekend baseline games):

| wave | emulator deaths/wave | console deaths/wave | emulator score/wave | console score/wave |
|---|---|---|---|---|
| 1 | 0.00 | 0.00 | 4.5k | 4.5k |
| 2 | 0.04 | 0.20 | 7.4k | 5.3k |
| 3 | 0.07 | 0.40 | 17.9k | 17.7k |
| 4 | 0.25 | 0.60 | 17.6k | 19.2k |
| 5 | 0.37 | 0.60 | 45.5k | 46.1k |
| 6 | 0.59 | 0.60 | 22.1k | 23.3k |
| 7 | 0.99 | 0.80 | 26.1k | 29.1k |
| 8 | 0.76 | 1.60 | 22.2k | 21.7k |
| **W1-9** | **0.50** | **0.73** | 21k | 21k |

Same income, ~1.5x the HUD deaths (true deaths from lives bought: three of
the five console games spent 10 lives by W9, ~1.1/wave, against ~0.6 on the
emulator). The excess starts in waves 2-5, which the emulator barely dies in.

What the summary report rules out (console vs the Sept 7 emulator
hardware-sim): arena geometry (border at rows 95-630 / cols 267-1022 in both
captures; the odd player-bounds figure is phantom detections on non-game
screens), cadence (16.2 Hz eye-synced vs 15.0, planner rescaled x0.91),
freshness (stale frames 4.7% vs 2.3%), player visibility (77% vs 81%), HUD
coverage (91% vs 94%), the detector on the console frames (clean boxes at the same
confidences), and the emulator's game speed (player 147 px/s vs the 142
calibrated, so Xenia is not running slow). Left unexplained: the console's
command-to-response estimate reads a 1.0-tick median with a 3.0-tick p90,
against a rock-stable 2.0 on the emulator, and the estimator is too coarse
to say what that means. **Nothing the console has ever sent back can say
what kills it.** Fourteen rounds of summaries cannot answer where the player
was, what was next to it, whether the detector saw the killer, or how long a
command takes to show on screen.

**Shipped in this commit: the console instrument** (`trace.py`,
`trace_report.py`, on by default in hardware mode, README "Decision trace and
death windows"). Every decision tick is recorded (player, entities, coasted
projectile tracks, command, blind/held, HUD state), and the 4.5 s of frames
before each HUD death report plus 1 s after are saved as JPEGs — the
collision is ~2.3 s before the report (the death-animation freeze, the blank,
the re-form, then the icons update). `python -m robotron_ai.trace_report
<folder>` turns a returned folder into the numbers below. The same tool run
on 112 weekend baseline emulator games (838k ticks, 2,118 located deaths)
gives the reference the console must be compared against:

| trace_report metric | emulator reference |
|---|---|
| blind ticks | 19% |
| player speed along a held axis command | 147 px/s x, 141 y (calibrated 142/138) |
| 180-degree reversal shows on screen after | +2 ticks in 92% of reversals |
| deaths within 50 px of a wall | 52% |
| killer UNSEEN (nothing lethal within 45 px at the collision tick) | 18% |
| killers | spark 31%, tank shell 14.5%, grunt 11%, cruise missile 10.5%, hulk 6%, spheroid 3%, electrode 1.5% |
| median threats within 60 px at the collision | 1 |
| HUD death report after the collision | 2.29 s median (p90 2.4) |
| HUD deaths / lives the score bought | 0.88 |

Round 15 is therefore: same shipping config, the operator plays five or more games,
sends the folder back, and the first three lines of the report decide the
direction — an UNSEEN share well above 18% is the detector on the console capture
chain (retrain on console frames); a reversal latency above +2 or a wide
spread is actuation/age in the serial pad or the card (measure, then lead
constants or hardware); a speed ratio off 1.0 is the controller or scale.
Only then is a console-specific policy change worth a screen.

**The operator's round-14 questions, against the ledger.**
- *Endgame ordering (spawners before the last civilians; keep one grunt alive
  until the family is collected):* not tested as such; it is a new, testable
  idea. Neighbours: rescue-seek and the endgame hunt ship; spawners-first
  lost six times; harder civilian pursuit lost three times; the late-band
  rescue economy is at the exact-state cap (section 5c). Bounded upside, and
  the console's losses are in waves 2-8, so it queues behind the diagnosis.
- *Shooting toward the civilian it is walking to:* real. When nothing is in
  fire range the FSM emits "no fire", and the brain maps that to the move
  direction, so the bot fires along its heading. The nearest measured
  alternative, fire at the nearest killable instead (ALWAYS_FIRE, section 5),
  cut deaths/wave by 0.026 and score by 1.4%, NET +0.011: parked as too
  small to ship on the emulator. Cheap to re-screen once the console's own
  numbers exist.
- *Boxes and collision geometry:* the planner uses box centres only, with
  per-class weights (hulk 2.2, spark/tank shell 1.8, missile 1.6, enforcer
  1.3, grunt 1.0, electrode 0.8) and a 21 px danger radius / 12 px margin on
  vision; no per-object extents. Box height/width errors are cosmetic to it
  as long as the centre is unbiased (≤1.2 px on the emulator). The wide
  wave-10/20 electrodes are a genuine gap in a centre-only model; electrodes
  are 1.5% of emulator deaths. The console trace will show its own share.
- *Hulks:* a laser hit shoves a hulk (asm 471); never-fire-at-hulks lost
  on MAME (−0.69 waves); the binding-threat fire plan shoots a hulk only
  inside 90 px. Hulks are 6% of emulator deaths.
- *Lower-delay capture / another language:* the Magewell Pro Capture is
  already a low-latency PCIe card. The probe picked DirectShow MJPG for
  unique-frame rate, not latency; MJPG adds an encode/decode step and
  DirectShow buffering is invisible to the freshness metric, so a raw format
  (YUY2/NV12) may be lower-latency. The trace's reversal-latency line
  measures the whole loop directly, so round 15 says whether age is the
  console's problem before anything is bought. A language change would not
  help: the loop's own work is ~10 ms; the age lives in the console's output,
  the card, and the detector.

## 1. Goal and constraint

Play Robotron 2084 (Xbox 360 XBLA) as deep as possible **from video only** on a
real console operated remotely by the operator: an HDMI capture card feeds a YOLO
detector, a planner decides, a serial adapter drives the pad. Target: wave 100.
The console rig is available only in rounds (the operator sends telemetry back). All
development happens on two test beds:

- **Xenia** (Xbox emulator on the dev PC): the real game code, played through the
  same vision pipeline via window capture and a virtual pad ("hardware-sim").
  ~1 game / 10 min. The only place the late game can be studied.
- **MAME** (arcade Robotron, WSL): 16 instances, ~250x realtime, memory-perfect
  input degraded by a calibrated defect model ("cal_d10": actuation 4 frames,
  1-frame vision age, 10% dropouts, 2 px noise) that reproduces Xenia's vision
  numbers in waves 5-25. 144 games in 16 min. Its natural late band (W25+) does NOT
  resemble Xenia's and must not be used for late-game questions. Since 2026-12-03 the
  MAME lab can start a one-wave episode at any wave (`--start-wave`); those episodes are
  compared with the console's per-wave deaths (section 00a), not with Xenia.

## 2. Architecture (production package `robotron_ai/`)

capture (`perception.py`: `XeniaWindowSource` / `HdmiSource`) -> YOLO detector
(14 classes incl. Player) -> optional `ThreadedVisionPerception` (background
eye) -> `harness.py` decision loop (TickClock 15 Hz, or eye-synchronised) ->
`engine/robotron_fsm.py` (rule FSM with evolved constants: flee radii, fire
tiers, rescue) + `engine/clearance_planner.py` (multi-step clearance search
that overrides the FSM heading when it is in danger, minimal deviation) ->
`control.py` (vgamepad on the sim, serial on the console). Bookkeeping from
video: `hud_ocr.py` (score/wave OCR, lives = icon count; deaths = lives drop).
Telemetry: `telemetry.py` -> `logs/hardware_report/`.

**Not in this repo.** Experiments run from two other code trees on the
development machine: the unversioned Windows dev tree `C:\Users\strid\code\robotron\`
(`brain_yolo.py` vision bot, `brain_champion.py` memory-input bot, dev copies of
`robotron_fsm.py` / `clearance_planner.py`, `ab_yolo.py` interleaved Xenia A/Bs,
`mame_lab.py` + `mame_run.sh` + `native_stats.py` for the MAME proxy) and the
MAME-side repo `~/Code/robotron-rl` in WSL (June-July MAME experiments; its
`EXPERIMENT_STATE.md` lab notebook is archived here as
[docs/archive/MAME_EXPERIMENT_LOG.md](docs/archive/MAME_EXPERIMENT_LOG.md)). File names below refer to
those trees. The production and dev FSM copies are re-synced after each
experiment (dev gains opt-in knobs first). The dev clearance planner carries
no-op-by-default experiment knobs (ACT_LAG, STICKY, WALL_W, MAXCLR, PROJ_W,
EXIT_W, SPARK_SLIDE, AGE_ADVANCE, STAY) that the production planner does not.

## 3. How we measure

**NET lives per wave = score/25,000 − deaths/wave**, over waves 5-25, unit of
analysis = game, interleaved arms, bootstrap CI by game. Positive NET means the
bot banks lives faster than it loses them. Resolution: Xenia 20 games/arm
≈ ±0.08; MAME 144 games ≈ ±0.04, 576 games ≈ ±0.02. **Rule learned the hard
way (2026-09-05): a 144-game screen that shows +0.03 is not a result; confirm
at 576 before believing it** (the kite sweep's +0.036 regressed to −0.011).
Same lesson on MAME in June: an analytic value override read +1.05 waves at
N=40 and +0.13 at N=100. Seed-pairing gives almost no variance reduction for
planner agents (same-seed per-game correlation r≈0.18, MAME 2026-07-01), so
only large-N means count. On Xenia, score/wave resolves effects ~100x faster
than deaths/wave (July 28: p=0.001 at 24/arm); never compare across sweeps
(the same config measured NET −0.06 and −0.185 in consecutive sweeps).

Reference points: memory-input champion on Xenia rides W100-158 at NET ≈ +0.07.
Vision bot before September: NET ≈ −0.09, mean max wave 13.5, best W26.

## 4. Current shipping configuration (origin/main 4db3b8b runtime, 2026-09-07)

- **Eye-synchronised decisions** (`--eye-sync 55`, default on): the loop waits
  for the newest frame's detections and acts at once instead of ticking on a
  fixed clock. Measured vision age 0.82 -> 0.51 ticks (55 -> 34 ms) on Xenia.
- **Hold-action 4** (default on): on a blind tick repeat the last stick command
  for up to 4 ticks instead of going neutral.
- **Entity lead 0.7 ticks** (`--lag-ticks` vision default; section 5b).
- **Start ladder** presses A at least 3 times before trusting the in-game sense
  (the attract screen fools the sense: a walking hulk reads as the player);
  the attract demo is detected by its spotlight vignette and escaped; a game
  over with zero deaths is not counted; game over is emitted once per game.
- Everything else as in round 12 (auto-lead = act + 0.5 ticks, capture flags,
  HUD bookkeeping thresholds).

Evidence: 2x2 factorial on Xenia, 20 games/arm, W5-25:

| arm | deaths/wave | score/wave | NET | games reaching W26 cap |
|---|---|---|---|---|
| base | 1.198 | 27.8k | −0.086 | 6/20 |
| hold-action | 1.179 | 28.2k | −0.051 | 9/20 |
| eye-sync | 1.096 | 27.5k | +0.006 | 10/20 |
| **eye-sync + hold** | **1.085** | **29.3k** | **+0.086** | **14/20** |

Eye-sync main effect p=0.005 (0.001 combined). Replicated direction in a second
A/B (16/arm, d/w 1.10 vs 1.16). Production smoke on the hardware-sim: W19,
bookkeeping flawless, 15 Hz, stale frames 3.5%.

**Uncapped depth.** Eye-sync + hold, lead 0.2 (50 Xenia games): median W28,
mean 29.5, records W42, W50 (1.38M), later W55 (1.49M, on a kite arm). With
lead 0.7 (41 games): mean 29.8, median 31, 51% ≥W30, 15% ≥W40; fresh
confirmation (20 games, all harness fixes): mean 31.4, median 30, 50% ≥W30,
20% ≥W40. Records W58, W60. Before September the all-time vision best was W26.

**Where the lives go now**: W5-25 NET ≈ +0.05; **W25-40 deaths/wave 1.32-1.43**;
the bank runs out in the mid-30s. Deaths cluster 8-20 s into a wave
(median 16 s), 0% at wave start. Late deaths have the same structure as early
ones (56% within 50 px of a wall, 35% boxed-in with <=2 free headings, same
killer mix: enforcer bullets, cruise missiles, tank shells, grunts) — same
mistakes at a higher rate, no distinct late failure mode.

## 5. Experiment ledger — September 2026 (what was tried, verdict, where)

Earlier campaigns (March-August) are in section 5i. The narrative version with
every number is [WHAT_WE_TRIED.md](WHAT_WE_TRIED.md).

Latency / loop

| lever | verdict | evidence |
|---|---|---|
| 30 Hz decision loop | dead | Xenia maxW 8.5 vs 20.4 p<.001; MAME NET −0.40 |
| eye-sync | **ship** | above |
| hold-action | ship with eye-sync | flat alone, best arm combined |
| TensorRT engine (detector 21.5 -> 9.2 ms) | no measurable effect (below the resolution of 16/arm + 12/arm); optional | d/w unchanged in both A/Bs, incl. late band 1.28 vs 1.39 ns |
| vision-age cost curve | NET by age: 0f +0.22, 1f +0.20, 2f +0.11, 3f +0.03, 4f −0.06 (non-linear; ~0.02/frame near zero, ~0.09/frame at 1-2 frames) | MAME LAB_AGE_FRAMES 0..4 |
| lead rule act+0.5 (was act−0.5) | ship (round 12) | MAME 40/arm; 1.0-1.5 flat optimum; 0.5 and 2.5 worse |

Planner knobs on the MAME proxy (all flat or negative, ≥144 games/arm)

| knob | NET vs base |
|---|---|
| actuation-aware dodge (3 variants), projectile weight, sticky heading, H4/H8, least-bad, EMA 0.3/0.8, extrapolation lag 0/0.6 | flat |
| wall repulsion (VSEARCH_WALL_W 0.3/0.6), max-clearance (MAXCLR) | −0.13 / −0.10 / −0.065*. **Caveat:** screened on the proxy build that was missing FSM_RESCUE_SEEK (found 2026-09-04 00:55) and never re-screened after the fix. MAXCLR's verdict also rests on MAME June 30 (global max-clearance override −2.71 waves vs min-deviation +2.57); WALL_W's on edge-deflect (MAME −0.40, proxy −0.015) and the launch-lane/slide results. |
| CLEAR_MARGIN 14 | −0.099* |
| FSM_THREAT_FIELD | −0.043* |
| FSM_EDGE_DEFLECT | −0.015 ns |
| FSM_SPAWNER_FIRE, radius 250, BRAIN_RESCUE_MULT 1.5 | flat / negative (72/arm) |
| evolved-constant ES, 24->48 games/candidate, 14 generations | random walk; stopped. A 288-games/candidate run was started twice and died (arm timeout, then killed for the rig) before producing a result. |
| **KITE mode 1** (circle at idle) | −0.035* (economy loss, no death change) |
| **KITE mode 2** (circle by default, clearance search dodges) | 144: d/w −0.04 but −0.026 NET; tuned (grab 300, ahead 0.9) +0.036 at 144 -> **−0.011 CI[−0.031,+0.010] at 576**; Xenia 12/arm +0.016 ns. **Null.** |
| KITE mode 3 (orbit the enemy centroid) | −0.074* |
| ALWAYS_FIRE (shoot nearest killable when fire idle) | d/w −0.026 (real, small), score −1.4%, NET +0.011 CI[−0.006,+0.029]. Parked. |
| real STAY (FSM STAY as neutral stick, planner-checked) | +0.004 ns (288/arm) |
| model-based threat advance (VSEARCH_AGE_ADVANCE) | −0.026 CI[−0.057,+0.003] |
| spawner-priority fire incl. spheroids/quarks at 300 px | −0.021 ns; score −2.6% (288/arm) |
| exit-preservation cost (VSEARCH_EXIT_W 6 / 2) | early band −0.031 / +0.003; exact-state late band 1.147 vs 1.143 (null), early 0.87 vs 0.77 (worse), W60 caps 4/8 vs 7/8. Closed. |
| class-specific projectile lead (1.0 / 1.3 vs 0.7) | null on Xenia (8/arm) and proxy |
| launch-lane prediction (virtual spark from each enforcer in range) | proxy flat; exact-state late band WORSE with slide (1.15 vs 1.02, p .08) |
| spark wall-slide at full speed (planner physics) | exact-state late band worse (1.11 vs 1.02); proxy null at 576/arm. The existing per-axis clamp already slides sparks at along-wall speed and is the better model. |

Bookkeeping / capture (all shipped, rounds 6-12): color-agnostic HUD OCR,
multi-variant wave templates (the operator's '8'), deaths = lives-drop only, no border
watchdog, glyph-count anchoring, capture probe (dshow MJPG 1080p), stale-frame
metric. Bookkeeping on the operator's rig is complete ("all waves correct, no false
deaths").

Dead ends not to reopen: start games at W24 by memory poke (0x82388E20 is a
display mirror; slot-1 "wave" word is a frame counter); wave-start opening
moves (0% spawn-in deaths); MAME late band as a proxy; the custom 6809
emulator `robotron_native` (freezes at wave 5 / wave 1, 5+ patches failed).

## 5b. 2026-09-06: the age finding and the entity-lead fix (SHIPPED as default)

Exact-state diagnostic (memory entities fed through the unchanged vision loop):
fresh exact state rides W100+ (censored at 16.6M points); exact state aged one
decision tick plays like vision (deaths/wave 1.15 vs 1.14); aging only the
player costs nothing, aging only the entities costs everything. The ~34 ms of
age is upstream of our capture (emulator presentation; the console will be the
same): WGC capture and TensorRT did not reduce the measured lag. So age is
compensated, not removed: the planner extrapolated entities by only 0.2 tick
against a measured 0.55-tick lag, i.e. it acted on positions ~1/3 tick behind
the truth. A/B on real vision (8 games/arm, W5-25):

| entity lead (ticks) | deaths/wave | score/wave | NET | mean max wave |
|---|---|---|---|---|
| 0.2 (old default) | 1.106 | 27.9k | +0.01 | 25.4 |
| **0.7 (new default)** | **1.024** | **29.5k** | **+0.155** | **38.1 (p=0.001)** |
| 1.2 | 1.077 | 28.8k | +0.08 | 31.1 |

Every 0.7 game reached W28+; record W58. Bracketing run (8/arm): lead 0.5 ->
NET +0.12, mean max wave 32.4; 0.7 -> +0.20, 34.5 (pooled 16 games: +0.175,
36.3); 0.9 -> +0.11, 26.6. The optimum is a plateau from 0.5 to 0.9, so the
setting is robust to the console's slightly different lag. Production
`--lag-ticks` vision default 0.3 -> 0.7; dev `ROBOTRON_YOLO_LAG_TICKS` 0.2 ->
0.7. Late band (W25-40) is still ~1.4 deaths/wave: the remaining frontier.
Closed the same day: real-STAY fix (+0.004), model-based threat advance
(−0.026), capture path changes (no lag reduction).

## 5c. The economy investigation (2026-09-08) - income is capped

Question: is the late band (W20-40, which repeats forever after W40) a bleed we
could fix by earning more, or a death problem?

**The late band is a rescue economy.** On XBLA every late wave has civilians
(0% zero-rescue waves), ~90% of score is rescue bonus (1000 to 5000 escalating,
then 5000 each), and kills are a few thousand per wave. Two wave types:

| late-band wave type | share | civilians on field (peak) | rescued | left unrescued |
|---|---|---|---|---|
| ordinary | ~80% | ~9 | ~8 | ~1 (tapped) |
| rich brain wave | ~20% | 25-26 | 8-15 | 10-18 |

Measured with a `peak_civ` instrument on the exact-state bot (max civilians
simultaneously on field per wave, logged to the dev tree's `logs/yolo_waves.jsonl`).

**The 17 unrescued civilians on a rich wave are NOT headroom.** The exact-state
bot, with perfect information, also rescues 8 of 25. They are converted to progs
by brains before any bot could reach them. Attempts to capture them:

| variant | mechanism | exact-state late band |
|---|---|---|
| FSM_RESCUE_BRAIN | brain gets fire priority over grunts while civilians present | d/w 1.07 to 1.17, rescues 8.1 to 7.8, score -5%: WORSE |
| (earlier) FSM_SPAWNER_FIRE / BRAIN_RESCUE_MULT | radius / priority tweaks | flat (proxy); BRAIN_RESCUE_MULT is a no-op under RESCUE_SEEK (byte-identical games, MAME July) |
| (earlier, memory bot) civilian boosts brainmult2 / mult2+civ150 / brainmult3 | pursue civilians harder | NET −0.009 / +0.003 / −0.022 vs +0.067 plain: all lost |

The rescue economy is at its cap and easily disturbed. The exact-state bot rides
W100 on the current economy (late-band NET about +0.02, censored 16.6M). Adding
economy is not the lever.

## 5d. The perception diagnostic (2026-09-08) - detection is not the gap

Vision detections vs memory truth, 74k late-band (W25-39) snapshot ticks from
the death rings (dev tree `logs/deaths_yolo/*.json`, fields `mem` and `vis`):

| on-field threats | recall |
|---|---|
| 5-9 | 89% |
| 10-14 | 92% |
| 15-19 | 91% |
| 20-24 | 91% |
| 25-29 | 91% |
| 30+ | 90% |

Recall is flat with density. Per class: Hulk 96, Grunt 95, Electrode 96, Tank 97,
Prog 97, Quark 92, Enforcer 91, Brain 90, Sphereoid ~97 (an earlier "8%" was a
spelling artifact - vision emits `Sphereoid`), TankShell 93, EnforcerBullet 87,
CruiseMissile 78. The projectile figures are lower only because they move more
than the 22 px match radius during the vision-age interval - that is the known
latency, not a miss. False positives 4-6%, falling with density. Player
position error median 0.6 px, p90 4.7 px. **The vision bot sees what the exact
state sees.**

## 5e. Bleed or luck? The Monte Carlo (2026-09-08)

From the shipped bot's own 61-game per-wave record (arm `both`, lead 0.7):

| | value |
|---|---|
| repeat band W20-39 deaths/wave | 1.23 |
| W40+ deaths/wave | 1.40 |
| income (score/25k) | ~1.10 lives/wave |
| net in the repeat band | about -0.13 lives/wave |
| bank of lives at W20 (median) | 4 |

Empirical reach from W20: W40 19%, W50 3%, W60 0% (best W57, W60). Resampling
waves from the record (an optimistic i.i.d. model; real deaths cluster):

| condition | P(reach W100 from W20) | median bust |
|---|---|---|
| current bot | ~2% | W43 |
| deaths/wave -0.10 | 13% | W53 |
| deaths/wave -0.15 | 24% | W62 |
| deaths/wave -0.20 | 37% | W77 |

**W60 is where a strong early bank runs out at -0.13/wave, not luck.** W100 by
luck is effectively zero. The nudge that would make W100 likely (-0.15 to
-0.20 deaths/wave in the repeat band) is exactly the vision-vs-exact age gap
(1.26 vs 1.07).

## 5f. The exact-state harness - how to test a planner idea cheaply

`ROBOTRON_ORACLE=1` runs the unchanged vision loop but replaces the detections
with the emulator's exact memory entities (velocities from the same tracker).
`=2` exact player only; `=3` exact entities only. `ROBOTRON_ORACLE_DELAY_MS`
ages the exact state (with `_DELAY_TARGET=both|entities|player`). Cap games
with `ROBOTRON_MAX_WAVE=40` so every game samples the repeat band; `ab_yolo.py
run --arm name=ENV,ENV --band 25 40` interleaves arms and reports per-band
deaths/wave, score/wave, rescues/wave with bootstrap CIs. 8 games/arm is about
2 h and resolves roughly +/-0.1 deaths/wave in the late band; 16/arm for +/-0.07.

Use it to measure a planner change with perception noise removed. If an idea
does not beat base on exact state, it will not on vision. The bar: late-band
deaths/wave clearly below base (1.02-1.07 in recent runs) with score not down.

## 5g. Knob inventory - what exists, and its status

The dev tree exposes about 110 environment knobs (`grep environ.get` over the
dev bots). Status as of 2026-09-10, so a reviewer does not re-propose closed items.

**Shipped ON in production (verified against `brain.py`, `cli.py` and `engine/`
defaults on 2026-09-10):** eye-sync 55 ms, hold-action 4, entity lead 0.7
(`--lag-ticks`), player lead 1.5 (auto-lead act+0.5 on real HDMI rigs),
velocity EMA 0.5, VSEARCH_ASMDYN=1, VSEARCH_H=6, CLEAR_DANGER/MARGIN 18/10
(memory) and **21/12 on the vision path** (`VISION_MARGINS`), VSEARCH_FIREPLAN
(vision path only), FSM_RESCUE_SEEK=1, FSM_ADJACENT_QUARK=75,
FSM_HULK_DEFLECT=1 (R 60), HUNT via the evolved `fsm_evolved_planner_v2_hunt.json`,
the ProjectileCoaster (TTL 3), yolo6 weights at `--conf 0.30`.

**Correction (2026-09-10).** An earlier version of this list also named
VSEARCH_ACT_LAG, VSEARCH_LEAST_BAD and FSM_BUFFER_SCALE 1.15 as shipped. They
are not: the production planner has no ACT_LAG knob (dev-only, rejected on the
proxy), VSEARCH_LEAST_BAD defaults to 0 (null on Xenia in July and on the proxy
in September), and FSM_BUFFER_SCALE defaults to 1.0 (1.15 was a dev-loop env
setting; its July weak positive did not reproduce in August). LOWCONF
continuation is not in production at all.

**Tested and closed (numbers in sections 5 and 5i):** 30 Hz loop; frameskip 2;
VSEARCH_H raised (never on vision); WALL_W and MAXCLR (see caveat in section 5);
CLEAR_DANGER 14; CLEAR_MARGIN 14; margins 1.3x; FSM_BUFFER_SCALE 1.15 / 1.30;
FSM_OVERRIDE_CLOSE_MOVE_PROJECTILE 70 / 45 (PROJ80 / PROJ52); fire bundle and
CLOSE_FIRE_COUNT_LIMIT; THREAT_FIELD (broad and pincer-gated); EDGE_DEFLECT;
FSM_HULK_NOFIRE; FSM_HULK_PUSH; FSM_NO_SHOOT_SHELLS; FSM_OVERRIDE_HUNT_STANDOFF
60; SPAWNER_FIRE / SPAWNER_ALL / SPAWNER_FIRE_R / MAME SPAWNER_HUNT;
BRAIN_RESCUE_MULT; RESCUE_BRAIN; MAME ORBIT_* genes; KITE modes 1-3 and all
KITE_* geometry; ALWAYS_FIRE (parked); VSEARCH_STAY / LAB_STAY;
VSEARCH_AGE_ADVANCE; VSEARCH_EXIT_W/MIN/STEPS; VSEARCH_SPARK_SLIDE;
ROBOTRON_LAUNCH_LANE/R/SPD; ROBOTRON_YOLO_LAG_PROJ / LAB_LAG_PROJ;
VSEARCH_W_SPARK, W_ENF, PROJ_W, STICKY, ACT_LAG (actuation-aware dodge family);
VSEARCH_LEAST_BAD; ROBOTRON_TRACK_ALL (phantom timidity);
ROBOTRON_TRACK_NOCOAST (lean tracker, null); ROBOTRON_PHANTOM_SOURCES (static
blob, timid); ROBOTRON_LOWCONF (+ WIDE); ROBOTRON_COAST_FIT (harmful);
ROBOTRON_COAST_MS_TURN (harmful); ROBOTRON_AUTOCAL_APPLY (score −1.5k/wave);
per-class conf table (score −2.5k/wave); gates 0.05 (FP flood); ROBOTRON_FOVEA
(catastrophic without crop-trained weights); ROBOTRON_ARENA_CROP (null despite
+6 pt recall, twice); TensorRT / WGC capture (age is upstream); evolved-constant
ES on the proxy (24-48 games/candidate, random walk) and on Xenia vision
(evolve_fsm.py, 8 games/eval, 12 generations, parity).

**2026-11 knob screens (MAME lab, package brain, ACT 8, 300 paired games per arm; all default OFF, all
closed, numbers in WHAT_WE_TRIED.md "The wall round" and "The Nov 26 round").** Nov 13: VSEARCH_WALL_H 10/14
(NET -0.027/-0.036), FSM_WALL_LEAVE 15/30 (-0.012/-0.004), VSEARCH_WALL_PROJ_W 0.25/0.5 (-0.029/-0.028),
VSEARCH_WALL_LEAST_BAD (-0.025). Nov 26: FSM_FIRE_FALLBACK_AIM 1/2 (-0.010/-0.008), FSM_SPARK_PERP (-0.022),
FSM_ENF_HUNT 90/140 (-0.032/-0.039), FSM_SPHEROID_FIRE_R 300/450 (-0.028/-0.023), FSM_SAVE_GRUNT 1/2
(-0.016/-0.028; with FSM_SAVE_MAX_S=6 -0.015; with FSM_SAVE_EXTRA=99 -0.024/-0.037). FSM_SAVE_GRUNT's cap
(FSM_SAVE_MAX_S, default 12) now counts game ticks, not wall time. The rebuilt spare-a-grunt (FSM_SPARE_GRUNT, Dec 3) also lost
(NET -0.014 to -0.040); the Dec 3-4 knobs (grunt-opening, missile, spare-a-grunt v2) are listed in section 00a. Still ON in vision: FSM_FIRE_SKIP_RECEDING=1
and FSM_FIRE_FALLBACK_REACH=250 (2026-11, see CONSOLE_HANDOFF.md section 4).

**Previously listed as "unverified" — all resolved from the campaign notes on
2026-09-10:**

| knob | status | evidence |
|---|---|---|
| FSM_HULK_DEFLECT | **shipped, default ON** | MAME June 29: +1.26 waves paired N=100 (13.04 -> 14.30, 60% win rate) |
| FSM_HULK_NOFIRE | closed, negative | MAME June 29: −0.69 paired over 61 games, declining with N |
| FSM_HULK_PUSH | closed, negative | MAME: recorded as failed ("reactive HULK_PUSH/NOFIRE both failed", MAME log July 1); numbers not carried forward |
| FSM_NO_SHOOT_SHELLS | closed, negative | MAME July 1: −3.04 [−5.2, −0.9] n=94; Xenia vision Aug 5: flat (p>0.48) |
| HUNT_STANDOFF | shipped at the evolved value (~90) | override 60 on Xenia vision Aug 5: flat (p>0.48) |
| ROBOTRON_COAST_FIT | closed, harmful | Xenia vision July 9: mean 10.6 vs 14.4 (n=5); a 4-sighting line fit lags every wall bounce |
| ROBOTRON_COAST_MS_TURN | closed, harmful | Xenia vision July 9 (MSTEER): mean 10.6 vs 14.4 (n=5); curved ghosts over-warn |
| ROBOTRON_TRACK_NOCOAST | closed, null | Xenia vision July 29, 25/arm: d/w 1.198 / 1.202 vs 1.215, score 27.1k / 28.0k vs 28.6k, maxW 16.3 vs 17.0 |
| ROBOTRON_AUTOCAL_APPLY | closed, negative | Xenia vision July 30: score −1,546/wave (p=0.08) |

The "hulk-pin = 30% of deaths" figure came from the MAME taxonomy of early July,
before rescue-seek and the hunt fix. Hulks were 20% of the memory bot's real
deaths on Xenia (July 4) and are **4.9%** of the vision bot's (600 deaths,
September; 6% in the late band).

## 5h. Genuinely untried directions (honest list, with priors)

Nothing below has been measured. Priors are my judgement from the record. The
previous version of this list had five items that turned out to have been
tested (TRACK_NOCOAST, COAST_FIT, hulk handling, NO_SHOOT_SHELLS, a learned
policy); they moved to 5g / 5i.

1. **Hardware age** - on the console the capture card and display path set the
   age (one rig: 40% duplicate frames). A lower-latency capture path is the
   only lever that attacks the residual directly. Not testable from here.
2. **Re-screen WALL_W / MAXCLR on the corrected proxy** - the only direct
   September screens ran without FSM_RESCUE_SEEK. ~1 h of farm time. Prior: low
   (every related test lost), but cheap and it closes a hole in the record.
3. **Exact forward model + beam search over move sequences** ("Stage 3", MAME
   plan of 2026-07-01). The sim-state plumbing exists on the MAME side
   (`MAME_EMIT_SIM=1`, `parse_sim_state()`); the model and search were never
   built. The one planner idea aimed at beating the oracle's capped late band.
   Prior: low-moderate; weeks.
4. **Coupled move+fire ("clear a route, then take it")** - FIREPLAN is a narrow
   version and won on vision; the general joint plan is untested. Prior:
   low-moderate.
5. **30 Hz decisions WITH eye-sync and the 9 ms TensorRT engine** - 30 Hz was
   "dead" before eye-sync existed; untested in the current stack. Prior: low
   (age, not cadence, is the cost; MAME frameskip 2 also lost −2.88), but cheap.
6. **Per-detection age** - extrapolate each entity by the measured age of its
   own frame instead of a global 0.7. Same plateau argument; prior low.
7. **FSM_HULK_PUSH on vision** - lost on MAME; hulks are ~5% of vision deaths.
   Prior: low.
8. **Re-evolve the FSM constants on VISION input at 576+ games/candidate** -
   the Xenia run used 8 games/eval (parity after 12 generations), the proxy runs
   24-48 (random walk). Cost: days of Xenia time per generation. Prior:
   moderate in principle, prohibitive in cost.
9. **A different kind of learned policy** - ~20 conventional variants (RL,
   reward shaping, grid/LSTM/attention networks, BC, DAgger, anchored RL,
   residual RL, curriculum, ExIt) all stayed below the FSM on MAME (best
   learned mean 9.41 vs FSM 12.6; a clone of the W100 champion 6.1-6.5). A new
   attempt would need a structurally different target (e.g. learning planner
   cost terms, not raw actions). Prior: low.

Closed-by-measurement list for reference: section 6, the ledgers in 5 and 5i,
and 5g. Do not spend time on those without a new mechanism.

## 5i. Earlier campaigns (March-August 2026), for completeness

The full narrative with every number is in [WHAT_WE_TRIED.md](WHAT_WE_TRIED.md).
MAME-era numbers are mean wave from wave 1 on perfect input (different seeding
from the later proxy); Xenia vision numbers are mean max wave unless stated.

Architecture (MAME, June-July; log: [docs/archive/MAME_EXPERIMENT_LOG.md](docs/archive/MAME_EXPERIMENT_LOG.md))

| lever | verdict | evidence |
|---|---|---|
| hand-written memory bots (brain2 force field, brain3 goal planner with orbit + spawners-first, brain4) | superseded | Xenia, March: best W7 (brain2 avg 4.7 over 30 games) |
| learned policies (~20 variants) | closed | best anchored RL 9.41 (N=100) vs FSM 12.6; teacher-agnostic (12.7- and 14.3-wave teachers both give ~9.4); W100-champion clone 6.1-6.5 |
| FSM constant evolution (honest reseed fitness) | **ship** | 10.4 -> 11.18 -> 12.72; combteacher (co-evolve ADJACENT_QUARK, HULK_DEFLECT_R) +2.84 paired N=100; planner-in-loop gen 6 +10.25 -> W113, official mean 49.1, max 142 |
| evolution round 2 (both times) | rejected | combteacher2 −0.85; planner_v3b mean 155.6 vs 173.7 |
| save/restore look-ahead search | impossible | MAME save-state lossy for this driver: diverges by step 4 |
| learned value model + analytic 1-step override | parity | N=100 12.32 vs 12.19 (+1.05 at N=40 was seed luck) |
| **minimal-deviation clearance search** (H=6, DANGER 18, MARGIN 10) | **ship** | +2.57 paired N=100 (15.21 vs 12.64); global max-clearance variant −2.71; DANGER 14-24 all +2.6..+3.1 |
| horizon H=8 / 10 / 14 | rejected | June +1.27 / +1.67 vs +2.57 for H=6; July with ASMDYN −4.7 (H10) / −5.7 (H14) |
| ASM-true dynamics (VSEARCH_ASMDYN) | kept, parity | +0.16 [−1.94, +2.27] n=97; the concurrent label fix took the planner 15.2 -> 22.7 |
| FIREPLAN on perfect input | parity | MAME July −0.85 [−3.1, +1.4]; Sept perfect-input +0.089 |
| frameskip 2 | rejected | −2.88 [−5.7, −0.05] n=50 |

FSM structure (MAME, June-July)

| lever | verdict | evidence |
|---|---|---|
| quark kiting (ADJACENT_QUARK 75) | **ship** | +0.72 paired N=100; 50 / 60 / 90 all worse; quark deaths 32% -> 27% |
| hulk deflection (HULK_DEFLECT) | **ship** | +1.26 paired N=100 |
| HULK_NOFIRE / HULK_PUSH | rejected | −0.69 / failed |
| threat field, broad / pincer-gated | rejected | −1.20 (40% win) / −2.65 (26% win) |
| edge deflect | rejected | −0.40 paired N=100 |
| CLOSE_MOVE_QUARK 100 (flee quarks 2x) | wash | −0.38 [−1.77, +1.02] |
| rescue-seek (FSM_RESCUE_SEEK) | **ship** | score +35% (621k vs 459k), wave +1.27 [−0.8, +3.4], income 25.6k/wave |
| endgame hunt (HUNT_KILLABLE, standoff 90) | **ship** | official mean 173.7 vs 49.1; W100+ 76% vs 4% |
| NO_SHOOT_SHELLS | rejected | −3.04 [−5.2, −0.9] n=94 |
| spawner snipe (any range; 250 px below priority) and orbit genes, 3 lag regimes | rejected | snipe −3.0 to −4.5 waves (score 18.2k -> ~13k/wave); orbit −0.9 / −1.9 / −5.1 |

Memory-input bot on Xenia (July)

| lever | verdict | evidence |
|---|---|---|
| 6809 list-walk entity reader (replaces 250 ms accumulator) | **ship** | ceiling W18 -> W39 first game (1.02M) |
| entity extrapolation by LAG_TICKS | **ship** | MAME latency lab: comp K=1 recovers 90% of lag-free depth; Xenia optimum 0.25 after frame-sync |
| actuation-lag cost curve (MAME latency lab, July 4) | measured | action applied A = 0 / 1 / 2 / 4 ticks late: mean wave 42.3 / 18.0 / 7.9 / 3.2; entity extrapolation does not compensate it (comp K=1 + A=1: 14.6 vs 35.1). Motivated player forward prediction. |
| frame-sync + velocity EMA 0.5 + false-death fix | **ship** | real d/w 1.22 -> 1.05 |
| player forward prediction (lead 0.45) | **ship** | W40-58 wall -> W138, then W158 |
| civilian boosts, EMA 0.35, FSM_BUFFER_SCALE 1.3 | rejected | all lost to plain; buffer 1.3 a wash under lag compensation |

Vision bot on Xenia (July-August)

| lever | verdict | evidence |
|---|---|---|
| label-reader fix + offsets (auto_labeler) | **ship** | mAP50 0.38 -> 0.85 |
| Prog gate missing / `--conf` 0.4 floor bugs | fixed | Prog fix: median 15 -> 16, max 16 -> 18 |
| rare-class export fix (snap fast-class boxes) | **ship** | yolo5 mAP50 0.906; NEVER_SEEN deaths 16-22% -> 2% |
| yolov8s-p2 small-object head (yolo6) at conf 0.30 | **ship** | mean parity, d/w 0.898 best, W20+ tail thicker |
| hard-example fine-tune; retrain cycle 2 | null | flat / ties |
| arena-crop training (yolo9) | null | +6 pt MS recall, mean 13.04 vs 13.49 |
| gates 0.05; per-class conf table | rejected | FP flood; score −2,454 (p=0.055) |
| ProjectileCoaster; COAST_TTL 5 -> 3 | **ship** | mean 10.7 -> ~14.5; p90 error 29 -> 19.7 px, 12.9 -> 13.6 |
| EntityTracker (TRACK_ALL); lean tracker (NOCOAST); PHANTOM_SOURCES; LOWCONF v1 / v1.1 / v2; ByteTrack | rejected / null | TRACK_ALL score 22.9k vs 27.7k p<0.001, maxW 10.0 vs 14.6; LOWCONF2 12.08 (−2.4 SE) |
| MSTEER homing coast; COAST_FIT line fit | rejected | both 10.6 vs 14.4 (n=5) |
| fovea 2x crop pass | rejected | games end W1-3 (out-of-distribution scale) |
| threaded vision (July 7) / threaded eye retry (Aug 1) | regressed / **ship** | 10.75 vs ~14.5; retry flat on primaries (p=0.97), shipped on consistent trend + hardware architecture |
| latency constants lead 1.5 / lag 0.3 | **ship** | maxW 14.6 -> 18.0 (p=0.003) |
| YOLO_LAG_TICKS 0.4 (vs 1.0, sync era) | null | 10.75 vs 12.1 (n=4) |
| margins 21/12 (1.15x) vs 23/13 (1.3x) | **ship** 1.15x | 14.4 vs 12.75 |
| FSM_BUFFER_SCALE 1.15 / 1.30 | not shipped / rejected | 1.15 13.71 vs 13.31 in July, flat n=20 in August; 1.30 12.60 (z −1.26), maxW −3.4 (p=0.084) |
| CLOSE_MOVE_PROJECTILE 70 / 45 (PROJ80 / PROJ52) | rejected | 10.6 (d/w unchanged) / 12.2 (d/w better, score worse) vs 13.49 |
| LEASTBAD | null | 14.1 vs 14.4 (n=10) |
| autocal per-game lag; perclass conf; CLEAR_DANGER 14 | rejected / rejected / flat | score −1,546 (p=0.08); −2,454 (p=0.055); flat |
| H=8 on vision | rejected | score −1,280, worst W5-13 drain −0.33/wave |
| VSEARCH_W_SPARK 2.4; VSEARCH_W_ENF 1.9 | null | all p>0.7 / flat |
| **VSEARCH_FIREPLAN** (fire at the clearance-binding threat) | **ship** | d/w 1.20 vs 1.38 (p=0.027), maxW 21.9 vs 17.5 (p=0.007), first positive NET on vision; replicated 40/arm |
| FSM_SPAWNER_FIRE on vision; BRAIN_RESCUE_MULT 1.5 | rejected / flat | score −3,615 (p=0.019), no death gain |
| coordinate descent: fireproj 150, moveproj 80, fire bundle + firecount | null | all flat: constants locally optimal on vision |
| hunt60; noshells | null | p>0.48 (noshells logged the then-record W55 in one game) |
| evolve_fsm.py on Xenia vision (24 dims, mirrored pairs, 8 games/eval) | stopped | 12 generations (gens 1-11 had a MAX_WAVE evaluator bug), evolved mean replay NET −0.067 ≈ parity |

## 6. Where the ceiling is (settled 2026-09-08)

Two investigations on 2026-09-08 closed the last two open levers by measurement.

**Planner economy is capped.** The late band is a rescue economy (~90% of
score is rescue bonus; every late wave has civilians). The rich brain waves
hold 25 civilians and the bot rescues 8 — but so does the EXACT-STATE bot
with perfect information. The other 17 are converted by brains before any
bot could reach them; they are not headroom. The exact-state bot already
rides W100 at late-band NET ≈ +0.02 (censored 16.6M). Adding economy is not
the lever; the brain-suppression variant (FSM_RESCUE_BRAIN) made deaths,
rescues and score all worse.

**Perception is not the gap.** Against memory truth over 74k late-band
snapshots: overall recall 89-92% at every density from 5 to 30+ threats on
field, 90-97% per non-projectile class, false positives 4-6%, player error
median 0.6 px. The vision bot sees what the oracle sees.

**The residual is unextrapolatable age.** Vision late-band deaths/wave
(1.26) equals the exact-state-aged-one-tick-plus-lead-0.7 arm (1.33), not
the fresh exact state (1.07). Lead 0.7 recovers the part of the age that
velocity extrapolation can predict. It cannot recover events inside the
aged interval — a projectile launched, an enemy re-aiming. Only reducing
the age itself helps, and that is upstream in presentation and capture,
where WGC and TensorRT showed no reduction.

**Launch prediction (2026-09-08 overnight) closed too.** The last open
mechanism — dodge the launch instead of the spark, via a virtual spark from
each in-range enforcer — was flat on the proxy and worse on the exact-state
late band, alone and combined with a full-speed wall-slide for sparks. The
planner's existing wall model (spark slides at its along-wall speed) was
already right; giving it full speed over-predicts wall danger and pushes the
bot off the walls into the pack.

**Verdict:** the shipped configuration is at the achievable ceiling for
this architecture at this latency: mean W31, median 30, half of games past
W30, records W58/W60. Reliable W100 on the emulator needs either a planner
that beats the oracle's capped +0.02 late band, or lower age from the
hardware chain. On the console, age is a property of the capture card and
display path; the bracketed lead (0.5-0.9 plateau) is the compensation.

## 6a. Previous lever ranking (superseded)

Where the late-band (W25-40) deaths/wave stands, from the exact-state harness:

| input | W25-40 deaths/wave |
|---|---|
| exact state, fresh (oracle0), lead 0.2 / 0.7 | 1.20 / 1.14 |
| exact state aged ~1 tick, lead 0.7 | 1.33 |
| real vision, lead 0.7 | 1.32-1.46 |
| real vision, old lead 0.2 | 1.36-1.50 |

So after the lead fix, roughly 0.13 of the late-band gap is residual age and
0.05-0.10 is detection quality under density; the planner itself (fresh exact
state) is at 1.20 and still bleeds slightly (income ~1.15 lives/wave there).

1. **Ship round 13 to the operator** (eye-sync, hold-action, lead 0.7, start-ladder
   and demo-phantom fixes). Expect a larger relative gain on the console than
   on the emulator if its lag is similar; the 0.5-0.9 plateau covers drift.
2. **Residual age**: class-specific lead (projectiles vs chasers) and a
   velocity tracker tuned on the oracle harness (exact velocities are
   available there as ground truth). Test on Xenia W5-25 first (cheap), then
   W25-40 at 40 games/arm.
3. **Late-band planner economy**: even fresh exact state is ~break-even at
   W25-40. Candidates in order: exit-preservation cost at the search horizon,
   coupled move+fire (the "clear a route" idea), rescue-sequence value. Use
   the oracle harness (fresh) to test planner changes without perception
   noise, then confirm on vision.
4. **Detection under density**: only worth attacking after 2 and 3; the
   harness says it is the smallest of the three terms.

Closed (do not reopen without a new mechanism): 30 Hz loop; kite/orbit
circling; wall repulsion / max-clearance / larger margins; threat-field;
edge-deflect; spawner-priority fire (brains, and spheroids/quarks at 300 px);
brain-wave rescue multiplier; always-fire; real-STAY; model-based threat
advance; class-specific projectile lead; exit-preservation cost (null late on
exact state, loss early); evolved-constant search on the proxy (24-48
games/candidate) and on Xenia vision (8 games/eval); TensorRT and WGC capture
(age is upstream); wave-start scripts; W24 memory poke.

## 6b. Known quirk (found by fresh-context review, 2026-09-06) - RESOLVED, null

All bots (production `brain.py`, dev `brain_champion.py`, `mame_lab.py`) map
the FSM's STAY output to direction 1 = UP: the bot never stands still; every
"hold position" decision walks toward the top wall. Consistent across the
proxy and Xenia, so the proxy is still valid. The STAY-as-neutral variant
(VSEARCH_STAY / LAB_STAY) measured +0.004 CI[−0.026, +0.035] over 288/arm:
harmless in practice. Knobs remain opt-in.

## 7. Operating rules that cost us time to learn

- Never run emulator bots while the user is at the machine (the virtual pad
  hijacks the mouse). Idle detection is only valid with no bot running; a
  foreground-window guard kills bots if Xenia loses focus. A `git push` that
  raises the 1Password SSH prompt steals the foreground and trips the guard.
- Xenia and 16 MAME instances together hang MAME sockets (games end at W2/3
  with <100 steps); hung games contribute nothing to band stats.
- Never run two window-capture processes on Xenia at once (native crashes);
  pair diagnostics with memory-input bots only.
- `pkill -f` patterns that match the invoking shell self-kill it; anchor on
  argv0. WSL background jobs need `setsid nohup ... < /dev/null & disown`.
- `cal act=` in the dev bot climbs to 2.0 as it saturates; compare like sample
  counts. Root repo `C:\Users\strid\code` has a stray first commit to delete.
- Always dry-run an optimizer before spending compute on it (the first 1+λ ES
  was proven broken by a dry run), and never ship an auto-calibration loop
  unvalidated (box-center auto-apply walked twice on the operator's rig).
- When a config wins, `setdefault` it in the brain that owns it: two validated
  settings were once lost because they lived only in launcher env vars.

## 8. Where the detail is

**In this repo:**
- Every attempt since March 2026, with numbers, verdicts and reasons:
  [WHAT_WE_TRIED.md](WHAT_WE_TRIED.md).
- Production flags and harness behaviour: [README.md](README.md).
- Game internals and archived research, indexed in [docs/](docs/README.md):
  [ENEMY_MODEL.md](docs/ENEMY_MODEL.md) (ROM-grounded behaviour of every entity),
  [XENIA_MEMORY.md](docs/XENIA_MEMORY.md) (what the memory bot reads, and the
  dead ends), [DISASM_REFERENCE.md](docs/DISASM_REFERENCE.md) (the annotated
  disassembly and its labels), [SPRITE_DATA.md](docs/SPRITE_DATA.md), and the
  June-July MAME notebook [docs/archive/MAME_EXPERIMENT_LOG.md](docs/archive/MAME_EXPERIMENT_LOG.md).

**External:**
- Scott Tunstall's annotated 6809 disassembly: <https://seanriddle.com/robomame.asm>;
  wave composition table: <https://seanriddle.com/robowaves.html>.

**Not in this repo** (on the development machine only; nothing above depends on
them):
- The unversioned dev tree `C:\Users\strid\code\robotron\`: dev bots, A/B
  harness, `logs/` (A/B logs `ab_*.log`, `uncapped.log`, death rings) and
  `SCRIPTS.md` (usage of the dev scripts).
- MAME logs in `~/mame_logs/` (WSL).
- Claude's project-memory notes (`project_yolo_pipeline_rework.md` and
  siblings): the source of the round-by-round history, now folded into
  WHAT_WE_TRIED.md and sections 5g-5i above.
