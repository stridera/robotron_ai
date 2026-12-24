"""Engine knobs: the planner and FSM settings an operator can change without
touching code, how they get set, and how a session records them.

The engine modules read these from the environment WHEN THEY ARE IMPORTED,
so a knob has to be in os.environ before `robotron_ai.cli` is imported.
`__main__.py` calls preload(argv) first for exactly that reason; a knob set
any later way is silently ignored. Three equivalent ways to set one:

    python -m robotron_ai ... --knob VSEARCH_CLEAR_DANGER=24 --knob VSEARCH_CLEAR_MARGIN=14
    python -m robotron_ai ... --config rig.json      # {"knobs": {"VSEARCH_CLEAR_DANGER": "24"}}
    set VSEARCH_CLEAR_DANGER=24                        # plain environment, before python

--knob wins over the config file, which wins over the shell environment.
`--list-knobs` prints the table below with current values. Every hardware
session writes the values in force into report.json ("knobs"), so a session
folder always says what produced it and tools/compare_sessions.py can show
what differed between two arms.

This module must import nothing from the engine.
"""
import json
import os
import sys
from collections import OrderedDict

# name -> (default as the engine reads it, one-line meaning)
# Defaults are the engine's own; where the vision path (the console) applies a
# different value unless the knob is pinned, the meaning says so.
REGISTRY = OrderedDict([
    # ── clearance planner (engine/clearance_planner.py) ──
    ("VSEARCH_CLEAR_DANGER", ("18", "planner danger radius, px: how close a threat may come before "
                                    "a move is ruled out. Vision path uses 21 unless pinned")),
    ("VSEARCH_CLEAR_MARGIN", ("10", "planner clearance margin, px, added around every threat when "
                                    "scoring moves. Vision path uses 12 unless pinned. Pin both "
                                    "margins together")),
    ("VSEARCH_H", ("6", "planner horizon in ticks (raising it never helped on vision)")),
    ("VSEARCH_FIRE_ALT", ("0", "1 = alternate the fire direction between the two best targets "
                               "(doubles laser throughput). Vision path: ON unless pinned; "
                               "--fire-alt / --no-fire-alt is the usual switch")),
    ("VSEARCH_FIRE_ALT_R", ("160", "px radius for the second fire target. Vision path uses 400 unless "
                                   "VSEARCH_FIRE_ALT is pinned; to change only the radius pin "
                                   "VSEARCH_FIRE_ALT=1 and this together")),
    ("VSEARCH_FIREPLAN", ("0", "1 = fire at the threat that binds the clearance (kill the launcher). "
                               "Vision path: ON unless pinned")),
    ("VSEARCH_FIREPLAN_HULK_R", ("90", "px: fire at a hulk only inside this (hulks are indestructible)")),
    ("VSEARCH_CLEAR_EXTENTS", ("0", "k > 0 = measure clearance edge to edge: centre distance minus k x (threat "
                                    "half-size + player half-size) along the line between them, ROM sprite "
                                    "sizes (hulk 14x16, grunt 10x13, spark 8x7...). Thresholds not retuned; "
                                    "try 0.5 and 1.0. 0 = centre to centre")),
    ("VSEARCH_W_SPARK", ("1.8", "danger weight of sparks (enforcer shots) relative to a grunt")),
    ("VSEARCH_W_ENF", ("1.3", "danger weight of enforcers relative to a grunt")),
    ("VSEARCH_DISCOUNT", ("0", "per-tick discount on future danger in the planner (0 = none)")),
    ("VSEARCH_ASMDYN", ("1", "1 = ROM-exact enemy motion in the planner's lookahead (keep on)")),
    ("VSEARCH_LEAST_BAD", ("0", "1 = when every move is unsafe pick the least bad (null on tests)")),
    ("VSEARCH_WALL_H", ("0", "ticks, 0 = off. Within 50 px of a wall with a spark / tank shell / cruise missile "
                             "within 200 px, simulate this many ticks per heading instead of 6. Try 10, 14")),
    ("VSEARCH_WALL_PROJ_W", ("0", "0..1, 0 = off. A projectile's clearance at a simulated step where the player "
                                  "is within 50 px of a wall is multiplied by (1 - w). Try 0.25, 0.5")),
    ("VSEARCH_WALL_LEAST_BAD", ("0", "1 = within 50 px of a wall, when no heading clears the margin take the "
                                     "max-clearance heading instead of keeping the FSM move")),
    ("VSEARCH_FRAMESKIP", ("4", "frames per decision the planner assumes (4 = 15 Hz); the loop "
                                "rescales this itself from the measured cadence, leave it")),
    # ── FSM (engine/robotron_fsm.py) ──
    ("FSM_RESCUE_SEEK", ("0", "1 = seek civilians when safe (shipped ON: brain.py sets it)")),
    ("FSM_BRAIN_RESCUE_MULT", ("1.0", "multiplier on the civilian-rescue pull")),
    ("FSM_HULK_DEFLECT", ("1", "1 = step around hulks instead of through them (validated +1.3 waves)")),
    ("FSM_HULK_DEFLECT_R", ("60", "px: hulk deflection radius")),
    ("FSM_HULK_NOFIRE", ("0", "1 = never fire at hulks (lost on MAME)")),
    ("FSM_HULK_PUSH", ("0", "1 = push hulks away with fire when cornered (lost on MAME)")),
    ("FSM_HULK_PUSH_R", ("40", "px: hulk push radius")),
    ("FSM_ADJACENT_QUARK", ("75", "px: treat a quark this close as adjacent (spawns tanks)")),
    ("FSM_HUNT", ("0", "hunt killable enemies when this many or fewer remain (0 = evolved default)")),
    ("FSM_HUNT_STANDOFF", ("90", "px: standoff distance while hunting")),
    ("FSM_NO_SHOOT_SHELLS", ("0", "1 = do not waste shots on tank shells (lost on MAME, flat on vision)")),
    ("FSM_SPAWNER_FIRE", ("0", "1 = prioritise firing at spawners (quarks/spheroids) within range")),
    ("FSM_SPAWNER_FIRE_R", ("150", "px: spawner fire range")),
    ("FSM_THREAT_FIELD", ("0", "1 = repulsive threat field steering (closed: broad and pincer-gated both lost)")),
    ("FSM_FIELD_RADIUS", ("140", "px: threat field radius")),
    ("FSM_FIELD_MAX_THREATS", ("3", "threat field pincer gate")),
    ("FSM_EDGE_DEFLECT", ("0", "1 = steer off the arena edge early (closed, lost)")),
    ("FSM_EDGE_DEFLECT_M", ("55", "px: edge deflection margin")),
    ("FSM_BUFFER_SCALE", ("1.0", "scales the FSM's collision buffers (1.15 and 1.30 both lost)")),
    ("FSM_KITE", ("0", "kiting mode 0-3 (all lost on MAME)")),
    ("FSM_ALWAYS_FIRE", ("0", "1 = hold fire every tick (parked)")),
    ("FSM_HULK_CLOSING", ("0", "1 = shoot a hulk only while it is closing on the player (or within 25 px); "
                               "one walking away gets no shot, the next target does. Movement unchanged")),
    ("FSM_FIRE_SKIP_RECEDING", ("0", "Vision default 1. 1 = do not aim at sparks / tank shells flying away from the player "
                                     "(unless it walks toward them, or a shell will bounce back within 40 px "
                                     "in 8 ticks); never skips cruise missiles. Movement unchanged")),
    ("FSM_FIRE_FALLBACK_REACH", ("0", "Vision default 250. px, 0 = off. When the FSM has no target, aim at the nearest killable "
                                      "within this reach that is lined up (+-12 deg) with a fire direction "
                                      "instead of along the move direction (which shoots civilians)")),
    ("FSM_WALL_LEAVE", ("0", "ticks, 0 = off. After this many consecutive ticks within 50 px of a wall, "
                             "head inward (perpendicular to the wall, diagonal in a corner) when that heading "
                             "clears the danger radius; until > 90 px from every wall. Not while a family "
                             "member is within 60 px. Try 15, 30")),
    ("FSM_SAVE_GRUNT", ("0", "N, 0 = off. Endgame farming: with civilians out and only <= N grunts left, "
                             "release the fire stick and rescue (protects the last N grunts from fire when "
                             "<= N+3 killables remain). Ends on: no civilian, Brain/Prog present, grunt within "
                             "45 px, hulk within 80 px of the civilian, or 12 s used. Try 1")),
    ("FSM_SAVE_MAX_S", ("12", "seconds of game time (ticks x 57.1 ms) FSM_SAVE_GRUNT may hold per wave before "
                              "it locks out; was wall time before 2026-11-26")),
    ("FSM_SAVE_EXTRA", ("3", "FSM_SAVE_GRUNT's protect stage starts when killables <= N + this. 99 = spare the N "
                             "farthest grunts for the whole wave (only hold time then counts toward FSM_SAVE_MAX_S)")),
    ("FSM_SPARE_GRUNT", ("0", "1 = save-a-grunt v2 (engine/spare_grunt.py; takes precedence over FSM_SAVE_GRUNT). Spare the "
                              "farthest grunt once <= FSM_SPARE_START killables remain and a civilian is known, kill "
                              "everything else (never along a lane through it), then walk the civilians with fire "
                              "released and kill the grunt. State survives detection dropouts. Ends on: no civilian, "
                              "grunt within FSM_SPARE_DANGER_R, grunt speed > FSM_SPARE_SPEED, caps. Try 1")),
    ("FSM_SPARE_START", ("6", "FSM_SPARE_GRUNT: begin sparing when killables (grunts included) <= N; 99 = all wave")),
    ("FSM_SPARE_MAX_S", ("12", "FSM_SPARE_GRUNT: hold seconds per wave (game ticks x 57.1 ms) before the grunt is shot")),
    ("FSM_SPARE_PROT_S", ("40", "FSM_SPARE_GRUNT: protect-stage seconds per wave before the grunt is shot")),
    ("FSM_SPARE_DANGER_R", ("45", "FSM_SPARE_GRUNT: px, shoot the spared grunt when it is this close")),
    ("FSM_SPARE_SPEED", ("10", "FSM_SPARE_GRUNT: px/tick, shoot the spared grunt when its smoothed speed exceeds "
                              "this (it has sped up); 0 = never")),
    ("FSM_SPARE_AVOID_R", ("0", "FSM_SPARE_GRUNT: px, 0 = off. In the protect stage, with the spared grunt this close, "
                                "take the move the FSM would pick if it could SEE the grunt (flee it, as for any grunt) "
                                "unless that move closes on the grunt; fire is still decided with the grunt hidden. Try 130")),
    ("FSM_SAVE_DIAG", ("0", "1 = lab only: extra FSM_SAVE_GRUNT diagnostic counters (dg_*) in brain.save_stats; "
                            "never changes a decision")),
    ("FSM_FIRE_FALLBACK_AIM", ("0", "0/1/2, 0 = off. Replaces only the LAST fire fallback (firing along the move "
                                    "direction when nothing is lined up): 1 = fire toward the nearest enemy/"
                                    "projectile at any range, 2 = toward the best-aligned one within 400 px "
                                    "(else the nearest). Nothing on screen = old behaviour")),
    ("FSM_SPARK_PERP", ("0", "1 = flee an approaching enforcer spark (velocity known) sideways, perpendicular "
                             "to its path on the side the player is already on, instead of straight away")),
    ("FSM_ENF_HUNT", ("0", "px standoff, 0 = off. When nothing forces a dodge and no family member is close, "
                           "walk toward the nearest Enforcer (firing at it) and stop at this distance, "
                           "before long-range rescue. Try 90, 140")),
    ("FSM_SPHEROID_FIRE_R", ("0", "px, 0 = off. Fire at Sphereoids out to this distance instead of the "
                                  "chase-enemy radius (~130 px); Quarks unchanged. Try 300, 450")),
    # ── grunt-swarm openings (engine/grunt_open.py, VSEARCH_ANTI_DITHER in the planner), 2026-12 ──
    ("FSM_BREAKOUT", ("0", "1 = swarm breakout: with >= FSM_BREAKOUT_N grunts within 150 px and >= FSM_BREAKOUT_OCT "
                           "octants occupied, commit to the least blocked of the 8 corridors (hulks = walls), "
                           "fire along it, no reversals, until outside the ring")),
    ("FSM_BREAKOUT_N", ("6", "grunts within 150 px that start a breakout")),
    ("FSM_BREAKOUT_OCT", ("5", "octants (of 8) occupied by a grunt within 150 px that start a breakout")),
    ("FSM_BREAKOUT_MAX", ("90", "ticks a breakout may last")),
    ("FSM_BREAKOUT_FIRE", ("1", "1 = fire along the corridor while a grunt stands in it (0 = the FSM's own fire), "
                                 "2 = fire along it every tick and keep that aim through the planner's FIREPLAN/FIRE_ALT")),
    ("FSM_BREAKOUT_AFTER", ("0", "1 = keep the heading commitment after the ring is left, until < 3 grunts within 250 px")),
    ("FSM_BREAKOUT_REPICKS", ("3", "how often a closed corridor may be re-picked before the breakout ends")),
    ("FSM_BREAKOUT_DEV", ("1", "compass steps (45 degrees each) the planner may turn the move away from the corridor")),
    ("FSM_SWARM_EVADE", ("0", "N, 0 = off. With >= N grunts within FSM_SWARM_EVADE_R px steer by the least blocked "
                              "corridor (no commitment) instead of away from the single nearest grunt")),
    ("FSM_SWARM_EVADE_R", ("110", "px radius of FSM_SWARM_EVADE's crowd count")),
    ("FSM_SWARM_EVADE_STICK", ("0.4", "corridor-cost charge per compass step away from the last evade heading")),
    ("FSM_SWARM_EVADE_MODE", ("0", "0 = score headings by the static corridor cost, 1 = by simulated contacts with chasing "
                                    "grunts and hulks over FSM_SWARM_EVADE_H ticks")),
    ("FSM_SWARM_EVADE_H", ("6", "ticks the FSM_SWARM_EVADE_MODE=1 simulation runs")),
    ("FSM_SWARM_EVADE_WAVE_NG", ("0", "G, 0 = no gate. Evade acts only on a latched swarm wave: the most grunts seen at once "
                                       "this wave (all of them, before the FSM's nearest-10 cap) is >= G. 50 separates grunt "
                                       "swarm waves (60-80 at the start) from standard (35) and brain (25-30) waves")),
    ("FSM_SWARM_EVADE_RELEASE", ("0", "K, 0 = off. Evade stops once K or fewer grunts remain on screen")),
    ("FSM_SWARM_EVADE_FIRE", ("0", "1 = while evading, fire along the chosen corridor when a grunt stands in it")),
    ("FSM_BREAKOUT_WALL", ("0", "1 = wall escape: breakout cost without the short-runway penalty (nearer empty wall wins), ends at "
                                "the wall, starts only on a latched swarm wave (FSM_ORBIT_WAVE_NG)")),
    ("FSM_ORBIT", ("0", "1 = orbit phase: on a latched swarm wave, once outside the ring and with more than FSM_ORBIT_K "
                        "grunts, circle the grunt centroid at FSM_ORBIT_R px, hold the direction, flip only when a wall or hulk "
                        "blocks, stay off the walls, the planner still overrides an unsafe move; hands back at <= FSM_ORBIT_K")),
    ("FSM_ORBIT_R", ("150", "px standoff radius of the orbit")),
    ("FSM_ORBIT_K", ("10", "grunts at or below which the orbit hands back to the stock FSM for the rest of the wave")),
    ("FSM_ORBIT_WALL", ("60", "px from a wall inside which the orbit pushes inward")),
    ("FSM_ORBIT_GAP", ("100", "degrees: the orbit starts when the largest angular gap between the grunts within 250 px is at least this")),
    ("FSM_ORBIT_GAP_KEEP", ("60", "degrees: a running orbit yields to the escape when that gap falls below this")),
    ("FSM_ORBIT_WAVE_NG", ("50", "G: the orbit (and FSM_BREAKOUT_WALL) act only on a latched swarm wave (see FSM_SWARM_EVADE_WAVE_NG)")),
    ("FSM_WALLC", ("0", "1 = wall circuit (engine/wall_circuit.py): on a latched swarm wave run to the top/bottom wall on a committed heading, "
                        "then circle the playfield along the wall away from the grunt pack, hand back at <= FSM_WALLC_K grunts")),
    ("FSM_WALLC_SIDE", ("0", "0 = run to the nearest top or bottom wall, 1 = nearest wall of any side")),
    ("FSM_WALLC_DELAY", ("0", "ticks of stock play at the start of a life before the run to the wall")),
    ("FSM_WALLC_HOLD", ("4", "ticks the run-to-the-wall heading is held before it may be re-picked")),
    ("FSM_WALLC_AT", ("35", "px from the border at which the run to the wall ends and the circuit begins")),
    ("FSM_WALLC_INSET", ("25", "px from the border the circuit hugs")),
    ("FSM_WALLC_D", ("250", "px, 0 = off. The circuit stands still while the grunt centroid is farther than D + 30 px and no grunt is within 120 px")),
    ("FSM_WALLC_FIRE", ("0", "0 = stock fire during the circuit, 1 = fire toward the densest part of the pack, octant held >= FSM_WALLC_FIRE_N ticks, "
                             "2 = also fire along the committed heading on every tick of the run to the wall")),
    ("FSM_WALLC_FIRE_N", ("3", "ticks the held fire octant is kept")),
    ("FSM_WALLC_KEEPFIRE", ("0", "1 = the planner's FIREPLAN and FIRE_ALT may not change the wall circuit's held fire, 2 = only FIRE_ALT may not")),
    ("FSM_WALLC_RUNMODE", ("0", "1 = the run to the wall chooses its heading by a contact simulation (grunts static for the first FSM_WALLC_STATIC ticks of a wave, then chasing at FSM_WALLC_VG px/tick) over FSM_WALLC_H ticks")),
    ("FSM_WALLC_H", ("24", "ticks the FSM_WALLC_RUNMODE=1 simulation runs")),
    ("FSM_WALLC_STATIC", ("16", "ticks after the first swarm tick of a wave during which the simulated grunts stand still")),
    ("FSM_WALLC_VG", ("4.5", "px per tick the simulated grunts chase at after that")),
    ("FSM_WALLC_RUN", ("1", "0 = no run to the wall: the stock FSM / swarm evade escapes and the circuit starts once the player is at a wall with the pack on one side; 2 = the herd-rollout planner (engine/herd_rollout.py) runs until the player is at a wall with the pack on one side, then the circuit, back to the rollout when enclosed; 3 = the rollout plays the whole swarm wave (no circuit)")),
    ("FSM_ROLLOUT_M", ("3", "herd rollout: ticks one macro-move (a held heading) lasts")),
    ("FSM_ROLLOUT_D", ("8", "herd rollout: macro-moves of the search depth (M x D ticks look-ahead)")),
    ("FSM_ROLLOUT_B", ("8", "herd rollout: beam width")),
    ("FSM_ROLLOUT_RCOL", ("34", "herd rollout: px within which a grunt (or other mover) counts as a collision")),
    ("FSM_ROLLOUT_RHULK", ("42", "herd rollout: the same for hulks")),
    ("FSM_ROLLOUT_KILLS", ("2", "herd rollout: grunts the modelled laser removes per macro-move in the chosen lane (every other macro-move gets 2, the rest 1)")),
    ("FSM_ROLLOUT_RANGE", ("330", "herd rollout: px reach of the modelled laser")),
    ("FSM_ROLLOUT_KRANGE", ("130", "herd rollout: px within which the modelled laser credits a kill (credited at the end of the macro-move)")),
    ("FSM_ROLLOUT_NHITS", ("1", "herd rollout: macro-moves of fire in a grunt's lane that remove it in the model (2 = slower, more cautious kill credit)")),
    ("FSM_ROLLOUT_LANE", ("18", "herd rollout: half width (px) of a fire lane")),
    ("FSM_ROLLOUT_W_WALL", ("3.0", "herd rollout cost: distance to the nearest top/bottom wall (all four with FSM_WALLC_SIDE=1), per macro-move, saturating at 160 px")),
    ("FSM_ROLLOUT_W_CEN", ("2.0", "herd rollout cost: shortfall of the distance to the grunt centroid below FSM_ROLLOUT_CEN")),
    ("FSM_ROLLOUT_CEN", ("250", "herd rollout: px of centroid distance that costs nothing")),
    ("FSM_ROLLOUT_W_RISK", ("1.5", "herd rollout cost: soft contact risk (grunts around 55 px)")),
    ("FSM_ROLLOUT_W_DEN", ("0.25", "herd rollout cost: grunts within 80 px")),
    ("FSM_ROLLOUT_W_KILL", ("0.4", "herd rollout reward: modelled kills")),
    ("FSM_ROLLOUT_W_TURN", ("0.15", "herd rollout cost: compass steps turned against the previous macro-move")),
    ("FSM_ROLLOUT_AGE", ("0", "herd rollout (FSM_WALLC_RUN=2): ticks of the wave after which the rollout stops and the escape is left to the stock FSM / swarm evade with the circuit-only logic (0 = never)")),
    ("FSM_ROLLOUT_WORST", ("0", "herd rollout cost: contact within the first macro-move if every grunt steps on every tick (worst case; 0 = off)")),
    ("FSM_ROLLOUT_STICK", ("0", "herd rollout cost: extra cost per compass step the first macro-move turns away from the heading executed last tick (commitment)")),
    ("FSM_ROLLOUT_W_CORNER", ("2.0", "herd rollout cost: being within 80 px of a top/bottom wall and a side wall")),
    ("FSM_ROLLOUT_PSCALE", ("1.0", "herd rollout: multiplier on the modelled per-tick grunt move probability")),
    ("FSM_ROLLOUT_FIRE", ("1", "herd rollout: 0 = stock fire, 1 = the planned fire survives FIRE_ALT, 2 = survives FIREPLAN too")),
    ("FSM_ROLLOUT_KP", ("0", "herd rollout: 1 = model the grunt speed from the kills so far (ROM $3A96: every kill speeds the survivors up until ~10 kills) instead of the wave age")),
    ("FSM_ROLLOUT_HOLD", ("0", "herd rollout with KP: below this many kills fire only along the planned heading at a grunt within FSM_ROLLOUT_HRANGE px (0 = off); no other fire")),
    ("FSM_ROLLOUT_HRANGE", ("100", "herd rollout: px reach of the path-clearing shot while the fire is held")),
    ("FSM_ROLLOUT_VETO", ("0", "herd rollout: 1 = the clearance planner does not see grunts during the rollout run (it still vetoes spheroids, enforcers, shots, hulks); 2 = only during the first FSM_ROLLOUT_VETO_AGE ticks of the wave")),
    ("FSM_ROLLOUT_VETO_AGE", ("20", "herd rollout: ticks of the wave during which FSM_ROLLOUT_VETO=2 blinds the clearance planner to grunts")),
    ("FSM_ROLLOUT_TIME", ("0", "herd rollout: 1 = count the planner's wall time in bo_roll_plan_us (lab only)")),
    ("FSM_WALLC_GAP", ("100", "degrees: with FSM_WALLC_RUN=0 the circuit starts when the largest angular gap between the grunts within 250 px is at least this")),
    ("FSM_WALLC_GAP_KEEP", ("60", "degrees: with FSM_WALLC_RUN=0 a running circuit yields to the escape when that gap falls below this")),
    ("FSM_WALLC_DEV", ("8", "compass steps the planner may turn the move away from the wall circuit's heading in the run to the wall (8 = unlimited)")),
    ("FSM_WALLC_DEV_B", ("8", "the same during the circuit")),
    ("FSM_WALLC_K", ("10", "grunts at or below which the wall circuit hands back to the stock FSM for the rest of the wave")),
    ("FSM_WALLC_WAVE_NG", ("50", "G: the wall circuit acts only on a latched swarm wave (see FSM_SWARM_EVADE_WAVE_NG)")),
    ("VSEARCH_ANTI_DITHER", ("0", "0 = off; 3 = block reversals (>= 135 degrees), 2 = also 90-degree turns, "
                                  "while the last heading is safe and the new one does not beat it by the margin")),
    ("VSEARCH_ANTI_DITHER_MARGIN", ("12", "px of clearance the new heading must beat the last one by to be allowed")),
    ("VSEARCH_ANTI_DITHER_NG", ("0", "N, 0 = always. Anti-dither only with >= N grunts within 150 px")),
    # ── target choice (engine/tactics.py, planner, FSM; 2026-12-23). The wave-number ones need brain.set_wave ──
    ("FSM_ELEC_EXTENTS", ("0", "k, 0 = off. Waves 10, 20, ... have an 18x7 electrode (ROM) and sprites are reported "
                               "from their top-left side: move this wave's electrodes to their centre and treat the "
                               "part beyond the standard 10x9 (x k) as solid. Needs the wave number. Try 1")),
    ("FSM_HULK_CLUSTER", ("0", "R px, 0 = off. Veto a heading that takes the player within R of >= 2 hulks, when "
                               "another heading is as safe. Try 70")),
    ("FSM_HULK_CLUSTER_FAM", ("0", "1 = with FSM_HULK_CLUSTER on, also ignore family whose straight path runs into "
                                   "such a hulk pair")),
    ("FSM_FAM_CLUSTER", ("0", "1 = brain waves (needs the wave number), 2 = all waves: head for a group of >= 3 family "
                              "within 100 px when it is at most 1.5x as far as the nearest member")),
    ("FSM_ENDGAME_FOCUS", ("0", "N, 0 = off. With <= 2 civilians and <= N killables, hunt spheroids / quarks / tanks / "
                                "brains before walking to far civilians. Try 6, 12")),
    ("FSM_MIKEY_LAST", ("0", "1 = brain waves (needs the wave number): leave the Mikey the brains walk to until the "
                             "other family are collected")),
    ("FSM_MIKEY_LAST_BRAINS", ("1", "FSM_MIKEY_LAST: only while at least this many brains are on screen")),
    # ── cruise missiles (engine/missile_knobs.py, FSM, planner; 2026-12) ──
    ("FSM_MISSILE_LANE_R", ("0", "px, 0 = off. Missile-lane fire priority: a cruise missile within this distance that lies "
                                 "within FSM_MISSILE_LANE_W px of one of the 8 fire lanes gets that lane fired now, ahead of "
                                 "other targets and exempt from fire alternation. Try 120")),
    ("FSM_MISSILE_LANE_W", ("10", "px: how far off a fire lane a missile may sit and still count as on it "
                                 "(FSM_MISSILE_LANE_R must be on)")),
    ("FSM_MISSILE_LANE_GAP", ("0", "ticks. After a missile-lane override leave this many ticks to the normal fire logic "
                                    "and alternation before overriding again (a held direction fires only every 8 frames)")),
    ("FSM_MISSILE_LANE_URGENT", ("0", "px, 0 = off. No missile-lane override while a non-missile killable hostile "
                                      "(grunt, prog, enforcer, spark...) is this close to the player. Try 70")),
    ("FSM_MISSILE_LANE_EMPTY", ("0", "1 = the missile-lane override replaces only a shot that would meet nothing "
                                     "(no non-family entity on the lane the normal logic chose)")),
    ("VSEARCH_MISSILE_STRAIGHT", ("0", "steps, 0 = off. The planner flies a cruise missile straight along its tracked "
                                       "velocity for this many simulated steps before it starts chasing (the ROM re-aims "
                                       "missiles only every <= 8 ticks). Try 2, 4")),
    ("VSEARCH_FIRE_TICK_FIX", ("0", "1 = the same unit fix on the fire side: the receding-projectile gate compares the player "
                                    "and threats per decision tick, and the laser aim lead counts flight time in decision "
                                    "ticks. Small; no effect when the tick scale is 1")),
    ("VSEARCH_PLAYER_STEP_MULT", ("1.0", "factor on the planner's player step (DXY x k) once the tick scale adapts (console only). "
                                         "The console's k is the MEDIAN tick; the real step is 1.07-1.09 x DXY x k. Try 1.08")),
    ("FSM_MISSILE_FIRE_R", ("0", "px, 0 = off. Wider fire tier for cruise missiles (the normal projectile tier is "
                                 "~104 px): a missile this close is shot at when nothing nearer was. Try 150")),
    ("FSM_MISSILE_STALL", ("0", "ticks, 0 = off. Anti-stall under a missile swarm: with >= 3 missiles visible, the "
                                 "nearest within 150 px, < 30 px travelled in the last 8 ticks and a free heading "
                                 "available, commit to that heading (diagonals preferred) for this many ticks. Try 3")),
    ("FSM_MISSILE_STALL_N", ("3", "missiles that must be visible for FSM_MISSILE_STALL")),
    ("FSM_MISSILE_STALL_R", ("150", "px: the nearest missile must be this close for FSM_MISSILE_STALL")),
    ("VSEARCH_W_MISSILE", ("1.6", "danger weight of a cruise missile in the planner (grunt = 1)")),
    ("VSEARCH_THREAT_TICK_FIX", ("0", "1 = simulate threats at their tracked per-decision-tick velocity instead of "
                                      "velocity x the adaptive tick scale (the console's scale ~0.86 made missiles "
                                      "~14% slow in the planner). No effect when the tick scale is 1, as in the lab")),
])

