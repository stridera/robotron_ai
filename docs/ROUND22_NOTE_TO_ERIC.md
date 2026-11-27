# Round 22 — note to Eric (2026-11-27)

Eric,

Thank you for the November 12 batch. Here is what it said, what we tested
since, and what I would like you to run next.

## The November 12 batch

Four sessions of 20 games, run base, conf20, base, conf20:

| session | mean wave |
|---|---|
| base | 38.4 |
| conf20 | 41.9 |
| base | 43.1 |
| conf20 | 40.9 (wave 80, ties the record) |

Pooled, conf20 is 41.4 and base is 40.8. That is no difference. The two base
sessions differ from each other by almost five waves on the same build, which
is how much a 20-game session moves by luck alone. So the detector confidence
stays at the default (0.30), and that question is closed. The wave-80 game is
real and ties your best; it just does not show that conf20 does anything.

## Deaths at the wall

You have seen that nearly half the deaths happen next to a wall. I tested
that properly in the emulator lab on Nov 13: four different ways of making
the bot treat the wall specially (look further ahead there, walk away from
the wall after a while, count shots as closer there, pick the least-bad move
there). All four lost. One of them did exactly what it was built to do, and
there were fewer deaths at the wall, but more deaths in the middle of the
room, by more than it saved. The bot does not die at the wall because it is
at the wall. It ends up at the wall because that is where the enemy shots
push it, and the death follows it wherever it goes. So wall deaths are not a
separate thing to fix, and I have stopped working on them.

## The civilian you saw it shooting

You noticed the bot "shooting at the civilian it is walking to". You were
right about what you saw, and here is what is happening. The family is never
a target. But when the bot has nothing to shoot at that is lined up with one
of the eight fire directions, the gun used to fire along the direction the bot
was walking, and that can be straight at the civilian it is walking toward.
Your own session data says 3.8% of shots point at nothing but a civilian, and
28% of shots hit nothing at all. (Since the last round the bot already
prefers an enemy that is lined up within 250 px; the civilian shots are what
is left when none is.)

I built two fixes and tested them in the lab, 300 games each: when nothing is
lined up, fire toward the nearest enemy, or toward the best-lined-up enemy
within 400 px, instead of along the walking direction. Both did what they
should in one respect: deaths from enemy bullets fell by about 0.02 a wave.
But the bot also scored a little less per wave
(the old shots that went nowhere were not all wasted), and the net result was
-0.01 and -0.008 men a wave. That is a tie with base, not a win, well inside
what 300 games can resolve. So the fix is in the build, switched off, and
nothing changes unless you ask for it.

While I was at it I tested four more ideas: stepping sideways out of an
enforcer's shot instead of backing away, walking up to the enforcer to kill
the shooter, shooting spheroids from much further away, and sparing the
last grunt of a wave on purpose to buy time for the civilians. The first
three lost in the lab, most of them clearly. The grunt idea did not get a
fair test: the bot held its fire for only a fraction of a second at a time,
so it collected no more civilians than before. It needs a rebuild before it
is worth your time. None of these is in the next test. The numbers are in
`WHAT_WE_TRIED.md`.

## The next test

No winner this round, so I am not asking for a comparison. What I need is a
fresh baseline on this build, so the next change can be measured against it:
**two plain sessions of 20 games each, no knobs.** The play should be the
same as November 12 (that is checked: with the new knobs off, the bot makes
exactly the same decisions), and if it is not, those two sessions will tell
us so.

Fresh download as usual: the GitHub page, green **Code** button, **Download
ZIP** (the `main` branch), extract into a fresh `C:\robotronai24`, rename the
folder to `robotron_ai`, venv per the README. (You can tell it is the new
build: `--list-knobs` now lists `FSM_FIRE_FALLBACK_AIM`.)

Session one:

```
.venv\Scripts\python -m robotron_ai --mode hardware --device 0 --port COM4 --loop --games 20 --capture-backend magewell --magewell-mode lowlatency --capture-res 1280x720 --sessions-dir C:\robotron_sessions --tag base4 --visualize
```

Session two, the same command again, nothing changed:

```
.venv\Scripts\python -m robotron_ai --mode hardware --device 0 --port COM4 --loop --games 20 --capture-backend magewell --magewell-mode lowlatency --capture-res 1280x720 --sessions-dir C:\robotron_sessions --tag base4 --visualize
```

Both sessions use the tag `base4` on purpose, so the comparison tool pools
them into one arm. On the console, near the top, check that the line says
`knobs pinned: none`.

**Please send me the whole session folder for each of the two sessions**,
`C:\robotron_sessions\<date>_base4`, one zip per session, with the console
text. Last time one of the base sessions only arrived as its wave log, and a
session without the full folder cannot be analysed the same way as the rest.
If the upload is too large, leave out the `deaths` subfolder (the death
pictures) and send everything else in the folder.

## If you want death pictures from late games

The trace keeps death pictures for the first 120 deaths of a session. A
20-game session that goes deep has far more deaths than that, so the later
games have none. If you want pictures from the late waves too, add
`--max-deaths 600` to the command. It makes the session folder much larger
(about 4 MB a death), which is why it is off by default. It does not change
how the bot plays.

Strider
