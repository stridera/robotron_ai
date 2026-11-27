"""wallstats.py - wall-death instrument for the pkg lab (stdlib only).

mame_lab_pkg.py feeds a WallTracker every in-play decision tick and every death and
writes `<stem>.jsonl.walllog` (one JSON object per line: kind "death" per death,
kind "game" once per game with the per-wave exposure). ab_stats.py reads those back.

Wall distance is trace_report._wall_distance on the 665x492 planner-pixel field:
min(x, W-x, y, H-y); "near the wall" = <= WALL_R (50) px, the console analysis' definition.
The file name does not end in .jsonl on purpose: analyze_collision_mame.load globs
`<prefix>_*.jsonl` for the per-wave rows.
"""
import json
import math
from collections import Counter

W, H = 665.0, 492.0
WALL_R = 50.0
FAMILY = frozenset(("Mikey", "Mommy", "Daddy"))
SUFFIX = ".walllog"


def wall_distance(x, y):
    return min(x, W - x, y, H - y)


def wall_side(x, y):
    """Nearest wall: L / R (x = 0 / W) or T / B (y = 0 / H; screen y is down)."""
    d = {"L": x, "R": W - x, "T": y, "B": H - y}
    return min(d, key=d.get)


def is_corner(x, y, r=WALL_R):
    return min(x, W - x) <= r and min(y, H - y) <= r


def nearest_threats(x, y, ents, n=3):
    """[(name, dist)] of the n nearest non-family entities; ents = [(name, ex, ey)]."""
    out = sorted((math.hypot(ex - x, ey - y), name) for name, ex, ey in ents if name not in FAMILY)
    return [[name, round(d, 1)] for d, name in out[:n]]


class WallTracker:
    """Per-game bookkeeping. tick() once per in-play decision tick (player position
    BEFORE the step), death() on the tick that ends in game_state 0x1B."""

    def __init__(self, game_id):
        self.game = game_id
        self.run = 0                       # consecutive in-play ticks within WALL_R of a wall
        self.waves = {}                    # wave -> [in-play ticks, ticks within WALL_R]
        self.deaths = []
        self.save = None                   # FSM_SAVE_GRUNT counters for this game (brain.save_stats delta)

    def reset_run(self):
        self.run = 0

    def tick(self, wave, x, y):
        w = self.waves.setdefault(wave, [0, 0])
        w[0] += 1
        if wall_distance(x, y) <= WALL_R:
            w[1] += 1
            self.run += 1
        else:
            self.run = 0

    def death(self, wave, x, y, ents, step=None):
        wd = wall_distance(x, y)
        rec = dict(kind="death", game=self.game, wave=wave, x=round(x, 1), y=round(y, 1),
                   wall_d=round(wd, 1), wall=wall_side(x, y), corner=is_corner(x, y),
                   dwell=self.run if wd <= WALL_R else 0, near=nearest_threats(x, y, ents), step=step)
        self.deaths.append(rec)
        self.run = 0
        return rec

    def write(self, path):
        with open(path, "a") as f:
            for r in self.deaths:
                f.write(json.dumps(r) + "\n")
            f.write(json.dumps(dict(kind="game", game=self.game,
                                    waves={str(k): v for k, v in sorted(self.waves.items())})) + "\n")
            if self.save:
                f.write(json.dumps(dict(kind="save", game=self.game, stats=self.save)) + "\n")


def load_game(path, band=(5, 25)):
    """Read one walllog -> dict(ticks, wall_ticks, wall_deaths, int_deaths, dwells, killers_wall,
    killers_int) restricted to waves in band, or None when the file is missing."""
    try:
        with open(path) as f:
            lines = f.read().splitlines()
    except OSError:
        return None
    g = dict(ticks=0, wall_ticks=0, wall_deaths=0, int_deaths=0, dwells=[],
             killers_wall=Counter(), killers_int=Counter(), corner_deaths=0, save=Counter())
    for ln in lines:
        r = json.loads(ln)
        if r["kind"] == "game":
            for w, (t, wt) in r["waves"].items():
                if band[0] <= int(w) <= band[1]:
                    g["ticks"] += t
                    g["wall_ticks"] += wt
        elif r["kind"] == "save":
            g["save"].update(r["stats"])
        elif band[0] <= r["wave"] <= band[1]:
            near = r["wall_d"] <= WALL_R
            killer = r["near"][0][0] if r["near"] else "none"
            if near:
                g["wall_deaths"] += 1
                g["dwells"].append(r["dwell"])
                g["killers_wall"][killer] += 1
                g["corner_deaths"] += bool(r.get("corner"))
            else:
                g["int_deaths"] += 1
                g["killers_int"][killer] += 1
    return g


def wall_metrics(trials):
    """Pooled metrics over a list of (load_game dict, band_waves) pairs. None-safe."""
    waves = sum(n for _g, n in trials)
    ticks = sum(g["ticks"] for g, _ in trials)
    wt = sum(g["wall_ticks"] for g, _ in trials)
    wd = sum(g["wall_deaths"] for g, _ in trials)
    idh = sum(g["int_deaths"] for g, _ in trials)
    nan = float("nan")
    return dict(
        wall_exposure=wt / ticks if ticks else nan,
        wall_death_share=wd / (wd + idh) if wd + idh else nan,
        wall_per_1000=1000.0 * wd / wt if wt else nan,
        int_per_1000=1000.0 * idh / (ticks - wt) if ticks > wt else nan,
        wall_deaths_per_wave=wd / waves if waves else nan,
        int_deaths_per_wave=idh / waves if waves else nan)


METRIC_NAMES = ("wall_exposure", "wall_death_share", "wall_per_1000", "int_per_1000",
                "wall_deaths_per_wave", "int_deaths_per_wave")
