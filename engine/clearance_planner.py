"""Minimal-deviation multi-step analytic clearance planner (the champion's brain).

Extracted from search_value.py (2026-07-01) so the eval harness, eval_protocol
promotions, and future live deploys share ONE implementation. Behavior-identical
to the N=100-validated champion: VSEARCH_CLEAR H=6 DANGER=18 MARGIN=10, ASM-true
dynamics (VSEARCH_ASMDYN=1 default).

Config via the same env vars search_value.py used, read at import:
  VSEARCH_H, VSEARCH_CLEAR_DANGER, VSEARCH_CLEAR_MARGIN, VSEARCH_ASMDYN,
  VSEARCH_FIREPLAN, VSEARCH_FIREPLAN_HULK_R, VSEARCH_CLEAR_EXTENTS,
  FSM_HULK_CLOSING, FSM_FIRE_SKIP_RECEDING
"""
from __future__ import annotations

import math
import os

import numpy as np

CLEAR_H = int(os.environ.get("VSEARCH_H", "6"))
CLEAR_DANGER = float(os.environ.get("VSEARCH_CLEAR_DANGER", "18"))
CLEAR_MARGIN = float(os.environ.get("VSEARCH_CLEAR_MARGIN", "10"))


def set_margins(danger: float, margin: float) -> None:
    """Rebind the safety margins after import (constants are read at call
    time, so this takes effect immediately). Used by ChampionBrain to apply
    the vision-path margins (2026-07-08 dose-response A/B: 18/10 is optimal
    on exact memory input; 21/12 (~1.15x) is optimal on vision, absorbing
    tracking noise — mean 14.4 vs 13.6, floor W10 vs W7; 1.3x regressed)."""
    global CLEAR_DANGER, CLEAR_MARGIN
    CLEAR_DANGER = float(danger)
    CLEAR_MARGIN = float(margin)


def set_fireplan(on: bool) -> None:
    """Enable/disable fire-at-the-binding-threat after import. ChampionBrain
    turns this ON for the vision path (2026-07-30, replicated 2026-07-31):
    with ~2 ticks of actuation latency a close-fired spark arrives before any
    dodge can act, so the only defence is killing the launcher — d/w 1.20 vs
    1.38 (p=.027), max wave 21.9 vs 17.5 (p=.007), and the first positive net
    life economy measured on vision. Memory input keeps its own default."""
    global FIREPLAN
    FIREPLAN = bool(on)
# Least-bad surround escape (2026-07-05): when NO heading clears the safety margin
# (fully boxed in), the old code falls back to the FSM move — which in a dense
# swarm is STAY (stand still = the classic deep-wave death). Instead pick the
# argmax-clearance heading — the least-bad direction always beats standing still.
LEAST_BAD = os.environ.get("VSEARCH_LEAST_BAD", "0") == "1"
ASMDYN = os.environ.get("VSEARCH_ASMDYN", "1") == "1"
FIREPLAN = os.environ.get("VSEARCH_FIREPLAN", "0") == "1"
FIREPLAN_HULK_R = float(os.environ.get("VSEARCH_FIREPLAN_HULK_R", "90"))
# DISCOUNT (2026-09-14, opt-in): horizon-discounted clearance. Longer horizons
# (H 8-14) always lost because the coarse chase model over-predicts danger far
# out, so every heading looked bad and the planner deviated from the FSM too
# often. With DISCOUNT g > 0 the clearance at step t counts as clr*(1 + g*t):
# near threats bind as before, far ones must be proportionally closer to bind.
# Screened together with VSEARCH_H=10. 0 = byte-identical to the champion.
DISCOUNT = float(os.environ.get("VSEARCH_DISCOUNT", "0"))
# FIRE_ALT (2026-09-14, opt-in; ROM asm:31D1-31DF + 3229): the fire task counts
# frames since the fire direction last CHANGED; a laser fires when the count
# hits 2 and then every 8 frames while the direction is held; a change clears
# the count. At our 4-frame decision tick, holding gives one shot per 8 frames;
# alternating between two directions every tick gives a shot every 4 frames —
# the same rate toward the primary target plus a free shot toward a second.
# With FIRE_ALT=1, when this tick's fire direction equals last tick's and
# another killable non-hulk threat within FIRE_ALT_R lies in a different
# compass direction, fire at that one instead this tick.
FIRE_ALT = os.environ.get("VSEARCH_FIRE_ALT", "0") == "1"
FIRE_ALT_R = float(os.environ.get("VSEARCH_FIRE_ALT_R", "160"))
LAST_FIRE = 0
_FIRE_ALT_SKIP = frozenset(("Player", "Mikey", "Mommy", "Daddy", "Hulk"))
# Per-class clearance weights for the two spark-band A/B knobs (2026-07-30).
# Both measured FLAT at 1.15-2.4x on vision — kept as env knobs, not defaults.
SPARK_W = float(os.environ.get("VSEARCH_W_SPARK", "1.8"))
ENF_W = float(os.environ.get("VSEARCH_W_ENF", "1.3"))
# ── cruise-missile model knobs (2026-12; default off = bit-identical) ─────────────────────────
# VSEARCH_W_MISSILE: danger weight of a cruise missile (grunt = 1; the model has used 1.6). Larger = the
#   planner keeps farther from missiles.
# VSEARCH_THREAT_TICK_FIX=1: do not multiply tracked threat velocities by TICK_SCALE. The tracker's
#   velocities are px per DECISION tick (consecutive samples), and a planner step is one decision tick (the
#   player moves DXY*k per step), so on a console whose tick adapts to k ~ 0.86 the threats were simulated
#   14% slow (measured 11% short on console traces). In the lab k = 1 and this changes nothing.
MISSILE_W = float(os.environ.get("VSEARCH_W_MISSILE", "1.6"))
THREAT_TICK_FIX = os.environ.get("VSEARCH_THREAT_TICK_FIX", "0") == "1"
# VSEARCH_MISSILE_STRAIGHT=K (steps, 0 = off): the ROM re-aims a cruise missile only every <= 8 ticks and it flies
#   straight in between, but the planner's chaser model re-aims it every step. With K > 0 a missile flies
#   along its tracked velocity for the first K simulated steps and chases only after that.
MISSILE_STRAIGHT = int(os.environ.get("VSEARCH_MISSILE_STRAIGHT", "0"))
# VSEARCH_FIRE_TICK_FIX=1: the same unit fix on the fire side. _alternate_fire compared the player's per-step move
#   (DXY, already x k) with threat velocities x k again; brain._player_vel divided the player's step by k (px per
#   nominal tick) against threat velocities in px per decision tick; the laser lead v*d/56 counted flight time in
#   nominal ticks against a per-decision-tick velocity (needs d/(56 k)). All three are small (receding gate and
#   a ~2 px aim lead) and vanish at k = 1.
# THREAT_SCALE_INJECT / FIRE_SCALE_INJECT: LAB ONLY (mame_lab_pkg sets them from LAB_THREAT_SCALE_INJECT /
#   LAB_FIRE_SCALE_INJECT). They make the lab, where k = 1, commit the console's double-scaling error with factor f:
#   threat velocities x f in the planner dynamics (threats move f times too slowly against a correct player), and
#   on the fire side threat velocity x f / player step / f / laser lead x f. None = off.
# VSEARCH_PLAYER_STEP_MULT (default 1.0): factor on the player step DXY x k when the tick scale adapts (console only; the
#   lab keeps k = 1 and is untouched). k comes from the MEDIAN decision period, but the player covers distance per MEAN
#   period, which jitter pushes 1-2 ms higher: on the five console sessions the real step is 1.07-1.09 x DXY x k.
PLAYER_STEP_MULT = float(os.environ.get("VSEARCH_PLAYER_STEP_MULT", "1.0"))
FIRE_TICK_FIX = os.environ.get("VSEARCH_FIRE_TICK_FIX", "0") == "1"
THREAT_SCALE_INJECT = None
FIRE_SCALE_INJECT = None


