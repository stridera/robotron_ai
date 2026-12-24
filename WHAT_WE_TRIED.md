# What we already tried: the Robotron bot idea ledger

**For:** anyone with an idea for making the bot play deeper.
**Covers:** March to December 2026. **Current as of:** 2026-12-24.
**Goal met:** the bot passed wave 100 on the real Xbox 360, on video only, on 2026-12-13 ([the game](#wave-104-game)).
**Engineering version:** [STATE_OF_PLAY.md](STATE_OF_PLAY.md).

This is every change we've tried on the bot since March 2026, what happened when
we measured it, and why we kept or dropped it. It exists so good ideas get tried
and already-answered ones don't get re-argued.

> [!TIP]
> Start with [§1](#1-before-you-suggest-something). It lists the ideas people
> suggest most often, with the answer for each. In the full ledger
> ([§4](#4-the-full-ledger)), **click any row to expand it** for the numbers and
> the reasoning. If your idea isn't in here, it's new and we want to hear it.
> [§6](#6-whats-still-open) lists where new ideas have the most room.

## Contents

1. [Before you suggest something](#1-before-you-suggest-something)
2. [How we got here](#2-how-we-got-here) (the history in one table)
3. [How we decide whether an idea worked](#3-how-we-decide-whether-an-idea-worked)
4. [The full ledger](#4-the-full-ledger) (every attempt, click to expand)
5. [Four things we measured that constrain every new idea](#5-four-things-we-measured-that-constrain-every-new-idea)
6. [What's still open](#6-whats-still-open)
7. [How to propose an idea so we can test it fast](#7-how-to-propose-an-idea-so-we-can-test-it-fast)

---

## 1. Before you suggest something

These are the suggestions that come up most often. We've built, run and
measured every one of them, most of them more than once.

| The idea | What happened | |
|---|---|---|
| "Shoot faster" | ✅ **Yes, and it was the breakthrough (Sep 2026).** The game only fires every 8 frames while you hold the stick, but 2 frames after every *change*. Alternating between two targets each tick doubles the shots. Deaths per wave fell ~30% at every test stage and the video bot went from a W60 record to **W198**. | [details](#fire-alternation) |
| "Circle the field / keep moving in a loop" | ❌ Tried **5 separate times** since March. All worse or no effect. | [details](#circle-the-field-kiting) |
| "Shoot the spawners first" | ❌ Tried **6 times**. It always cost score and never cut deaths. | [details](#shoot-spawners-first) |
| "Just shoot constantly" | 🅿️ Slightly fewer deaths, slightly less score. A wash. | [details](#always-be-shooting) |
| "Stay away from the walls" | ❌ Worse. Walls are where the bot dies, not why. | [details](#stay-away-from-the-walls) |
| "Run toward the most open space" | ❌ One of the clearest losses we've measured. | [details](#head-for-the-most-open-space) |
| "Dodge earlier / give it more room" | ❌ A little extra room (15%) helps and ships. Anything more loses. | [details](#bigger-safety-margins) |
| "Break out of the grunt swarm at a wave start" | ⚪ Committed breakout lost (0.3 to 1.0 *more* deaths a wave). Steering by the least blocked corridor on swarm waves only (G2) saves 0.2-0.35 deaths a wave on waves 19/29/39, but whole-game NET is zero in the lab. Default off. Console (`swarm2`, 40 games, Dec 10 and 12): grunt deaths −0.32 a wave but rescues −1.18, net men +0.00. Closed. | [details](#swarm2-verdict) |
| "Run for the emptiest wall, shooting, then circle the herd" (the operator's opening) | ❌ Built and run on waves 19/29/39 on Dec 7. The wall escape costs 2-2.6 *more* deaths a wave; the orbit is worse than plain steering. Leaving hulks alone does nothing. | [details](#gruntorbit-round) |
| "Copy how strong players open the grunt waves" | ❌ Measured from 19 videos (Dec 13): they reach a wall, stay about 250 px from the pack and circle it, and shoot slower than the bot. Built into the bot as a wall circuit: the circuit is safe but the run to the wall loses 0.1-0.6 deaths a wave; with G2's escape in front it only matches G2. A herd-rollout planner (accurate model, 2.5 ms) also only matches G2. Five grunt-wave openings now end at the same 0.2-0.4 deaths saved a wave, paid in rescues. Closed for now. | [wall circuit](#wall-circuit), [rollout](#herd-rollout), [study](#video-study) |
| "Can the bot get past wave 100?" | ✅ **Yes, on the console, no knobs** (confirmed Dec 15): one `base5` game (Dec 13) went from 99 to 104 while the wave counter, which seems to wrap at 100 on the Xbox, stayed at 99. No picture; counter fixed in `r25-20261213`. | [details](#wave-104-game) |
| "Spare the last grunt so the civilians can be rescued" | ❌ Tried twice (Nov 26, and rebuilt Dec 3). The chance comes up in 6-10% of waves; NET −0.014 to −0.040. | [details](#spare-a-grunt-v2) |
| "Shoot the cruise missile that is lined up" | ❌ Three approaches, 15 mini-screen arms. The shots come out of the shots at grunts and progs. | [details](#dec03-missile-round) |
| "Fix the planner's tick scale" | ⚪ A real unit error on the console only. Fix tested on the console Dec 4 and Dec 6 (40 games): the planner now predicts correctly, deaths do not change. Closed, default off. | [details](#tickfix-console) |
| "Don't let it get cornered" | ❌ Tried 3 ways. Worse early, no effect late. | [details](#keep-an-escape-route-open) |
| "Handle hulks better" | ✅ One fix ships (steer around them, +1.26 waves). Two others lost. | [details](#hulk-handling) |
| "Rescue more civilians for more points" | ❌ Not possible. A bot with *perfect* information rescues the same number. | [details](#rescue-more-civilians) |
| "The vision must be missing things" | ⚪ Checked against the game's memory. It isn't. | [details](#is-the-vision-missing-things) |
| "Make it think faster" | ❌ 30 decisions/second was a disaster. *Fresher* frames were a big win. | [details](#think-faster-30-decisions-per-second) |
| "Make it plan further ahead" | ❌ Every longer look-ahead we tried lost. | [details](#look-further-ahead) |
| "Use AI / machine learning instead" | ❌ About 20 variants in June. None beat the hand-written rules. | [details](#learned-policies-rl-and-imitation) |
| "Let evolution tune it" | ✅ Built the W100 champion on perfect input. ❌ On video, noise swamps it. | [details](#evolve-the-constants) |
| "Practice the late waves by starting at wave 24" | ❌ Not possible on the Xbox: the memory address is only a display copy. ✅ Possible in the MAME lab since Dec 3 (the ROM's own wave counter). | [details](#start-wave-lab) |

---

## 2. How we got here

The bot has been rebuilt several times. Most "new" ideas were first tried in an
earlier version, so it helps to know the eras.

| When | What we were building | Best result | How it ended |
|---|---|---|---|
| Mar 2026 | Hand-written bots on the Xbox emulator | wave 7 | Replaced by the MAME-developed rule bot |
| Jun 2026 | Learned policies (reinforcement / imitation learning) on MAME | mean ≈ 9.4 | Never beat the hand-written rules. Dropped. |
| Jun 2026 | Rule-based bot + evolved constants + a look-ahead dodge planner, on MAME | mean 12.6 → 15.2 | Became the core of today's bot |
| Jul 1–3 | Same bot on MAME: fixed a label bug, added rescue-seeking, re-evolved, added endgame hunting | **mean 174; 76% of games reach W100** | Proved the planner can reach W100 *with perfect, instant information* |
| Jul 2026 | Same bot on the Xbox game, reading the game's memory | **W158** | Showed delay was the gap. Memory reading isn't possible on a real console. |
| Jul 2026 | Same bot on **video only** (the version the operator runs) | mean ≈ 13.5, best W26 | Detection solved. Stuck at a plateau. |
| Late Jul–Aug | Video bot rework + hardware rounds 1–12 with the operator | first life-positive video bot; scoreboard reading correct on the operator's rig | |
| Sep 16 2026 | Console round 16: corrected forward prediction (2.5 ticks) and an uncompressed capture format | Neither changed anything: same deaths per wave, same 3-decision delay. The delay is in the control adapters or the console's output, and the bot cannot compensate it. | Next: bypass the two X-Arcade adapters (optoisolators straight onto a wired 360 pad). |
| Sep 15 2026 | Console round 15 with fire alternation and the new per-decision recorder | Waves 9–22, mean 17.5 (was 12). The recorder found the console's loop is 3–4 decisions late where the emulator's is 2, and the bot had been predicting its own position a tick short. | First measured explanation of the console gap. Round 16 corrects the prediction. |
| Sep 14–15 2026 | **Fire alternation**: switch the fire stick between two targets every tick, because the game fires 2 frames after a change and only every 8 while held | **W117, W90 and W198 on video** (previous record W60); deaths per wave down 25–35% at every stage of a one-night confirmation ladder | Found in the game's own code, not by tuning. Shipped on by default. |
| Sep 2026 | Delay work: fresher frames and aiming ahead | **mean ≈ 31, records W58 / W60** | The ceiling for this design at this delay ([§5](#5-four-things-we-measured-that-constrain-every-new-idea)) |
| Sep 22–24 2026 | Console rounds 18–20: direct-wired pad, Magewell low-latency capture | mean 29.8, then 38.1 and 40.5; record W64 | The hardware latency budget is spent. The console sits at break-even (about 1.07 deaths per wave against about 1.02 lives bought). |
| Nov 2026 | Knob screens in the MAME lab (walls, the Nov 26 round) | twelve arms, none better than base | A hand-tuned bot at a local optimum. Console base batch of 60 games: mean 42.0. |
| Dec 3–4 2026 | Console baseline of 100 games, the wave-number finding, single-wave lab episodes, four more rounds of knobs ([the Dec 3-4 round](#the-dec-3-4-round-console-round-23-and-the-lab-work-behind-it)) | console mean 41.7, NET −0.054 to −0.060; waves ending in 9 cost 1.81 deaths each | Swarm evasion and the tick fix are real but small; everything else lost. Next: a console test of the tick fix. |
| Dec 7 2026 | Console round 24 (tick fix, two sessions; swarm evasion, one session) and the lab test of the operator's grunt-wave opening ([the Dec 7 round](#the-dec-7-round-console-round-24-and-the-operators-grunt-wave-opening)) | console base still 41.7; tick fix 37.1 over 40 games; swarm session 33.1 | Tick fix closed (works as built, changes nothing). The swarm session was spoiled by a bug (a wave latch never reset on the console), fixed. The operator's opening lost in the lab. Next: `base5`, then two `swarm2` sessions. |
| Dec 10-13 2026 | Console round 25: two `swarm2` sessions and one plain `base5` session, all without `--visualize`; a video study of strong players ([the Dec 13 round](#the-dec-13-round-console-round-25-the-wave-104-game-and-what-strong-players-do)) | `swarm2` 48.3 and 41.1, `base5` 46.0 (median 40 everywhere); **one game went past wave 100, the project goal** (W104 by the trace count, counter stuck at 99) | Swarm evasion closed: net zero on the console. Typical game unchanged, tail fatter (may be luck). Wave counter wrap fixed (`r25-20261213`). Next: plain `base6` sessions. |

**There are three versions of the same bot, and the difference matters:**

- **The video bot** is the one the operator runs. It sees only the screen, like a person.
- **The memory-reading bot** has the same brain, but reads every position straight
  out of the emulator's memory: perfect, instant information. That's impossible on
  a real console, so we use it as a reference. When this doc says "perfect
  information" or "exact-state", this is the bot it means.
- **The MAME bot** has the same brain again, running on the original arcade game
  in an emulator, where we can run hundreds of games an hour.

---

## 3. How we decide whether an idea worked

**The number we track is `NET`: lives earned minus lives lost, per wave.**
You get a free life every 25,000 points, so:

```
NET  =  (score per wave / 25,000)  −  (deaths per wave)
```

Positive NET means the bot banks lives faster than it loses them and keeps going
deeper. Negative means it's counting down to game over. The shipped video bot is
about **+0.05 in waves 5–25** and about **−0.13 from wave 20 on**, which is why
most games end between waves 30 and 40.

> [!NOTE]
> **NET is a lab measure, not a separate console yardstick.** It is independent of the mean wave only where the number of
> lives is fixed (lab start-wave episodes). On the console a game ends when the men run out: it starts with 3 and gains one
> per 25,000 points, so the men lost at game over are 3 + floor(score / 25,000) (true in 160 of 160 games) and a session's NET
> is (mean fraction − 3) / mean wave, about −2.34 / mean wave (correlation of NET with 1 / mean wave over 8 sessions: −0.98).
> Console NET resolves exactly as much as the mean wave does. See [the correction](#net-correction).

This catches two things "it felt better" doesn't:

- **An idea that cuts deaths but also cuts score usually breaks even or loses.**
  Many "safer" ideas below did exactly that: the bot survives by playing
  cautiously, and cautious play doesn't earn the lives it needs.
- **Robotron is extremely swingy.** A change can look like a clear +10% over 20
  games and turn out to be worth nothing.

> [!IMPORTANT]
> **A small improvement over 144 games is not a result.** Confirm it at 576
> before believing it. We learned this in September when a circling variant
> measured **+0.036** at 144 games and **−0.011** at 576. An earlier version of the
> same lesson: in June, an idea looked like **+1.05 waves at 40 games** and was
> **+0.13 (a dead heat) at 100**.

**Where we run tests**

| Test bed | What it is | Speed | Good for |
|---|---|---|---|
| **Xenia** | The real Xbox game on a PC emulator, played through the same camera-and-detector pipeline as the console | ~1 game / 10 min | The truth. The only place where late waves behave like the real game. |
| **MAME farm** | 16 copies of arcade Robotron at 250× speed, with a deliberate handicap that makes it match the video bot's numbers | 144 games / 16 min | Cheap screening in waves 5–25. **Its late waves don't match the Xbox's.** |
| **Exact-state harness** | The video bot on Xenia, fed the game's memory instead of the camera | Xenia speed | Testing a *decision* idea with all camera error removed. If an idea can't win here, it won't win on video. |

---

## 4. The full ledger

**Verdict key:**
✅ **Shipped** (running today) ·
❌ **Rejected** (measurably worse) ·
⚪ **No effect** (measured, indistinguishable from nothing) ·
🅿️ **Parked** (real but too small to be worth it)

**Click any row to expand it.** Inside each one, a *"likely why"* is our reading
of a result, and a plain *"why"* is something we measured directly.

### The Dec 3-4 round (console round 23 and the lab work behind it)

This is one round of work, written up as one group. On November 27 and 28 the operator ran two 20-game baseline sessions
(`base4`) on the console, with the current build (`4998ba9`) and no knobs. With 100 console games on the current
defaults we could for the first time split the deaths by wave number, and that showed where the lives go: the
grunt-swarm waves (9, 19, 29, 39 ...). On December 3 four lab branches went after that finding and two other open
questions (the last grunt, cruise missiles), and a unit error in the planner turned up on the way. The entries
below are in the order the work was done. What it adds up to: two lab arms are real but small (swarm evasion,
the tick fix), the rest lost, and the next step was a console test of the tick fix
([§6](#6-whats-still-open); the operator's instructions are in the round 23 notes). That test was run Dec 4-7: see [the Dec 7 round](#the-dec-7-round-console-round-24-and-the-operators-grunt-wave-opening).

| Entry | Verdict |
|---|---|
| [Console baseline, five sessions](#console-baseline-dec) | ⚪ the Nov 12 result again (the "judge by NET" rule was withdrawn Dec 7, see [the correction](#net-correction)) |
| [Where the lives go: waves ending in 9](#wave-number-finding) | a finding: 1.81 deaths per grunt-swarm wave |
| [The lab can start at any wave](#start-wave-lab) | ✅ tooling, checked against natural games |
| [Surviving the grunt-swarm opening](#grunt-openings) | ⚪ breakout lost, anti-dither flat, gated swarm evasion real but NET-neutral |
| [Spare the last grunt, rebuilt](#spare-a-grunt-v2) | ❌ closed |
| [Cruise-missile knobs](#dec03-missile-round) | ❌ all lost |
| [The tick-scale error](#tick-scale-error) | ⚪ fix built, default off, to be tested on the console (about +0.02 NET expected) |

<details>
<summary><a id="console-baseline-dec"></a>⚪ <b>Console baseline, five sessions</b>: mean wave 41.7 over 100 games (corrected Dec 7: NET is not a separate yardstick)</summary>

**What was run.** Two `base4` sessions (Nov 27 and Nov 28), build `4998ba9`, no knobs, 20 games each, the operator's rig
(Magewell low-latency capture, direct-wired pad).

| batch | games | mean wave | best | deaths/wave | NET |
|---|---|---|---|---|---|
| `base4`, Nov 27 | 20 | 42.2 | 71 | n/a | n/a |
| `base4`, Nov 28 | 20 | 40.5 | 79 | n/a | n/a |
| `base4`, both | 40 | 41.4 | 79 | 1.072 | −0.057 |
| Nov 12 batch (the earlier build) | 60 | 42.0 | 80 | n/a | −0.056 |
| all, current defaults | 100 | 41.7 (95% 39.2-44.3) | 80 | n/a | n/a |

**Result.** The two builds play the same: the difference is −0.6 waves (p = 0.82), and the rig health fields
(capture rate, score reading, response time) are the same in both batches, so the rig did not drift.

**What it settles about measuring.** The mean wave of a 20-game session moves between 40.5 and 43.1 on one build.
NET (lives bought minus lives lost per wave) is −0.054 to −0.060 in all five sessions.
**Corrected Dec 7.** This entry first said that 40 against 60 games "resolves a difference of about 0.01 NET but only about 7 waves" and that console comparisons would be judged on NET from now on. That was wrong:
on the console NET is a function of the mean wave, so it moves little for the same reason the mean wave does and resolves no more than it ([the correction](#net-correction)). Judge console comparisons on the mean wave over as many games as there are, and on the cause-specific counts (deaths by killer, by wave type).

**Data.** The operator now uploads through Box. `robotron-box-pull` copies the sessions to `~/robotron_box/`; the analysis is in
`~/robotron_box/analysis_base4/`.

</details>

<details>
<summary><a id="wave-number-finding"></a><b>Where the lives go: waves ending in 9 are grunt swarms</b>: 1.81 deaths per wave and NET −0.89</summary>

**The finding.** On the 100 console games, from wave 11 on, deaths per wave fall into three groups by the last digit of the wave number.

| waves | what is on the field | deaths/wave | NET per wave | what kills |
|---|---|---|---|---|
| ending in 9 (9, 19, 29, 39 ...) | grunt swarm: 70-80 grunts, no electrodes | **1.81** | **−0.89** | grunts 64% of deaths |
| brain waves (ending in 0 or 5) | brains, progs, cruise missiles | 1.45-1.59 | **+0.27 to +0.36** (about 10 rescues a wave) | cruise missiles 53% |
| all other waves | | about 1.1 | about −0.26 | |

29 of the 100 games ended on a wave ending in 9. On those waves 79% of wave starts lose a life within 10 seconds (57% on wave 9,
83-92% on wave 19 and later), 92% of those deaths in the centre of the screen, with about 7 reversals per second and a net displacement
of 22-33% of the path length: the bot dithers in the middle while the ring closes.

**How the per-wave deaths were counted.** The lives display shows at most 8 icons, so the deaths per wave had to be reconstructed; 38% of waves were interpolated. Counts from the HUD alone show the same pattern.

**Size of the prize.** Bringing the waves ending in 9 to the NET of the other digits would return about 215 lives per 100 games, about +0.05 NET.
That is a static upper bound: it assumes nothing else changes when those waves get easier.

</details>

<details>
<summary><a id="start-wave-lab"></a>✅ <b>The lab can start at any wave</b>: `--start-wave`, single-wave episodes, checked against natural games</summary>

**Why.** Natural lab games rarely get past wave 20, so waves 29 and 39 and the deep brain waves could not be tested at all. The lab can now
poke the ROM's wave counter so that the game itself builds wave N (the same arcade code that builds it in a natural game), and play that wave
with extra lives so that deaths per wave are not cut off. This is not the Xbox "start at wave 24" idea in [test-bed dead ends](#start-deep-to-practice-late-waves):
that was a display copy of the number on the Xbox; this is the arcade ROM's real counter. The mechanism, the flags and the checks are in `docs/MAME_LAB.md`.

**New tooling.** `--start-wave N`, `--start-lives K`, `--start-lives-dist`, `--max-waves K`, and `wave_stats.py` (per-wave statistics).

**Is a poked wave the real wave?** The RAM block that defines the wave (difficulty variables and object counts) is identical to naturally reached waves 9 and 19.
Deaths per wave, poked against natural: wave 9 1.60 against 1.58, wave 19 2.11 against 1.91 (ACT 8).

**Base cells** (default bot, no knobs, 9 lives, 300 episodes per cell, seed base 20261203; deaths per wave, ACT 8 / ACT 4):

| wave | 9 | 19 | 29 | 39 | 25 | 30 | 35 | 40 |
|---|---|---|---|---|---|---|---|---|
| ACT 8 | 1.75 | 2.64 | 3.47 | 4.06 | 1.90 | 2.24 | 2.97 | 3.06 |
| ACT 4 | 1.49 | 2.26 | 2.95 | 3.68 | 1.60 | 1.81 | 2.50 | 2.72 |

ACT 4 (4 frames of actuation delay) tracks the console better than ACT 8 on both the wave numbers of natural games and these cells. Both are above the console's
deaths per wave on these waves (the console numbers are cut off by the lives the bot has left; the lab cells are not).

**Two things found on the way.** The lab ends a game when the header lives reach 0, which is the start of the last life, so a default lab game plays 2 lives, not 3. The CMOS difficulty setting is 3
("easier than recommended"), which gives waves 5-13 the easier difficulty column unless the player has three or more men; from wave 14 on the normal column is always used. Natural ACT 4 lab games average about 19 waves, NET −0.066.

</details>

<details>
<summary><a id="grunt-openings"></a>⚪ <b>Surviving the grunt-swarm opening</b>: committed breakout lost, anti-dither flat, gated swarm evasion saves lives but is NET-neutral in the lab</summary>

**The question.** On the console 79% of the starts of grunt-swarm waves end in a death within 10 seconds, 92% of them at the screen centre, and the bot changes heading
about 12 times a second there (about 7 of them reversals). Can the opening be played better?

**The lab shows the same thing.** From the wave start with 9 lives (`--start-wave`, single-wave episodes) the lab reproduces the console signature: on wave 19, 78% of starts die within 10 seconds,
6.1 reversals a second, net displacement 77-82 px after 3 s (console 81-119), 83-85% of deaths at the centre. In the lab 91% of ALL deaths on waves 19 and 29 fall in the first 10 s of a life
(66% in the first 5 s), so the problem is the opening of each life, wave starts and respawns alike.

| Knob (default off) | What it does | Result (ACT 4, 100-episode screens, deaths per wave, positive = fewer with the knob) |
|---|---|---|
| `FSM_BREAKOUT` | on a swarm (6+ grunts within 150 px, 5+ octants), commit to the least blocked of 8 corridors (hulks count as walls), fire along it, planner may turn it only ±45 degrees | W19 −0.31, W29 −0.54 (more deaths, so worse). Keeping the commitment after leaving the ring: −0.77 / −0.99; reversals fell to 1 a second and the 3 s displacement tripled, but the bot died running into grunts. With the planner free to turn (`_DEV=4`) it was neutral (0 / +0.04). Overall: **0.31 to 0.99 more deaths per wave** |
| `VSEARCH_ANTI_DITHER=3` | block reversals while the old heading is safe | +0.04 / +0.06: flat |
| `FSM_SWARM_EVADE=N` (+`_R`, `_MODE`, `_H`) | with N grunts within R px steer by the least blocked corridor (or by a simulated chase) instead of away from the nearest grunt; no commitment | +0.1 to +0.4 in every variant |

**Ungated swarm evasion.** The first setting, `FSM_SWARM_EVADE=6` with `_R=150` ("F1"), saved 0.24-0.34 deaths per wave on W19 / W29 / W39 on fresh seeds. Over natural games (300, ACT 8,
paired) it lost: NET −0.018 [−0.042, +0.007], because evasion acted on 14% of all ticks, overrode rescue and hunting, and cut rescues per wave from 7.53 to 7.44 and score per wave from 24.1k to 23.4k.
A second ungated setting, `=4 _R=150 _MODE=1 _H=8`, was on for 27% of ticks and lost NET −0.041 (rescues 7.09, score 22.1k per wave).

**Gated version.** `FSM_SWARM_EVADE_WAVE_NG=50` lets evasion act only on a wave whose grunt count peaked at 50 or more (swarm waves start with 60-80 grunts, standard waves 35, brain waves 25-30).
The latch is cleared by `brain.reset(new_wave=True)` and kept across deaths; an optional `FSM_SWARM_EVADE_RELEASE` ends it early. On W23 and W30 the gated bot is
bit-identical to base, episode by episode (240 of 240). The best setting, called G2 below, is
`FSM_SWARM_EVADE=4 FSM_SWARM_EVADE_R=150 FSM_SWARM_EVADE_MODE=1 FSM_SWARM_EVADE_H=8 FSM_SWARM_EVADE_WAVE_NG=50`.

| G2 result | W19 | W29 | W39 |
|---|---|---|---|
| deaths saved per wave, 300-episode screen | +0.26 | +0.18 | +0.29 |
| deaths saved per wave, confirmation seeds, ACT 4 (all intervals exclude zero) | +0.19 | +0.26 | +0.35 |
| lives economy per episode, confirmation seeds | +0.09 | +0.16 | +0.29 |

Wave 9: +0.04. Natural games with G2: ACT 8, 300 games, NET −0.004 [−0.023, +0.016]; ACT 4, 746 paired games, NET −0.0011 [−0.0045, +0.0024], deaths per wave −0.0082 [−0.0145, −0.0017],
deaths on waves ending in 9 from 1.703 to 1.621 (−0.08 [−0.16, −0.01]), evasion on 7% of ticks.

**Verdict.** A real reduction in grunt-wave deaths, NET-neutral in the lab: the saved lives are paid back in rescues and kills given up while steering. G2 stays in the code, default off.
It is offered to the console as a second-priority arm (tag `swarm`), because console games reach waves 29 and 39 much more often than lab games do, and that is where G2 helps most.
It has not been tested together with the tick fix, and should not be until each has been judged alone. Numbers: `results/dec03/gruntopen/PROGRESS.md`. (Dec 7: the first console session of G2 did not test it, because of a latch bug; see [the swarm session](#swarm-latch-bug).)

</details>

<details>
<summary><a id="spare-a-grunt-v2"></a>❌ <b>Spare the last grunt, rebuilt</b>: the new state machine holds and walks the family, and still loses (NET −0.014 to −0.040)</summary>

**The old knob was not a fair test.** The Nov 26 screen ([above in the Nov 26 round](#nov26-round)) found `FSM_SAVE_GRUNT` active on 2% of ticks and in the hold stage (the gun released)
on 0.31% of ticks, for a mean of 2.7 ticks. A diagnosis on 60 instrumented games found why:

- the spared grunt or the last civilian was missing from the detections on about 12% / 10% of ticks, and the old code ended the stay on any single miss;
- with early protect the "farthest grunt" identity flipped on 28% of protect ticks;
- a shot lane passed the protected grunt on 4.7% of protect ticks (FSM shot 5.6%, move-direction fallback 3.6%, fire alternation 3.3%, planned fire 8%);
- no grunt survived while enemies and civilians remained in 79% of waves, and hold was reached in 9% of them.

**The rebuild** (`FSM_SPARE_GRUNT`, `engine/spare_grunt.py`, knobs `FSM_SPARE_*`) tracks the grunt and the civilians through dropouts, refuses every shot whose lane passes the grunt (every fire path), walks the civilians nearest-first
(going first to the civilian a hulk is closing on), and releases the grunt on no civilian, a grunt inside the danger radius, speed, or the time caps.

**Result.** Same lab, same base arm as the Nov 26 screen: 300 paired games each, ACT 8, NET against base:

| setting | NET vs base [95%] | hold, share of ticks |
|---|---|---|
| danger radius 90 px, start 3 | −0.014 [−0.039, +0.009] | 0.40% |
| danger radius 90 px, start 2 | −0.018 [−0.042, +0.005] | 0.36% |
| danger radius 45 px, start 3 | **−0.040** [−0.064, −0.016] | 0.95% (25.7 ticks = 1.5 s per hold, 366 holds in 300 games); deaths per wave +0.044, rescues 7.58 against 7.53 |

**Why it loses.** Holds happen in only about 6-10% of waves and last 1-1.5 s, and each collects about 0.65 rescues (worth about +0.01 NET at most). The lone grunt closes to 90 px in half of all stays (it moves about 4 px per tick against
the player's 9.4, but the tour walks toward civilians, not away from the grunt), and releasing it at 45 px costs deaths (a death within 20 ticks of 22% of those releases), while releasing it at 90 px ends the hold. Deaths inside protect and hold are proportional to the time
spent there; they are not the cost. **Verdict: closed.** The knobs stay in the code, off.

</details>

<details>
<summary><a id="dec03-missile-round"></a>❌ <b>Cruise-missile knobs on the brain waves</b>: fire the missile's lane, break a stall, shoot from farther, change how the planner flies them. Fifteen mini-screen arms, two full screens, all lost</summary>

**The ideas** (default-off knobs in `engine/missile_knobs.py`, written from the console traces: 569 fatal missiles, `analysis_base4/missile_*.txt`). On the console a stalled player (moving under 30 px in 8 ticks) dies to a missile within 60 px in 25.5% of
the next 3 ticks against 8.8% when moving; the fatal missile sits on a fire lane on 67% of the last 9 ticks but is shot at on 34%; the hazard rises with the number of missiles visible, not with the number of brains alive; and 41% of fatal encounters are stalls.

- **Missile-lane fire priority** (`FSM_MISSILE_LANE_R`, `_W`, `_GAP`, `_URGENT`, `_EMPTY`): fire the lane a missile within R px sits on (within W px of the lane), ahead of other targets and exempt from fire alternation.
- **Wider missile fire tier** (`FSM_MISSILE_FIRE_R` 150): the FSM's 104 px projectile tier, for missiles only.
- **Anti-stall under a swarm** (`FSM_MISSILE_STALL`, `_N`, `_R`): 3 or more missiles visible, nearest within 150 px, under 30 px travelled in 8 ticks, a free heading: commit to it for 3-4 ticks, diagonals preferred.
- **Planner missile model** (`VSEARCH_W_MISSILE`, `VSEARCH_MISSILE_STRAIGHT`): missile danger weight (1.6); fly a missile straight along its velocity for K steps before it chases (the ROM re-aims only every 8 ticks or less).

**First check: the lab shows the same failure.** 60 base episodes each, ACT 4 (`tools/mamelab/missile_signatures.py` on `LAB_TRACE=1` traces): missile deaths are 63% (W30) and 50% (W40) of deaths; 44.6% / 41.0% of fatal missiles come after a stall (console 41%);
with a missile within 60 px the death rate over the next 3 ticks is 13.7% / 14.1% stalled against 7.3% / 8.1% moving (console 25.5% against 8.8%); a missile within 120 px on a lane gets that lane fired on 33.9% / 32.8% of ticks (console 38%);
6.3-6.7 missiles are visible at the hit (console 6); 46% / 44% of shots meet nothing (console 55%); 61% / 67% of missile deaths are within 50 px of a wall (console 59%). So the lab is a fair test of these knobs.

**The test.** Single-wave episodes (9 lives), ACT 4, seed base 20261203, arm A = the stored base cells (a null run of the new code was bit-identical to them). Mini screens: 100 paired episodes on W30 and W40, four design rounds. The two best settings:
300 paired episodes on W25 / W30 / W35 / W40 at ACT 4 and W30 / W40 at ACT 8. Lives economy per episode = score / 25000 − deaths. Full numbers: `results/dec03/missile/TABLE.md`.

| setting (full screen) | W30 ACT 4 deaths/episode diff | W35 | W40 | W30 ACT 8 | economy diff W30 / W35 / W40 (ACT 4) |
|---|---|---|---|---|---|
| `FSM_MISSILE_LANE_R=160 FSM_MISSILE_LANE_EMPTY=1` | +0.05 [−0.06, +0.16] | **+0.17 [+0.05, +0.29]** | +0.04 [−0.09, +0.18] | +0.09 [−0.03, +0.19] | −0.06 / **−0.19 [−0.33, −0.06]** / −0.04 |
| `VSEARCH_W_MISSILE=1.2` | +0.06 [−0.04, +0.17] | +0.01 [−0.10, +0.14] | −0.05 [−0.18, +0.06] | −0.02 [−0.13, +0.10] | −0.04 / −0.03 / +0.08 (all intervals contain 0) |

(Positive deaths difference = more deaths with the knob.) Mini screens, W30 / W40 deaths per episode, knob minus base: lane 120 +0.30 / +0.31 (harmful); lane 120 with a gap tick +0.30 / +0.15; lane 120 with gap and "no urgent hostile within 70 px" +0.14 / +0.08;
lane 60 +0.17 / +0.24; lane 90 with 8 px lanes +0.22 / +0.25; lane on empty shots only (120, 160) +0.09 / +0.04 and +0.08 / −0.07; wider fire tier 150 +0.11 / +0.08; stall 3 +0.11 / −0.05, stall wide +0.14 / −0.01, stall swarm of 4 +0.16 / −0.05;
missile weight 2.2 +0.16 / +0.05, 1.2 +0.14 / −0.08; straight-flight model, 3 steps +0.24 / +0.15 and 5 steps +0.22 / +0.26 (missile deaths +0.3 to +0.6 per episode: the chaser model is the right one).

**Why none works (measured).** Missile deaths per episode do not move (W30 1.03 for base against 1.00-1.13 in every lane arm) while other deaths rise: the lane override takes shots from grunts and progs, and with it on the bot kills fewer missiles
(25-point events per episode 20.6 base, 16.7 lane 120; 19.5 with a gap tick), because holding a direction fires every 8 frames and the alternation was already shooting missiles that crossed a lane. The stall knob engages in 13% of ticks (14 commitments per episode) but
in 70% of the stalled swarm ticks no free heading exists (35-51 "no free heading" events per episode), and the stalls it breaks do not become fewer deaths. Every perturbation costs about 0.1 deaths on W30 (all 15 arms; the null run reproduces base exactly),
which says the base sits on a flat optimum there. **Verdict: all lost.** The knobs stay in the code, off.

</details>

<details>
<summary><a id="tick-scale-error"></a>⚪ <b>The tick-scale error</b>: the planner believes threats move 14-16% slower than they do on the console; fix built, default off, expected gain about +0.02 NET, only a console test can settle it</summary>

**The error (console only).** The tracker's velocities are px per decision tick (consecutive samples), and the planner's step is one decision tick: the player moves DXY x k per step, where k = the measured decision tick / the 66.7 ms nominal tick
(k about 0.864 on the console, 0.853-0.874 over five sessions; a 57 ms tick). But `_clearance_search_impl` (`engine/clearance_planner.py:506`) also multiplies every threat velocity by k. The same mistake is made in the fire-lane test of `_alternate_fire`,
in the player velocity (divided by k) and in the laser lead (56 px should be 56 x k). The clamps and the horizons are correct. The lab runs at k = 1, so it cannot show this error. It was found while looking at the missile deaths.

Audit, one line per use (units: the tracker and `ProjectileCoaster` give px per DECISION tick; DXY x k is px per decision tick; the laser, 56 px, is per NOMINAL tick):

| where | quantity | right on the console (k 0.86)? | error | knob |
|---|---|---|---|---|
| `clearance_planner.py:506` | threat velocity x k, per-decision-tick velocity on a per-decision-tick step | no, should be x1 | threats 0.84-0.86 of real (grunts 0.79) | `VSEARCH_THREAT_TICK_FIX=1` |
| `clearance_planner.py:591` (`_alternate_fire`) | threat velocity x k in the fire-lane block test | no, should be x1 | same 14% | `VSEARCH_FIRE_TICK_FIX=1` |
| `brain.py:377` (`_player_vel`) | DXY (px per decision tick) / k, compared with per-decision-tick threat velocity | no, should be /1 | player 1/k = 16% fast against threats | `VSEARCH_FIRE_TICK_FIX=1` |
| `brain.py:451-485` (`_laser_ppt`, lead `v*d/56`) | flight time d/56 nominal ticks applied to a per-decision-tick velocity | no, needs d/(56 k) | lead 16% too long | `VSEARCH_FIRE_TICK_FIX=1` |
| `clearance_planner.py:354` (`set_tick_scale`, DXY x k) | player step per decision tick | right in k, but the real step is 1.06-1.10 x DXY x k | player 8% faster than modelled (k is the median tick, the player covers distance per mean tick) | `VSEARCH_PLAYER_STEP_MULT=1.08`, not part of the fix |
| `clearance_planner.py:359-362` (`_spd`) and the `_spd(...)` calls in `:388-424` | speed clamps in nominal px per tick, x k | yes, a clamp on a per-decision-tick speed | none | none needed |
| `clearance_planner.py:355` (`CLEAR_H / k`), `:531` (`WALL_H / k`) | horizons in steps from times | yes, a time over a longer step count | none | none needed |

**Measured on the console** (`analysis_base4/tickscale_measure.py`, 150,000 ticks per session, straight 12-tick chains, ratio = planner step k x |v| over the real step per decision tick, median with bootstrap interval; five sessions):

| class | chains/session | planner / real step | tracked v / real |
|---|---|---|---|
| CruiseMissile | 145-231 | 0.844-0.877 (CI half-width 0.01) | 0.99-1.01 |
| EnforcerBullet (sparks) | 1,275-1,665 | 0.832-0.856 | 0.98 (tracker 2% low) |
| TankShell | 370-469 | 0.842-0.872 | 1.00 |
| Hulk | 50,000-54,000 | 0.832-0.852 | 0.97-0.98 |
| Grunt | 26,000-27,600 | 0.786-0.801 | 0.92 (tracker 8% low) |
| player: real step / (DXY x k) | 650-760 runs | 1.062-1.097 (CI ±0.005) | |

For projectiles and hulks the error is k (within 1-3%). The tracker itself is right for projectiles. Grunts are another 8% low because of the EMA of their jittery steps; that is the same in the lab and not a unit error. The fix makes projectile steps right and leaves grunts 8% slow and the player 8% under-modelled.

**The fix** (default off): `VSEARCH_THREAT_TICK_FIX=1`, `VSEARCH_FIRE_TICK_FIX=1` and `VSEARCH_PLAYER_STEP_MULT=1.08` (the first two alone are the minimal version). `tests/test_tick_scale_fix.py` pins the knob behaviour at k = 0.864 and the knobs-off identity with `4998ba9`.

**Injection in the lab.** The lab cannot run a 57 ms decision tick, but it can run the error: `LAB_THREAT_SCALE_INJECT=f` and `LAB_FIRE_SCALE_INJECT=f` (see `docs/MAME_LAB.md`). Arm A = the correct lab, arm B = the error injected; the loss from injecting the error estimates
what the console gains from the fix. Natural games (300, ACT 8, seed 20261113, A = stored base, band W5-25, NET = score/25000 − deaths per wave):

| B arm | deaths/wave diff | NET diff | what moves |
|---|---|---|---|
| threat x 0.864 | +0.025 [+0.001, +0.049] | −0.018 [−0.042, +0.006] | "other" killers +0.020 [+0.004, +0.036]; projectiles +0.006 |
| threat x 0.75 | +0.046 [+0.019, +0.073] | −0.035 [−0.061, −0.008] | other +0.024; projectiles +0.023 [−0.006, +0.052] |
| threat x 0.93 | +0.022 [−0.001, +0.045] | −0.033 [−0.056, −0.009] | CruiseMissile +0.009; other +0.015 |
| threat x 1.08 (the opposite sign: what the threat-only fix leaves) | −0.000 [−0.024, +0.023] | −0.028 [−0.053, −0.002] | projectiles −0.020 [−0.048, +0.007]; score per wave −700 |
| fire x 0.864 | +0.010 [−0.013, +0.033] | −0.019 [−0.041, +0.003] | nothing |
| threat + fire x 0.864 | +0.021 [−0.004, +0.046] | −0.016 [−0.042, +0.010] | other +0.020; CruiseMissile +0.010 |

Single-wave episodes (300, ACT 4, seed 20261203, lives economy per episode = score/25000 − deaths, B − A): threat x 0.864: W19 +0.001 [−0.19, +0.19], W23 **−0.169 [−0.325, −0.012]**, W30 −0.102 [−0.233, +0.024], W40 +0.095 [−0.076, +0.265];
fire x 0.864: +0.044 [−0.005, +0.095], +0.019, −0.002, −0.006 (all contain 0); both: +0.012, −0.098, −0.115, +0.123 (all contain 0); threat x 0.75 (W30, W40): −0.071, +0.113; threat x 0.93: −0.077, +0.041;
threat x 1.08 (W23, W30, W40): +0.025, −0.125 [−0.264, +0.008], −0.009. Missile deaths per episode do not move on W30 / W40 (+0.00 to +0.03; +0.11 at 0.75 on W30).

**Estimate for the console: about +0.02 NET per wave, weak.** Threat injection costs 0.02-0.035 NET per wave (0.864, 0.75 and 0.93: 0-4% more deaths per wave; each NET negative, two with intervals excluding 0, no clean dose response). The 1.08 dose, the error in the
opposite direction, costs the same (−0.028 [−0.053, −0.002]) by a different route (fewer projectile deaths, less score), so the lab's base sits near a flat optimum in this scale and any perturbation of it costs about 0.02-0.03. The fire-side error costs about the same on its own (−0.019, interval including 0),
and adding it to the threat error does not add up (−0.016). No single arm is clearly non-zero. What limits the estimate:

1. The lab is at k = 1, so the injection reproduces the relative scale error and the clamp interplay but not the console's timing (57 ms decision, its input delay, jitter).
2. The planner margins were tuned with the error present, so the fixed console resembles the lab but the lab never saw the console's other errors (player +8%, grunts −8%), which a hand-tuned planner may have partly compensated for.
3. The half-width of one natural arm is 0.025 NET, as large as the effect.
4. The single-wave cells disagree in sign between W23 / W30 and W40.
5. The planner's threat step is 0.855 of real and its player step is 1/1.08 = 0.926 of real, so the relative error today is 0.855 / 0.926 = 0.92 (the 0.93 dose, −0.033). The threat fix alone turns that into 1.0 / 0.926 = 1.08, an error of the same size the other way
   (threats look 8% fast against the player, which is cautious; the 1.08 dose above is the lab's version of it, −0.028); only with `VSEARCH_PLAYER_STEP_MULT=1.08` is the relative scale right.

**Verdict (as of Dec 4).** Built and unit-tested, default off. Only a console A/B can settle it: two 20-game sessions tagged `tickfix` with all three knobs, judged against the 100 base games (operator command in the round 23 notes). **Outcome (Dec 7): closed, no gain** ([the console result](#tickfix-console)).

</details>

**How the merge was checked.** The four lab branches (start-wave, grunt openings, missile knobs with the tick-scale fixes, spare-a-grunt v2) were merged into one branch. 356 tests pass, the golden-hash file is unchanged,
the knob registry went from 49 to 90 knobs, and with every new knob off the lab is identical to the stored arms: 20 of 20 natural games and 20 of 20 start-wave episodes.

### The Dec 7 round (console round 24 and the operator's grunt-wave opening)

This is one round of work, written up as one group. The operator ran three 20-game console sessions on build `ae64433` (run from `C:\robotronai25`, knobs confirmed pinned in
the console text, no warnings or reconnects): the tick fix on Dec 4 and again on Dec 6 (tag `tickfix`, the same command both times), and gated swarm evasion on Dec 7 (tag `swarm`).
In the lab, on the same day, the branch `lab/grunt-orbit` (merged at `c7e3685`) built the opening the operator described for the grunt waves and ran it on waves 19, 29 and 39.
What it adds up to: the tick fix is closed (it works as built and changes nothing); the swarm session did not test swarm evasion, because a bug on the console kept the
wave latch set for the whole game (fixed in `bdc52b9`); the operator's opening lost in the lab in the bot's hands; and the ledger's claim that NET is a sharper console yardstick than the mean wave was
wrong and is withdrawn. The next console test was one `base5` session and two `swarm2` sessions ([§6](#6-whats-still-open); the operator's instructions are in the round 24 notes); it was run Dec 10-13: see [the Dec 13 round](#the-dec-13-round-console-round-25-the-wave-104-game-and-what-strong-players-do).

| Entry | Verdict |
|---|---|
| [The tick fix on the console, two sessions](#tickfix-console) | ⚪ engaged as built, no gain; closed, default off |
| [The swarm session and the wave-latch bug](#swarm-latch-bug) | ❌ the session was not a test; bug fixed in `bdc52b9`; re-run Dec 10 and 12 (`swarm2`), [closed](#swarm2-verdict) |
| [Correction: console NET is not independent of the mean wave](#net-correction) | a correction to the Dec 3-4 round |
| [The operator's grunt-wave opening in the lab](#gruntorbit-round) | ❌ wall escape and orbit lost; hulk no-fire does nothing; G2 plus hulk knobs the same as G2 |

<details>
<summary><a id="tickfix-console"></a>⚪ <b>The tick fix on the console, two sessions</b>: the planner now predicts threat speed correctly and the deaths do not change; closed</summary>

**What was run.** `VSEARCH_THREAT_TICK_FIX=1 VSEARCH_FIRE_TICK_FIX=1 VSEARCH_PLAYER_STEP_MULT=1.08` (tag `tickfix`), 20 games on Dec 4 and 20 on Dec 6, the same command. The comparison is the 100 base games.

| arm | games | mean wave | best | deaths/wave | NET |
|---|---|---|---|---|---|
| base (all, current defaults) | 100 | 41.7 | 80 | 1.068 | −0.056 |
| `tickfix`, Dec 4 | 20 | 42.8 | 79 | 1.061 | −0.053 |
| `tickfix`, Dec 6 | 20 | 31.4 | 56 | 1.048 | −0.074 |
| `tickfix`, pooled | 40 | 37.1 | | | |

Pooled against base: mean wave −4.6 [−9.6, +0.7] (p = 0.06); NET −0.006 [−0.015, +0.002]. The two sessions are eleven waves apart on one build and one command, so a single 20-game session cannot be trusted either way. The pooled 40 games read as no gain: the interval runs from −9.6 to +0.7 waves, and the replay below shows there is no mechanism for a gain.

**The fix was engaged and did what it was built to do.** Replaying the logged frames of both sessions through the planner:

- the planner's moves match the moves the console actually made on 96.9% and 93.3% of ticks with the knobs on, against 86.9% and 84.9% with them off;
- the planner's threat step over the real step is now 0.996-1.002 for missiles and shells (it was 0.855-0.871, [the error](#tick-scale-error));
- the choice differs from the knobs-off choice on about 15% of ticks;
- the measured player step multiplier was 1.079 (Dec 4) and 1.061 (Dec 6), close to the 1.08 that was set.

**It bought nothing.** Projectile deaths per wave, against the two `base4` sessions: missile 0.125 to 0.125, spark 0.254 to 0.241, shell 0.142 to 0.148. There is no earlier reaction distance either.
So the console does not support the lab's estimate (about +0.02 NET, weak, [the injection](#tick-scale-error)): the planner's 14% unit error was not what was killing the bot.
**Verdict: closed.** The knobs stay in the code, default off.

**Rig note.** At game 15 of the Dec 6 session the bot's decision tick (p50) stepped from 57.5 to 60.5 ms and the trace capture rate from about 115 to about 125 per second, and all of Dec 7 ran in that state.
It does not explain the short Dec 6 session, because games 1-14 of that session were already short (mean wave 30.6 against 33.5 for games 15-20). The cause is unknown; the operator was asked whether anything changed on the PC.

</details>

<details>
<summary><a id="swarm-latch-bug"></a>❌ <b>The swarm session and the wave-latch bug</b>: the console never reset the swarm-evasion latch, so the session ran ungated evasion from wave 9 on; fixed, to be re-run</summary>

**What was run.** G2 (`FSM_SWARM_EVADE=4 FSM_SWARM_EVADE_R=150 FSM_SWARM_EVADE_MODE=1 FSM_SWARM_EVADE_H=8 FSM_SWARM_EVADE_WAVE_NG=50`, tag `swarm`), 20 games, Dec 7.

| | games | mean wave | best | deaths/wave | points/wave | NET |
|---|---|---|---|---|---|---|
| base | 100 | 41.7 | 80 | 1.068 | 25,297 | −0.056 |
| `swarm`, Dec 7 | 20 | 33.1 | 72 | 0.983 | 22,785 | −0.072 |

Mean wave against base: −8.6 [−15.4, −1.3].

**The bug.** On the console `play_vision_game` never called `brain.reset` on a wave change or a death. The lab's game loop does. The `FSM_SWARM_EVADE_WAVE_NG` gate keeps a latch (`wave_max` in `engine/grunt_open.py`) that is set when a wave's grunt
count peaks at 50 or more and is cleared by `brain.reset(new_wave=True)`. On the console it was set on wave 9 and stayed set for the rest of every game. Replaying the logged frames:

- the latch is set on 100% of ticks on waves 10-40;
- evasion acted on 15.5% of ticks on ordinary waves 11-40 and on 13.5% on brain waves, where the gate should give 0%;
- on the ticks where the stuck-latch replay and the correctly gated replay choose differently, the console matched the stuck one 83.7% of the time and the gated one 6.7%.

So the session ran the "ungated" setting of [the Dec 3-4 round](#grunt-openings) from wave 9 on, which the lab had already found costs rescues. The numbers agree: rescues per wave were 4.75 against 5.25-5.42 in each of the seven other sessions, and the score deficit
is almost all rescue points (about −2,530 a wave) and hardly kill points (about −126 a wave).

**Where it did act as designed.** On the waves ending in 9, where the gate is open anyway: grunt deaths per wave 0.50 against 1.15, deaths per wave 1.56 against 1.81 (difference −0.25 [−0.55, +0.07], 42 waves).
That is the direction and about the size the lab promised (+0.2 to +0.35 deaths saved), but 42 waves cannot confirm it. **The session did not test gated swarm evasion.**

**The fix** (commit `bdc52b9`). `ChampionBrain.reset_knob_state(new_wave)` clears only the state that default-off knobs own (missile-stall history, save/spare-grunt state, wall-leave dwell, the grunt-opening corridor, evade memory and wave latch, the anti-dither heading);
`brain.reset()` calls it, so the lab is unchanged. `harness.console_knob_resets` calls it after `bookkeeper.feed` on a debounced wave change (`new_wave=True`) and on a death (`new_wave=False`, which keeps the latch).
The velocity tracker, the projectile coaster and `last_mv` are deliberately **not** reset on the console: stock console play has never reset them, and every knobs-off decision reads them.
The same commit adds `BUILD_ID = "r24-20261207"`, printed as `[cli] build:` under `knobs pinned:` and written to `report.json` as `build_id`, so a session can be matched to its build.

**The lesson.** The lab harness and the console harness differ in their reset calls. A knob with per-wave or per-life state must keep that state where `reset_knob_state` clears it, and a knob that is clean in the lab is not thereby clean on the console.
Any new default-off knob with state needs a console-path test (`tests/test_console_wave_reset.py` is the pattern).

**Next.** Two `swarm2` sessions with the same five knobs, judged on deaths and points on the waves ending in 9 against the 290 base waves of that kind, not on the mean wave (the effect is one or two waves over a game, below what 40 games resolve).

</details>

<details>
<summary><a id="net-correction"></a><b>Correction: console NET is not independent of the mean wave</b>; the Dec 3-4 round's "judge by NET" rule is withdrawn</summary>

**What was claimed.** The Dec 3-4 round said NET (score / 25,000 − deaths, per wave) hardly moves between 20-game sessions (−0.054 to −0.060) and that 40 against 60 games "resolves about 0.01 NET but only about 7 waves", so console comparisons would be judged on NET.

**Why that is wrong.** The console game starts with 3 men and grants one per 25,000 points, so a game that ends has lost 3 + floor(score / 25,000) men. That holds in 160 of 160 games. A session's NET is then (mean fractional men − 3) / mean wave, which is a function of the mean wave.
Over the 8 console sessions the correlation of NET with 1 / mean wave is −0.98, and the fit is NET = −2.34 / mean wave. NET looks steady because the mean wave is steady (40.5 to 43.1 in the five base sessions), not because it measures something the mean wave does not.
**Console NET and mean wave have the same resolution**, and "men lost per wave" is the mean wave turned upside down.

The Dec 6 and Dec 7 sessions show it: NET −0.074 and −0.072 are what a mean wave of 31-33 gives, and the pooled tick-fix NET of −0.006 against base is the same statement as −4.6 waves.

**What stays valid.** NET is independent of the mean wave in the lab's start-wave episodes, where the lives are fixed (9 per episode) and every episode plays the same wave. There it is still the right measure of lives bought minus lives lost, and the lab tables above use it.
For console sessions use the mean wave (40 games against our 100 cannot show a change smaller than about five waves) and counts tied to a mechanism, such as deaths by killer or by wave type, which do not depend on how long the game lasted.
The statements corrected in this document are marked "corrected Dec 7"; in `STATE_OF_PLAY.md` the same one is in section 00a.

</details>

<details>
<summary><a id="gruntorbit-round"></a>❌ <b>the operator's grunt-wave opening in the lab</b>: escape to the emptiest wall (2-2.6 more deaths a wave), circle the herd (worse than plain steering), leave hulks alone (no effect)</summary>

**The idea.** The operator opens the grunt waves by heading for the emptiest wall while shooting along the way, circling the herd once outside it, and leaving the hulks alone. Each part was built as a default-off knob in `engine/grunt_open.py` (build `b7b99b1`) and run on single-wave episodes
(`--start-wave` 19, 29 and 39, ACT 4, 300 episodes per cell, seed base 20261203, then a fresh seed 20261204; branch `lab/grunt-orbit`, merged at `c7e3685`). Results: `results/dec07/gruntorbit/` (`PROGRESS.md`, `full1_table.txt`, `fresh1_table.txt`, `natural_table.txt`).

| arm | knobs (all with ACT 4, ROM wave counter poked) |
|---|---|
| A0 | hulk no-fire: `FSM_HULK_NOFIRE=1 VSEARCH_FIREPLAN_HULK_R=0` |
| A | G2 ([above](#grunt-openings)) plus the two hulk knobs |
| B150, B200 | A plus `FSM_ORBIT=1` with `FSM_ORBIT_R=150` or `200`: once outside the ring, circle the grunt centroid at that standoff, hold the direction, hand back at 10 grunts or fewer |
| C | A plus `FSM_BREAKOUT=1 FSM_BREAKOUT_WALL=1 FSM_BREAKOUT_FIRE=2` plus the orbit at 150: run to the nearest empty wall with unconditional lane fire (`keep_fire`: the planner still picks the move but may not change the fire aim, because FIREPLAN and FIRE_ALT otherwise override the lane) |

**Results** (deaths saved per wave against base, positive = fewer deaths; [95%] where the interval excludes zero it is noted):

| arm | W19 | W29 | W39 | note |
|---|---|---|---|---|
| A0, seed 20261203 | +0.05 | +0.13 | +0.10 | all intervals include 0 |
| A0, fresh seed | +0.02 | +0.06 | +0.01 | all include 0 |
| A, seed 20261203 | +0.23 [+0.04, +0.43] | +0.21 [−0.02, +0.45] | +0.34 [+0.07, +0.61] | economy +0.12 / +0.13 / +0.26; rescues −0.64 / −0.60 / −0.42 per episode |
| A, fresh seed | +0.20 | +0.24 | +0.43 | all significant; economy +0.09 / +0.15 / +0.37 |
| B150 against base | −0.03 | −0.08 | −0.04 | worse than A by 0.23 / 0.32 / 0.41 deaths per wave |
| B200 against base | +0.12 | −0.01 | +0.02 | worse than A by 0.09 / 0.24 / 0.36 |
| C | −1.95 | −2.57 | −2.62 | i.e. that many MORE deaths per wave |

- **A0 (leave hulks alone) does nothing.** Hulks are the first thing in the fire lane on only 6.6% of the fire ticks on W19 and 8.1% on W29 (about 17 and 23 shots per episode), so there is little to save. Natural lab games at ACT 4, 327 paired: NET −0.0047 [−0.0106, +0.0008].
- **A (G2 plus the hulk knobs) is G2.** It saves 0.2-0.4 deaths on the single waves, pays about half of it back in rescues, and over natural lab games is neutral: 326 paired, NET −0.0003 [−0.0062, +0.0058] (G2 alone: −0.0011).
- **B (the orbit) loses.** It adds nothing against base and costs 0.1-0.4 deaths a wave against A, and 0.7-0.9 rescues per wave. The planner overrode the orbit move on 51-58% of orbit ticks (its own safety check refused the circling move).
- **C (wall escape) loses badly.** 10%, 22% and 29% of the episodes on W19, W29 and W39 did not clear the wave, the clear time rose by 7 to 8 s, and about 1.8 deaths per episode happen during the breakout itself: the bot cannot clear a lane fast enough while it is moving through it.
  The earlier committed breakout of the Dec 3-4 round lost the same way (0.3 to 1.0 more deaths a wave).
- Orbit and C arms had negative lives economy, so they were not run on natural games.

**Verdict.** The operator's opening is not shown to be wrong; it is shown not to work in the bot's hands. What a person actually does in the first ten seconds is not known from a description, which is why a `--simulate` recording of the operator playing by hand
(tag `human`) was the next step on this question; it was withdrawn on Dec 13 and replaced by [a video study of strong players](#video-study). All the knobs stay in the code, default off; the knobs-off identity was re-proved on 893 start-wave episodes, and 383 unit tests pass (`tests/test_behaviour_knobs.py` unchanged).

**Tooling.** `tools/mamelab/orbit_report.py` (paired per-cell report: deaths, economy, rescues, time to clear, mechanism counters, hulk shots) and the trace field `fh` (`docs/MAME_LAB.md`, section "Grunt-orbit lab").

</details>

### The Dec 13 round (console round 25, the wave-104 game, and what strong players do)

This is one round of work, written up as one group. The operator ran three 20-game console sessions on build `r24-20261207` (run from `C:\robotronai26`, knobs and build line confirmed in the console text and in `report.json`, no warnings):
gated swarm evasion twice (tag `swarm2`, Dec 10 and Dec 12, the five G2 knobs) and one plain session (tag `base5`, Dec 13, no knobs). It was the first time all three were run without `--visualize`.
What it adds up to: swarm evasion is closed on the console (it saves grunt deaths and loses them again in rescues, net zero); the typical game has not moved (median wave 40 in every session), but the top end is fatter than before and one `base5` game went past wave 100 (confirmed Dec 15),
which the bot's wave counter missed because the Xbox appears to show the wave number modulo 100 (fixed in build `r25-20261213`, commits `3b8b5a5` and `a11d9e9`, not yet verified on capture-card pixels); and the bot's own detector can read clean gameplay video, which gave the first measurements of how strong players open the grunt waves.
The next console test is plain sessions tagged `base6` ([§6](#6-whats-still-open); the operator's instructions are in the round 25 notes).

| Entry | Verdict |
|---|---|
| [The console batch: three sessions, no established change in the typical game](#console-round25) | ⚪ a fatter tail that may be luck; the knob and the build are not the cause |
| [The wave-104 game and the wave counter wrap](#wave-104-game) | the goal met, and a counter fix, `r25-20261213` |
| [Swarm evasion on the console: the verdict](#swarm2-verdict) | ⚪ net zero on the console, closed, default off |
| [What strong players do on a grunt wave (video study)](#video-study) | a finding: wall, distance from the pack, circling |
| [Wall circuit: the video measurements built into the bot](#wall-circuit) | ❌ the circuit works, the run to the wall kills; with G2's escape in front it only matches G2 |
| [Herd rollout planner: predict the herd, plan the first seconds](#herd-rollout) | ⚪ the model is accurate and fits the budget; the result matches G2 and does not beat it |

<details>
<summary><a id="console-round25"></a>⚪ <b>The console batch</b>: base5 46.0, swarm2 48.3 and 41.1, against 41.7 over 100 base games; median unchanged at 40</summary>

**What was run.** `swarm2` = `FSM_SWARM_EVADE=4 FSM_SWARM_EVADE_R=150 FSM_SWARM_EVADE_MODE=1 FSM_SWARM_EVADE_H=8 FSM_SWARM_EVADE_WAVE_NG=50` (Dec 10 and Dec 12), `base5` = no knobs (Dec 13), 20 games each, build `r24-20261207`, the operator's rig, all three without `--visualize`.

| batch | games | mean wave | median | best |
|---|---|---|---|---|
| base (all earlier sessions, current defaults) | 100 | 41.7 | 39 | 80 |
| `swarm2`, Dec 10 | 20 | 48.3 | 43.5 | 89 (and an 88) |
| `swarm2`, Dec 12 | 20 | 41.1 | 39.5 | 60 |
| `swarm2`, pooled | 40 | 44.7 | | 89 |
| `base5`, Dec 13 | 20 | 46.0 (45.8 as logged) | 40 | 104 (logged as 99, [below](#wave-104-game)) |

`base5` final waves as logged: 28 29 34 35 36 37 38 39 40 40 40 41 43 45 50 55 59 60 67 and one game logged as 99 whose true final wave is 104.

**Differences in mean wave** (game bootstrap, as logged; 95% interval in brackets):

| comparison | difference | p |
|---|---|---|
| `base5` against base | +4.0 [−2.7, +12.0] | 0.22 |
| `swarm2` (40 games) against base | +3.0 [−2.3, +8.7] | 0.24 |
| `swarm2` against `base5` | −1.0 [−9.6, +7.1] | 0.82 |
| all 60 no-`--visualize` games against base | +3.3 [−1.3, +8.0] | 0.15 |

The median did not move (40 against 39). Reaching wave 40: 57% of the 60 games against 41% of base, +16 points [0, +32], p = 0.07. Games reaching wave 80 or more: 3 of 60 against 1 of 160 earlier games (Fisher p = 0.06).

**Reading.** There is no established change in the typical game, and a fatter tail that may be luck: the intervals include zero, and 60 games can swing by more than the gap on their own. The three possible causes (luck, `--visualize` off, the rig's state) cannot be separated with this data.
**The knob and the build are ruled out as the cause**, because the no-knob session did as well as the swarm sessions (swarm2 against `base5` −1.0).

**Rig note.** The fast-capture state (decision tick about 61 ms against 57 ms, [the Dec 7 rig note](#tickfix-console)) is not caused by `--visualize`: the Dec 7 session, with visualize on, was already in it, and `swarm2` of Dec 12 stepped in and out of it within one session. The operator reports no updates, settings or hardware changes.
The planner's tick scale k is a snapshot with a sticky deadband: on Dec 12 `k_applied` was 0.919 while the true tick median gave about 0.87, so the planner was about 5% off all session. This is not fixed; the tick-fix result ([above](#tickfix-console)) says play is insensitive at that size.

</details>

<details>
<summary><a id="wave-104-game"></a><b>The wave-104 game and the wave counter wrap</b>: one <code>base5</code> game was logged as wave 99 and went past wave 100 (W104 by the trace count); the Xbox appears to show the wave modulo 100; reader and bookkeeper fixed in <code>r25-20261213</code></summary>

**What was seen.** `base5` game `1a2707c22c3`: the logged wave held 99 for about 175 s, in which the bot scored 140,325 points and lost about 12 men (about 12 deaths in that row).

**What it was.** Counting wave starts from the trace independently of the HUD (at least 17 consecutive ticks with 0-2 enemy boxes, then a full new set of enemies; the family reset as a second signal; validated on waves 90-99 of the same game, where it finds exactly 10 starts) gives five more waves after 99, in the order the ROM's cycle says they should come:
100 brain wave (26 brains, 29 family), 101 ordinary, 102 tank/hulk wave, 103 ordinary, 104 tank/hulk wave.

| wave | score at its start |
|---|---|
| 99 | 2,570,025 |
| 100 | 2,592,050 |
| 101 | 2,646,225 |
| 102 | 2,657,525 |
| 103 | 2,677,300 |
| 104 | 2,693,900 |
| game over | 2,710,350, 2311 s into the game |

Confidence from the trace alone was about 90%; that the game passed wave 100 was confirmed on 2026-12-15. There is no image proof: the 120-death picture cap was spent by game 19, and the one frame saved in the stretch, `wave_fail_2.png` at true wave 103, shows a single half-drawn glyph. No other game of 220 shows unaccounted wave starts.
**This is the first console game past wave 100, with knobs off and `--visualize` off.**

**Cause.** The Xbox 360 display appears to show the wave number modulo 100. In a public Xbox 360 run to wave 100 the number is two glyphs wide through wave 99 and one glyph wide after it, never three, and all six `wave_fail` frames show one glyph in the ones cell.
Not conclusive: no readable "0" has been seen. The old reader dropped the 0 and the forward-only bookkeeper ignored the small values 1-4 as going backward, so the count stayed at 99.

**The fix** (commits `3b8b5a5` and `a11d9e9`, `BUILD_ID = "r25-20261213"`):

1. The reader no longer returns a truncated prefix when a glyph is below threshold; it returns `None`.
2. The ink threshold is taken from the digit area (x < 605) instead of the whole strip, which the bright WAVE label dominated. Over all 79,796 saved console frames with a known wave, 89 reads changed: 87 to the true value, 0 away from it, 2 other (half-drawn intro frames: one 1 → None, one None → 7 on a wave-9 frame). Score and lives reads are unchanged.
3. A wrap-aware bookkeeper: from an accepted wave % 100 of 95 or more, six agreeing reads of 0-5 count as a wrap into the next hundred and later small reads are offset; true three-digit reads are still accepted directly; a "1" after a wrap counts as a new game only if the score is under 10,000. The console prints `[hud] wave counter wrapped: showing R, counting W`.
4. A safety net: rejected reads are counted and printed (`[hud] REJECTED wave read`, rate-limited), and raw reads go to `hud_waves_raw.jsonl` whenever the accepted wave is 90 or more or a read is rejected.
5. Proof frames in `<session>/deep/`: 2.5 s into each accepted wave of 90 or more, the first accepted wave of 100 or more, and the final and game-over frames of games reaching 80; at most 400 per session; `deep_frames` in `report.json`.

Nothing under `engine/` or in `brain.py` changed; the golden-hash test is untouched; 414 unit tests pass. **The three-digit and wrap behaviour is not yet verified on capture-card pixels;** the next deep console game will settle it (and show what the screen really shows after 99).

</details>

<details>
<summary><a id="swarm2-verdict"></a>⚪ <b>Swarm evasion on the console: the verdict</b>: the latch fix worked; grunt deaths fell by a third of a man a wave and rescues fell by more than a man a wave; net men zero; closed, default off</summary>

**The fix worked.** Replaying the logged frames of both sessions with the console's resets: the latch was set on 0 of 440,760 ordinary and brain-wave ticks; evasion acted on 47-52% of the ticks of waves ending in 9; no wave above 40 opens the gate wrongly; rescues on ordinary waves 11-40 are back to 4.28 against 4.32 for base. The [Dec 7 session](#swarm-latch-bug) is the one this fixes.

**The pre-declared test**, on the waves ending in 9 from wave 11 on, `swarm2` (127 waves) against base (290 waves), difference per wave:

| measure | `swarm2` minus base |
|---|---|
| deaths | −0.12 [−0.30, +0.07] |
| deaths to grunts | −0.32 [−0.48, −0.14] |
| points | −2,817 [−4,214, −1,390] |
| rescues | −1.18 [−1.55, −0.78] |
| **net men** (lives earned minus lives lost) | **+0.00 [−0.19, +0.20]** |

Against `base5` instead of the 290 base waves: deaths +0.02, rescues −1.74, net men −0.22 [−0.62, +0.22].
This is the lab's result again ([the Dec 3-4 round](#grunt-openings), [the Dec 7 round](#gruntorbit-round)): evasion saves grunt deaths and gives them back in rescues. **Closed: net zero on the console.** The knobs stay in the code, default off.

</details>

<details>
<summary><a id="video-study"></a><b>What strong players do on a grunt wave</b>: the bot's detector can read clean gameplay video; 19 openings by strong players measured against the bot's own; two lab arms built on it ([the wall circuit](#wall-circuit), [the herd rollout](#herd-rollout)) did not beat swarm evasion</summary>

**Who the player is.** The earlier request for a `--simulate --tag human` session was based on a wrong assumption and is withdrawn; the video route replaces it.

**What experts say** (web guides and the ROM disassembly): go to a wall, run straight orthogonal lines, circle the playfield to bunch the grunts, fire back at the pack. From the ROM: grunts step 4 px in x and y at once (about 1.41 times faster diagonally); the step delay is multiplied by 0.875 per grunt killed (the herd is at top speed after about 8-10 kills);
the player can have at most 4 shots in flight; the fire direction must be held for 2 polls.

**Can the bot's detector read videos?** On clean gameplay video at 720p or better, mapped to the console layout, yes: grunt counts at wave start 60 / 69 / 76 / 80 against the true 60 / 70 / 75 / 80, and the player is found on 79-92% of ticks. One filter was needed (drop Player boxes outside the arena; the HUD digit is sometimes boxed as a Player).
It cannot read phone or camera recordings of a screen or 320x240 footage, and 480p needs manual help. Tools and outputs: `~/robotron_box/video_study/` (`scripts/`, `out/table_main.md`).

**What it measured.** 19 grunt-wave openings by strong players (16 of them on waves 19 and later), against the bot's own openings on the same measures:

| in the opening of a grunt wave | the bot | strong players |
|---|---|---|
| on a wall at 5 s | 52% | 80-100% |
| ticks within 50 px of a wall | 9% | 36-52% |
| net displacement in the first 3 s | about 90 px | about 190 px |
| distance to the grunt centroid at 5 s | 166 px | about 250 px |
| angular travel (circling) after 5 s | 93° | about 165° |
| kills per second | 7.9 | 5-6 |
| fire-direction changes per second | 16.5 (commanded) | about 5 (inferred) |
| lost a man within 10 s | 79% | 0% on clean video (probably a highlights reel), 44% on the other source |

Humans do **not** head for the emptiest sector (29-38% of headings, against 25% by chance), so the "emptiest wall" part of the opening that was [built and lost](#gruntorbit-round) is not what strong players do. What they do is reach a wall, stay far from the middle of the pack, and go round it, while killing grunts more slowly than the bot.
**Caveats:** small n; one source is probably curated (hence the 0% deaths); deaths are inferred from video, not read from a HUD.

**What was built on it.** Two lab arms, both on single grunt waves and both lost or tied: [the wall circuit](#wall-circuit) (the measurements built directly) and [the herd rollout planner](#herd-rollout) (a model of the herd to plan the first seconds). Neither is in the current build.

</details>

<details>
<summary><a id="wall-circuit"></a>❌ <b>Wall circuit</b>: the video measurements built into the bot; the circuit is safe, the run to the wall costs 0.1-0.6 more deaths a wave, and with G2's escape in front it only matches G2</summary>

**The idea.** Build what the [video study](#video-study) measured: go to the top or bottom wall, run along it, circle the herd at about 250 px, fire steadily. Branch `lab/grunt-wall` (head `ac32ace`; `engine/wall_circuit.py`, knobs `FSM_WALLC*`; tools `tools/mamelab/opening_measures.py` and `human_metrics.py`, which put the video measures on lab traces). Start-wave episodes W9/W19/W29/W39, ACT 4, 300 episodes per cell, seed 20261203, then a fresh seed 20261204.
"Deaths saved" is base minus arm, positive is better. The reference is G2 plus the hulk no-fire knobs (`FSM_SWARM_EVADE=4 _R=150 _MODE=1 _H=8 _WAVE_NG=50`), which saves +0.23 / +0.21 / +0.34 on W19/29/39 and 0.00 on W9 ([the Dec 7 round](#gruntorbit-round), arm A).

| arm | what it does | W19 | W29 | W39 |
|---|---|---|---|---|
| W0 | run to the wall, then the circuit, stock fire | −0.10 | −0.23 | −0.57 [−0.86, −0.28] |
| W13 | heading held against the clearance planner, steady fire (reproduces the human movement shape) | −2.26 | −3.14 | −3.38 |
| W15 | G2's escape first, then the circuit | +0.29 [+0.08, +0.49] | +0.18 [−0.04, +0.40] | +0.42 [+0.16, +0.70] |
| W15, fresh seed | | +0.16 | +0.26 | +0.40 |
| W15 against G2, paired | | +0.04 | −0.05 | +0.03 |

W15 saves 0.00 on W9. Natural lab games at ACT 4 (327 pairs), W15: NET −0.0015 [−0.0070, +0.0037] (G2: −0.0003).

- **The run to the wall is the blocker.** In W0, 38% of the W19 deaths happen in the run, all in the open field, about 183 px from the wall, 2.4 s after the spawn, with a grunt in front in 71%. The grunts are static for the first 17 ticks (1.1 s), then move about 4.3 px a tick against the player's 9.5 (13 diagonally). The clearance planner vetoes 47-54% of the run ticks, so the heading changes on most ticks.
- **Moving like a human kills.** W13 reproduces the human shape (net 263 px in 3 s, net/path 0.74, against 187-192 px and 0.45-0.61 for humans) and loses 2.3-3.4 deaths a wave; it clears only 91 / 75 / 56% of the episodes (W19/29/39), and 92% die within 10 s. Limiting the planner's turn is as bad (W19 −1.96 and −1.49). A start delay of 30 or 45 ticks is neutral.
- **The circuit itself is safe.** 16 circuit deaths per 100 episodes (4,470 circuit ticks), against 110 in G2's escape ticks. But it lasts only 47 ticks per start (the wall is lost or the standoff is reached), and tuning its gap, standoff and fire hold changes nothing.
- **Steady fire changes nothing** (W10: −0.06 / −0.39). Suppressing FIREPLAN and FIRE_ALT costs 0.8-1.0 deaths a wave: the bot's fast fire matters.

Opening measures on W19 (stock / G2 / W0 / W13 / strong players): lost a man within 10 s 86% / 75% / 79% / 92% / 0-44%; ticks within 50 px of a wall 5% / 20% / 25% / 26% / 36-52%; distance to the centroid at 5 s 166 / 194 / 275 / 260 / 250-255 px; circling after 5 s 73 / 54 / 62 / 100 / 164-167°.
The bot can be made to look like the humans on the position measures, and it then dies more, not less.

**Verdict.** Lost. The circuit works; the run to the wall is the blocker, and the only version that wins (W15) wins because of G2's escape, not the circuit (paired against G2 +0.04 / −0.05 / +0.03, no difference; rescues 0.5-0.8 an episode lower than base, as for G2).
Knobs-off identity: 40 of 40 W19 and 39 of 39 W39 episodes identical; 433 unit tests pass. Merged to main default-off on 2026-12-15 (`r26-20261215`). Results: `~/Code/robotron_data/mamelab/results/dec13/gruntwall/` (`PROGRESS.md`); `docs/MAME_LAB.md` has a section.

</details>

<details>
<summary><a id="herd-rollout"></a>⚪ <b>Herd rollout planner</b>: a model of the herd from the ROM rule predicts to 11-14 px at 30-40 ticks and fits the budget (2.5 ms); the result matches G2 (+0.2 to +0.4 deaths a wave) and does not beat it</summary>

**The idea.** If the first seconds of a grunt wave are lost because the bot cannot see far enough ahead, give it a model of the herd and let it plan 40 ticks. Branch `lab/grunt-rollout` (head `4b64382`, on top of `lab/grunt-wall`; `engine/herd_model.py`, `engine/herd_rollout.py`, knobs `FSM_ROLLOUT_*` and `FSM_WALLC_RUN=2/3`; tools `tools/mamelab/herd_validate.py` and `rollout_bench.py`). Same cells, seeds and reference as [the wall circuit](#wall-circuit).

**The model** is the ROM grunt rule (robomame.asm `$39CD-$3A2B`, `$3A96`): each grunt steps 4 ROM px in x and y toward the player on its own countdown, and the delay is multiplied by 224/256 per grunt killed.

| measure | model | static herd |
|---|---|---|
| position error at +30 ticks, median / p90 | 11 / 26 px | 40 / 67 px |
| position error at +40 ticks, median / p90 | 14 / 28 px | 79 / 105 px |
| centroid error | 2-4 px median | |

Move probability per tick: 0.05 with no kills, 0.08 after 1-2, 0.22 after 6-9, about 0.29 after 15 or more. **The speed-up is driven by kills; there is no time ramp at the spawn.** Compute (beam 8, depth 8, 3-tick macro-moves): median 2.2-2.5 ms, p95 2.5-2.6 ms, max 3.4 ms a decision on one core, planner only. It fits the console budget.

**Results** (deaths saved against base, 300 episodes, seed 20261203; `[95%]` where given):

| arm | W9 | W19 | W29 | W39 |
|---|---|---|---|---|
| R19: G2's escape, rollout plays the first 40 ticks, then the circuit | +0.17 [+0.03, +0.31] | +0.39 [+0.21, +0.58] | +0.26 [+0.03, +0.49] | +0.32 [+0.07, +0.57] |
| R19, fresh seed | +0.10 | +0.23 | +0.48 | +0.39 |
| R19 against G2, paired | +0.17 | +0.12 | +0.05 | −0.06 |
| R12: rollout for the whole wave, then the circuit | −0.01 | +0.29 | +0.35 | +0.44 |

R19's rescues are 0.54-0.67 an episode lower than base (G2's loss, again). R12 fails W9 (economy −0.15). Natural lab games at ACT 4 (327 pairs), R19: NET +0.0014 [−0.0038, +0.0065]; deaths per wave on the waves ending in 9 −0.13 [−0.25, −0.01] (1.63 to 1.50).
Died within 10 s on W19: stock 86%, G2 76%, R19 70%, R12 66% (strong players 0-44%); on W29: 92 / 89 / 78 / 80%.

**Why it stops there.**
- In 35 of 40 run-phase deaths the planner never saw an unavoidable contact, because it credited the bot's laser with the kill. In the lab the laser is slower than the model: with stock fire, the nearest in-lane grunt at 0-60 px is gone after 3 ticks 54% of the time (14% after 1 tick), and at 60-120 px 56% (31% after 1 tick). With no kill credit the planner sees the contact 3 or more ticks ahead in 60% of the cases, 8 or more in 45% (median 5.5 ticks).
- Slower or shorter-range kill credit did not help: −0.15 to +0.09 on W19. Planning with the kill-driven speed-up: +0.01. Holding fire below 10 kills: −0.29. A fire-held dash of 40 ticks then G2: +0.26, the same as every other hybrid (rollout for 16 / 25 / 40 / 60 ticks: +0.26 / +0.28 / +0.39 / +0.27 on W19; G2 +0.23).
- After the hand-back, 76% of the deaths are enforcer bullets at about 11 s. Blinding the clearance planner to grunts costs about 0.1 deaths; a stronger wall pull changes nothing.

**Verdict.** Matches G2, does not beat it; the same 0.4-0.7 rescue loss; the whole-game result is null. **Not worth a console test.** Knobs-off identity: 40 of 40 W19 and 40 of 40 W39 episodes identical; 452 unit tests pass. Merged to main default-off on 2026-12-15 (`r26-20261215`).
Results: `~/Code/robotron_data/mamelab/results/dec13/gruntrollout/` (`PROGRESS.md`).

**What the two arms say together.** Five different grunt-wave openings (breakout, swarm evasion G2, orbit, wall circuit, herd rollout) end in the same place: 0.2-0.4 deaths saved per grunt wave, paid for in rescues, null over whole games, and net zero on the console for G2. The binding limit looks like firepower in the opening seconds, not prediction or path choice.

</details>

### The Dec 23 round (five target-choice knobs, lab only)

Five default-off knobs for choices the bot makes about what to walk to and what to walk around, each tested in the MAME lab
(package brain, ACT 4, paired seeds, `LAB_ELEC_CENTRE=1` on both arms). The plan was written before any run: one-wave
screens (300 episodes a wave), the better of two settings to 900 whole games per arm against one common base, and every
arm with a positive point estimate again on fresh seeds. **The fresh-seed number is the estimate.** No arm was confirmed
on that first pass (fresh-seed interval above zero), so no combination was run; the hulk knob then got one larger
pre-registered deciding run and passed. NET is lives gained
(score / 25000) minus lives lost, per wave, W5-25. All five knobs off is bit-identical to the previous build (20 of 20
natural games, and 20 of 20 again with the lab's electrode-centre shift on). No console session has run any of them;
the console loop passes them the wave number since `r27-20261223` (only while the HUD reads agree with it).

| Entry | Verdict |
|---|---|
| [Electrode size by wave](#dec23-electrode) | ⚪ electrode deaths on waves 10-40 nearly halve; NET +0.012 [-0.015, +0.039] there and -0.006 over whole games |
| [Stay out of hulk pairs](#dec23-hulk) | ✅ lab (ACT 4): NET +0.022 [+0.013, +0.031] a wave over 2,903 pairs, nothing at ACT 8; default off, not yet on the console |
| [Head for the family group](#dec23-family) | ⚪ -0.001, no gain |
| [Hunt spawners before the last civilians](#dec23-focus) | ❌ NET -0.017 on fresh seeds |
| [Leave the brains' Mikey for last](#dec23-mikey) | ⚪ +0.003, not confirmed |

<details>
<summary><a id="dec23-electrode"></a>⚪ <b>Electrode size by wave</b> (<code>FSM_ELEC_EXTENTS</code>): waves 10, 20, ... have an electrode twice as wide; telling the bot nearly halves electrode deaths there, and NET does not clearly move</summary>

**The idea.** The ROM picks the electrode picture from the wave number (table at `$2A5F`): on waves 10, 20, ... it is 18x7
pixels instead of at most 10x10. The bot treated every electrode as a point of one size, reported from its top-left side,
so the wide one sat 4 ROM px left of where the bot believed it. The knob moves it to its centre and counts the part beyond
10x9 as solid, in the planner and in the FSM's flee distance.

**The first test was wrong.** It assumed the console detector reports sprite centres (`LAB_ELEC_CENTRE=1`) and only widened
the electrode: screens +0.016 [-0.052, +0.085] (k=1) and -0.009 [-0.081, +0.059] (k=1.5), whole games -0.000
[-0.014, +0.014]. On real frames the detector's box is anchored to the sprite's left edge and top, as the lab's positions
are, and it finds 817 of 818 wide electrodes (an earlier note here said 60%: a matching error).

**Rerun** (moved and widened, k=1, lab positions as they are, unseen seeds, plan written first):

| arm - base | waves 10/20/30/40 (7,993 pairs) | whole games (903 pairs) |
|---|---|---|
| NET / wave | +0.012 [-0.015, +0.039] | -0.006 [-0.020, +0.009] |
| electrode deaths | -0.037 [-0.044, -0.030] an episode (0.078 to 0.042) | -0.068 [-0.122, -0.014] a game (0.36 to 0.29) |
| all deaths | -0.029 [-0.052, -0.006] an episode | +0.005 [-0.008, +0.018] a wave |
| rescues | -0.09 [-0.17, -0.02] an episode | +0.02 [-0.04, +0.09] a wave |

**Verdict.** It works as built, on a cause of death too small to show in NET: electrodes are about 4% of the deaths on
these waves, one wave in ten. Default off. No console session has run it. Details:
[MAME_LAB.md](docs/MAME_LAB.md).

</details>

<details>
<summary><a id="dec23-hulk"></a>✅ <b>Stay out of hulk pairs</b> (<code>FSM_HULK_CLUSTER</code>, <code>_FAM</code>): NET +0.022 a wave and about 0.8 of a wave deeper in the lab; default off, waiting for a console session</summary>

**The idea.** Do not walk to within 70 px of two or more hulks when another heading is as safe, and (`_FAM`) do not go after
family whose straight path runs into such a pair.

| setting | one-wave screens (W8/14/27/34, 1,200 pairs) | whole games | fresh seeds |
|---|---|---|---|
| veto only | +0.046 [-0.025, +0.117] | not run | |
| veto + family drop | +0.073 [-0.002, +0.151] | +0.032 [+0.017, +0.047] (941) | +0.009 [-0.006, +0.024] (892) |

**Deciding run** (written down before it was run: veto + family drop, whole games, unused seeds, ACT 4, no extensions).
The estimate is the pool of the two runs that did not select the arm; the first whole-game run is left out.

| arm - base | deciding run (2,011 pairs) | **estimate: fresh + deciding (2,903 pairs)** |
|---|---|---|
| NET / wave | +0.028 [+0.017, +0.039] | **+0.022 [+0.013, +0.031]** |
| deaths / wave | -0.032 [-0.041, -0.023] | -0.028 [-0.035, -0.021] (base 1.10) |
| rescues / wave | +0.00 [-0.04, +0.05] | -0.01 [-0.05, +0.02] (base 7.78) |
| score / game | +19,800 [+9,900, +30,000] | +14,700 [+6,400, +22,900] (base 388,700) |
| mean max wave (cap 26) | +0.96 [+0.57, +1.36] | +0.76 [+0.44, +1.08] (base 18.2) |

Score a wave falls slightly (-145 [-267, -23], 0.6%); games score more because they last longer.

**Second latency setting** (ACT 8, 608 pairs, do-no-harm check only; every other run was ACT 4): NET -0.000
[-0.017, +0.016], deaths -0.002 [-0.019, +0.014], mean max wave +0.17 [-0.36, +0.73]. No harm, and no gain shows at
ACT 8. ACT 8 is a harsher lab than the console and ACT 4 matches the console's wave numbers better
([MAME_LAB.md](docs/MAME_LAB.md)), but which of the two answers for the console is not settled.

**On real console input** (308,894 ticks replayed from two December sessions, knob off and on; a replay cannot measure
deaths). The move changes on 4.8% of ticks: 10.7% when a spot within 70 px of two hulks lies within 150 px of the player
(41% of ticks), 0.74% otherwise, never with no hulk on screen. 70% of the changes come from the family drop alone, which
hides at least one family member on 26% of ticks; the heading veto acts on 1.5%. Back-and-forth does not increase
(reversals 7.1% off, 6.6% on) and no new stalls show.
Brain time per tick on an idle desktop goes from a median 0.84 to 0.92 ms (p99 1.50 to 1.65;
the control loop is about 57 ms, and the console PC is a different machine).

**Verdict.** A small gain, confirmed in the lab at ACT 4 and absent at ACT 8. It is not a default: it has not run on the
console, where hulk positions come from the detector and most of its changed moves come from dropping family, not from the
heading veto.

</details>

<details>
<summary><a id="dec23-family"></a>⚪ <b>Head for the family group</b> (<code>FSM_FAM_CLUSTER</code>): prefer 3 or more family within 100 px over a lone nearer one; no gain</summary>

**The idea.** When a group is at most 1.5 times as far as the nearest family member, go to the group (with hysteresis).

| setting | one-wave screens | whole games (899) |
|---|---|---|
| brain waves only | +0.029 [-0.041, +0.099] (W5/25/35) | not run |
| all waves | +0.039 [-0.018, +0.093] (W5/14/25/27/35) | -0.001 [-0.016, +0.014] |

It redirects often (some 500 ticks a game). Rescues a wave +0.05 [-0.01, +0.12], deaths a wave +0.010 [-0.003, +0.022].
The sizing study's upper bound (0.05 NET if every lost group member were saved) does not turn into anything: the bot
collects about as many as before.

</details>

<details>
<summary><a id="dec23-focus"></a>❌ <b>Hunt spawners before the last civilians</b> (<code>FSM_ENDGAME_FOCUS</code>): fewer deaths, many fewer rescues, NET -0.017 on fresh seeds</summary>

**The idea.** With at most 2 civilians and at most N killables left, walk to the nearest sphereoid, quark, tank or brain and
shoot it instead of fetching far civilians.

| setting | one-wave screens (W7/17/25/34, 1,200 pairs) | whole games (899) | fresh seeds |
|---|---|---|---|
| N=6 | +0.022 [-0.014, +0.060] | +0.004 [-0.011, +0.021] | **-0.017 [-0.031, -0.002]** (897) |
| N=12 | +0.004 [-0.040, +0.048] | not run | |

Whole games, N=6: deaths a wave -0.026 [-0.039, -0.013], rescues a wave -0.20 [-0.27, -0.13], mean max wave -0.45 [-1.04, +0.14].
Fresh seeds: deaths a wave -0.021 [-0.034, -0.009], rescues a wave -0.30 [-0.37, -0.24], mean max wave -0.56 [-1.16, +0.06].
The lives saved are paid back, and more, in rescue points: the same trade the other endgame and swarm ideas made.
**Verdict.** Closed.

</details>

<details>
<summary><a id="dec23-mikey"></a>⚪ <b>Leave the brains' Mikey for last</b> (<code>FSM_MIKEY_LAST</code>): the identification works where there is one Mikey, and the gain is too small to see</summary>

**The idea.** At the start of a brain wave every brain targets the first slot of the family list (`$B354`), a Mikey (asm
`$1B95`). Collect the others while they walk to him. Vision cannot read the list, so the bot takes a lone Mikey among other
family at the wave start, or else the Mikey most brains are moving toward.

**Identification**, checked against RAM: waves 5 and 25 (one Mikey) 31,316 ticks right and none wrong. Wave 35 (25 Mikeys)
38% right: the brains' 8-way steps do not single one out. Wave 30 has no Mikey (all Daddies), so the knob never acts there.

| setting | one-wave screens (W5/25/35, 900 pairs) | whole games (899) | fresh seeds (900) |
|---|---|---|---|
| any brain on screen | -0.010 [-0.042, +0.023] | +0.006 [-0.006, +0.018] | +0.003 [-0.009, +0.015] |
| 5 or more brains | -0.013 [-0.044, +0.019] | not run | |

Deaths and rescues do not move (fresh: -0.004 and +0.007 a wave).

</details>

Raw results: `~/Code/robotron_data/mamelab/results/dec23/`; the plan and analysis scripts are in
`~/robotron_box/analysis_dec23/lab/`. On the console `FSM_ELEC_EXTENTS`, `FSM_MIKEY_LAST` and `FSM_FAM_CLUSTER=1` use the
HUD wave number, which the game loop passes to the brain (`harness.console_knob_resets`); it passes "unknown", which
leaves them off, whenever the latest wave read disagrees with the bookkeeper's wave or a game over is showing.

### The overall approach

<details>
<summary><a id="hand-written-bots"></a>❌ <b>Hand-written bots (force fields, goal planners)</b>: best wave 7, March 2026</summary>

Three bots on the Xbox emulator, all reading the game's memory:

- **brain2, force fields:** every enemy pushes the bot away, civilians pull it
  in, walls push it off, and it's pulled toward the center. It also had a
  circling mode. Result: average wave 4.7, best wave 7, over 30 games.
  Documented failures: opposing forces cancel so the bot jitters in place, and
  it got stuck bouncing between a wall and a civilian.
- **brain3, goal-directed:** locks one target at a time, with **spawners ranked
  first**, and blends a **circling orbit into every move** ("orbit, don't
  flee"). Best wave 7.
- **brain4, grid blend:** best wave 5.

**Why they were replaced:** the rule-based bot developed on MAME reached wave 19
to 22 on the same game on its first day.

**Worth knowing:** two of the most common suggestions today, circling and killing
spawners first, were brain3's founding design rules.

</details>

<details>
<summary><a id="early-expert-fsm"></a>❌ <b>Early "expert" rule bot on our first simulator</b>: superseded when we moved to MAME</summary>

Before June 2026 the bot was developed on a custom simulator. Version 1 used
human-expert tactics: circle the edges, spawners first, dodge projectiles,
collect family when safe, kite. It reached about level 1. Six rounds of
death-analysis fixes followed (spawner priority boost, shooter priority, wall
avoidance when bullets are near, an "escape corridor" mode that flees before the
bot is boxed in). It reached level 18 once, averaging 6.7.

In June 2026 we moved to MAME, which runs the real arcade code, because the
simulator didn't match the real game closely enough. Its numbers don't carry
over. Each of its ideas was re-tested later on MAME or video. See the entries on
[circling](#circle-the-field-kiting), [spawners](#shoot-spawners-first),
[walls](#stay-away-from-the-walls) and
[escape routes](#keep-an-escape-route-open).

</details>

<details>
<summary><a id="learned-policies-rl-and-imitation"></a>❌ <b>Learned policies (reinforcement and imitation learning)</b>: ~20 variants, best ≈ 9.4 vs the rule bot's 12.6</summary>

In June 2026 we spent weeks trying to *learn* a player on MAME instead of writing
rules. Mean or median wave reached, each started from wave 1:

| Approach | Result |
|---|---|
| Reinforcement learning (RL) from scratch | median 3 |
| RL + reward shaping (aim, evasion, hulk-aim bonuses) | median 3, mean 3.2 |
| Image-grid inputs (24×36 and 48×72) | median 3 |
| Curriculum (start training in deep waves) | median 3 |
| Memory (LSTM) network | median 3 |
| Copy the rule bot (behavior cloning) | median 2 |
| Copy with corrections (DAgger), scaled up | median 3 → 8 |
| Attention network | median 1–2 |
| Copy the rule bot, then RL on top ("anchored RL") | **mean 9.41** (best, 100 games) |
| RL that may override the rule bot ("residual"), 3 versions | 5.3 / 7.3 / 9.35 |
| Copy the later W100 champion | 6.1–6.5 |
| **The rule bot itself** (same time, same game) | **12.6** |

**Why it failed (measured):** a network copies the rule bot's choices only about
80% of the time. In Robotron the other 20% are fatal. Better teachers made no
difference: a 12.7-wave teacher and a 14.3-wave teacher both produced about a
9.4-wave student. Copying the W100 champion did *worse*, because its behavior is
harder to imitate.

**We'd reopen it for** a fundamentally different setup, not another variant of
these. See [§6](#6-whats-still-open).

</details>

<details>
<summary><a id="evolved-rule-bot"></a>✅ <b>Rule-based bot with evolved constants</b>: the core of today's bot</summary>

A hand-written rule set (how far to run from each enemy type, what to shoot
first, when to go for a rescue) with about 20–25 numeric constants. The constants
were found by evolution: try many variations, keep the best. See
[evolve the constants](#evolve-the-constants) for how that went.

On MAME this bot reached a mean of 12.6 in June, and with the planner and fixes
below, a mean of 174 by July 3. It's the brain in every version today.

</details>

<details>
<summary><a id="search-with-save-states"></a>❌ <b>Look-ahead by replaying the emulator (save / try / restore)</b>: not possible on MAME</summary>

**The idea.** Before each move, save the game, try each of the 8 directions a few
steps ahead, restore, and pick the best.

**What happened.** Play collapsed from wave 13 to wave 4, **even with the choice
switched off**. So the damage came from the saving and restoring itself.

**Why (measured).** MAME's save-states aren't exact for this game. Restore and
replay the same inputs, and the game drifts apart within 4 steps. Every trial run
corrupted the real game. An earlier short look-ahead version also played at wave
3–4, because over a one-second horizon every move looks equally survivable, so it
just chased points.

</details>

<details>
<summary><a id="learned-danger-model"></a>⚪ <b>Learned danger model + one-step prediction</b>: tied with the rule bot</summary>

We trained a network to predict "how soon will I die from here" (correlation
0.956 with the truth). Then we simulated each of the 8 moves one step ahead in
Python, with no emulator replay, and took the safest when the rule bot's choice
looked dangerous.

**Result, 100 paired games:** 12.32 vs 12.19 for the rule bot, 44 wins vs 42
losses. A tie. It had looked like **+1.05 waves at 40 games**; that was luck in
which games were sampled.

It led directly to the next entry, which did win.

</details>

<details>
<summary><a id="clearance-planner"></a>✅ <b>Minimal-deviation dodge planner ("clearance search")</b>: +2.57 waves, the planner we ship</summary>

**What it does.** Every decision, it projects 6 steps ahead in each of 8
directions, with chasing enemies re-aiming at where the player will be. If the
rule bot's chosen direction ends up too close to something, it **switches to the
safe direction closest to what the rule bot wanted**. Otherwise it leaves the rule
bot alone.

**Result (June 30, MAME, 100 games):** 15.21 vs 12.64, winning 66% of paired
games. It was the first method to beat the hand-written rules. The danger
threshold turned out not to matter much (14, 18 and 24 all won by 2.6–3.1).

**The key detail:** an aggressive version that always picks the *most open*
direction **lost 2.71 waves**. The planner wins because it changes as little as
possible. It keeps the rule bot's kills and rescues and only steps in to avoid a
predicted death. This is also the measured answer to
["run toward open space"](#head-for-the-most-open-space).

</details>

<details>
<summary><a id="look-further-ahead"></a>❌ <b>Look further ahead (longer planning horizon)</b>: every length tried was worse than 6 steps</summary>

| Test | Result |
|---|---|
| MAME, June: 8 steps / 10 steps vs 6 steps | +1.27 / +1.67 over the rule bot, vs +2.57 for 6 steps |
| MAME, July (with exact enemy physics): 10 / 14 steps | **−4.7 / −5.7 waves** |
| Video, July: 8 steps | harmful: score −1,280/wave, worst early-wave life drain measured |
| Farm, Sept: 4 / 8 steps | flat |

**Likely why.** On MAME, longer horizons make the planner step in more often, and
every extra intervention costs kills and rescues. On video, speed estimates are
slightly noisy, and projecting them 8 steps ahead produces wrong predictions that
the planner then dodges. **Rule since July: never raise the horizon on video.**

</details>

<details>
<summary><a id="exact-enemy-physics"></a>⚪ <b>Exact enemy physics (from the game's disassembly) in the planner</b>: no gain, kept because it's correct</summary>

We rebuilt the planner's model of each enemy from the game's own code: tank
shells bounce, cruise missiles home, brains chase humans rather than the player,
and so on.

**Result:** +0.16 waves (range −1.9 to +2.3) over 97 paired games. A tie. It stays
on because it's the true behavior and costs nothing.

**Found alongside it:** a bug in how enemy types were labeled. Fixing it raised
the same bot from a mean of **15.2 to 22.7 waves**, one of the largest single
jumps in the project.

</details>

### Movement, dodging and positioning

<details>
<summary><a id="circle-the-field-kiting"></a>❌ <b>Circle the field (kiting)</b>: 5 separate attempts since March, all worse or no effect</summary>

**The idea.** Good human players keep moving in a loop, pulling enemies into a
line behind them.

| When | Version | Result |
|---|---|---|
| Mar | brain2 circling mode; brain3 blended an orbit into every move | best wave 7; replaced ([details](#hand-written-bots)) |
| Early sim | "Edge circling" in the first expert bot | level ≈ 1 ([details](#early-expert-fsm)) |
| Jul 4, MAME | Tangential orbit around mobs, with a keep-out spiral and wall flip, tested at three delay levels | **−0.9 / −1.9 / −5.1 waves**; in deep waves, deaths/wave 1.06 vs 1.00 and games surviving to the cap 40% vs 61% |
| Sep 5, farm | Kite 1: circle the arena when idle | NET **−0.035**: same deaths, less score |
| Sep 5, farm | Kite 2: circle by default, planner dodges | 144 games: **+0.036** → 576 games: **−0.011** (range −0.031 to +0.010). Noise. |
| Sep 5, video | Kite 2 on Xenia (default, then tuned) | default version aborted (worse); tuned: deaths 1.112 vs 1.142 (p=0.60), NET +0.014 vs −0.002. No effect. |
| Sep 5, farm | Kite 3: orbit the middle of the enemy pack | NET **−0.074** |

**Why we rejected it.** Circling costs *score*: kite 1 died just as often and
simply earned less. In deep waves on MAME, orbiting *raised* the death rate. The
bot's existing flee + [hulk steering](#hulk-handling) + planner already handles
mobs better than circling does.

**Note:** the video record of W55 came from a kite-arm game. One game proves
nothing; the full test showed no effect.

**We'd reopen it for** a variant that doesn't cost score, e.g. circling *through*
civilians instead of around the edge.

</details>

<details>
<summary><a id="stay-away-from-the-walls"></a>❌ <b>Stay away from the walls</b>: worse; walls are where the bot dies, not why</summary>

**The idea.** A very convincing one: **56% of video deaths happen within 50 px of
a wall**, and 35% happen with 2 or fewer open directions.

**What we tried:**
- Wall repulsion in the March force-field bot (replaced).
- Wall avoidance when bullets are near, on the early simulator (mixed).
- **Edge deflection** (turn along the wall instead of into it): MAME June, −0.40
  waves over 100 paired games; farm September, −0.015 (no effect). See
  [edge deflection](#edge-deflection).
- **Wall repulsion in the planner** (September): strongly negative. **Caveat:**
  that screen ran on a farm build later found to have rescue-seeking accidentally
  switched off, and it was never re-run after the fix. This one is cheap to
  repeat (see [§6](#6-whats-still-open)).
- Indirect evidence: two September changes that happened to push the bot off the
  walls ([launch-lane](#dodge-the-shot-before-its-fired) and
  [spark slide](#sparks-sliding-along-walls)) made it worse on the exact-state
  harness. The analysis: it "pushes the bot off the walls into the pack."

**Why the statistic misleads.** Moving away from the walls moves the bot toward
the middle, where the enemies are. The June analysis of edge deaths put it this
way: "the spark-edge clustering was correlation, not causation."

**Also measured:** late-wave deaths look the *same* as early ones (same wall
distance, same share boxed in, same killers). There's no special late-game
failure. The bot makes the same mistakes, just more often.

</details>

<details>
<summary><a id="wall-round-nov13"></a>❌ <b>The wall round (Nov 13)</b>: four wall-specific knobs, all lost; wall deaths are not a separate problem</summary>

**The idea.** The console diagnosis keeps saying the same thing: **23% of ticks are
spent within 50 px of a wall, and 44.7% of deaths happen there**, and the planner has
no wall term at all when no projectile is within 150 px. If the wall is where the bot
dies, give the wall its own handling. Four knobs, all default off, each aimed at one
way the bot could be failing there.

**The test.** MAME lab, package brain, ACT 8, 300 paired games per arm, the same seeds
in every arm (base: 13.26 mean wave, 1.188 deaths/wave, NET −0.226). A new lab
instrument logs every tick's wall distance and every death's nearest wall, so the
test reports wall deaths and interior deaths separately.

| Knob | What it does | NET vs base (paired 95%) |
|---|---|---|
| `VSEARCH_WALL_H` 10 / 14 | near a wall with a projectile within 200 px, look 10 / 14 ticks ahead instead of 6 | **−0.027** [−0.049, −0.004] / **−0.036** [−0.060, −0.013] |
| `FSM_WALL_LEAVE` 15 / 30 | after 15 / 30 ticks in a row at a wall, head for open floor | −0.012 / −0.004 (both flat; waves −0.9 at 15) |
| `VSEARCH_WALL_PROJ_W` 0.25 / 0.5 | a projectile counts 25% / 50% closer at any simulated step spent at a wall | **−0.029 / −0.028** |
| `VSEARCH_WALL_LEAST_BAD` | at a wall, when no heading clears the margin take the best one instead of keeping the FSM's | −0.025 |

**What the instrument showed.** `WALL_PROJ_W` did exactly what it was built to do:
wall deaths per wave fell from 0.381 to 0.344 (0.25) and 0.302 (0.5). **Interior
deaths per wave rose from 0.807 to 0.859 and 0.914**, by more than the wall deaths
fell. The bot left the wall, and the deaths followed it into the room. Where it was measured,
wall exposure barely moved (16.2% of band ticks in the base arm; `WALL_H` 16.2-16.6%,
`WALL_LEAVE` 15.6%).

**Conclusion.** The wall is a symptom of projectile pressure, not a cause. The bot
ends up at a wall because that is where the spark traffic pushes it, and the death
follows the player wherever it goes. Wall deaths cannot be fixed separately from the
projectile problem; this closes the "repeat the September wall tests on a fixed farm"
line in [§6](#6-whats-still-open) (the lab here is the fixed one). The earlier
September wall-repulsion loss stands, now with a mechanism.

</details>

<details>
<summary><a id="head-for-the-most-open-space"></a>❌ <b>Head for the most open space</b>: −2.71 waves on MAME</summary>

**The idea.** Instead of any safe move, always run to the biggest open area.

**What happened.** When the planner was first built (June 30), the version that
always chose the *most open* direction **lost 2.71 waves**, while the version that
changes course as little as possible won 2.57 ([details](#clearance-planner)). A
September farm screen of the same idea was also negative (with the same rescue
caveat as [wall repulsion](#stay-away-from-the-walls)).

**Likely why.** The most open part of the arena usually has nothing worth going
to. The bot spends the wave in empty space, kills and rescues less, and runs short
of lives. Safety works best as a limit on the bot's choices, not its goal.

</details>

<details>
<summary><a id="bigger-safety-margins"></a>❌ <b>Dodge earlier / give it more room</b>: 15% more room helps on video and ships; anything more loses</summary>

| Test | Result |
|---|---|
| Video, July: planner margins 1.15× | mean 14.4 vs 13.6, fewer early busts → **shipped** (margins 21/12 on video) |
| Video, July: planner margins 1.3× | mean 12.75: worse |
| Video, July–Aug: rule-bot buffer 1.15× | weakly positive at first (13.71 vs 13.31); didn't reproduce in August. Not in production. |
| Video, July–Aug: rule-bot buffer 1.3× | mean 12.60, and max wave −3.4 in a second test: worse |
| Video, July: dodge projectiles 17% earlier | mean 10.6 vs 13.5; **deaths unchanged**. Pure timidity. |
| Video, July: dodge projectiles 25% *later* | fewer deaths, less score, no net gain |
| Farm, Sept: planner margin 14 | NET **−0.099** (range −0.139 to −0.060) |
| MAME, June: flee quarks twice as far | tie (fewer early deaths, shallower deep games) |

**Likely why.** Robotron gets crowded. A margin that's comfortable in an empty
arena can't be met in wave 25, so the planner rejects most directions. More room
also keeps the bot from closing on grunts and civilians, so it earns less.
"Dodge earlier" failed in a telling way: deaths didn't drop at all, because the
fatal shots are fired from point-blank range, where no amount of early dodging
helps.

**Across 6 July–August sweeps, every blanket-caution change lost, in both
directions.** The wins came from removing errors and adding abilities.

</details>

<details>
<summary><a id="threat-field-steering"></a>❌ <b>Threat-field steering (add up a push from every enemy)</b>: lost 3 times</summary>

Classic "potential field" navigation: each enemy pushes the bot away, and it moves
along the combined push.

| Test | Result |
|---|---|
| March: force-field bot (brain2) | best wave 7; replaced |
| MAME, June: applied to every flee | **−1.20 waves** (40% win rate) |
| MAME, June: only when 2–3 threats form a pincer | **−2.65 waves** (26% win rate) |
| Farm, Sept | NET **−0.043**, statistically significant |

**Why (measured in June):** in a crowd the pushes cancel out around the player, so
the resulting flee is weak and erratic. Running from the single nearest threat is
decisive, and it's better. The fix that *did* work was more surgical:
[steer around hulks](#hulk-handling).

</details>

<details>
<summary><a id="edge-deflection"></a>❌ <b>Edge deflection (turn along the wall instead of into it)</b>: −0.40 waves on MAME, no effect on the farm</summary>

**The idea.** On MAME, 73% of spark deaths were at edges or corners. So when the
bot flees toward a nearby edge, turn 45° to run along it.

**Results:** MAME June, −0.40 waves over 100 paired games (41% win rate). Farm
September, −0.015 (range −0.056 to +0.028).

**Why (from the June analysis):** the edge clustering was correlation, not cause.
Forcing the flee off the edge breaks the decisive flee from the nearest threat,
the same failure as the [threat field](#threat-field-steering).

</details>

<details>
<summary><a id="hulk-handling"></a>✅ <b>Handle hulks better</b>: steering around them ships (+1.26 waves); not shooting them and shoving them both lost</summary>

Hulks can't be killed and they push toward the player, so they get their own
rules.

| Change | Result |
|---|---|
| **Steer around hulks:** when the flee points at a nearby hulk, turn 45° to the nearest clear direction | ✅ **+1.26 waves**, 100 paired games, 60% win rate. On by default. Evolution later widened its range from 60 to 90 px. |
| **Don't waste shots on hulks:** shoot the nearest killable enemy instead | ❌ −0.69 waves over 61 paired games, getting worse as games were added |
| **Shove hulks with shots when pinned** (shots push hulks back) | ❌ lost on MAME. The log records it as failed; the exact numbers weren't carried forward. |

**How the hulk problem has shrunk:** hulks caused about 30% of deaths on MAME in
early July, 20% for the memory-reading bot on July 4, and **about 5–6% for today's
video bot** (September: 4.9% of 600 deaths, 6% in late waves).

**The June lesson** was that *movement* fixes for hulks and quarks worked and the
*shooting* fix didn't.

</details>

<details>
<summary><a id="quark-kiting"></a>✅ <b>Back away from quarks while shooting them</b>: +0.72 waves</summary>

**The problem (June, MAME).** Quarks caused 32% of deaths. The bot walked *toward*
them to get a shot and died on contact.

**The fix.** A close quark is now a top-priority threat: flee it from 75 px while
firing at it.

**Result:** +0.72 waves over 100 paired games (58% win rate), with quark deaths
down from 32% to 27%. The range was tuned: 50, 60 and 90 px were all worse than
75. Evolution later pushed it to 84.

**Correction:** the June explanation ("quarks teleport") turned out to be a
label-decoding error. Quarks drift slowly. The measured gain stands.

</details>

<details>
<summary><a id="keep-an-escape-route-open"></a>❌ <b>Keep an escape route open / don't get cornered</b>: tried 3 ways, worse early, no effect late</summary>

| Version | Result |
|---|---|
| June, MAME (learned policy): penalty for being surrounded on 3+ sides | mean 3.2 → 2.9; it learned to freeze and flee. Reverted. |
| Early simulator: "escape corridor" mode | built on the old simulator; its numbers don't transfer |
| Sept: planner penalty for moves that leave few exits, strength 6 and 2 | farm, waves 5–25: **−0.031** / +0.003 |
| Sept: same, on the exact-state harness | late waves 1.147 vs 1.143 deaths/wave (no effect); early waves 0.87 vs 0.77 (**worse**); games reaching the wave-60 cap 4/8 vs 7/8 |

**Why we closed it.** It was the most promising planner idea we had left. It did
nothing where it should have helped and hurt where it shouldn't have mattered.
"Don't get cornered" *sounds* impossible to argue with, and that's why it's worth
listing.

</details>

<details>
<summary><a id="smarter-dodging-math"></a>⚪ <b>Smarter dodging math</b>: about 10 variants, all flat</summary>

Refinements to how the planner searches, each tested on the farm or on video:

- Account for the controller's delay while dodging (3 versions)
- Weight projectiles more heavily; widen the spark danger zone
- Keep more distance from enforcers
- Prefer to keep the current heading ("sticky")
- 4 vs 6 vs 8 search steps
- Better handling of "every option is bad" (tested on both the farm and video)
- Different speed smoothing (0.3 and 0.8 vs 0.5) and projection lengths

**All flat.** The mechanism was found in July: with about 2 ticks of controller
delay, a spark fired from point-blank range arrives before *any* dodge can land.
So the spark problem is really a problem with whoever fired it. That insight
became [shoot the launcher](#shoot-the-launcher-boxing-you-in), which worked.

</details>

<details>
<summary><a id="actually-stand-still-when-told-to-hold"></a>⚪ <b>Actually stand still when told to hold</b>: fixed a real bug that turned out not to matter</summary>

A review in September found that every bot turned the rule bot's `STAY` ("hold
position") into **UP**. The bot never stood still: every "hold" walked it toward
the top wall. With 56% of deaths near walls, it looked like the smoking gun.

**Fixed and tested over 288 games: +0.004.** No effect.

**Likely why:** the planner overrides the rule bot whenever the bot is in danger,
so a `STAY` rarely reached the controller in the moments that kill it.

</details>

<details>
<summary><a id="dodge-the-shot-before-its-fired"></a>❌ <b>Dodge the shot before it's fired</b>: flat on the farm, worse on exact-state</summary>

**The idea.** Enforcer sparks are the top killer and they're fast. Treat the lane
each nearby enforcer is about to fire down as already dangerous.

**Result:** flat on the farm. On exact-state late waves, **worse**: 1.15 vs 1.02
deaths/wave (p≈0.08).

**Why (measured):** it predicted too much danger near walls and pushed the bot off
the walls into the pack. This was the last untested idea on our list in
September. Closing it is what settled [the ceiling](#5-four-things-we-measured-that-constrain-every-new-idea).

**Related:** a July version that placed fixed danger zones on spawners and tanks
("phantom sources") also lost. It made the bot timid.

</details>

<details>
<summary><a id="sparks-sliding-along-walls"></a>❌ <b>Model sparks sliding along walls at full speed</b>: worse; the old model was already right</summary>

From an observation of real play: sparks that hit a wall slide along it, and
that's where a player backed against the wall gets hit.

**Result:** exact-state late waves, 1.11 vs 1.02 deaths/wave (worse). The farm
showed no effect at 576 games.

**Why:** the planner already slid sparks along walls, at the part of their speed
that runs along the wall. That turned out to be the correct model. Full speed
overestimates wall danger and pushes the bot into the pack.

</details>

<details>
<summary><a id="endgame-hunt"></a>✅ <b>Chase the last enemies instead of hiding</b>: took MAME games reaching W100 from 4% to 76%</summary>

**Spotted by watching play (July 3):** with one enemy left, the bot ran to a wall
and waited for it to come, wasting time while the remaining grunts sped up.

**The fix:** when nothing is threatening, advance on the nearest killable enemy
and fire from a 90 px standoff. Fleeing threats still takes priority.

**Result (MAME, 90 games):** mean **174 vs 49** waves, and games reaching W100
went from **4% to 76%**. On the memory-reading Xbox bot at the time, no
measurable change, because its games were limited by deaths rather than by
wasted time. It ships in production. A more aggressive 60 px standoff was tested
on video in August: no effect.

</details>

<details>
<summary><a id="scripted-wave-openings"></a>❌ <b>Scripted opening moves at wave start</b>: nothing to fix</summary>

**Measured:** **0% of video deaths** happen within 3 seconds of a wave starting.
Deaths cluster 8–20 seconds in (median 16 s). The memory-reading bot's July
analysis agrees: 1 of 41 real deaths was a spawn-in. A "wave-start blind window"
theory was ruled out at the same time.

</details>

### Shooting and target choice

<details>
<summary><a id="nov26-round"></a>❌ <b>The Nov 26 round</b>: fire at something when nothing is lined up, dodge sparks sideways, hunt the enforcer, shoot sphereoids from afar, spare the last grunt. Twelve arms, none better than base</summary>

**The ideas.** Five default-off knobs, written from the console data and the ROM notes
(`docs/ENEMY_MODEL.md`), screened as a batch.

- **Aim the fallback shot** (`FSM_FIRE_FALLBACK_AIM`). When the FSM has no target and no enemy is
  lined up with one of the 8 fire directions, the gun fired along the *move* direction. On the console
  that is 28% of shots hitting nothing and 3.8% pointing at nothing but a civilian (the operator noticed the bot
  "shooting at the civilian it is walking to"), while enemies were somewhere on screen 80-90% of the time.
  Mode 1 fires at the nearest enemy or projectile in its 8-way direction (led, any range); mode 2 at the
  best-aligned one within 400 px.
- **Spark dodge sideways** (`FSM_SPARK_PERP`). Sparks never re-home and curve a fixed amount (ROM), so
  step perpendicular to an approaching spark, on the side of its path you are already on, instead of
  straight away. The "hug and sidestep beats fleeing" idea from the enemy model, never tried as such.
- **Hunt the enforcer** (`FSM_ENF_HUNT`, 90 / 140 px standoff). When nothing forces a dodge and no
  civilian is close, walk to the nearest enforcer (the spark launcher) before any long-range rescue.
- **Shoot sphereoids from far away** (`FSM_SPHEROID_FIRE_R`, 300 / 450 px). Not a repeat of
  [spawners first](#shoot-spawners-first), which only ever fired at brains in code, but it is the
  Sep 6 farm test's cousin (sphereoids and quarks up to 300 px, NET −0.021).
- **Spare the last grunt** (`FSM_SAVE_GRUNT`, the Nov 3 knob, re-tested because its Nov 3 screen was
  invalid: the 12 s cap counted wall time, which never expires under the fast lab). The cap now counts
  game ticks (`FSM_SAVE_MAX_S`), and an early-protect variant (`FSM_SAVE_EXTRA=99`) was added.

**The test.** MAME lab, package brain, ACT 8, 300 paired games per arm on the Nov 13 seeds (base:
13.26 mean wave, 1.188 deaths/wave, NET −0.226, rescues 7.53/wave). A 20-game sanity run of the new
code on two hosts was bit-identical to the Nov 13 base and to each other, so that base arm was reused.

| arm | mean wave | d/w | NET | NET vs base (paired 95%) | waves vs base (paired 95%) |
|---|---|---|---|---|---|
| `FIRE_FALLBACK_AIM=1` | 13.15 | 1.182 | −0.233 | −0.010 [−0.035, +0.016] | −0.11 [−0.93, +0.68] |
| `FIRE_FALLBACK_AIM=2` | 12.93 | 1.173 | −0.236 | −0.008 [−0.033, +0.017] | −0.32 [−1.13, +0.47] |
| `SPARK_PERP=1` | 12.63 | 1.199 | −0.248 | −0.022 [−0.048, +0.004] | −0.62 [−1.40, +0.16] |
| `ENF_HUNT=90` | 12.06 | 1.159 | −0.258 | **−0.032** [−0.054, −0.009] | **−1.20** [−1.99, −0.41] |
| `ENF_HUNT=140` | 11.80 | 1.184 | −0.265 | **−0.039** [−0.064, −0.014] | **−1.46** [−2.19, −0.72] |
| `SPHEROID_FIRE_R=300` | 12.65 | 1.195 | −0.253 | **−0.028** [−0.051, −0.004] | −0.60 [−1.38, +0.17] |
| `SPHEROID_FIRE_R=450` | 12.50 | 1.184 | −0.249 | −0.023 [−0.048, +0.002] | −0.76 [−1.55, +0.02] |
| `SAVE_GRUNT=1` | 12.68 | 1.191 | −0.241 | −0.016 [−0.039, +0.009] | −0.60 [−1.32, +0.13] |
| `SAVE_GRUNT=2` | 12.46 | 1.204 | −0.254 | **−0.028** [−0.053, −0.004] | −0.77 [−1.54, −0.01] |
| `SAVE_GRUNT=1`, cap 6 s | 12.70 | 1.189 | −0.241 | −0.015 [−0.039, +0.008] | −0.56 [−1.27, +0.19] |
| `SAVE_GRUNT=1`, early protect | 12.71 | 1.199 | −0.250 | −0.024 [−0.047, −0.000] | −0.53 [−1.27, +0.21] |
| `SAVE_GRUNT=2`, early protect | 12.46 | 1.206 | −0.262 | **−0.037** [−0.061, −0.012] | −0.82 [−1.61, −0.01] |

Not one arm had a positive NET, so none went to confirmation.

**The fallback shot.** Aiming it removed 0.02 deaths per wave from enforcer bullets (0.368 to 0.342 and
0.355) and left grunts, hulks and shells where they were (total 1.188 to 1.182 and 1.173), but it also
costs score (23.7k and 23.4k per wave against 24.1k), and NET ends a hair below base. The 28% of shots
hitting nothing are not a free lunch: the shots that go along the move direction were doing something.

**Enforcer hunt.** It cut interior deaths and added wall deaths (0.381 to 0.456 per wave at 140 px) and
cost rescues (7.16 against 7.53 per wave at 90 px). Walking at the launcher costs more than the launcher's
sparks save.

**Sparing the last grunt.** The question was whether a spared grunt buys rescue time. It does not,
because save mode almost never gets going. With the shipped rule (protect once 4 or fewer killables
remain) the knob was active on 2% of ticks and each stay lasted 3 ticks; hold, the stage that actually
releases the gun, was 0.3% of ticks. It ended mostly because the killable count went back above the
limit (new arrivals), because a hulk came within 80 px of the civilian, or because the spared grunt was
gone; a grunt reaching the player ended only 2% of stays. With early protect (spare the farthest grunt
for the whole wave) protect covers 25% of ticks, 60% of its stays end on a hulk near the civilian (19% on a
grunt reaching the player), and
hold still happens on 0.35-0.58% of ticks for about 3 ticks at a time. Rescues per wave were 7.47-7.48 against
7.53 in every variant. Nothing is saved and shots are given up.

**Conclusion.** Everything here lost or tied. All twelve arms have a negative NET point estimate and
the base arm is not a lucky draw (it reproduces the Nov 13 base bit for bit on two hosts); a bot tuned by
hand and A/B for months is simply at a local optimum where small steering and targeting changes cost more
than they win. All five knobs stay in the code, off, for anyone who wants a console test.

**Dec 3: the rebuilt spare-a-grunt.** The Nov 26 test of `FSM_SAVE_GRUNT` was not a fair test of the idea (save mode hardly ever got going). A rebuilt version (`FSM_SPARE_GRUNT`)
was tested on the same arm and also lost; see [Spare the last grunt, rebuilt](#spare-a-grunt-v2) in the Dec 3-4 round.

</details>

<details>
<summary><a id="shoot-spawners-first"></a>❌ <b>Shoot spawners first</b>: 6 attempts; it always costs score and never cuts deaths</summary>

**The idea.** Spheroids, quarks and brains produce the enemies that kill you.
Kill the source.

| When | Version | Result |
|---|---|---|
| Mar | brain3: spawners are target tier 1, with extra aggression after a death | best wave 7; replaced |
| Early sim | Spawner priority +1000 | old simulator; numbers don't transfer |
| Jul 4, MAME | Snipe spawners at any range / at up to 250 px below enforcer priority, at two delay levels | **−3.0 to −4.5 waves**; score/wave 18.2k → ~13k for any-range sniping |
| Jul 31, video | Brains first (`FSM_SPAWNER_FIRE`) | score **−3,615/wave (p=0.019)**, no fewer deaths |
| Sep 4, farm | Brains first, 150 and 250 px | +0.023 (range −0.04 to +0.09) and −0.008: flat |
| Sep 6, farm | Spheroids and quarks first, up to 300 px | NET **−0.021**, score **−2.6%** |

Evolution came to the same conclusion by itself: it **shrank** the fire range
for spawner-type enemies (175 → 130 px) and **grew** it for grunts
(75 → 219 px).

**Why (from the July MAME analysis):** cross-board shots at moving spheroids miss,
because there are only 8 fire directions and the target moves while the shot
travels. Meanwhile the enforcers and grunts in the danger zone go unshot. Fewer
kills means fewer points, fewer extra lives, and shorter games.

**One nuance.** The W158 record on the memory-reading bot used a configuration
that included brains-first. That setting's own contribution was never isolated
there, and every isolated test, on three test beds, came out flat or negative.

</details>

<details>
<summary><a id="always-be-shooting"></a>🅿️ <b>Shoot whenever the gun is idle</b>: slightly fewer deaths, slightly less score</summary>

When nothing else wants the gun, shoot the nearest killable enemy.

**Result (864 games per arm):** deaths **−0.026/wave** (real, consistent in both
runs), score **−1.4%**, NET **+0.011** (range −0.006 to +0.029).

**Why it's parked:** the range includes zero, and the score cost caps the upside at
about a rounding error. It's built and harmless, but it won't move the results.

</details>

<details>
<summary><a id="shoot-the-launcher-boxing-you-in"></a>✅ <b>Shoot the enemy that's boxing you in</b>: the first life-positive video bot</summary>

**The idea (July 30).** Sparks fired from point-blank range can't be dodged (see
[smarter dodging](#smarter-dodging-math)). So when the planner has to step in,
aim the gun at the enemy that's limiting its escape. Kill the launcher.

**Result on video:** deaths 1.20 vs 1.38 (p=0.027), max wave 21.9 vs 17.5
(p=0.007), NET +0.079 vs −0.039. **The first positive NET ever measured on
video.** Replicated at 40 games per arm: max wave 23.1 vs 20.0, NET +0.115 vs
+0.013.

**Worth knowing:** on perfect-information MAME it was a tie (July), and slightly
positive in September. It helps most when input is imperfect. It ships on the
video path.

</details>

<details>
<summary><a id="dont-shoot-tank-shells"></a>❌ <b>Don't shoot tank shells (the shell-budget trick)</b>: −3.04 waves on MAME, no effect on video</summary>

**The idea.** From the game's code: tanks have a shell budget per wave, and shells
that expire on their own are never counted back. If you dodge instead of
shooting them, the tanks eventually go silent for the rest of the wave.

**Results:** MAME July, **−3.04 waves** (range −5.2 to −0.9, 94 games). Video
August, no effect (p>0.48).

**Why (from the MAME analysis):** shooting shells was protecting the bot. The
tank-silencing payoff comes too late to make up for it.

</details>

<details>
<summary><a id="per-class-aim-lead"></a>⚪ <b>Different aim-ahead per projectile type</b>: no effect</summary>

A longer lead for projectiles (1.0 or 1.3 ticks) than for other enemies (0.7).
No effect on Xenia (8 games per arm) or on the farm.

**Why:** the best lead is a flat plateau from 0.5 to 0.9 ticks (see
[the lead fix](#aim-where-things-will-be-the-biggest-win)), so differences this
small don't change play.

</details>

### Rescue and scoring

<details>
<summary><a id="rescue-seeking"></a>✅ <b>Go get civilians whenever it's safe</b>: +35% score</summary>

**The problem (July 1, MAME).** The bot only rescued civilians that happened to be
close by (~92 px). When idle, it preferred chasing spheroids to rescuing. Yet
rescues escalate from 1,000 to 5,000 points each, and a free life comes every
25,000.

**The fix:** when no threat demands attention, head for the nearest civilian at
any distance.

**Result:** score **+35%** (621k vs 459k per game), waves +1.27 (range −0.8 to
+3.4), and income crossed the self-sustaining line (25.6k points/wave). Records
at the time: wave 48, 1.15M points. It ships in production.

</details>

<details>
<summary><a id="rescue-more-civilians"></a>❌ <b>Rescue more of the civilians on rich waves</b>: not possible, and we checked directly</summary>

**The idea.** In late waves about 90% of score is rescue bonus. A "rich" brain
wave has 25–26 civilians and the bot rescues 8, leaving 17. That looks like a
huge pile of free points.

**How we checked.** We counted the peak number of civilians each wave, then ran
the **exact-state bot**, with perfect knowledge of every civilian and brain.

| Wave type | Share of late waves | Civilians (peak) | Rescued | Left |
|---|---|---|---|---|
| Ordinary | ~80% | ~9 | ~8 | ~1 |
| Rich brain wave | ~20% | 25–26 | 8–15 | 10–18 |

**The perfect-information bot also rescues about 8 of 25.** Brains turn the rest
into progs before *anything* could reach them. That's how those waves work, not
a gap in the bot's play. The perfect-information bot reaches W100 with the rescue
rate we already have. **Earning more is not the lever.**

</details>

<details>
<summary><a id="rescue-boosts"></a>⚪ <b>Boost rescue priority</b>: no effect or worse in every form</summary>

| Version | Result |
|---|---|
| Memory-reading bot, July 5: go after civilians harder (3 versions) | all lost: NET −0.009 / +0.003 / −0.022 vs +0.067 for no change |
| MAME, July: wider civilian range while brains are on screen | no effect at all: identical games, because rescue-seeking already goes after civilians at any distance |
| Video July 31 and farm Sept: same, at 1.5× | flat |

**Likely why:** once the bot goes for civilians whenever it's safe, pushing harder
just trades safety for rescues it would have made anyway.

</details>

<details>
<summary><a id="shoot-the-brains-during-rescue-waves"></a>❌ <b>Target brains first while civilians are on the field</b>: everything got worse at once</summary>

The obvious next step from the entry above: if brains are converting the
civilians, shoot the brains first.

| Exact-state late waves | before | after |
|---|---|---|
| Deaths/wave | 1.07 | **1.17** |
| Rescues/wave | 8.1 | **7.8** |
| Score | | **−5%** |

More deaths, *fewer* rescues, and less score. Chasing brains pulls the bot away
from both the civilians and safety.

</details>

### Reaction time and delay

<details>
<summary><a id="aim-where-things-will-be-the-biggest-win"></a>✅ <b>Aim where enemies will be (0.7-tick lead)</b>: the biggest single win on video</summary>

**How we found it (Sept 6).** On the exact-state harness we gave the bot perfect
information and then deliberately delayed parts of it:

| Input | Result |
|---|---|
| Exact state, no delay | plays past W100 (stopped at 16.6M points) |
| Exact state, delayed one tick | plays like the video bot (1.15 vs 1.14 deaths/wave) |
| Delay **only the player** | no effect |
| Delay **only the enemies** | all of the damage |

That pinned down a plain bug. The planner projected enemies forward by only
**0.2 ticks** when the measured delay was **0.55**, so it was dodging where things
had been a third of a tick earlier.

**The fix, tested on real video** (8 games per setting):

| Enemy lead | Deaths/wave | Score/wave | NET | Mean best wave |
|---|---|---|---|---|
| 0.2 (old) | 1.106 | 27.9k | +0.01 | 25.4 |
| **0.7 (new)** | **1.024** | **29.5k** | **+0.155** | **38.1** (p=0.001) |
| 1.2 | 1.077 | 28.8k | +0.08 | 31.1 |

Every game at 0.7 reached wave 28 or later. Record: W58, then W60. A follow-up
test found results about equally good **from 0.5 to 0.9**, so the setting holds
up on a rig whose delay differs from the emulator's.

</details>

<details>
<summary><a id="predict-where-the-player-will-be"></a>✅ <b>Predict where the player will be when the move lands</b>: the memory-reading bot's breakthrough to W138</summary>

Controller input takes a moment to take effect, so plan from where the player
*will be*, not where it is.

- **Memory-reading bot (July):** a 0.45-tick player lead took it from a wall around
  wave 40–58 to **W138**, and later W158.
- **Video bot (July 29):** player lead 1.5 plus enemy lead 0.3 raised the mean best
  wave from 14.6 to **18.0** (p=0.003).
- **The rule (September):** the best player lead is about "measured controller
  delay + 0.5 ticks". Testing it exposed a bug on the operator's rig: auto-lead had been
  using *delay − 0.5*, which set the lead to 0.5 every session since round 2 and
  threw away about 0.15 lives/wave. It's fixed (lead 1.5 on that rig).

</details>

<details>
<summary><a id="act-on-the-freshest-frame-eye-sync"></a>✅ <b>Act the moment a new frame arrives (eye-sync)</b>: deaths 1.20 → 1.10</summary>

The bot used to decide on a fixed 15-per-second clock, so it might act on a frame
anywhere from brand new to a full tick old. Now it waits for the newest frame's
detections and acts right away. The average input age dropped from **55 to 34
ms**.

**The 2×2 test** (Xenia, 20 games per setup, waves 5–25):

| Setup | Deaths/wave | Score/wave | NET | Reached wave 26 |
|---|---|---|---|---|
| Baseline | 1.198 | 27.8k | −0.086 | 6/20 |
| Hold-action only | 1.179 | 28.2k | −0.051 | 9/20 |
| Eye-sync only | 1.096 | 27.5k | +0.006 | 10/20 |
| **Both** | **1.085** | **29.3k** | **+0.086** | **14/20** |

Eye-sync's effect: p=0.005 (p=0.001 together with hold-action), replicated in a
second test.

</details>

<details>
<summary><a id="keep-moving-on-a-blind-tick-hold-action"></a>✅ <b>Repeat the last move when no new frame arrives (hold-action)</b>: pays off together with eye-sync</summary>

When a decision comes with no new detections, repeat the last stick command for
up to 4 ticks instead of centering the stick. Flat on its own, best result
combined with eye-sync (table above), so they ship as a pair.

</details>

<details>
<summary><a id="background-vision-thread"></a>✅ <b>Run the vision on its own thread</b>: failed in early July, shipped in August</summary>

- **July 7:** vision on a separate thread at ~31 frames/s → mean 10.75 vs ~14.5.
  A regression, blamed on speed estimates getting noisier. Reverted.
- **August 1 retry:** flat on the main numbers (deaths p=0.97) over about 47 games
  per arm. Every late-wave number leaned positive, and it matches how the
  hardware version has to work anyway, so it shipped. Eye-sync (above) builds on
  it.

</details>

<details>
<summary><a id="fresher-memory-reads"></a>✅ <b>Fresher data for the memory-reading bot</b>: W18 → W39 in one change</summary>

This only applies to the memory-reading bot on the emulator, but it shows how
much stale data costs.

- **Reading the enemy lists the way the game does** (July 3) cut about 250 ms of
  staleness. The very next game went from a W18 ceiling to **W39 and 1.02M
  points**.
- **Syncing reads to the game's frame, smoothing speeds (0.5), and fixing a
  false-death counter** (July 4): real deaths/wave 1.22 → 1.05.
- **July lab test:** delaying the MAME bot's input by 1 / 2 / 4 ticks alone
  reproduced the Xbox gap exactly. Projecting enemies forward recovered 90% of
  the loss at a 1-tick delay.

</details>

<details>
<summary><a id="think-faster-30-decisions-per-second"></a>❌ <b>Think faster (30 decisions per second)</b>: the worst result in the ledger</summary>

| Test | Result |
|---|---|
| Video, Sept: 30 decisions/s | mean best wave **20.4 → 8.5** (p<0.001) |
| Farm, Sept: same | NET **−0.40** |
| MAME, July: act every 2 frames instead of 4 | **−2.88 waves** (range −5.7 to −0.05) |
| Early sim, June: same | no better |

**Why (from the July analysis):** halving the time between decisions also halves
how far each decision moves the player, so dodges take longer to execute. The
rule bot's constants also assume 15 decisions per second. Retuning for 30 would
mean re-evolving everything with no guaranteed gain.

**The lesson: fresher input beats more frequent decisions.** That's why
[eye-sync](#act-on-the-freshest-frame-eye-sync) worked.

**Caveat:** 30 Hz has never been tested together with eye-sync and the faster
detector. That's cheap and on the [open list](#6-whats-still-open), though we
expect it to lose again.

</details>

<details>
<summary><a id="faster-detector-tensorrt"></a>⚪ <b>Faster detector (TensorRT, 21.5 → 9.2 ms)</b>: no measurable effect</summary>

More than twice as fast. Deaths per wave didn't change in either test, including
a late-wave test (1.28 vs 1.39, not significant).

**Why:** a frame is already about 34 ms old when it reaches the detector, because
of the display and capture path. Speeding up our own processing doesn't change
that. It's optional, and we don't recommend it for the operator's rig.

</details>

<details>
<summary><a id="faster-screen-capture"></a>⚪ <b>Faster screen capture</b>: the delay happens before our capture</summary>

- **Windows Graphics Capture** (September): measured delay unchanged.
- **Cheaper capture methods** (BitBlt, a faster PrintWindow mode): 2–4× faster, but
  they return **black frames** from the emulator's window.
- Two other libraries (dxcam, bettercam) crashed.

**Where this still leaves room:** on the real console, the delay comes from the
capture card and display path. One rig showed 40% duplicate frames. That's the one
place a hardware change could reduce the delay directly, and only the operator can test
it. See [§6](#6-whats-still-open).

</details>

<details>
<summary><a id="auto-calibrate-the-delay"></a>❌ <b>Measure the delay live and adjust automatically</b>: worse</summary>

- **Per-game delay auto-calibration** (July 30): score −1,546/wave (p=0.08).
  Rejected. It stays measure-only.
- **Auto-correcting the detector's box positions** on the operator's rig (hardware
  round 3): drifted twice, because menu icons and color changes fooled the
  estimate. Demoted to measure-only.

**Rule since then:** automatic adjustment loops don't ship until they've been
checked against the truth.

</details>

<details>
<summary><a id="predict-enemy-movement-with-a-model"></a>❌ <b>Predict enemies with a movement model instead of straight lines</b>: no gain</summary>

Advance every threat 0.75 ticks using its real behavior (chasers chase, shells
bounce) before the search, instead of projecting straight lines.

**Result (farm, 288 games):** −0.026 (range −0.057 to +0.003). The simple straight
projection is as good or better.

</details>

### Vision and detection

<details>
<summary><a id="better-training-labels"></a>✅ <b>Fix the detector's training labels</b>: detector accuracy (mAP) 0.38 → 0.85</summary>

**July 3:** the detector's training boxes were being generated from the wrong
memory reader, so many were drawn over empty screen (82% of electrode boxes). We
fixed the reader and two screen-offset errors (−15 px vertical, +3.5 px
horizontal).

**Result:** detector accuracy (mAP50) **0.38 → 0.85**, with electrode recall
0.04 → 0.95. The video bot's range moved from W7–10 to W9–15. Label quality was
the whole story; model size wasn't the problem.

</details>

<details>
<summary><a id="more-missile-and-shell-training-data"></a>✅ <b>Recover the missing missile and shell training data</b>: "never-seen" deaths 16–22% → 2%</summary>

**July 8:** we'd thought missiles were rare in the data (431 examples). In fact
the archive held over a million. A filter was throwing away 91% of missile frames,
because fast objects move between the memory read and the screen grab. We
re-centered those boxes on the visible sprite instead.

**Result:** accuracy 0.906, missile recall 0.34 → 0.60, and deaths from threats
the bot **never saw** dropped from **16–22% to 2%**. New records at the time:
W21–W23.

</details>

<details>
<summary><a id="small-object-detector-head"></a>✅ <b>A detector variant tuned for small objects</b>: kept for fewer deep-wave deaths</summary>

A detector with an extra small-object layer (yolov8s-p2): accuracy 0.921,
missile recall up at every threshold. The mean was a tie (13.92 vs 13.71), but
deaths per wave were the best ever at the time (0.898), and there were 3 games
past W20 in 50 vs 4 in 1,146 before. It ships (weights "yolo6", confidence
threshold 0.30).

</details>

<details>
<summary><a id="more-retraining"></a>⚪ <b>More retraining</b>: the detector is at its ceiling</summary>

- **Hard-example fine-tune** (July 7): oversampling frames the detector missed.
  Flat. Duplicates add no information.
- **Retrain cycle 2** (July 15): 32k new frames from the bot's own deep-wave play.
  Tied with the previous model at every threshold.

**Conclusion (July 15):** for this model size and resolution, more data isn't the
constraint.

</details>

<details>
<summary><a id="detection-thresholds"></a>❌ <b>Lower detection thresholds</b>: more detections = more phantoms = worse play</summary>

| Change | Result |
|---|---|
| Thresholds 0.05 for projectiles | a flood of false detections. The bot dodged phantoms into real enemies. Reverted. |
| Per-class threshold table active (July 30) | score −2,454/wave (p=0.055). Rejected. |
| Flat 0.30 | ✅ ships |

**Two bugs found along the way:** progs were missing from the threshold table, so
the bot **never saw a prog** (fixing it: median wave 15 → 16, max 16 → 18). And a
`--conf` default of 0.4 silently overrode every per-class threshold for weeks,
which makes several early threshold results suspect.

**The pattern:** *false positives cost more than misses.* The bot reacts to
everything it sees.

</details>

<details>
<summary><a id="coast-projectiles-when-unseen"></a>✅ <b>Keep tracking projectiles for a moment when a detection drops out</b>: mean 10.7 → ~14.5</summary>

**July 7 ("the coaster"):** sparks, shells and missiles fly straight, so when the
detector misses one for a frame, carry it forward along its path. Per-frame recall
of about 70% becomes about 95% effective coverage.

**Result:** mean wave 10.7 → ~14.5, and the video record went to W19 at the time.
Shortening how long a missed projectile is carried from 5 ticks to 3 cut position
error by a third (p90 29 → 20 px), and the mean went from 12.9 to 13.6. Kept.

</details>

<details>
<summary><a id="remember-what-you-saw-object-tracking"></a>❌ <b>Remember every object between frames</b>: better recall, worse play, 5 versions</summary>

| Version | Result |
|---|---|
| Track and carry **every** enemy type (July 28) | best recall (0.979) and fewest deaths, **but** score 22.9k vs 27.7k (p<0.001), fewer rescues, **max wave 10.0 vs 14.6** (p<0.001) |
| "Lean" tracker: track but don't carry electrodes and civilians (and grunts/hulks) | deaths 1.20 vs 1.22, score 27.1k / 28.0k vs 28.6k, max wave 16.3 vs 17.0: no gain |
| Infer spawn points as fixed objects | W6 / W10: a regression |
| Continue tracks from low-confidence detections (3 versions) | one tie, then mildly harmful, then 2.4 standard errors worse. Retired. |
| Frame-to-frame box persistence (ByteTrack) | no change |

**Why (measured):** about one extra phantom per tick made the bot evasive. It died
less but rescued less, and rescues are what earn lives. **Better perception doesn't
automatically mean better play.**

</details>

<details>
<summary><a id="smarter-projectile-tracking"></a>❌ <b>Smarter projectile tracking (homing missiles, line fitting)</b>: both harmful</summary>

- **Curve missed missiles toward the player** (they home): mean 10.6 vs 14.4.
  Harmful. The curved ghosts over-warned the planner, and it fled into real
  threats.
- **Fit a straight line to the last 4 positions** instead of using the last 2: mean
  10.6 vs 14.4. Harmful. Sparks bounce off walls, and a 4-point fit lags every
  bounce.

Both were stopped early (5 games each), which is enough to see results this large.
The simple 2-point estimate with smoothing is close to right for this game.

</details>

<details>
<summary><a id="crop-and-zoom-the-detector"></a>⚪ <b>Crop or zoom the detector</b>: cropping had no effect, zooming was disastrous</summary>

- **Arena crop** (drop the HUD, retrain on the play area): missile recall
  **+6 points**, **zero** effect on play (mean 13.04 vs 13.49). That's useful on its
  own: the tracker already covered almost every missile by the time it mattered.
- **Zoom on the busy area ("fovea"):** games ended at W1–3. The detector was never
  trained on zoomed images. It would need retraining before it could even be
  judged.

</details>

<details>
<summary><a id="is-the-vision-missing-things"></a>⚪ <b>Is the vision missing things?</b> Checked three times: no</summary>

**September:** 74,000 late-wave snapshots, comparing detections with the game's
memory.

| Enemies on screen | Share detected |
|---|---|
| 5–9 | 89% |
| 10–14 | 92% |
| 15–19 | 91% |
| 20–24 | 91% |
| 25–29 | 91% |
| 30+ | 90% |

**Flat:** the detector doesn't get worse on busy screens. By type: Tank 97, Prog
97, Spheroid ~97, Electrode 96, Hulk 96, Grunt 95, Quark 92, Enforcer 91, Brain
90. False detections are 4–6%, and the player's position is typically off by
0.6 px. Missiles (78%), sparks (87%) and shells (93%) score lower only because they
move farther than the 22 px matching distance during the 34 ms delay. That's the
delay showing up in the numbers, not a detector failure.

**July, two earlier checks:** 98–99% of deaths were from threats the bot *had*
seen, and the arena-crop retrain gained recall without gaining waves.

</details>

### Tuning the constants

<details>
<summary><a id="evolve-the-constants"></a>✅ <b>Evolve the constants</b>: built the W100 champion on MAME; can't see through video noise</summary>

**On MAME with perfect information, evolution was the engine of progress:**

| Round | Result (mean wave) |
|---|---|
| June: honest fitness | 10.4 → 11.18 → **12.72** |
| June 30: also evolve the quark and hulk distances | **+2.84 waves** over 100 paired games |
| July 2: evolve with the planner running | **+10.25 waves**; first W100+ game (W113); official mean 49, max 142 |
| Second rounds (June and July) | both lost to the version before (−0.85; mean 156 vs 174) |

**On video it hasn't worked:**
- **Xenia, 24 constants, 12 generations** (August–September): the evolved mean
  replayed at NET −0.067, about the same as the defaults. Stopped at 7.5 hours per
  generation, with differences inside the ±0.07 noise. (Generations 1–11 also
  carried an evaluation bug.)
- **Farm, 14 generations at 24–48 games per candidate:** a random walk. A run at
  288 games per candidate was started twice and died both times before producing
  a result.

**Likely why:** game-to-game luck on video is bigger than the difference between a
good and an average set of constants. Fixing that needs 576+ games per candidate,
which means days per generation. See [§6](#6-whats-still-open).

</details>

<details>
<summary><a id="tune-one-constant-at-a-time"></a>⚪ <b>Tune constants by hand, one or a few at a time</b>: the evolved values hold</summary>

All on video, July–August:

| Change | Result |
|---|---|
| Dodge projectiles 17% earlier / 25% later | both lost ([details](#bigger-safety-margins)) |
| Fire range for projectiles 150; move range 80 | flat |
| Whole fire bundle (5 fire ranges + consider 3 targets instead of 1) | flat |
| Hunt standoff 60 (more aggressive) | flat |
| Planner danger 14 ("braver") | flat |

**Conclusion (August):** the rule bot's constants are at a local optimum even on
video. The gap isn't in any one of them.

</details>

### Test-bed dead ends

<details>
<summary><a id="start-deep-to-practice-late-waves"></a>❌ <b>Start games at wave 24 to practice late waves</b>: not possible</summary>

The wave address we found (`0x82388E20`) only holds a copy of the number shown on
screen. Writing to it changes the display and nothing else. A second candidate
turned out to be a frame counter.

**What we do instead:** the exact-state harness ends each game at a set wave, so
every game spends as much time as possible in the late waves. This is about the Xbox
game. The MAME lab can start a game at any wave since Dec 3, by writing the arcade
ROM's own wave counter, so that the game builds wave N itself
([the lab entry](#start-wave-lab)).

</details>

<details>
<summary><a id="use-the-fast-farm-for-late-wave-questions"></a>❌ <b>Use the MAME farm for late-wave questions</b>: invalid</summary>

The farm is tuned to match the video bot **in waves 5–25**, and it does. Past wave
25, deaths fall on the farm while they rise on the Xbox, and it only gets about
200 late-wave samples per 144 games. Late-wave questions are answered on Xenia or
the exact-state harness.

</details>

<details>
<summary><a id="other-test-bed-dead-ends"></a>❌ <b>Other test-bed dead ends</b></summary>

- **A faster custom 6809 emulator** (Sept 3): freezes at wave 5 in one mode and wave
  1 in the other. More than 5 patches failed. Parked.
- **Two screen-capture processes on the emulator at once:** the emulator crashes.
  Pair diagnostics only with the memory-reading bot.
- **Evaluation pairing on MAME:** two games with the same random seed diverge
  within a wave or two for planner bots (correlation 0.18), so "paired" tests
  barely reduce noise. Only large-sample means count.

</details>

### Scoreboard and harness

<details>
<summary><a id="reading-the-scoreboard-off-the-screen"></a>✅ <b>Read score, wave and lives off the screen</b>: confirmed working on the operator's rig</summary>

Not a gameplay change, but every measurement depends on it. Over hardware rounds
1–12 (August–September) we shipped:
- score and wave reading that works with any HUD color
- wave-digit templates built from the console's own frames (its '8' was reading as '0')
- deaths counted only when the lives icons drop
- fixes for 6-digit scores past 100k and a phantom first-game death
- menu handling that only ever presses A
- a capture test tool (it found `dshow MJPG 1080p` for the Magewell card)
- a stale-frame measure

**On the real console: "all waves correct, no false deaths."** Two follow-ups: the
attract-mode demo is recognized by its spotlight effect and skipped instead of
played, and each game's end is reported only once.

</details>

---

<a id="weekend-20260912"></a>
<details>
<summary>❌ <b>Weekend of September 12–14 (GPT Astra, unattended)</b>: twelve video-bot tweaks and four planner variants, none confirmed</summary>

The emulator ran unattended for the weekend under an automated review loop.
Every change was an opt-in switch screened at 8–12 games a side on the real
game with the bot's own video input (W25 cap), scored on NET lives per wave
with a whole-game bootstrap. Full record: `docs/archive/weekend_20260912/`.

| change | idea | NET vs baseline (95% interval) | verdict |
|---|---|---|---|
| timestamp-normalised tracking | divide velocities by the real time between frames instead of assuming one tick | −0.110 [−0.243, +0.022] | no |
| tracker reset on a scoreboard-read death | forget stale tracks after dying | +0.060 [−0.112, +0.213] | inconclusive |
| tracker reset on a wave change | same at wave transitions | +0.069 [−0.075, +0.215] | inconclusive |
| fresh player coordinates only | never plan from a held (reused) player position | +0.068 [−0.098, +0.216] | inconclusive |
| neutral-lead reset | after 0.3 s of neutral stick, stop leading the player along the old command | +0.133 [−0.069, +0.312] | inconclusive (one invalid game) |
| full player bounds in the planner | let the simulated player reach the true wall positions | −0.064 [−0.271, +0.126] | no |
| one-to-one velocity matching | stop two detections sharing one old track's velocity | +0.000 [−0.051, +0.054] | null |
| stationary electrodes | zero the velocity of electrodes | +0.076 [−0.104, +0.269] | inconclusive |
| closest-pair projectile association | match projectile tracks by distance, not detector order | −0.005 [−0.215, +0.208] | null |
| spark birth velocity | give a newly seen spark its launcher's direction as an initial velocity | −0.063 [−0.218, +0.093] | no |
| command-history player lead | blend the previous command into the player's lead at a turn | −0.125 [−0.286, +0.014] | no |
| confirmed-only projectile ghosts | keep a coasted track only after a second sighting | **+0.186 [+0.031, +0.335]**, then **−0.026 [−0.185, +0.130]** on an independent 9/arm replication | not confirmed |

On the emulator-proxy farm (144 games a side): two-step turning paths −0.203
[−0.242, −0.162]; turn variants −0.17 to −0.33; a joint move-and-shoot search
−0.02 / −0.01; projectile velocity fans −0.02 / −0.12; collision sub-step
sampling −0.03; a residual learned policy on top of the champion +0.011
[−0.031, +0.055] (its greedy version was identical to the champion).

**What it tells us:** the tracking and timing details of the vision path are
not where the losses are; a dozen careful fixes to them moved nothing. The
one thing that did move the numbers the next night (fire alternation) was in
the game's fire routine, not in the bot's perception.
</details>

<a id="fire-alternation"></a>
<details>
<summary>✅ <b>Fire alternation</b> (Sep 14–15 2026): switch the fire stick between two targets every tick</summary>

**Where it came from:** the game's own fire routine. It counts frames since the
fire direction last changed, fires when the count reaches 2, then every 8
frames while the direction is held, and any change resets the count. Our bot
decides every 4 frames, so alternating between two live targets fires every 4
frames instead of every 8, and the main target still gets a shot every 8.

**What happened:** on the emulator-proxy farm deaths per wave fell from 1.13 to
0.84 (NET +0.31), confirmed on 576 fresh games per side (+0.31, interval +0.29
to +0.33). On the real Xbox code with perfect information, W25–40 deaths per
wave fell from 1.22 to 0.76. On real video with the shipping setup, 12 games a
side: W5–25 1.06 → 0.81, W25–40 1.33 → 1.10, ten of twelve games reached the
W40 cap against one of twelve. Uncapped video games then reached **W117**, **W90**
and **W198** against baseline games ending at 31, 16 and 31. Score per wave was
unchanged or slightly up throughout; rescues unchanged.

**Why it works when so much else didn't:** it doesn't ask the bot to see
better, react sooner or position differently. It removes a self-imposed cap
on how fast it kills, and killing faster is what thins the swarm before the
swarm boxes it in. Shipped on by default for video (400 px second-target
radius). Full numbers: `docs/FIRE_ALT_EXPERIMENT.md`.
</details>

## 5. Four things we measured that constrain every new idea

**1. The bot can't earn more points.** After wave 20, about 90% of score is rescue
bonus. The perfect-information bot rescues the same ~8 of 25 civilians on rich
waves. Every attempt to earn more made things worse
([details](#rescue-more-civilians)).

**2. The bot isn't blind.** About 90% of enemies detected, flat from 5 to 30+ on
screen. Player position typically within 0.6 px
([details](#is-the-vision-missing-things)).

**3. What's left is delay, and it happens before the frame reaches our code.**
Every frame is about 34 ms old when we act on it. That delay comes from the
emulator's (or the console's and capture card's) display path. A faster detector
and faster capture didn't reduce it. Aiming ahead makes up for the *predictable*
part. It can't account for things that *happen* within those 34 ms, like a shot
being fired or an enemy turning. The video bot dies about as often as the
perfect-information bot given one tick of delay (1.26 vs 1.33 deaths/wave), and
far more often than it does with no delay (1.07).

**4. Hand-written rules plus a light-touch planner beat everything else we've
built.** About 20 learned policies never matched the rules. Every planner change
that steps in more often, whether planning further ahead, preferring open space,
or wider margins, lost. The wins removed errors (labels, delay, stale data) or
added an ability (dodge planner, hunting, rescuing, shooting the launcher).

> [!IMPORTANT]
> **So the shipped video bot is at the ceiling for this design at this delay:**
> mean wave 31, median 30, half of games past wave 30, records W58 and W60.
> Reaching W100 reliably needs either a decision-maker that beats the
> perfect-information bot in late waves, or less delay in the capture hardware.

---

## 6. What's still open

Nothing below the struck-through rows has been tested to a result. This is where new ideas have room. Each has a
rough estimate of its chances, so nobody spends a week on a long shot by
accident.

| Direction | Why it might work | Chances |
|---|---|---|
| ~~**Find out what actually kills the bot on the console**~~ | Done in rounds 15-20 and again on the 100 baseline games: see [the Dec 3-4 round](#wave-number-finding) for where the lives go now. | Closed |
| ~~**Lower-delay capture on the console**~~ | Done Sep 23: the Magewell low-latency mode took the console from a mean of about 30 to about 39; the card's own cost is 16.9 ms, the floor for any card. | Closed |
| ~~**Test the tick-scale fix on the console**~~ | Done Dec 4 and Dec 6 (40 games): the planner's threat step is now 0.996-1.002 of the real one, the choice changes on about 15% of ticks, and projectile deaths per wave do not move. Mean wave 37.1 against 41.7, no gain ([the result](#tickfix-console)). | Closed |
| ~~**Swarm evasion (G2) on the console**~~ | Closed Dec 13: two `swarm2` sessions after the latch fix, net men +0.00 [−0.19, +0.20] a wave on the waves ending in 9 ([the verdict](#swarm2-verdict)). Earlier: saves 0.2-0.35 deaths on waves 19/29/39 in the lab but is NET-neutral there; console games reach waves 29 and 39 far more often. The first console session (Dec 7) did not test it: the wave latch never reset on the console ([the bug](#swarm-latch-bug), fixed in `bdc52b9`). Default off. | Closed |
| ~~**An opening for the grunt waves modelled on what strong players do**~~ | the operator's description was built and lost in the lab on Dec 7 ([the result](#gruntorbit-round)); the `human` recording idea was withdrawn Dec 13. 19 openings by strong players were measured from video ([the study](#video-study)) and built two ways on Dec 13: a wall circuit ([result](#wall-circuit): the run to the wall kills, 0.1-0.6 more deaths a wave; with G2's escape in front it matches G2) and a herd rollout planner ([result](#herd-rollout): accurate model, matches G2). Five openings end at 0.2-0.4 deaths saved per grunt wave, paid in rescues; the binding limit looks like firepower in the opening seconds. Both are on main, default-off, since 2026-12-15. | Closed for now |
| **Verify the wave counter past 99, and see whether deep games repeat** | Wave 100 is passed; the next step is to do it again. One `base5` game reached W104 with the counter stuck at 99 ([the game](#wave-104-game)); the fix in `r25-20261213` is untested on capture-card pixels. Next: plain `base6` sessions (no knobs, no `--visualize`, build `r26-20261215`): a documented game past wave 100, and whether the deeper tail of Dec 10-13 repeats or was luck. | **A test, not an idea** |
| **Grunt deaths on the deep brain waves** | Grunts are 12-29% of deaths on waves 25-40 in the lab (ACT 4), more as the waves deepen, and the missile knobs did not touch them. Not looked at yet. | **Low to moderate** |
| ~~Re-run the wall-repulsion and open-space tests on the fixed farm~~ | Done Nov 13 on the MAME lab: four wall knobs, all lost ([the wall round](#wall-round-nov13)). | Closed |
| **An exact game model + look-ahead over whole move sequences** | Planned on MAME in July; the data plumbing was built, the model never was. It's the one planner idea aimed at beating the perfect-information bot's late waves. | Low to moderate; weeks of work |
| **"Clear a route, then take it"** (plan moves and shots together) | [Shoot the launcher](#shoot-the-launcher-boxing-you-in) is a narrow version and it won on video. The general version is untested. | Low to moderate |
| 30 Hz decisions *with* eye-sync and the faster detector | 30 Hz was only tested before eye-sync existed | Low, but cheap |
| Aim-ahead per detection's own delay instead of one global value | More precise leads | Low (the lead has a wide flat optimum) |
| Shove hulks on video | Lost on MAME; hulks cause only ~5% of video deaths now | Low |
| Re-evolve on video at 576+ games per candidate | Earlier video runs used far too few games | Moderate in principle, too expensive in practice |
| A *different kind* of learned policy (e.g. learn the planner's scoring, not raw moves) | About 20 standard variants failed; a new setup would have to avoid copying moves directly | Low |

---

## 7. How to propose an idea so we can test it fast

1. **Check §1 and §4 first.** If your idea is already here, explain what's
   different now. That's a valid reason to reopen something: "you tested it before
   X existed" is exactly why 30 Hz is back on the open list.
2. **Describe the change, not the result you want.** "Target brains first while
   civilians are on the field" can be tested in an afternoon. "Play the rescue
   waves better" can't.
3. **Explain how it earns or saves lives.** A change that cuts deaths but costs
   score has a high bar. See [kiting](#circle-the-field-kiting) and
   [spawners first](#shoot-spawners-first) for how that usually ends.
4. **Check it against [§5](#5-four-things-we-measured-that-constrain-every-new-idea).**
   If it depends on earning more points, seeing better, or the planner stepping in
   more often, we've already measured those.

> [!WARNING]
> **Several ideas here were obviously right and still lost:** don't get cornered,
> stay off the walls, kill the spawners, save more civilians, dodge earlier,
> don't waste shots on hulks. Robotron punishes them in ways you can't see from
> the outside. That's not a reason to stop suggesting things. It's why we measure
> every idea instead of arguing about it.

---

*Every number here comes from a logged run. For file names, settings and exact
commands, see [STATE_OF_PLAY.md](STATE_OF_PLAY.md). How each enemy actually
behaves, from the game's own code, is in [docs/ENEMY_MODEL.md](docs/ENEMY_MODEL.md).
The raw June–July MAME lab notebook is archived at
[docs/archive/MAME_EXPERIMENT_LOG.md](docs/archive/MAME_EXPERIMENT_LOG.md).*
