"""FSM_SPARE_GRUNT: the second try at "save a grunt" (2026-12).

A Robotron wave ends when the last killable enemy dies, and the family still on screen is
lost. So near the end of a wave one grunt is spared (a lone grunt is slow and almost
harmless), everything else is killed, the family is walked, and only then is the grunt shot.

The 2026-11 version (brain._save_grunt) was re-decided from scratch every tick, so a single
missed detection of the grunt or of the last civilian ended it, a hulk near any civilian
ended it, and fire paths that never knew about the grunt (planned fire, fire alternation,
the move-direction fallback) shot it anyway. This version is a small state machine that
keeps its state through detection dropouts:

  * the protected grunt is a TRACK (position, velocity, miss counter), coasted through up
    to GRUNT_TTL missed ticks; civilians are ghosts kept CIV_TTL ticks after the last sighting;
  * protect (1): spare the farthest grunt once <= START killables remain and a civilian is
    known; everything else is shot as usual, never along a lane that passes the grunt;
  * hold (2): no other killable has been seen for HOLD_DELAY ticks; fire released, the bot
    walks the civilians nearest-first (the one a hulk is closing on first), keeping away from
    the grunt, hulks and electrodes; any other killable seen drops back to protect at once;
  * ends (the grunt is then shot normally): no civilian known, the grunt within DANGER_R px
    (it may be re-spared once it is back past REENTER_R), the grunt has sped up (SPEED), no
    civilian reachable for UNREACH_TICKS, or a time cap (locked for the rest of the wave).

Pure python on (x, y, name, vx, vy) sprites in planner pixels; brain.py wires it in.
"""
import math
import os

from . import clearance_planner as cp

SPARE = int(os.environ.get("FSM_SPARE_GRUNT", "0"))
START = int(os.environ.get("FSM_SPARE_START", "6"))          # killables left (grunts included) to begin sparing
HOLD_CAP_S = float(os.environ.get("FSM_SPARE_MAX_S", "12"))  # hold seconds per wave (game ticks x 57.1 ms)
PROT_CAP_S = float(os.environ.get("FSM_SPARE_PROT_S", "40"))  # protect seconds per wave
DANGER_R = float(os.environ.get("FSM_SPARE_DANGER_R", "45"))
SPEED = float(os.environ.get("FSM_SPARE_SPEED", "10"))        # px per tick (smoothed); 0 = no speed exit
AVOID_R = float(os.environ.get("FSM_SPARE_AVOID_R", "0"))    # px, 0 = off: protect-stage movement keeps the FSM's own grunt avoidance
REENTER_R = 75.0
LOG = os.environ.get("FSM_SPARE_LOG", "")      # lab only: path prefix; one JSON line per lost grunt (last ticks of context)
GATE0, GATE_STEP, GATE_MAX = 35.0, 12.0, 110.0   # px: track gate around the last sighting, + per missed tick
GRUNT_TTL = 8          # ticks a missing protected grunt is coasted before it is given up
CIV_TTL = 6            # ticks a missing civilian is remembered
HOLD_DELAY = 3         # ticks without any other killable before the fire stick is released
UNREACH_TICKS = 12     # ticks with no reachable civilian before the hold is abandoned
REF_TICK_S = 0.0571
LANE_R = 22.0
LASER_PX_PER_TICK = 56.0
LEAD_TICKS = 2.0       # the grunt keeps moving during the ~2 tick actuation delay: the lane guard also checks where it will be
KEEP_R = 110.0         # try not to walk closer than this to the grunt during the hold
HULK_BLOCK_R = 40.0    # a civilian with a hulk this close is not reachable
HULK_THREAT_R = 140.0  # a hulk this close to a civilian threatens it: go there first
SPEED_PERSIST = 3      # consecutive ticks above SPEED before the speed exit fires
SPEED_WIN = 8          # sightings in the speed window
SPEED_MIN_SPAN = 4     # ticks the window must span before there is a speed (and a speed exit)