def fire_k() -> float:
    """The factor the fire-side code (alternation gate, brain._player_vel) applies to threat velocities (and
    divides the player step by): 1.0 with the fix, the lab injection if set, else TICK_SCALE (the console today)."""
    if FIRE_TICK_FIX:
        return 1.0
    return TICK_SCALE if FIRE_SCALE_INJECT is None else FIRE_SCALE_INJECT


LAST_CLR = None          # per-heading clearance (index d-1) of the last planner search with threats, else None
# ── end cruise-missile model knobs ──

# CLEAR_EXTENTS k (2026-11, opt-in A/B, 0 = off = byte-identical): the clearance is
# measured between sprite CENTRES, but a hulk (14x16 ROM px) or an electrode is
# far wider than a spark (8x7), so the same centre distance means very different
# real gaps. With k > 0 the distance is edge-to-edge along the line between the
# two: max(0, centre_dist - k*(threat_extent + player_extent)), each extent being
# the box half-size along that direction (ROM sprite sizes, docs/SPRITE_DATA.md;
# player hitbox ~8x12, docs/ENEMY_MODEL.md). Thresholds are NOT retuned: k only
# makes big things count as closer. Electrodes use their widest frame (10 px) —
# the docs give no per-wave electrode shape.
CLEAR_EXTENTS = float(os.environ.get("VSEARCH_CLEAR_EXTENTS", "0"))
# FSM_ELEC_EXTENTS (engine/tactics.py, default off): (hx, hy) planner px by which this wave's
# electrode reaches beyond the standard 10x9 sprite, set by brain.py every tick; None = none.
ELEC_EXCESS = None
# Planner px per ROM pixel: the player walks 1 px/frame per axis (ENEMY_MODEL.md)
# and DXY below is 9.5/9.2 planner px per 4 frames.
_PX_PER_ROM_X, _PX_PER_ROM_Y = 2.375, 2.3
_ROM_SIZE = {"Hulk": (14, 16), "Brain": (14, 16), "Grunt": (10, 13), "Prog": (10, 13),
             "Electrode": (10, 9), "Enforcer": (10, 11), "EnforcerBullet": (8, 7),
             "TankShell": (8, 7), "CruiseMissile": (6, 4), "Quark": (16, 15),
             "Sphereoid": (16, 15), "Tank": (16, 15)}
_ROM_DEFAULT = (10, 13)
_ROM_PLAYER = (8, 12)
_PLAYER_HX, _PLAYER_HY = (_ROM_PLAYER[0] / 2.0 * _PX_PER_ROM_X, _ROM_PLAYER[1] / 2.0 * _PX_PER_ROM_Y)


def _half_extent(rom):
    return rom[0] / 2.0 * _PX_PER_ROM_X, rom[1] / 2.0 * _PX_PER_ROM_Y


def set_clear_extents(k: float) -> None:
    """Set CLEAR_EXTENTS after import (tests, A/B)."""
    global CLEAR_EXTENTS
    CLEAR_EXTENTS = float(k)