# Knobs the brain overrides on the vision path unless the operator pins them.
VISION_EFFECTIVE = {"VSEARCH_CLEAR_DANGER": "21", "VSEARCH_CLEAR_MARGIN": "12",
                    "VSEARCH_FIRE_ALT": "1", "VSEARCH_FIRE_ALT_R": "400",
                    "VSEARCH_FIREPLAN": "1", "FSM_RESCUE_SEEK": "1",
                    "FSM_FIRE_SKIP_RECEDING": "1", "FSM_FIRE_FALLBACK_REACH": "250"}

PREFIXES = ("VSEARCH_", "FSM_", "ROBOTRON_")
APPLIED = OrderedDict()      # what preload() put into the environment, in order


def parse_pair(text):
    if "=" not in text:
        raise ValueError(f"--knob wants NAME=VALUE, got {text!r}")
    k, v = text.split("=", 1)
    k = k.strip().upper()
    if not k.startswith(PREFIXES):
        raise ValueError(f"{k!r} is not an engine knob (they start with {', '.join(PREFIXES)})")
    return k, v.strip()


def _config_path(argv):
    for i, a in enumerate(argv):
        if a == "--config" and i + 1 < len(argv):
            return argv[i + 1]
        if a.startswith("--config="):
            return a.split("=", 1)[1]
    return None