FAMILY = frozenset(("Mikey", "Mommy", "Daddy"))
KILLABLE = frozenset(("Grunt", "Brain", "Prog", "Sphereoid", "Spheroid", "Quark", "Enforcer", "Tank"))
_UNIT = {3: (1.0, 0.0), 4: (0.7071, 0.7071), 5: (0.0, 1.0), 6: (-0.7071, 0.7071),
         7: (-1.0, 0.0), 8: (-0.7071, -0.7071), 1: (0.0, -1.0), 2: (0.7071, -0.7071)}


def lane_hits(px, py, fr, prot_pos, r=LANE_R):
    """True when a shot from (px, py) in fire direction fr passes within r px of a protected grunt."""
    u = _UNIT.get(fr)
    if u is None:
        return False
    for g in prot_pos:
        gx, gy = g[0], g[1]
        t = (gx - px) * u[0] + (gy - py) * u[1]
        if t > 0.0 and abs((gx - px) * u[1] - (gy - py) * u[0]) <= (g[2] if len(g) > 2 else r):
            return True
    return False


def guard_fire(px, py, fr, prot_pos, targets):
    """Never fire through a protected grunt. Returns (fire, blocked): fr unchanged when its lane is
    clear; else the nearest other killable (x, y) in `targets` that is lined up on a clear lane, else 0."""
    if fr < 1 or not prot_pos or not lane_hits(px, py, fr, prot_pos):
        return fr, False
    best = None
    for tx, ty in targets:
        if any(math.hypot(tx - g[0], ty - g[1]) < 6.0 for g in prot_pos):
            continue
        d = math.hypot(tx - px, ty - py)
        if d < 1.0:
            continue
        for fd, u in _UNIT.items():
            t = (tx - px) * u[0] + (ty - py) * u[1]
            if t > 0.0 and abs((tx - px) * u[1] - (ty - py) * u[0]) <= LANE_R \
                    and not lane_hits(px, py, fd, prot_pos) and (best is None or d < best[0]):
                best = (d, fd)
    return (best[1] if best else 0), True


def tour_move(px, py, civs, hulks, electrodes, gpos):
    """Hold-stage steering. civs/hulks/electrodes: [(x, y)], gpos: protected grunt (x, y) or None.
    Returns (move 1..8 or 0, reachable) : nearest reachable civilian first (a civilian a hulk is
    closing on counts 120 px nearer), each heading scored by the distance left to it after three
    steps plus penalties for ending up near the grunt, a hulk or an electrode."""
    best, bd = None, 1e18
    for c in civs:
        if any(math.hypot(h[0] - c[0], h[1] - c[1]) <= HULK_BLOCK_R for h in hulks):
            continue
        d = math.hypot(c[0] - px, c[1] - py)
        if any(math.hypot(h[0] - c[0], h[1] - c[1]) <= HULK_THREAT_R for h in hulks):
            d -= 120.0
        if d < bd:
            bd, best = d, c
    if best is None:
        return 0, False
    cands = []
    for d, (dx, dy) in cp.DXY.items():
        nx = min(cp.PX_MAX, max(cp.PX_MIN, px + 3 * dx))
        ny = min(cp.PY_MAX, max(cp.PY_MIN, py + 3 * dy))
        cost = math.hypot(best[0] - nx, best[1] - ny)
        if gpos is not None:
            cost += 2.0 * max(0.0, KEEP_R - math.hypot(gpos[0] - nx, gpos[1] - ny))
        for h in hulks:
            cost += 3.0 * max(0.0, 90.0 - math.hypot(h[0] - nx, h[1] - ny))
        for e in electrodes:
            cost += 4.0 * max(0.0, 40.0 - math.hypot(e[0] - nx, e[1] - ny))
        cands.append((cost, d))
    return min(cands)[1], True