# ── Wall knobs (2026-11, all OFF = byte-identical; console deaths: 44.7% happen within
# 50 px of a wall, which is 23% of the ticks, and the excess is projectiles + hulks) ──
# Wall distance is trace_report._wall_distance's: min(x, W-x, y, H-y) on the 665x492
# planner-pixel field (NOT measured from the 10 px clamp PX_MIN..PY_MAX), near = <= WALL_R.
_FIELD_W, _FIELD_H = 665.0, 492.0
WALL_R = 50.0
WALL_FAR_R = 90.0                      # FSM_WALL_LEAVE hysteresis: leaving ends beyond this
WALL_PROJ_R = 200.0                    # VSEARCH_WALL_H: a projectile this close arms the long horizon
WALL_FAMILY_R = 60.0                   # FSM_WALL_LEAVE: no override while a family member is this close
_WALL_PROJ_NAMES = frozenset(("EnforcerBullet", "Spark", "TankShell", "CruiseMissile"))
_FAMILY = frozenset(("Mikey", "Mommy", "Daddy"))
# VSEARCH_WALL_H (ticks, 0 = off): near a wall with a projectile within WALL_PROJ_R,
# simulate this many ticks per heading instead of CLEAR_H (the decision is lost 0.5-1 s
# before a wall death, past the 6-tick horizon).
WALL_H = int(os.environ.get("VSEARCH_WALL_H", "0"))
# FSM_WALL_LEAVE (consecutive ticks, 0 = off): after this many consecutive ticks within
# WALL_R of a wall, the heading the planner treats as the FSM's becomes the inward one
# (perpendicular to the nearest wall, the inward diagonal in a corner) when its clearance
# is >= CLEAR_DANGER (otherwise the FSM move stands). Stays on until the player is
# > WALL_FAR_R from every wall. Not applied while a family member is within WALL_FAMILY_R.
WALL_LEAVE = int(os.environ.get("FSM_WALL_LEAVE", "0"))
# VSEARCH_WALL_PROJ_W (0..1, 0 = off): a projectile's clearance at a simulated step where
# the PLAYER is within WALL_R of a wall is multiplied by (1 - w).
WALL_PROJ_W = float(os.environ.get("VSEARCH_WALL_PROJ_W", "0"))
# VSEARCH_WALL_LEAST_BAD (0/1): LEAST_BAD, but only while the player is within WALL_R of a wall.
WALL_LEAST_BAD = os.environ.get("VSEARCH_WALL_LEAST_BAD", "0") == "1"
_wall_dwell = 0                        # consecutive planner calls within WALL_R of a wall
_wall_leaving = False                  # FSM_WALL_LEAVE mode engaged


def set_wall_knobs(h=None, leave=None, proj_w=None, least_bad=None) -> None:
    """Set the four wall knobs after import (tests, A/B) and clear the leave state."""
    global WALL_H, WALL_LEAVE, WALL_PROJ_W, WALL_LEAST_BAD
    if h is not None:
        WALL_H = int(h)
    if leave is not None:
        WALL_LEAVE = int(leave)
    if proj_w is not None:
        WALL_PROJ_W = float(proj_w)
    if least_bad is not None:
        WALL_LEAST_BAD = bool(least_bad)
    reset_wall_state()


def reset_wall_state() -> None:
    """Forget the FSM_WALL_LEAVE dwell count (death / wave change; ChampionBrain.reset)."""
    global _wall_dwell, _wall_leaving
    _wall_dwell = 0
    _wall_leaving = False


def wall_distance(x, y) -> float:
    return min(x, _FIELD_W - x, y, _FIELD_H - y)


def inward_heading(x, y):
    """Heading 1..8 pointing away from the nearest wall: perpendicular to it, or the
    inward diagonal in a corner (an x wall AND a y wall both within WALL_R). Screen y is
    down, 1 = N (y decreasing). Defined everywhere (leave mode lasts out to WALL_FAR_R)."""
    dl, dr, dt, db = x, _FIELD_W - x, y, _FIELD_H - y
    if min(dl, dr) <= WALL_R and min(dt, db) <= WALL_R:          # corner
        sx = 1 if dl <= dr else -1                               # +1 = go east
        sy = 1 if dt <= db else -1                               # +1 = go south
        return {(1, -1): 2, (1, 1): 4, (-1, 1): 6, (-1, -1): 8}[(sx, sy)]
    m = min(dl, dr, dt, db)
    if m == dl:
        return 3
    if m == dr:
        return 7
    if m == dt:
        return 5
    return 1


def _wall_step(px, py, sprites):
    """FSM_WALL_LEAVE bookkeeping, once per planner call. Returns True while the
    override may apply (leaving mode engaged and no family member within WALL_FAMILY_R)."""
    global _wall_dwell, _wall_leaving
    wd = wall_distance(px, py)
    _wall_dwell = _wall_dwell + 1 if wd <= WALL_R else 0
    if _wall_leaving and wd > WALL_FAR_R:
        _wall_leaving = False
    if not _wall_leaving and _wall_dwell > WALL_LEAVE:
        _wall_leaving = True
    if not _wall_leaving:
        return False
    r2 = WALL_FAMILY_R * WALL_FAMILY_R
    return not any(s[2] in _FAMILY and (s[0] - px) ** 2 + (s[1] - py) ** 2 <= r2 for s in sprites)


def _box_reach(hx, hy, ux, uy):
    """Distance from a box's centre to its edge along the unit direction (ux, uy)
    (absolute components); hx/hy are half-sizes. Works on numpy arrays."""
    return np.minimum(hx / np.maximum(ux, 1e-6), hy / np.maximum(uy, 1e-6))