def _knob_args(argv):
    out = []
    for i, a in enumerate(argv):
        if a == "--knob" and i + 1 < len(argv):
            out.append(argv[i + 1])
        elif a.startswith("--knob="):
            out.append(a.split("=", 1)[1])
    return out


def preload(argv, environ=None):
    """Put the config file's "knobs" and every --knob into the environment.
    Called by __main__ before the CLI is imported. Returns what it set."""
    env = os.environ if environ is None else environ
    applied = OrderedDict()
    path = _config_path(argv)
    if path:
        try:
            with open(path, encoding="utf-8") as f:
                cfg = json.load(f)
        except (OSError, ValueError) as e:
            sys.exit(f"error: --config {path}: {e}")
        for k, v in (cfg.get("knobs") or {}).items():
            k2, v2 = parse_pair(f"{k}={v}")
            applied[k2] = v2
    for text in _knob_args(argv):
        try:
            k, v = parse_pair(text)
        except ValueError as e:
            sys.exit(f"error: {e}")
        applied[k] = v
    for k, v in applied.items():
        env[k] = v
        APPLIED[k] = v
    return applied


# brain.py seeds these into the environment at import (setdefault), so their
# mere presence in os.environ does not mean the operator pinned them.
BRAIN_SEEDED = {"VSEARCH_ASMDYN": "1", "VSEARCH_H": "6", "VSEARCH_CLEAR_DANGER": "18",
                "VSEARCH_CLEAR_MARGIN": "10", "FSM_RESCUE_SEEK": "1"}


