"""herd_model.py - fast expected-motion model of the grunt herd (numpy, vectorised over plans and grunts).

ROM facts (robomame.asm $39CD-$3A2B, $3A96, $2C20), confirmed against the lab traces:
  * every grunt has a countdown; the AI task runs once per decision tick (ACT 4); at zero the grunt makes ONE step
    of 4 ROM px (about 9.5 lab px) in x AND in y toward the player (y deadband ~2 ROM px, x about none), then reloads
    the countdown with 1 + rand * delay / 256 (delay 13-15 at the start, x 224/256 per grunt killed, floor 4-8);
  * steps that would leave the playfield are dropped per axis;
  * a wave starts with the grunts still: no moves in the first ~5 ticks, a low rate (~0.07/tick) until ~16, then
    a ramp to the steady rate (0.2-0.27/tick; grows as the herd thins) around tick 28 (lab: W9/W19/W29/W39 base traces).

The model is an EXPECTED-value one: a grunt moves p * STEP per tick along sign(player - grunt) per axis, where p is
the per-tick move probability (age ramp at the start of a wave, then estimated online from tracked grunt motion).
Positions are lab pixels (y down). Nothing here touches the decision unless a knob that imports it is on.
"""
import numpy as np

STEP_X = 9.5
STEP_Y = 9.1
DEAD_X = 2.0
DEAD_Y = 4.5
LO = (10.0, 12.0)
HI = (650.0, 480.0)
P_SS = 0.27                  # steady-state fallback (lab: 0.25-0.31 once the herd moves; W39 lower, thin herds higher)
# per-tick move probability of a freshly spawned herd by ticks since the first full-herd tick
RAMP_AGE = (0.0, 5.0, 7.0, 16.0, 24.0, 28.0)
RAMP_P = (0.0, 0.0, 0.05, 0.08, 0.20, 1.0)       # last entry = "steady" (multiplier of the steady p)


# The speed ramp of a fresh herd is the KILL speed-up, not an age ramp (lab traces, W19/W29: p(move) by grunts killed so far,
# ticks >= 6: 0 kills 0.05, 1-2 kills 0.077, 3-5 0.10-0.13, 6-9 0.22, 10-14 0.27, then 0.28-0.30; ROM $3A96: the countdown
# range shrinks by 224/256 per kill down to a floor). Static for the first 5 ticks of a life.
KILL_X = (0.0, 1.0, 3.0, 6.0, 10.0, 15.0)
KILL_Y = (0.05, 0.077, 0.115, 0.22, 0.27, 0.29)
STATIC_TICKS = 5


def p_kills(kills, p_ss=P_SS):
    """Per-tick move probability after `kills` grunts have been killed (scalar or array), scaled so the plateau is p_ss."""
    return np.interp(np.asarray(kills, dtype=np.float32), KILL_X, KILL_Y).astype(np.float32) * np.float32(p_ss / KILL_Y[-1])


def p_at(age, p_ss=P_SS):
    """Move probability per tick at `age` ticks after the first full-herd tick (scalar or array)."""
    a = np.asarray(age, dtype=np.float32)
    r = np.interp(a, RAMP_AGE, RAMP_P)
    steady = a >= RAMP_AGE[-1]
    return np.where(steady, p_ss, np.minimum(r, p_ss))


def step(g, pl, p):
    """One tick of expected herd motion. g: (..., N, 2) grunt positions; pl: (..., 1, 2) player; p: scalar or
    broadcastable per-plan move probability. Returns the new positions (same shape)."""
    d = pl - g
    sx = np.where(np.abs(d[..., 0]) > DEAD_X, np.sign(d[..., 0]), 0.0)
    sy = np.where(np.abs(d[..., 1]) > DEAD_Y, np.sign(d[..., 1]), 0.0)
    nx = g[..., 0] + p * STEP_X * sx
    ny = g[..., 1] + p * STEP_Y * sy
    return np.stack((np.clip(nx, LO[0], HI[0]), np.clip(ny, LO[1], HI[1])), axis=-1)


def predict(g0, path, age0=0, p_ss=P_SS, kills=None):
    """Predicted grunt positions after each tick of `path`. g0: (N,2); path: (T,2) player positions the grunts chase
    on ticks 1..T. Returns (T, N, 2). With `kills` (T,) (grunts killed so far at each tick) the move probability follows
    the kill speed-up (p_kills; static for the first STATIC_TICKS ticks) instead of the wave-age ramp."""
    g = np.asarray(g0, dtype=np.float32)
    path = np.asarray(path, dtype=np.float32)
    out = np.empty((len(path),) + g.shape, dtype=np.float32)
    if kills is not None:
        ps = p_kills(kills, p_ss) * ((age0 + 1 + np.arange(len(path))) > STATIC_TICKS)
    else:
        ps = p_at(age0 + np.arange(len(path)), p_ss)
    for t in range(len(path)):
        g = step(g, path[t][None, :], ps[t])
        out[t] = g
    return out


class Tracker:
    """Online per-tick grunt tracking: nearest-neighbour association of consecutive grunt lists, from which the
    steady move probability is estimated (EWMA of the moved share of matched grunts)."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.prev = None
        self.age = 0
        self.p = P_SS
        self.n_obs = 0
        self.vel = None

    def update(self, g, learn=True):
        """g: (N,2) current grunt positions (lab px). Advances the age and refines p (only when `learn`: the plateau
        estimate must not be fed by a herd that has not been sped up by kills yet)."""
        g = np.asarray(g, dtype=np.float32).reshape(-1, 2)
        if self.prev is not None and len(g) and len(self.prev):
            d = np.hypot(self.prev[:, None, 0] - g[None, :, 0], self.prev[:, None, 1] - g[None, :, 1])
            j = d.argmin(1)
            dm = d[np.arange(len(self.prev)), j]
            ok = dm < 16.0
            if learn and ok.sum() >= 8 and self.age >= RAMP_AGE[-1]:
                moved = (dm[ok] > 4.0).mean()
                self.p = 0.85 * self.p + 0.15 * float(moved)
                self.n_obs += 1
        self.prev = g
        self.age += 1

    def p_steady(self):
        return float(min(max(self.p, 0.08), 0.45))