# ── VSEARCH_ANTI_DITHER (2026-12, grunt-swarm openings; default OFF) ──────────────────────────────
# The bot changes heading 10-12 times a second in a grunt swarm (7 reversals), walking 16% of its path as net
# displacement. K = 0 off; K = 3 blocks reversals (>= 135 degrees from the last SENT heading), K = 2 also blocks
# 90-degree turns. A blocked turn is replaced by the last heading when that heading is itself safe (clearance >=
# CLEAR_DANGER) and the FSM's new heading does not beat it by VSEARCH_ANTI_DITHER_MARGIN px, and the last heading
# is not about to run into the arena border (3 steps). With VSEARCH_ANTI_DITHER_NG = N > 0 it only applies with
# >= N grunts within 150 px (a swarm), so ordinary waves are untouched.
ANTI_DITHER = int(os.environ.get("VSEARCH_ANTI_DITHER", "0"))
ANTI_DITHER_MARGIN = float(os.environ.get("VSEARCH_ANTI_DITHER_MARGIN", "12"))
ANTI_DITHER_NG = int(os.environ.get("VSEARCH_ANTI_DITHER_NG", "0"))
ANTI_DITHER_R = 150.0
LAST_MV = 0
AD_STATS = {}


def set_anti_dither(k=None, margin=None, ng=None) -> None:
    """Set the anti-dither knobs after import (tests, A/B) and forget the last heading."""
    global ANTI_DITHER, ANTI_DITHER_MARGIN, ANTI_DITHER_NG
    if k is not None:
        ANTI_DITHER = int(k)
    if margin is not None:
        ANTI_DITHER_MARGIN = float(margin)
    if ng is not None:
        ANTI_DITHER_NG = int(ng)
    reset_dither_state()


def reset_dither_state() -> None:
    global LAST_MV
    LAST_MV = 0


def _anti_dither(px, py, fsm_mv, clr, xs, ys, nm):
    """The heading to treat as the FSM's after the anti-dither filter (see the knob comment)."""
    prev = LAST_MV
    if prev < 1 or fsm_mv == prev or _angdist(fsm_mv, prev) < ANTI_DITHER:
        return fsm_mv
    if ANTI_DITHER_NG > 0:
        r2 = ANTI_DITHER_R * ANTI_DITHER_R
        if sum(1 for n, x, y in zip(nm, xs, ys) if n == "Grunt" and (x - px) ** 2 + (y - py) ** 2 <= r2) < ANTI_DITHER_NG:
            return fsm_mv
    dx, dy = DXY[prev]
    if not (PX_MIN < px + 3 * dx < PX_MAX and PY_MIN < py + 3 * dy < PY_MAX):
        return fsm_mv                                   # the last heading runs into the border
    if clr[prev - 1] >= CLEAR_DANGER and clr[fsm_mv - 1] < clr[prev - 1] + ANTI_DITHER_MARGIN:
        AD_STATS["kept"] = AD_STATS.get("kept", 0) + 1
        return prev
    return fsm_mv
# ── end VSEARCH_ANTI_DITHER ──────────────────────────────────────────────────────────────────────


# Fire-target gating (2026-11, opt-in A/B, both default OFF; the FSM has its own
# copies, see robotron_fsm.HULK_CLOSING / SKIP_RECEDING): FIREPLAN and FIRE_ALT
# may not aim at a hulk that is walking away, nor at a spark / tank shell flying
# away from the player (never a cruise missile: it homes). Velocities passed to
# the two helpers must be in one unit (px per step); the player's is DXY[move].
HULK_CLOSING = os.environ.get("FSM_HULK_CLOSING", "0") == "1"
SKIP_RECEDING = os.environ.get("FSM_FIRE_SKIP_RECEDING", "0") == "1"
HULK_CLOSE_HARD = 25.0       # a hulk this close is shot at regardless of its heading
RECEDING_MIN_SPEED = 1.0     # slower than this the velocity is unknown (new track): never skip
BOUNCE_BACK_R = 40.0         # a shell that will come this close within BOUNCE_BACK_TICKS is kept
BOUNCE_BACK_TICKS = 8
FIRE_EXCLUDE = frozenset()   # (x, y, name) keys the fire logic must not aim at (set by brain.py)


def set_fire_gates(hulk_closing=None, skip_receding=None) -> None:
    """Set the two fire-gating knobs after import (tests, A/B)."""
    global HULK_CLOSING, SKIP_RECEDING
    if hulk_closing is not None:
        HULK_CLOSING = bool(hulk_closing)
    if skip_receding is not None:
        SKIP_RECEDING = bool(skip_receding)


def set_fire_exclude(keys) -> None:
    global FIRE_EXCLUDE
    FIRE_EXCLUDE = frozenset(keys)


def hulk_closing(px, py, pvx, pvy, hx, hy, hvx, hvy) -> bool:
    """True when the hulk is closing on the player: range rate (hulk velocity
    minus player velocity) negative, or inside the hard HULK_CLOSE_HARD radius."""
    dx, dy = hx - px, hy - py
    if dx * dx + dy * dy <= HULK_CLOSE_HARD ** 2:
        return True
    return dx * (hvx - pvx) + dy * (hvy - pvy) < 0.0


def projectile_receding(name, px, py, pvx, pvy, x, y, vx, vy) -> bool:
    """True for a spark / tank shell the player should not waste a shot on: its
    range to the player is increasing (relative velocity), the player is not
    walking toward it, and (shells) it will not bounce back within
    BOUNCE_BACK_R inside BOUNCE_BACK_TICKS steps. Cruise missiles and anything
    with an unknown velocity are never receding."""
    if name != "EnforcerBullet" and name != "TankShell":
        return False
    if vx * vx + vy * vy < RECEDING_MIN_SPEED ** 2:
        return False
    dx, dy = x - px, y - py
    if dx * (vx - pvx) + dy * (vy - pvy) <= 0.0:
        return False
    if pvx * dx + pvy * dy > 0.0:
        return False                      # walking toward it
    if name == "TankShell":
        sx, sy, svx, svy = x, y, vx, vy
        for t in range(1, BOUNCE_BACK_TICKS + 1):
            sx += svx; sy += svy
            if sx < PX_MIN or sx > PX_MAX:
                svx = -svx; sx = 2 * (PX_MIN if sx < PX_MIN else PX_MAX) - sx
            if sy < PY_MIN or sy > PY_MAX:
                svy = -svy; sy = 2 * (PY_MIN if sy < PY_MIN else PY_MAX) - sy
            if math.hypot(sx - (px + pvx * t), sy - (py + pvy * t)) < BOUNCE_BACK_R:
                return False
    return True