def pinned(env, applied=None):
    """Knobs the operator set: via preload (--knob / config) or found in the
    environment with a value the brain would not have seeded."""
    applied = APPLIED if applied is None else applied
    out = set(applied)
    for k in env:
        if k.startswith(PREFIXES) and k != "ROBOTRON_ARM" and k not in out:
            if k not in BRAIN_SEEDED or env[k] != BRAIN_SEEDED[k]:
                out.add(k)
    return out


def effective_values(environ=None, vision=True, applied=None):
    """Every registered knob with the value actually in force, following
    brain.py's rules for the vision path: the vision margins apply only if
    NEITHER margin is pinned, the vision fire-alt radius only if
    VSEARCH_FIRE_ALT is not pinned, fireplan only if not pinned, and FSM_FIRE_SKIP_RECEDING
    (1) / FSM_FIRE_FALLBACK_REACH (250) each only if that knob is not pinned. Plus any
    unregistered knob the operator set. Written into report.json."""
    env = os.environ if environ is None else environ
    pin = pinned(env, applied)
    out = OrderedDict()
    for k, (default, _) in REGISTRY.items():
        out[k] = env.get(k, default)
    if vision:
        if not ({"VSEARCH_CLEAR_DANGER", "VSEARCH_CLEAR_MARGIN"} & pin):
            out["VSEARCH_CLEAR_DANGER"], out["VSEARCH_CLEAR_MARGIN"] = "21", "12"
        if "VSEARCH_FIRE_ALT" not in pin:
            out["VSEARCH_FIRE_ALT"], out["VSEARCH_FIRE_ALT_R"] = "1", "400"
        if "VSEARCH_FIREPLAN" not in pin:
            out["VSEARCH_FIREPLAN"] = "1"
        # independent of each other: pinning one leaves the other's vision default
        if "FSM_FIRE_SKIP_RECEDING" not in pin:
            out["FSM_FIRE_SKIP_RECEDING"] = "1"
        if "FSM_FIRE_FALLBACK_REACH" not in pin:
            out["FSM_FIRE_FALLBACK_REACH"] = "250"
        out["FSM_RESCUE_SEEK"] = env.get("FSM_RESCUE_SEEK", "1")
    for k in sorted(env):
        if k.startswith(PREFIXES) and k not in out and k != "ROBOTRON_ARM":
            out[k] = env[k]
    return out


