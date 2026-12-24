"""mame_lab_pkg.py - MAME proxy lab that drives the robotron_ai PACKAGE brain.

Same MAME gym, same vision-defect model and the same LAB_* knobs as
~/Code/robotron/mame_lab.py (ACT_FRAMES, K, LEAD, LAG, DROP, PDROP, NOISE),
but the decision is made by robotron_ai.brain.ChampionBrain.decide() with
use_coaster=True - i.e. the console's code: VelocityTracker, ProjectileCoaster,
engine/robotron_fsm.py, engine/clearance_planner.py, brain.py's vision-path
pinning (margins 21/12, FIREPLAN on, FIRE_ALT on R=400, FSM_FIRE_SKIP_RECEDING=1,
FSM_FIRE_FALLBACK_REACH=250, each unless env-pinned).

The package to test is whatever `robotron_ai` resolves to on PYTHONPATH
(run_ab.py --checkout PATH sets that up through a symlink).
Output format is identical to mame_lab.py so analyze_collision_mame.py works.
"""
import argparse
import json
import os
import random
import sys
import time
from collections import deque

os.environ.setdefault("MAME_RL_RESEED", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import labpaths                                                       # noqa: E402
import startwave                                                      # noqa: E402
import trace_ep                                                       # noqa: E402
import wallstats                                                      # noqa: E402
# External dependencies (see docs/MAME_LAB.md): the MAME gym in robotron-rl, and
# mame_score.py from the dev tree (~/Code/robotron, no git remote; NOT vendored).
for p in (labpaths.RL / "mame_gym", labpaths.RL, labpaths.DEV):
    sys.path.insert(0, str(p))

import numpy as np                                                   # noqa: E402
import robotron_ai.brain as brain_mod                                # noqa: E402
from robotron_ai.engine import robotron_fsm as fsm                   # noqa: E402
from mame_obs import (_gxgy_to_pixel, _LIST1_SW, _LIST2_SW, _LIST3_SW,  # noqa: E402
                      iter_entities, parse_header)
from mame_robotron_env import MameRobotronEnv                        # noqa: E402
from mame_score import ScoreMeasurement                              # noqa: E402

W, H = 665.0, 492.0
FRAMESKIP = int(os.environ.get("LAB_FRAMESKIP", "4"))
K = int(os.environ.get("LAB_K", "0"))
COMP = os.environ.get("LAB_COMP", "1") == "1"
ACT_FRAMES = int(os.environ.get("LAB_ACT_FRAMES", "0"))
DROP = float(os.environ.get("LAB_DROP", "0"))
PDROP = float(os.environ.get("LAB_PDROP", "0"))
NOISE = float(os.environ.get("LAB_NOISE", "0"))
LEAD = float(os.environ.get("LAB_LEAD", str(ACT_FRAMES / 4.0)))
LAG = float(os.environ.get("LAB_LAG", "0"))
VEL_ALPHA = float(os.environ.get("ROBOTRON_VEL_EMA_ALPHA", "0.5"))
TICK_SCALE = FRAMESKIP / 4.0
ACT_STEPS = int(round(ACT_FRAMES / FRAMESKIP))
NEUTRAL = -1
TRACE = os.environ.get("LAB_TRACE", "0") == "1"      # per-tick trace beside the jsonl (reads only; no effect on play)
assert FRAMESKIP == 4, "package brain is tuned in 15 Hz ticks; keep LAB_FRAMESKIP=4"


def packet_entities(packet):
    out = []
    for addr, list_id, sw, x, y in iter_entities(packet):
        if list_id == 4:
            name = "Electrode"
        elif list_id == 2:
            name = _LIST2_SW.get(sw)
        elif list_id == 1:
            name = _LIST1_SW.get(sw, "TankShell")
        else:
            name = _LIST3_SW.get(sw)
        if name:
            out.append((addr, name, x, y))
    return out


# The lab reports a sprite's top-left corner (blitter destination). So, in effect, does the console: the
# detector's box centre sits a fixed distance from the sprite's left edge and top whatever the sprite's size,
# so LAB_ELEC_CENTRE=0 (the default) is the console stand-in. LAB_ELEC_CENTRE=1 instead reports electrodes of
# other sizes than 10x9 as a detector with centred boxes would: shifted by the difference between this wave's
# centre offset and the standard sprite's (FSM_ELEC_EXTENTS then does not shift them again). Same for both
# arms; draws no random numbers.
ELEC_CENTRE = os.environ.get("LAB_ELEC_CENTRE", "0") == "1"
ELEC_SHAPE = ((10, 9), (10, 9), (10, 9), (10, 9), (6, 9), (10, 9), (10, 9), (10, 10), (10, 9), (18, 7))


def elec_shift(wave):
    w, h = ELEC_SHAPE[(wave - 1) % 10] if wave >= 1 else (10, 9)
    return (w - 10) / 2.0 * 2.375, (h - 9) / 2.0 * 2.3


def detections(ents, rng, wave=0):
    """Memory read -> YOLO-like detections [(x, y, name)] in planner pixels:
    gaussian position noise and per-entity miss rate (no velocities, no ids:
    the brain's own VelocityTracker / ProjectileCoaster supply those)."""
    out = []
    for _addr, name, gx, gy in ents:
        x, y = _gxgy_to_pixel(gx, gy)
        if ELEC_CENTRE and name == "Electrode":
            dx, dy = elec_shift(wave)
            x, y = x + dx, y + dy
        if NOISE > 0:
            x += rng.gauss(0, NOISE)
            y += rng.gauss(0, NOISE)
        if DROP > 0 and rng.random() < DROP:
            continue
        out.append((x, y, name))
    return out


def _mikey_diag(env, brain):
    """LAB_MIKEY_DIAG=1 (needs the patched server): compare the Mikey that FSM_MIKEY_LAST marked with the
    object in the first family-list slot ($B354, what every brain targets at the wave start). Reads only;
    counters only."""
    m = getattr(getattr(brain, "tactics", None), "marked", None)
    if m is None or m.miss:
        return
    raw = startwave.peek(env._bridge, 0xB354, 2)
    addr = (raw[0] << 8) | raw[1]
    st = brain.save_stats
    for a, n, gx, gy in packet_entities(env._last_packet):
        if a == addr:
            x, y = _gxgy_to_pixel(gx, gy)
            k = "tk_ml_diag_right" if (x - m.x) ** 2 + (y - m.y) ** 2 <= 30.0 ** 2 else "tk_ml_diag_wrong"
            st[k] = st.get(k, 0) + 1
            return
    st["tk_ml_diag_gone"] = st.get("tk_ml_diag_gone", 0) + 1


def dump_wave_state(env, path, game_id, kind, wave, h, ents, step):
    """Authenticity dump (--dump-wave-state): the player-1 wave state block $BDE4-$BE71 (score,
    lives, wave, the per-wave snapshot written by the ROM's $2B7C, the live difficulty
    variables $BE5C-$BE67 and enemy counters), plus entity counts by type, as one JSON line.
    Peeks only read memory between steps: they do not change the game."""
    blk = startwave.peek(env._bridge, 0xBDE4, 0x8E)
    cmos = startwave.peek(env._bridge, 0xCC00, 0x20)
    names = {}
    for _a, n, _x, _y in ents:
        names[n] = names.get(n, 0) + 1
    with open(path, "a") as f:
        f.write(json.dumps(dict(game=game_id, kind=kind, wave=wave, lives=h["lives"], step=step,
                                block=blk.hex(), cmos=cmos.hex(), ents=names)) + "\n")


def play_game(env, brain, arm, game_id, out_path, stepcap, rng, cap_wave,
              start_wave=0, max_waves=0, dump_path=None):
    env.reset()
    brain.reset()
    hist = deque(maxlen=K + 1)
    act_q = deque([(1, 1)] * ACT_STEPS)
    held = (1, 1)
    last_mv = 0
    h = parse_header(env._last_packet)
    prev_lives, prev_wave, prev_gs = h["lives"], h["wave"], h["game_state"]
    if start_wave and prev_wave != start_wave:
        raise RuntimeError(f"start-wave warp failed: the game is on wave {prev_wave}, wanted {start_wave}")
    wave0 = prev_wave                                   # first played wave (1 unless --start-wave)
    episode = bool(start_wave or max_waves)             # new-style per-wave fields only when asked for
    wave_deaths, wave_score0, wave_rescues = 0, h["score"], 0
    wave_step0, wave_lives0, lives_pending = 0, prev_lives, True    # lives0 = header lives at the first in-play tick
    saw_transition = h["game_state"] != 0     # the wave-clear screens (game_state != 0) were seen since the wave began
    deaths, max_wave, rows, steps = 0, prev_wave, [], 0
    prev_score = h["score"]
    want_play_dump, done_waves = bool(dump_path), False
    if dump_path:
        dump_wave_state(env, dump_path, game_id, "start", prev_wave, h, packet_entities(env._last_packet), 0)

    def score_event(event):
        with open(out_path + '.score.log', 'a') as f:
            f.write(json.dumps(dict(game=game_id, **event)) + '\n')
    sm = ScoreMeasurement(prev_score, emit=score_event)
    RESCUE_VALUES = (1000, 2000, 3000, 4000, 5000)

    def log_wave(w, score_now, cleared=False):
        if w > 0:
            row = {'t': round(time.time(), 2), 'game': game_id, 'arm': arm, 'wave': w,
                   'deaths': wave_deaths, 'rescues': wave_rescues,
                   'score': score_now - wave_score0, 'src': 'mame_lab_pkg'}
            if episode:       # per-wave episode fields (start-wave / max-waves runs only)
                row.update(cleared=cleared, ticks=steps - wave_step0, lives0=wave_lives0)
            rows.append(row)

    wall = wallstats.WallTracker(game_id)            # wall-death instrument (docs/MAME_LAB.md)
    ept = trace_ep.EpTrace(game_id) if TRACE else None   # LAB_TRACE=1: per-tick trace (off by default; trace_ep.py)
    last_cmd = 0
    mikey_diag = os.environ.get("LAB_MIKEY_DIAG", "0") == "1" and bool(start_wave or dump_path)
    save0 = dict(getattr(brain, 'save_stats', {}))   # FSM_SAVE_GRUNT counters at game start
    while steps < stepcap:
        packet = env._last_packet
        h = parse_header(packet)
        ents = packet_entities(packet)
        saw_transition = saw_transition or h["game_state"] != 0
        if lives_pending and saw_transition and h["game_state"] == 0:
            wave_lives0, lives_pending = h["lives"], False
        if dump_path and want_play_dump and saw_transition and h["game_state"] == 0:   # first in-play tick of a wave
            dump_wave_state(env, dump_path, game_id, "play", prev_wave, h, ents, steps)
            want_play_dump = False
        hist.append(detections(ents, rng, prev_wave))
        px, py = _gxgy_to_pixel(h["player_x"], h["player_y"])
        if h["game_state"] == 0:
            wall.tick(prev_wave, px, py)
        if PDROP > 0 and rng.random() < PDROP:
            brain.blind_tick(hist[0])                 # production: keep tracks ageing
            action = (0, 0)
        else:
            age_ticks = ((len(hist) - 1) * TICK_SCALE) if K else 0.0
            brain.lag_ticks = (age_ticks if COMP else 0.0) + LAG
            brain.last_mv = last_mv
            getattr(brain, 'set_wave', lambda w: None)(prev_wave)     # the console's HUD wave number
            mv, fr = brain.decide((px, py), hist[0])
            if mikey_diag and h["game_state"] == 0:
                _mikey_diag(env, brain)
            last_mv = mv
            action = (mv, fr)
        if ept is not None and h["game_state"] == 0:
            last_cmd = action[0]
            ept.tick(steps, prev_wave, px, py, action[0], action[1],
                     [(n, *_gxgy_to_pixel(gx, gy)) for _a, n, gx, gy in ents],
                     getattr(getattr(brain, 'breakout', None), 'mode', 0), prev_score)
        act_q.append(action)
        mv_now, fr_now = act_q.popleft()
        if mv_now == 0:
            mv_now, fr_now = held
        held = (mv_now, fr_now)
        _, _, term, trunc, info = env.step(np.array([mv_now - 1, fr_now - 1]))
        steps += 1
        lives = info.get("lives", prev_lives)
        wave = info.get("wave", prev_wave)
        score = sm.observe(info.get('score', 0), terminal=bool(term),
                           recovered=bool(info.get('recovered')), wave=wave, step=steps,
                           header=bytes(env._last_packet[:11]).hex())
        if score - prev_score in RESCUE_VALUES:
            wave_rescues += 1
        prev_score = score
        gs = parse_header(env._last_packet)["game_state"]
        if gs == 0x1B and prev_gs != 0x1B:
            deaths += 1
            wave_deaths += 1
            wall.death(prev_wave, px, py,
                       [(n, *_gxgy_to_pixel(gx, gy)) for _a, n, gx, gy in ents], steps)
            if ept is not None:
                ept.death(steps, prev_wave, px, py, last_cmd,
                          [(n, *_gxgy_to_pixel(gx, gy)) for _a, n, gx, gy in ents])
            getattr(brain, 'note_death', lambda: None)()   # save-mode counter: mode at the time of death
            brain.reset(new_wave=False)               # harness resets on death (same wave)
            hist.clear()
            last_mv = 0
        prev_gs = gs
        prev_lives = lives
        if wave != prev_wave:
            log_wave(prev_wave, score, cleared=True)
            prev_wave = wave
            wave_deaths, wave_score0, wave_rescues = 0, score, 0
            wave_step0, wave_lives0, lives_pending = steps, lives, True
            saw_transition = False
            max_wave = max(max_wave, wave)
            if dump_path:
                dump_wave_state(env, dump_path, game_id, "transition", wave, parse_header(env._last_packet),
                                packet_entities(env._last_packet), steps)
                want_play_dump = True
            wall.reset_run()
            brain.reset()                             # harness resets on wave change
            hist.clear()
            last_mv = 0
            if cap_wave and wave > cap_wave:
                break
            if max_waves and wave >= wave0 + max_waves:
                done_waves = True                     # episode over; the next wave was never played
                break
        if term or trunc:
            break
    if not done_waves:
        log_wave(prev_wave, sm.value)
    st = getattr(brain, 'save_stats', {})
    wall.save = {k: v - save0.get(k, 0) for k, v in st.items() if v - save0.get(k, 0)}
    wall.write(out_path + wallstats.SUFFIX)
    if ept is not None:
        ept.write(out_path + trace_ep.SUFFIX)
    with open(out_path, "a") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return max_wave, sm.value, deaths, steps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=3)
    ap.add_argument("--arm", default="base")
    ap.add_argument("--port", type=int, default=9930)
    ap.add_argument("--out", default=None)
    ap.add_argument("--stepcap", type=int, default=15000)
    ap.add_argument("--cap-wave", type=int, default=26)
    ap.add_argument("--start-wave", type=int, default=0,
                    help="first played wave (patched server warps there with the ROM's own wave-clear code; "
                         "docs/MAME_LAB.md, Start-wave episodes). 0 = natural game from wave 1")
    ap.add_argument("--start-lives", type=int, default=None,
                    help="header 'lives' ($BDEC, spare men) while playing the first wave of a --start-wave game; "
                         "default: the game's own (2). >= 2 gives the ROM's normal difficulty on waves 5-13")
    ap.add_argument("--max-waves", type=int, default=0,
                    help="end the episode once this many waves are completed after the first played wave "
                         "(or on game over); 0 = play on")
    ap.add_argument("--dump-wave-state", default=None, metavar="FILE",
                    help="append the wave-state RAM block and entity counts at every wave start to FILE (authenticity checks)")
    args = ap.parse_args()
    if args.start_wave and args.start_wave < 2:
        ap.error("--start-wave must be >= 2 (wave 1 is the normal game)")
    if args.start_lives is not None and not args.start_wave:
        ap.error("--start-lives needs --start-wave")
    patched_server = None
    if args.start_wave or args.dump_wave_state:
        import tempfile
        import mame_bridge
        fd, patched_server = tempfile.mkstemp(prefix="robotron_server_sw_", suffix=".lua")
        os.close(fd)
        startwave.write_patched_server(mame_bridge.LUA_SCRIPT, patched_server)
        mame_bridge.LUA_SCRIPT = patched_server
        os.environ.update(startwave.start_env(args.start_wave, args.start_lives))
    # Console wiring (cli.py): lag/lead from config, coaster on for vision.
    brain = brain_mod.ChampionBrain(lag_ticks=LAG, player_lead_ticks=LEAD,
                                    vel_ema_alpha=VEL_ALPHA, use_coaster=True)
    brain.elec_centred = ELEC_CENTRE                  # already shifted here: FSM_ELEC_EXTENTS must not
    for k, v in os.environ.items():                   # FSM constants, as mame_lab.py
        if k.startswith("FSM_OVERRIDE_"):
            setattr(fsm, k[len("FSM_OVERRIDE_"):], float(v))
    out = args.out or os.path.expanduser(f"~/mame_logs/{args.arm}_{args.port}.jsonl")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    rng = random.Random(int(os.environ.get('LAB_RNG_SEED', args.port * 31 + 7)))
    env = MameRobotronEnv(rank=0, base_port=args.port, frameskip=FRAMESKIP,
                          reset_pool=[0], obs_mode="slot")
    from robotron_ai.engine import clearance_planner as cpl
    for _var, _attr in (("LAB_THREAT_SCALE_INJECT", "THREAT_SCALE_INJECT"), ("LAB_FIRE_SCALE_INJECT", "FIRE_SCALE_INJECT")):
        if os.environ.get(_var):      # lab-only: commit the console's double tick scaling at this factor (docs/MAME_LAB.md)
            setattr(cpl, _attr, float(os.environ[_var]))
    print(f"[lab] PKG brain={brain_mod.__file__} arm={args.arm} port={args.port} K={K} comp={COMP} "
          f"act_frames={ACT_FRAMES} drop={DROP} pdrop={PDROP} noise={NOISE} lead={LEAD} lag={LAG} "
          f"| planner danger={cpl.CLEAR_DANGER} margin={cpl.CLEAR_MARGIN} fireplan={cpl.FIREPLAN} "
          f"fire_alt={cpl.FIRE_ALT}@{cpl.FIRE_ALT_R} -> {out}", flush=True)
    try:
        waves, t0 = [], time.time()
        for g in range(args.games):
            gid = f"{args.arm}-{args.port}-{g}"
            mw, sc, d, steps = play_game(env, brain, args.arm, gid, out, args.stepcap, rng, args.cap_wave,
                                         start_wave=args.start_wave, max_waves=args.max_waves,
                                         dump_path=args.dump_wave_state)
            waves.append(mw)
            print(f"[lab] game {g + 1}/{args.games}: maxW {mw:3d}  score {sc:7d}  deaths {d:2d}  "
                  f"steps {steps:5d}  ({(time.time() - t0) / (g + 1):.0f}s/game)", flush=True)
        print(f"[lab] {args.arm}: mean maxW {np.mean(waves):.2f}  median {np.median(waves):.0f}  "
              f"games {len(waves)}", flush=True)
        env.close()
    finally:
        if patched_server:
            os.unlink(patched_server)


if __name__ == "__main__":
    main()