def _fire_blocked(name, key, px, py, pvx, pvy, x, y, vx, vy) -> bool:
    """True when the fire logic must not aim at this sprite (see the knobs above)."""
    if key in FIRE_EXCLUDE:
        return True
    if HULK_CLOSING and name == "Hulk" and not hulk_closing(px, py, pvx, pvy, x, y, vx, vy):
        return True
    return SKIP_RECEDING and projectile_receding(name, px, py, pvx, pvy, x, y, vx, vy)


# Per-env-step player displacement (obs px) by server move dir 1..8, measured
# 2026-06-28 at frameskip 4; scales linearly with frameskip (1px/frame per axis).
_FS_SCALE = int(os.environ.get("VSEARCH_FRAMESKIP", "4")) / 4.0
DXY = {1: (0.0, -9.2), 2: (9.5, -9.2), 3: (9.5, 0.0), 4: (9.5, 9.2),
       5: (0.0, 9.2), 6: (-9.5, 9.2), 7: (-9.5, 0.0), 8: (-9.5, -9.2)}
DXY = {d: (x * _FS_SCALE, y * _FS_SCALE) for d, (x, y) in DXY.items()}
_DXY_NOMINAL = {d: v for d, v in DXY.items()}
PX_MIN, PX_MAX, PY_MIN, PY_MAX = 10.0, 655.0, 10.0, 482.0

# ── decision-tick rescaling (2026-07-28) ──────────────────────────────────
# Every per-step constant here (DXY player displacement, the chase-speed
# bands, the CLEAR_H horizon) is calibrated for ONE decision step = 66.7 ms
# (15 Hz). If the live loop can't hold that — a slower host, or the real-
# hardware path where HDMI capture + serial actuation cost more — the game
# advances further per decision and every constant is silently wrong (an
# 83 ms tick makes them 25% short). set_tick_scale(k) rescales for a step
# k x the nominal duration: DXY x k, chase-speed bands x k, horizon
# CLEAR_H / k (same look-ahead TIME). Driven by the harness TickClock from
# the measured cadence; k == 1.0 (the deadline-held 15 Hz) is a no-op.
TICK_SCALE = 1.0
CLEAR_H_EFF = CLEAR_H


def set_tick_scale(k: float) -> float:
    """Rescale per-step kinematics for a decision tick k x the nominal 66.7 ms.
    Returns the clamped k actually applied. DXY is mutated IN PLACE so modules
    that did `from clearance_planner import DXY` see the update."""
    global TICK_SCALE, CLEAR_H_EFF
    k = min(max(float(k), 0.25), 4.0)
    if abs(k - TICK_SCALE) < 1e-3:
        return TICK_SCALE
    TICK_SCALE = k
    for d, (x, y) in _DXY_NOMINAL.items():
        DXY[d] = (x * k * PLAYER_STEP_MULT, y * k * PLAYER_STEP_MULT)
    CLEAR_H_EFF = int(min(max(round(CLEAR_H / k), 3), 12))
    return k


def _spd(spd, lo, hi):
    """Clamp a measured per-step speed into a class's [lo, hi] band, with the
    band scaled to the real tick duration."""
    return max(lo * TICK_SCALE, min(spd, hi * TICK_SCALE))


_FIRE_DIRS = (3, 4, 5, 6, 7, 8, 1, 2)   # compass by 45deg from East, screen y-down


def _angdist(a, b):
    d = abs(a - b)
    return min(d, 8 - d)   # compass steps 0..4


def _dir_toward(px, py, tx, ty):
    """Quantize the bearing player->target to the 1..8 compass (1=N .. 3=E .. 5=S)."""
    ang = math.degrees(math.atan2(ty - py, tx - px))   # 0=E, +90=S (screen y-down)
    return _FIRE_DIRS[int(round(ang / 45.0)) % 8]