class Out:
    __slots__ = ("mode", "keys", "pos", "move", "why")

    def __init__(self, mode=0, keys=(), pos=(), move=0, why=""):
        self.mode, self.keys, self.pos, self.move, self.why = mode, tuple(keys), tuple(pos), move, why


class SpareGrunt:
    def __init__(self, stats):
        self.stats = stats          # shared with brain.save_stats (lab counters, never read by a decision)
        self.tick_s = REF_TICK_S
        self.reset()

    def _bump(self, k, n=1):
        self.stats[k] = self.stats.get(k, 0) + n

    def reset(self):
        if getattr(self, "engaged", False):
            self._bump("sp_waves_engaged")
        if getattr(self, "pos", None) is not None:
            self._bump("end_reset")
            if self.mode == 2:
                self._bump("holdend_reset")
        self.pos = None             # protected grunt (x, y) or None
        self.last_end = None        # (tick, why) of the last release (lab counters: deaths soon after it)
        self.engaged = False        # sparing happened in this wave (lab counters)
        self.vel = (0.0, 0.0)
        self.miss = 0
        self.age = 0                # ticks the current grunt has been tracked
        self.spd = 0.0
        self.trk = []               # [(tick, x, y)] recent sightings of the protected grunt
        self.last_seen = None
        self.ring = []              # lab log only
        self.fast = 0               # consecutive ticks the windowed speed has been above SPEED
        self.shots = []             # [(tick, px, py, fire dir)] our last shots (lab diagnostics only)
        self.t = 0
        self.civs = []              # [x, y, age]
        self.mode = 0
        self.quiet = 0
        self.unreach = 0
        self.hold_used = 0.0
        self.prot_used = 0.0
        self.locked = False
        self.hold_run = 0

    # ------------------------------------------------------------------
    def update(self, px, py, others):
        """others = [(x, y, name, vx, vy)] without the player. Returns an Out."""
        self.t += 1
        if LOG:
            self.ring.append([self.t, round(px), round(py), None, 0])
            del self.ring[:-16]
        seen = [(s[0], s[1]) for s in others if s[2] in FAMILY]
        civs = [[x, y, 0] for x, y in seen]
        for c in self.civs:
            if c[2] < CIV_TTL and not any(math.hypot(c[0] - x, c[1] - y) < 40.0 for x, y in seen):
                if math.hypot(c[0] - px, c[1] - py) > 30.0:
                    civs.append([c[0], c[1], c[2] + 1])
                else:
                    self._bump("sp_touch_m%d" % self.mode)      # vanished beside the player: rescued (lab counter)
        self.civs = civs
        civ_xy = [(c[0], c[1]) for c in civs]
        grunts = [s for s in others if s[2] == "Grunt"]
        killables = [s for s in others if s[2] in KILLABLE]

        why = "off"
        prot_sprite = None
        if self.pos is not None:                      # follow the track through dropouts
            # match around the LAST SEEN position, the gate widening with every missed tick (a coasted
            # prediction from a noisy velocity drifted off the real grunt and lost the track)
            gate = min(GATE0 + GATE_STEP * self.miss, GATE_MAX)
            near = [s for s in grunts if math.hypot(s[0] - self.pos[0], s[1] - self.pos[1]) <= gate]
            if near:
                prot_sprite = min(near, key=lambda s: math.hypot(s[0] - self.pos[0], s[1] - self.pos[1]))
                self.pos = self.last_seen = (prot_sprite[0], prot_sprite[1])
                # speed = displacement over the last <= SPEED_WIN sightings / ticks elapsed: the 2 px
                # detection noise differenced tick to tick would read ~3.5 px/tick even on a still grunt
                self.trk.append((self.t, self.pos[0], self.pos[1]))
                del self.trk[:-SPEED_WIN]
                span = self.trk[-1][0] - self.trk[0][0]
                if span >= SPEED_MIN_SPAN:
                    self.spd = math.hypot(self.trk[-1][1] - self.trk[0][1], self.trk[-1][2] - self.trk[0][2]) / span
                    ab = "a" if self.age < 30 else "b" if self.age < 90 else "c"
                    self._bump("sp_spd_%s_%02d" % (ab, min(int(self.spd), 20)))      # speed histogram by age (lab)
                if LOG:
                    self.ring[-1][3] = [round(self.pos[0]), round(self.pos[1])]
                if self.miss:
                    self._bump("sp_grunt_gap_%d" % min(self.miss, 5))
                self.miss = 0
                self.age += 1
            else:
                self.miss += 1
                self._bump("sp_grunt_miss_ticks")
                if self.miss > GRUNT_TTL:
                    self._bump("sp_grunt_lost")
                    self._lost_diag(px, py, others, len(killables))
                    self._end("lost")
        n_other = len(killables) - (1 if prot_sprite is not None else 0)
        if self.pos is not None and prot_sprite is None:
            n_other = len(killables)

        if not self.locked:
            if self.pos is None and civ_xy and grunts and len(killables) <= START:
                cand = max(grunts, key=lambda s: (s[0] - px) ** 2 + (s[1] - py) ** 2)
                if math.hypot(cand[0] - px, cand[1] - py) > REENTER_R:
                    self.pos, self.vel, self.miss, self.age, self.spd = (cand[0], cand[1]), (0.0, 0.0), 0, 0, 0.0
                    self.trk = [(self.t, cand[0], cand[1])]
                    self.fast = 0
                    self.last_seen = (cand[0], cand[1])
                    prot_sprite = cand
                    self.quiet = self.unreach = 0
                    n_other = len(killables) - 1
                    self._bump("sp_picks")
        elif self.pos is not None:
            self._end("locked")

        self.fast = self.fast + 1 if (SPEED > 0 and self.spd > SPEED and prot_sprite is not None) else 0
        mode, move = 0, 0
        if self.pos is not None:
            gd = math.hypot(self.pos[0] - px, self.pos[1] - py)
            if not civ_xy:
                self._end("no_civilian")
            elif gd <= DANGER_R:
                self._end("grunt_close")
            elif SPEED > 0 and self.fast >= SPEED_PERSIST:
                self.locked = True
                self._end("speed")
            elif self.prot_used > PROT_CAP_S:
                self.locked = True
                self._end("cap_protect")
            elif self.hold_used > HOLD_CAP_S:
                self.locked = True
                self._end("cap_hold")
        if self.pos is not None:
            self.engaged = True
            self.quiet = self.quiet + 1 if n_other <= 0 else 0
            mode = 2 if self.quiet >= HOLD_DELAY else 1
            if mode == 2:
                hulks = [(s[0], s[1]) for s in others if s[2] == "Hulk"]
                elec = [(s[0], s[1]) for s in others if s[2] == "Electrode"]
                move, ok = tour_move(px, py, civ_xy, hulks, elec, self.pos)
                self.unreach = 0 if ok else self.unreach + 1
                if self.unreach >= UNREACH_TICKS:
                    self.locked = True
                    self._end("unreachable")
                    mode, move = 0, 0
                self.hold_used += self.tick_s
            else:
                self.prot_used += self.tick_s
                self.unreach = 0
        if self.pos is None:
            mode = 0
        why = self._why if mode == 0 and getattr(self, "_why", None) else why
        self._count(mode)
        self.mode = mode
        keys = ((prot_sprite[0], prot_sprite[1], prot_sprite[2]),) if (mode and prot_sprite is not None) else ()
        lanes = ()
        if mode and self.pos is not None:
            # where a shot decided now will find the grunt: actuation delay + the laser's flight
            vx = vy = 0.0
            if len(self.trk) >= 2 and self.trk[-1][0] - self.trk[0][0] >= 3:
                sp = float(self.trk[-1][0] - self.trk[0][0])
                vx, vy = (self.trk[-1][1] - self.trk[0][1]) / sp, (self.trk[-1][2] - self.trk[0][2]) / sp
                m = math.hypot(vx, vy)
                if m > 8.0:
                    vx, vy = vx * 8.0 / m, vy * 8.0 / m
            lead = min(LEAD_TICKS + math.hypot(self.pos[0] - px, self.pos[1] - py) / LASER_PX_PER_TICK, 8.0)
            r = min(LANE_R + 6.0 * self.miss, 60.0)          # an unseen grunt could be anywhere near its last sighting
            lanes = ((self.pos[0], self.pos[1], r), (self.pos[0] + lead * vx, self.pos[1] + lead * vy, r))
        return Out(mode, keys, lanes, move, why)

    def note_fire(self, px, py, fr):
        if fr >= 1:
            self.shots.append((self.t, px, py, fr))
            del self.shots[:-6]
            if LOG and self.ring:
                self.ring[-1][4] = fr

    def _lost_diag(self, px, py, others, n_killables):
        """The spared grunt has been unseen for GRUNT_TTL ticks (shot, or the wave ended): was one of our
        recent shots on a lane through its last known position? (lab counters only)"""
        g = self.last_seen
        best = 1e9
        t_seen = self.t - self.miss                 # tick of the last sighting; shots decided just before it are the ones in flight
        for (t, sx, sy, fr) in self.shots:
            u = _UNIT[fr]
            if t_seen - 4 <= t <= t_seen + 1 and (g[0] - sx) * u[0] + (g[1] - sy) * u[1] > 0.0:
                best = min(best, abs((g[0] - sx) * u[1] - (g[1] - sy) * u[0]))
        if LOG:
            import json
            ev = dict(last_seen=[round(g[0]), round(g[1])], ring=self.ring, best_lat=round(best), n_killables=n_killables,
                      others=[[round(s[0]), round(s[1]), s[2]] for s in others
                              if s[2] != "Mikey" and math.hypot(s[0] - g[0], s[1] - g[1]) < 220],
                      civs=[[round(c[0]), round(c[1])] for c in self.civs])
            with open("%s.%d" % (LOG, os.getpid()), "a") as f:
                f.write(json.dumps(ev) + "\n")
        self._bump("sp_lost_lane22" if best <= 22 else "sp_lost_lane45" if best <= 45 else "sp_lost_nolane")
        if math.hypot(g[0] - px, g[1] - py) > 250:
            self._bump("sp_lost_far")
        if any(s[2] == "Electrode" and math.hypot(s[0] - g[0], s[1] - g[1]) <= 60.0 for s in others):
            self._bump("sp_lost_electrode60")
        if n_killables == 0:
            self._bump("sp_lost_nokillables")      # the wave is probably over

    def _end(self, why):
        """The grunt is released (shot normally) this tick."""
        self._why = why
        self.last_end = (self.t, why)
        if self.mode:
            self._bump("end_" + why)
            if self.mode == 2:
                self._bump("holdend_" + why)
        self.pos = None
        self.miss = 0

    def _count(self, mode):
        self._bump("ticks")
        if mode:
            self._bump("protect" if mode == 1 else "hold")
            if not self.mode:
                self._bump("starts")
        if mode == 2 and self.mode != 2:
            self._bump("hold_starts")
            self._bump("sp_hold_civ_start", len(self.civs))
        if self.mode == 2 and mode == 1:
            self._bump("holdend_to_protect")
        if mode == 2:
            self.hold_run += 1
        elif self.hold_run:
            r = self.hold_run
            self._bump("sp_holdlen_" + ("1" if r == 1 else "2" if r == 2 else "3" if r == 3
                                        else "4_6" if r <= 6 else "7_12" if r <= 12
                                        else "13_30" if r <= 30 else "31p"))
            self.hold_run = 0
        self._why = None
