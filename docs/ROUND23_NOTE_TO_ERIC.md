# Round 23 — note to Eric (2026-12-04)

Eric,

Both `base4` sessions arrived complete, folders and console text. The Box
upload works well and I can now pull from it directly, so please keep using
it. I remove the files from Box once I have them, so an empty folder means
they arrived.

## The two baseline sessions

| session | games | mean wave | best |
|---|---|---|---|
| Nov 27 | 20 | 42.2 | 71 |
| Nov 28 | 20 | 40.5 | 79 |
| both | 40 | 41.4 | 79 |
| Nov 12 (all 60 games) | 60 | 42.0 | 80 |

That is the same result as November 12. The new build plays like the old one,
as it should with the new knobs off, and the rig has not drifted: capture
rate, score reading and response time all match November 12 to within a
percent. We now have 100 games on this setup, mean wave 41.7.

One thing these sessions settle. The mean wave of a 20-game session moves
between 40.5 and 43.1 on the same build. The men lost per wave hardly moves
at all: every one of the five sessions nets between -0.054 and -0.060 men a
wave. So from now on I will judge a change by men per wave. Two sessions can
show a change of about 0.01 there. On mean wave they cannot show anything
smaller than about seven waves.

## Where the men go

With 100 games I could split the deaths by wave number.

- **Waves 9, 19, 29, 39 and so on** (60 to 80 grunts, no electrodes). The bot
  loses about 1.8 men on each of these, against about 1.1 on an ordinary
  wave. 29 of the 100 games ended on one of them. Four times out of five it
  loses a man within ten seconds of the wave starting, in the middle of the
  screen, to a grunt arriving from the side. It changes direction about seven
  times a second and gets nowhere while the ring closes.
- **The brain waves** (5, 10, 15 and so on). It loses about 1.5 men here, half
  of them to cruise missiles. But it rescues about ten family members a wave
  and earns the men back. These are the only waves after wave 10 where it
  comes out ahead.
- **Everything else** loses about a quarter of a man a wave, steadily.

## What I tested since

The emulator lab can now start a game at any wave, so I could test wave 19,
29, 39 and the deep brain waves directly, 300 tries each.

- **Sparing the last grunt.** Rebuilt properly this time: the bot really does
  hold its fire and walk the family. It still loses. The chance comes up in
  fewer than one wave in ten and the lone grunt closes in too fast. That idea
  is closed.
- **Cruise missiles.** Three approaches, including always shooting the missile
  that is lined up. All lost: the shots it takes at missiles are shots it no
  longer takes at grunts and progs.
- **Grunt waves, running for the gap.** Picking the emptiest direction and
  committing to it made things much worse. It died on the way out.
- **Grunt waves, steering by the crowd.** Instead of backing away from the one
  nearest grunt, steer toward the least crowded side, without committing.
  This saves about a quarter of a man on each of waves 19, 29 and 39, and it
  held up on a second set of games. But over whole games the net result is
  zero: the bot gives up some rescues and kills to stay alive. It is in the
  build, switched off.

## A timing error, and the next test

While looking at the missiles I found a mistake that only exists on your rig.
The bot's planner was written for a tick of four video frames (67 ms). Your
rig runs faster than that, 57 ms a tick, and the bot corrects for it. One of
those corrections is applied twice. The result is that the bot believes every
enemy and every shot moves about 14% slower than it really does, and it aims
its own shots as if its laser were faster than it is. The emulator runs at
exactly four frames a tick, so the error never showed there, which is why no
lab test ever caught it.

I measured it on all five of your sessions and it is the same in each. My
estimate of what the fix is worth is about 0.02 men a wave, a third of the
shortfall. That is only an estimate. Other settings were tuned with the
error in place, so the fix could also come out at nothing. Your console is
the only place it can be tested.

**So the next test is two sessions of 20 games with the fix switched on.**

Fresh download as usual: the GitHub page, green **Code** button, **Download
ZIP** (the `main` branch), extract into a fresh `C:\robotronai25`, rename the
folder to `robotron_ai`, venv per the README. (You can tell it is the new
build: `--list-knobs` now lists `VSEARCH_THREAT_TICK_FIX`.)

Session one:

```
.venv\Scripts\python -m robotron_ai --mode hardware --device 0 --port COM4 --loop --games 20 --capture-backend magewell --magewell-mode lowlatency --capture-res 1280x720 --sessions-dir C:\robotron_sessions --tag tickfix --knob VSEARCH_THREAT_TICK_FIX=1 --knob VSEARCH_FIRE_TICK_FIX=1 --knob VSEARCH_PLAYER_STEP_MULT=1.08 --visualize
```

Session two, the same command again, nothing changed:

```
.venv\Scripts\python -m robotron_ai --mode hardware --device 0 --port COM4 --loop --games 20 --capture-backend magewell --magewell-mode lowlatency --capture-res 1280x720 --sessions-dir C:\robotron_sessions --tag tickfix --knob VSEARCH_THREAT_TICK_FIX=1 --knob VSEARCH_FIRE_TICK_FIX=1 --knob VSEARCH_PLAYER_STEP_MULT=1.08 --visualize
```

On the console, near the top, check that the `knobs pinned:` line lists those
three knobs. No base sessions are needed this time: the 100 games we already
have are the comparison.

Please upload the whole session folder for each, one zip per session, with
the console text, the same as last time.

## If you have time for a third and fourth session

The grunt-wave steering is the only other thing worth your time, and it is
second in line. The lab says fewer deaths on the grunt waves and no net gain,
but your games reach waves 29 and 39 far more often than the lab's do, and
that is where it helped most. Same command, with the tag and knobs changed:

```
.venv\Scripts\python -m robotron_ai --mode hardware --device 0 --port COM4 --loop --games 20 --capture-backend magewell --magewell-mode lowlatency --capture-res 1280x720 --sessions-dir C:\robotron_sessions --tag swarm --knob FSM_SWARM_EVADE=4 --knob FSM_SWARM_EVADE_R=150 --knob FSM_SWARM_EVADE_MODE=1 --knob FSM_SWARM_EVADE_H=8 --knob FSM_SWARM_EVADE_WAVE_NG=50 --visualize
```

Please do not combine it with the timing fix. I have not tested the two
together.

## One question

**How do you open wave 9, 19 or 29 yourself?** Where do you go in the first
few seconds, which way do you shoot, and what do you do about the hulks? The
bot's two attempts were "run for the gap" (worse) and "drift toward the
empty side" (a little better). If you do something else, I would like to try
it.

Strider