def _classify_threat(name, vx, vy):
    """(weight, is_chaser, chase_speed, reflects). weight<=0 => ignore (family).
    ASM-grounded dynamics (ENEMY_MODEL.md §4/§9 + robomame.asm); ASMDYN=0 restores
    the pre-2026-07 model (A/B control)."""
    spd = math.hypot(vx, vy)
    if not ASMDYN:                                   # pre-2026-07 baseline (A/B control)
        if name in ("Mikey", "Mommy", "Daddy"):
            return 0.0, False, 0.0, False
        if name == "Hulk":
            return 2.5, True, _spd(spd, 2.5, 6.0), False
        if name == "Quark":
            return 2.0, False, 0.0, False
        if name in ("EnforcerBullet", "Spark", "CruiseMissile", "TankShell"):
            return 1.8, False, spd, False
        if name == "Grunt":
            return 1.0, True, _spd(spd, 5.0, 13.0), False
        if name in ("Brain", "Prog"):
            return 1.2, True, _spd(spd, 4.0, 12.0), False
        if name == "Electrode":
            return 0.8, False, 0.0, False
        return 1.0, False, spd, False
    if name in ("Mikey", "Mommy", "Daddy"):
        return 0.0, False, 0.0, False                # family — not lethal
    if name == "Hulk":
        # invincible pinning obstacle (30% of deaths) — wide berth, slow 4-dir mover
        return 2.2, True, _spd(spd, 2.0, 5.0), False
    if name == "Quark":
        # slow random wanderer, NO homing, <=~9.5px/step (asm:7201-7248)
        return 1.0, False, spd, False
    if name == "TankShell":
        # straight & fast, REFLECTS off all 4 walls (asm:7807-7857); ~half are
        # deliberate wall-bank shots (asm:7694-7757)
        return 1.8, False, spd, True
    if name == "CruiseMissile":
        # homes on the player, re-aims every <=8 ticks (asm:3082-3118)
        return MISSILE_W, True, _spd(spd, 6.0, 14.0), False
    if name == "EnforcerBullet":
        # spark: ballistic + fixed curvature, never re-homes (asm:2082-2087)
        return SPARK_W, False, spd, False
    if name == "Enforcer":
        # dives at the player, velocity ∝ distance (asm:1933-1964)
        return ENF_W, True, _spd(spd, 3.0, 22.0), False
    if name == "Grunt":
        return 1.0, True, _spd(spd, 5.0, 13.0), False   # 4px axis beeline
    if name == "Prog":
        return 1.1, True, _spd(spd, 4.0, 12.0), False
    if name == "Brain":
        # chases the nearest HUMAN, not the player (asm:2466-2475)
        return 1.1, False, spd, False
    if name == "Electrode":
        return 0.8, False, 0.0, False
    return 1.0, False, spd, False                    # Tank/Spheroid/other


def _heading_clearance(px, py, T, d, H, return_argmin=False, proj=None, mstr=None, ex=None):
    """Min weighted clearance if the player commits to heading d for H env-steps.
    T = (tx,ty,vx,vy,w,chase,spd,refl) numpy arrays. Chasers re-aim toward the
    player each step; reflectors mirror off walls with velocity negation
    (asm:7807-7857); others clamp at the border like the game's integrator
    (asm:17308-17327). T may carry two extra arrays (box half-sizes) for
    CLEAR_EXTENTS. With return_argmin, also returns the BINDING threat index.
    proj (bool array, only with VSEARCH_WALL_PROJ_W > 0): projectile-class threats.
    ex (only with ELEC_EXCESS): (mask, hx, hy) arrays; a masked threat's distance is measured to the
    box of half-size (hx, hy) around its centre instead of to the centre."""
    tx, ty, tvx, tvy, w, chase, spd, refl = T[:8]
    ppx, ppy = px, py
    dx_, dy_ = DXY[d]
    tx = tx.copy(); ty = ty.copy()
    tvx = tvx.copy(); tvy = tvy.copy()
    worst = 1e18; worst_i = 0
    for step_i in range(H):
        ppx = min(PX_MAX, max(PX_MIN, ppx + dx_))
        ppy = min(PY_MAX, max(PY_MIN, ppy + dy_))
        if chase.any():
            ax = ppx - tx; ay = ppy - ty
            dist = np.sqrt(ax * ax + ay * ay) + 1e-6
            step = spd / dist
            ch = chase if (mstr is None or step_i >= MISSILE_STRAIGHT) else chase & ~mstr
            tx = np.where(ch, tx + ax * step, tx + tvx)
            ty = np.where(ch, ty + ay * step, ty + tvy)
        else:
            tx = tx + tvx; ty = ty + tvy
        if ASMDYN:
            if refl.any():
                lo = refl & (tx < PX_MIN); hi = refl & (tx > PX_MAX)
                tvx = np.where(lo | hi, -tvx, tvx)
                tx = np.where(lo, 2 * PX_MIN - tx, np.where(hi, 2 * PX_MAX - tx, tx))
                lo = refl & (ty < PY_MIN); hi = refl & (ty > PY_MAX)
                tvy = np.where(lo | hi, -tvy, tvy)
                ty = np.where(lo, 2 * PY_MIN - ty, np.where(hi, 2 * PY_MAX - ty, ty))
            tx = np.clip(tx, PX_MIN, PX_MAX); ty = np.clip(ty, PY_MIN, PY_MAX)
        dist = np.sqrt((ppx - tx) ** 2 + (ppy - ty) ** 2)
        if ex is not None:              # FSM_ELEC_EXTENTS: only the masked (wide electrode) entries change
            dist = np.where(ex[0], np.hypot(np.maximum(np.abs(ppx - tx) - ex[1], 0.0),
                                            np.maximum(np.abs(ppy - ty) - ex[2], 0.0)), dist)
        if len(T) > 8:                  # CLEAR_EXTENTS: edge-to-edge instead of centre-to-centre
            inv = 1.0 / np.maximum(dist, 1e-6)
            ux, uy = np.abs(ppx - tx) * inv, np.abs(ppy - ty) * inv
            reach = _box_reach(T[8], T[9], ux, uy) + _box_reach(_PLAYER_HX, _PLAYER_HY, ux, uy)
            dist = np.maximum(0.0, dist - CLEAR_EXTENTS * reach)
        clr = dist / w
        if proj is not None and wall_distance(ppx, ppy) <= WALL_R:
            clr = np.where(proj, clr * (1.0 - WALL_PROJ_W), clr)
        if DISCOUNT > 0.0:
            clr = clr * (1.0 + DISCOUNT * step_i)
        i = int(clr.argmin()); m = float(clr[i])
        if m < worst:
            worst = m; worst_i = i
    return (worst, worst_i) if return_argmin else worst