def current_values(environ=None, vision=True):
    return effective_values(environ, vision)


def config_dict(cfg):
    """The effective CLI settings as plain JSON for report.json (only
    simple values; paths and objects are stringified)."""
    out = OrderedDict()
    for k in sorted(vars(cfg)):
        v = getattr(cfg, k)
        if isinstance(v, (int, float, str, bool, type(None))):
            out[k] = v
        elif isinstance(v, (list, tuple)):
            out[k] = [x if isinstance(x, (int, float, str, bool)) else str(x) for x in v]
        else:
            out[k] = str(v)
    return out


def describe(environ=None, vision=True):
    """The --list-knobs text."""
    env = os.environ if environ is None else environ
    eff = effective_values(env, vision)
    pin = pinned(env)
    L = ["engine knobs (set with --knob NAME=VALUE, a config \"knobs\" block, or the environment)",
         "", f"{'knob':<26}{'default':>8}{'in force':>10}  meaning"]
    for k, (default, meaning) in REGISTRY.items():
        mark = "*" if k in pin else " "
        L.append(f"{k:<26}{default:>8}{eff[k]:>9}{mark}  {meaning}")
    L.append("")
    L.append("  * = pinned for this run. 'in force' is the value the " +
             ("vision path (console)" if vision else "memory path") + " will run with;")
    L.append("    the brain applies its vision defaults only to knobs that are not pinned, so")
    L.append("    pinning one margin leaves the other at the engine default (pin both).")
    L.append("  Closed knobs (measured, lost or null) are listed in STATE_OF_PLAY.md section 5g;")
    L.append("  candidates worth a console A/B are in docs/CONSOLE_HANDOFF.md.")
    return "\n".join(L)