def _clearance_search_impl(sprites, fsm_mv, first_fire):
    """Guarded multi-step clearance override over pre-extracted sprites
    [(x, y, name, vx, vy), ...]. Keeps the FSM move unless its heading is in
    danger and a clearly-safer heading exists (minimal deviation)."""
    global LAST_CLR
    LAST_CLR = None
    player = next((s for s in sprites if s[2] == "Player"), None)
    if player is None:
        return fsm_mv, first_fire
    px, py = player[0], player[1]
    leave = _wall_step(px, py, sprites) if WALL_LEAVE > 0 else False
    xs, ys, vxs, vys, ws, ch, sp, rf, nm = [], [], [], [], [], [], [], [], []
    hxs, hys = [], []
    for s in sprites:
        if s[2] == "Player":
            continue
        # Velocities arrive in px per NOMINAL (66.7 ms) tick. The search
        # steps are TICK_SCALE nominal ticks long (set_tick_scale), and the
        # player already moves DXY*k per step — threats must move v*k per
        # step too, or at a 30 Hz decision rate (k=0.5) every projectile
        # flies twice as fast in the simulation as on screen (2026-09-03).
        _k = 1.0 if THREAT_TICK_FIX else (TICK_SCALE if THREAT_SCALE_INJECT is None else THREAT_SCALE_INJECT)
        svx, svy = s[3] * _k, s[4] * _k
        wt, isch, speed, refl = _classify_threat(s[2], svx, svy)
        if wt <= 0.0:
            continue
        xs.append(s[0]); ys.append(s[1]); vxs.append(svx); vys.append(svy)
        ws.append(wt); ch.append(isch); sp.append(speed); rf.append(refl)
        nm.append(s[2])
        if CLEAR_EXTENTS > 0.0:
            ehx, ehy = _half_extent(_ROM_SIZE.get(s[2], _ROM_DEFAULT))
            hxs.append(ehx); hys.append(ehy)
    if not xs:
        return fsm_mv, first_fire
    T = (np.array(xs), np.array(ys), np.array(vxs), np.array(vys),
         np.array(ws), np.array(ch, dtype=bool), np.array(sp),
         np.array(rf, dtype=bool))
    if CLEAR_EXTENTS > 0.0:
        T += (np.array(hxs), np.array(hys))
    H = CLEAR_H_EFF
    proj = None
    near_wall = wall_distance(px, py) <= WALL_R
    if WALL_H > 0 and near_wall:
        pr2 = WALL_PROJ_R * WALL_PROJ_R
        if any(n in _WALL_PROJ_NAMES and (x - px) ** 2 + (y - py) ** 2 <= pr2
               for n, x, y in zip(nm, xs, ys)):
            H = max(1, int(round(WALL_H / TICK_SCALE)))
    if WALL_PROJ_W > 0.0:
        proj = np.array([n in _WALL_PROJ_NAMES for n in nm], dtype=bool)
    mstr = (np.array([n == "CruiseMissile" and math.hypot(vx, vy) > 2.0 for n, vx, vy in zip(nm, vxs, vys)], dtype=bool)
            if MISSILE_STRAIGHT > 0 else None)          # a missile with no velocity estimate keeps chasing
    ex = None
    if ELEC_EXCESS is not None and "Electrode" in nm:
        mask = np.array([n == "Electrode" for n in nm], dtype=bool)
        ex = (mask, np.where(mask, ELEC_EXCESS[0], 0.0), np.where(mask, ELEC_EXCESS[1], 0.0))
    clr = [_heading_clearance(px, py, T, d, H, proj=proj, mstr=mstr, ex=ex) for d in range(1, 9)]
    if leave:                                      # FSM_WALL_LEAVE: hand the planner the inward heading
        inward = inward_heading(px, py)
        if clr[inward - 1] >= CLEAR_DANGER:
            fsm_mv = inward
    if ANTI_DITHER > 0:                            # VSEARCH_ANTI_DITHER (block of its own above)
        fsm_mv = _anti_dither(px, py, fsm_mv, clr, xs, ys, nm)
    LAST_CLR = clr
    v_fsm = clr[fsm_mv - 1]
    if v_fsm >= CLEAR_DANGER:                      # FSM heading is safe enough — trust it
        return fsm_mv, first_fire
    cand = [d for d in range(1, 9) if clr[d - 1] >= v_fsm + CLEAR_MARGIN]
    if cand:
        best_d = min(cand, key=lambda d: (_angdist(d, fsm_mv), -clr[d - 1]))
    elif LEAST_BAD or (WALL_LEAST_BAD and near_wall):
        best_d = max(range(1, 9), key=lambda d: clr[d - 1])   # surrounded: least-bad dir
    else:
        best_d = fsm_mv
    if FIREPLAN:
        _, bi = _heading_clearance(px, py, T, best_d, H, return_argmin=True, proj=proj, mstr=mstr, ex=ex)
        bx, by = float(T[0][bi]), float(T[1][bi])
        if nm[bi] != "Hulk" or ((bx - px) ** 2 + (by - py) ** 2) <= FIREPLAN_HULK_R ** 2:
            if not (HULK_CLOSING or SKIP_RECEDING or FIRE_EXCLUDE) or not _fire_blocked(
                    nm[bi], (bx, by, nm[bi]), px, py, DXY[best_d][0], DXY[best_d][1],
                    bx, by, float(T[2][bi]), float(T[3][bi])):
                return best_d, _dir_toward(px, py, bx, by)
    return best_d, first_fire


def set_fire_alt(on: bool, radius: float = None) -> None:
    """Enable/disable FIRE_ALT after import (mirrors set_fireplan)."""
    global FIRE_ALT, FIRE_ALT_R, LAST_FIRE
    FIRE_ALT = bool(on)
    if radius is not None:
        FIRE_ALT_R = float(radius)
    LAST_FIRE = 0


def _alternate_fire(sprites, fire, mv=0):
    """FIRE_ALT: see the knob comment. Returns the fire direction to send. mv is
    the move being sent (the player's velocity for the fire-gating knobs)."""
    global LAST_FIRE
    if FIRE_ALT and fire >= 1 and fire == LAST_FIRE:
        player = next((s for s in sprites if s[2] == "Player"), None)
        if player is not None:
            px, py = player[0], player[1]
            best = None
            r2 = FIRE_ALT_R * FIRE_ALT_R
            gate = HULK_CLOSING or SKIP_RECEDING or FIRE_EXCLUDE
            pvx, pvy = DXY.get(mv, (0.0, 0.0))
            for s in sprites:
                if s[2] in _FIRE_ALT_SKIP:
                    continue
                d2 = (s[0] - px) ** 2 + (s[1] - py) ** 2
                if d2 > r2 or d2 < 1.0:
                    continue
                if gate and _fire_blocked(s[2], (s[0], s[1], s[2]), px, py, pvx, pvy, s[0], s[1],
                                          s[3] * fire_k(), s[4] * fire_k()):
                    continue
                dd = _dir_toward(px, py, s[0], s[1])
                if dd != fire and (best is None or d2 < best[0]):
                    best = (d2, dd)
            if best is not None:
                fire = best[1]
    LAST_FIRE = fire
    return fire


# FSM_HULK_CLUSTER (R px, 0 = off): a heading that takes the player within R of >= 2 hulks (predicted
# along their tracked velocity) over the planner horizon, when he is not already that close to 2, is
# replaced by the nearest heading that does not and is at least as safe (clearance >= the chosen one's,
# capped at CLEAR_DANGER). No such heading = the chosen one stands.
HULK_CLUSTER = float(os.environ.get("FSM_HULK_CLUSTER", "0"))
HULK_VMAX = 5.0                      # px per tick: clamp on a hulk's tracked velocity
HC_STATS = {"veto": 0, "blocked": 0}     # lab counters (never read by a decision)


def set_hulk_cluster(r) -> None:
    global HULK_CLUSTER
    HULK_CLUSTER = float(r)


def _hulk_cluster_veto(sprites, mv):
    player = next((s for s in sprites if s[2] == "Player"), None)
    hulks = []
    for s in sprites:
        if s[2] == "Hulk":
            vx, vy = s[3], s[4]
            v = math.hypot(vx, vy)
            if v > HULK_VMAX:
                vx, vy = vx * HULK_VMAX / v, vy * HULK_VMAX / v
            hulks.append((s[0], s[1], vx, vy))
    if player is None or mv < 1 or len(hulks) < 2 or LAST_CLR is None:
        return mv
    px, py = player[0], player[1]
    r2 = HULK_CLUSTER * HULK_CLUSTER

    def inside(x, y, t):
        return sum(1 for hx, hy, vx, vy in hulks
                   if (hx + vx * t - x) ** 2 + (hy + vy * t - y) ** 2 <= r2) >= 2

    def enters(d):
        x, y = px, py
        for t in range(1, CLEAR_H_EFF + 1):
            x = min(PX_MAX, max(PX_MIN, x + DXY[d][0]))
            y = min(PY_MAX, max(PY_MIN, y + DXY[d][1]))
            if inside(x, y, t):
                return True
        return False

    if inside(px, py, 0) or not enters(mv):
        return mv
    floor = min(LAST_CLR[mv - 1], CLEAR_DANGER)
    cand = [d for d in range(1, 9) if LAST_CLR[d - 1] >= floor and not enters(d)]
    if not cand:
        HC_STATS["blocked"] += 1
        return mv
    HC_STATS["veto"] += 1
    return min(cand, key=lambda d: (_angdist(d, mv), -LAST_CLR[d - 1]))


FIRE_CHANGES = {"fireplan": 0, "alt": 0}     # lab counters (never read by a decision): fire aims the planner changed


def clearance_search(sprites, fsm_mv, first_fire, keep_fire=False):
    """Guarded multi-step clearance override (see _clearance_search_impl),
    plus the opt-in FIRE_ALT fire-direction alternation.
    keep_fire (FSM_BREAKOUT_FIRE=2 during the wall escape): the planner still chooses the move but the fire aim
    first_fire is kept; FIREPLAN / FIRE_ALT changes are only counted in FIRE_CHANGES."""
    global LAST_MV, LAST_FIRE
    mv, fire = _clearance_search_impl(sprites, fsm_mv, first_fire)
    if HULK_CLUSTER > 0:
        mv = _hulk_cluster_veto(sprites, mv)
    if ANTI_DITHER > 0:
        LAST_MV = mv
    if keep_fire == 2:                  # only FIRE_ALT may not change the aim; FIREPLAN (fire at the binding threat) still may
        if FIRE_ALT:
            f2 = _alternate_fire(sprites, fire, mv)
            if f2 != fire:
                FIRE_CHANGES["alt"] += 1
            LAST_FIRE = fire
        return mv, fire
    if keep_fire:
        if fire != first_fire:
            FIRE_CHANGES["fireplan"] += 1
        f2 = _alternate_fire(sprites, first_fire, mv) if FIRE_ALT else first_fire
        if f2 != first_fire:
            FIRE_CHANGES["alt"] += 1
        LAST_FIRE = first_fire                       # what is actually sent
        return mv, first_fire
    if FIRE_ALT:
        fire = _alternate_fire(sprites, fire, mv)
    return mv, fire
