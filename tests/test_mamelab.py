"""tools/mamelab without MAME: ab_stats on a synthetic results dir, run_ab's
KEY=VALUE routing and labpaths overrides.

Run from the package's parent directory:
    python -m unittest robotron_ai.tests.test_mamelab -v
"""
import contextlib
import importlib
import io
import json
import os
import signal
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1] / "tools"
MAMELAB = TOOLS / "mamelab"


def _import(name):
    for p in (str(MAMELAB), str(TOOLS)):
        if p not in sys.path:
            sys.path.insert(0, p)
    return importlib.import_module(name)


def _episode(arm, port, wave, d=1, score=60000):
    return dict(game=f"{arm}-{port}-1", wave=wave, n=20, d=d * 20, s=score * 20)


class AbStatsTest(unittest.TestCase):
    def test_synthetic_results_dir(self):
        ab = _import("ab_stats")
        ana = _import("analyze_collision_mame")
        base = 23000
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "t1"
            out.mkdir()
            man = dict(names=["a", "b"], prefix="t1", port_base=base)
            (out / "manifest.json").write_text(json.dumps(man))
            arms = {
                "t1_a": [_episode("t1_a", base + t, 10 + t % 3) for t in range(8)],
                "t1_b": [_episode("t1_b", base + 2000 + t, 14 + t % 3, d=1) for t in range(8)],
            }
            fake_load = mock.Mock(return_value=(arms, {}))
            with mock.patch.object(ab, "load", fake_load):
                js = out / "o.json"
                buf = io.StringIO()
                with mock.patch.object(sys, "argv", ["ab_stats", str(out), "--boot", "200", "--json", str(js)]), \
                        contextlib.redirect_stdout(buf):
                    ab.main()
            rep = json.loads(js.read_text())
            self.assertEqual(rep["paired_trials"], 8)
            self.assertAlmostEqual(rep["paired_diff_B_minus_A"]["wave"]["diff"], 4.0)
            self.assertAlmostEqual(rep["arms"]["a"]["mean_wave"], sum(10 + t % 3 for t in range(8)) / 8)
            self.assertEqual(rep["per_trial_wave"]["B_wins"], 8)
            self.assertIn("B-A", buf.getvalue())
            self.assertTrue(callable(ana.load))


class WallStatsTest(unittest.TestCase):
    def test_distance_side_corner_and_threats(self):
        ws = _import("wallstats")
        self.assertEqual(ws.wall_distance(30, 250), 30)
        self.assertEqual(ws.wall_distance(600, 480), 12)
        self.assertEqual((ws.wall_side(30, 250), ws.wall_side(640, 250), ws.wall_side(300, 20), ws.wall_side(300, 470)),
                         ("L", "R", "T", "B"))
        self.assertTrue(ws.is_corner(30, 30))
        self.assertFalse(ws.is_corner(30, 250))
        near = ws.nearest_threats(100, 100, [("Mommy", 101, 100), ("Grunt", 160, 100), ("Hulk", 130, 100),
                                             ("Electrode", 400, 400), ("Spark", 100, 300)])
        self.assertEqual(near, [["Hulk", 30.0], ["Grunt", 60.0], ["Spark", 200.0]])

    def test_tracker_dwell_exposure_and_load(self):
        ws = _import("wallstats")
        t = ws.WallTracker("g-1-0")
        for x in (200, 40, 40, 40, 200):               # interior, 3 wall ticks, interior
            t.tick(5, x, 250)
        for _ in range(4):
            t.tick(5, 30, 250)
        r = t.death(5, 30, 250, [("Grunt", 60, 250)], 9)
        self.assertEqual((r["dwell"], r["wall"], r["corner"], r["near"]), (4, "L", False, [["Grunt", 30.0]]))
        t.tick(6, 300, 250)
        t.death(6, 300, 250, [("Hulk", 320, 250)], 20)  # interior death
        t.death(30, 30, 30, [], 21)                     # out of band
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "x.jsonl" + ws.SUFFIX)
            t.write(path)
            g = ws.load_game(path, (5, 25))
        self.assertEqual((g["ticks"], g["wall_ticks"], g["wall_deaths"], g["int_deaths"]), (10, 7, 1, 1))
        self.assertEqual(g["dwells"], [4])
        m = ws.wall_metrics([(g, 2)])
        self.assertAlmostEqual(m["wall_exposure"], 0.7)
        self.assertAlmostEqual(m["wall_death_share"], 0.5)
        self.assertAlmostEqual(m["wall_per_1000"], 1000 / 7)
        self.assertAlmostEqual(m["int_per_1000"], 1000 / 3)
        self.assertAlmostEqual(m["wall_deaths_per_wave"], 0.5)
        self.assertEqual(ws.load_game("/nonexistent/x" + ws.SUFFIX), None)

    def test_save_counters_round_trip_and_do_not_disturb_the_wall_metrics(self):
        ws = _import("wallstats")
        with tempfile.TemporaryDirectory() as td:
            tr = ws.WallTracker("g")
            tr.tick(8, 300, 250)
            tr.death(8, 20, 250, [("Grunt", 30, 250)], 1)
            tr.save = {"ticks": 50, "hold": 20, "protect": 5, "starts": 2, "end_grunt_close": 2}
            path = str(Path(td) / ("g" + ws.SUFFIX))
            tr.write(path)
            g = ws.load_game(path)
            self.assertEqual(g["save"]["hold"], 20)
            self.assertEqual(g["save"]["end_grunt_close"], 2)
            self.assertEqual((g["wall_deaths"], g["int_deaths"]), (1, 0))
            tr2 = ws.WallTracker("h")
            tr2.write(path + "2")
            self.assertEqual(sum(ws.load_game(path + "2")["save"].values()), 0)

    def test_ab_stats_prints_the_wall_block(self):
        ab = _import("ab_stats")
        ws = _import("wallstats")
        base = 23000
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "t2"
            out.mkdir()
            (out / "manifest.json").write_text(json.dumps(dict(names=["a", "b"], prefix="t2", port_base=base)))
            arms = {"t2_a": [], "t2_b": []}
            for t in range(6):
                for arm, off, wall_deaths in (("a", 0, 2), ("b", 2000, 1)):
                    port = base + off + t
                    arms[f"t2_{arm}"].append(_episode(f"t2_{arm}", port, 12))
                    tr = ws.WallTracker(f"t2_{arm}-{port}-1")
                    for _ in range(10):
                        tr.tick(8, 300, 250)
                    for _ in range(5):
                        tr.tick(8, 20, 250)
                    for _ in range(wall_deaths):
                        tr.death(8, 20, 250, [("EnforcerBullet", 40, 250)], 1)
                    tr.death(8, 300, 250, [("Grunt", 320, 250)], 2)
                    tr.write(str(out / f"t2_{arm}_{port}.jsonl{ws.SUFFIX}"))
            js = out / "o.json"
            buf = io.StringIO()
            with mock.patch.object(ab, "load", mock.Mock(return_value=(arms, {}))), \
                    mock.patch.object(sys, "argv", ["ab_stats", str(out), "--boot", "100", "--json", str(js)]), \
                    contextlib.redirect_stdout(buf):
                ab.main()
            rep = json.loads(js.read_text())["wall"]
            self.assertEqual(rep["trials"], 6)
            self.assertAlmostEqual(rep["arms"]["a"]["wall_exposure"], 1 / 3)
            self.assertAlmostEqual(rep["arms"]["a"]["wall_death_share"], 2 / 3)
            self.assertAlmostEqual(rep["arms"]["b"]["wall_death_share"], 0.5)
            self.assertAlmostEqual(rep["diff"]["wall_deaths_per_wave"]["diff"], -1 / 20)
            self.assertEqual(rep["detail"]["a"]["killers_wall"], [["EnforcerBullet", 12]])
            self.assertIn("wall_death_share", buf.getvalue())


class RunAbTest(unittest.TestCase):
    def test_kv_routing(self):
        ra = _import("run_ab")
        import argparse
        ap = argparse.ArgumentParser()
        self.assertEqual(ra.kv(ap, ["VSEARCH_FIRE_ALT=0", "LAB_DROP=0.05"]),
                         {"VSEARCH_FIRE_ALT": "0", "LAB_DROP": "0.05"})
        self.assertEqual(ra.kv(ap, None), {})
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            ra.kv(ap, ["PATH=/x"])

    def test_help_and_defaults(self):
        ra = _import("run_ab")
        buf = io.StringIO()
        saved = signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGINT)   # main() replaces them
        self.addCleanup(lambda: (signal.signal(signal.SIGTERM, saved[0]), signal.signal(signal.SIGINT, saved[1])))
        with mock.patch.object(sys, "argv", ["run_ab", "--help"]), contextlib.redirect_stdout(buf), \
                self.assertRaises(SystemExit) as cm:
            ra.main()
        self.assertEqual(cm.exception.code, 0)
        self.assertIn("--checkout-b", buf.getvalue())
        self.assertIn("--port-base", buf.getvalue())


class StartWaveTest(unittest.TestCase):
    """startwave.py (patched MAME server, env), wave_stats.py, wavestate_compare.py, run_ab's new flags."""

    ANCHORS = ("local settle = 0\n",
               "        pending_reseed = RESEED and (idx == 0)   -- poke AFTER load settles (load is async)\n",
               "    elseif c == CMD_SAVE then\n",
               "            checkpoint()  -- send loaded-state obs, read next\n",
               "emu.register_frame_done(function()\n",
               '    elseif state == "loading" then\n')

    def test_patch_server_lua_stub_and_anchor_checks(self):
        sw = _import("startwave")
        stub = "".join(self.ANCHORS)
        out = sw.patch_server_lua(stub)
        for needle in ("MAME_RL_START_WAVE", "local function warp_tick", "elseif c == 5 then",
                       "warp_pending = (START_WAVE ~= nil) and (idx == 0)", 'elseif state == "warp" then'):
            self.assertIn(needle, out)
        for a in self.ANCHORS:                       # every original line survives
            self.assertIn(a, out)
        with self.assertRaises(RuntimeError):         # an anchor missing
            sw.patch_server_lua(stub.replace(self.ANCHORS[2], ""))
        with self.assertRaises(RuntimeError):         # an anchor twice
            sw.patch_server_lua(stub + self.ANCHORS[0])

    def test_patch_applies_to_the_real_server_when_present(self):
        sw = _import("startwave")
        lp = _import("labpaths")
        real = lp.RL / "mame_gym" / "robotron_server.lua"
        if not real.exists():
            self.skipTest("MAME gym not on this host")
        with tempfile.TemporaryDirectory() as td:
            dest = sw.write_patched_server(real, Path(td) / "x.lua")
            self.assertIn("warp_tick", Path(dest).read_text())

    def test_start_env(self):
        sw = _import("startwave")
        self.assertEqual(sw.start_env(0, 5), {})
        self.assertEqual(sw.start_env(9), {"MAME_RL_START_WAVE": "9"})
        self.assertEqual(sw.start_env(19, 4), {"MAME_RL_START_WAVE": "19", "MAME_RL_START_MEN": "4"})

    def test_completed_games_relaxed_keeps_short_zero_score_episodes(self):
        ana = _import("analyze_collision_mame")
        line = "[lab] game 1/1: maxW  19  score      0  deaths  2  steps    60  (1s/game)"
        v, r = ana.completed_games(line, "p_a", "40000")
        self.assertEqual((v, len(r)), ({}, 1))
        v, r = ana.completed_games(line, "p_a", "40000", relaxed=True)
        self.assertEqual((len(v), r), (1, {}))
        bad = "[lab] game 1/1: maxW  19  score     13  deaths  2  steps    60  (1s/game)"
        self.assertEqual(len(ana.completed_games(bad, "p_a", "40000", relaxed=True)[1]), 1)

    def test_run_ab_flag_checks(self):
        ra = _import("run_ab")
        saved = signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGINT)
        self.addCleanup(lambda: (signal.signal(signal.SIGTERM, saved[0]), signal.signal(signal.SIGINT, saved[1])))
        for argv in (["--start-lives", "3"], ["--lab", "legacy", "--start-wave", "9"], ["--lab", "legacy", "--max-waves", "1"]):
            with tempfile.TemporaryDirectory() as td, mock.patch.object(sys, "argv", ["run_ab", "--out-root", td] + argv), \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as cm:
                ra.main()
            self.assertEqual(cm.exception.code, 2, argv)

    def test_lives_for_trial_is_deterministic_and_follows_the_weights(self):
        ra = _import("run_ab")
        dist = {"1": 30, "2": 51, "4": 71}
        draws = [ra.lives_for_trial(dist, 20261203, t) for t in range(3000)]
        self.assertEqual(draws, [ra.lives_for_trial(dist, 20261203, t) for t in range(3000)])   # same trial, same lives
        self.assertEqual(set(draws), {1, 2, 4})
        self.assertAlmostEqual(draws.count(4) / 3000, 71 / 152, delta=0.03)
        self.assertNotEqual(draws, [ra.lives_for_trial(dist, 20261204, t) for t in range(3000)])

    def _write_episode(self, out, prefix, arm, port, trial, rows, deaths):
        stem = out / f"{prefix}_{arm}_{port}"
        stem.with_suffix(".jsonl").write_text("".join(json.dumps(dict(game=f"{prefix}_{arm}-{port}-0", **r)) + "\n" for r in rows))
        wl = [dict(kind="death", game="g", wave=r["wave"], x=1, y=1, wall_d=1, wall="L", corner=False, dwell=0,
                   near=[[k, 10.0]], step=1) for r, k in deaths]
        wl.append(dict(kind="game", game="g", waves={str(r["wave"]): [r["ticks"] - 10, 0] for r in rows}))
        Path(str(stem) + ".jsonl.walllog").write_text("".join(json.dumps(x) + "\n" for x in wl))
        return dict(arm=arm, trial=trial, port=port, valid=True)

    def test_wave_stats_per_wave_and_paired(self):
        wsx = _import("wave_stats")
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            (out / "manifest.json").write_text(json.dumps(dict(names=["a", "b"], prefix="p", port_base=100)))
            eps = []
            for t in range(10):
                # arm a: dies twice on wave 9 on even trials (not cleared), once + cleared otherwise
                ra = dict(wave=9, deaths=2 if t % 2 == 0 else 1, cleared=t % 2 == 1, ticks=150, rescues=0, score=0)
                kil = [(ra, "Grunt"), (ra, "Grunt" if t % 4 else "Hulk")][: ra["deaths"]]
                eps.append(self._write_episode(out, "p", "a", 100 + t, t, [ra], kil))
                rb = dict(wave=9, deaths=1, cleared=True, ticks=300, rescues=0, score=0)
                eps.append(self._write_episode(out, "p", "b", 2100 + t, t, [rb], [(rb, "Spark")]))
            eps.append(dict(arm="a", trial=99, port=199, valid=False))
            (out / "episodes.jsonl").write_text("".join(json.dumps(e) + "\n" for e in eps))
            names, arms = wsx.load_arms(out)
            self.assertEqual((names, len(arms["a"]), len(arms["b"])), (["a", "b"], 10, 10))
            ra = wsx.wave_rows(arms["a"], 200)[9]
            self.assertEqual((ra["games"], ra["deaths_total"]), (10, 15))
            self.assertAlmostEqual(ra["deaths_per_game"], 1.5)
            self.assertTrue(ra["ci95"][0] < 1.5 < ra["ci95"][1])
            self.assertAlmostEqual(ra["cleared"], 0.5)
            self.assertAlmostEqual(ra["mean_seconds"], 150 / 15.0)
            self.assertEqual(ra["killers"][0][0], "Grunt")
            pr = wsx.paired(arms["a"], arms["b"], 200)[9]
            self.assertEqual(pr["n"], 10)
            self.assertAlmostEqual(pr["diff"], 0.5)
            buf = io.StringIO()
            js = out / "o.json"
            with mock.patch.object(sys, "argv", ["wave_stats", str(out), "--boot", "100", "--json", str(js),
                                                 "--waves", "9"]), contextlib.redirect_stdout(buf):
                wsx.main()
            self.assertIn("paired a - b", buf.getvalue())
            self.assertEqual(json.loads(js.read_text())["arms"]["a"]["waves"]["9"]["games"], 10)
        self.assertTrue(all(x != x for x in wsx.boot_mean_ci([])))
        self.assertEqual(wsx.boot_mean_ci([3, 3, 3], 50), (3.0, 3.0, 3.0))

    def test_wavestate_compare_flags_a_differing_difficulty_cell(self):
        wc = _import("wavestate_compare")
        def rec(kind, grunt_delay, lives=2):
            b = bytearray(0x8E)
            b[0xBDEE - 0xBDE4] = grunt_delay
            b[0xBDFA - 0xBDE4] = 60                         # grunts
            b[0xBDEC - 0xBDE4] = lives
            return dict(game="g", kind=kind, wave=9, lives=lives, step=0, block=bytes(b).hex(), cmos="", ents={"Grunt": 60})
        with tempfile.TemporaryDirectory() as td:
            nat, pok = Path(td) / "n", Path(td) / "p"
            nat.mkdir(); pok.mkdir()
            (nat / "a.wavestate").write_text(json.dumps(rec("transition", 15, 3)) + "\n" + json.dumps(rec("play", 15)) + "\n")
            (pok / "a.wavestate").write_text(json.dumps(rec("start", 15, 2)) + "\n" + json.dumps(rec("play", 15)) + "\n")
            with mock.patch.object(sys, "argv", ["x", "--natural", str(nat), "--poked", str(pok), "--wave", "9"]), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(wc.main(), 0)              # lives differ (history), counts identical
            (pok / "a.wavestate").write_text(json.dumps(rec("start", 12, 2)) + "\n" + json.dumps(rec("play", 15)) + "\n")
            with mock.patch.object(sys, "argv", ["x", "--natural", str(nat), "--poked", str(pok), "--wave", "9"]), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(wc.main(), 1)


class LabPathsTest(unittest.TestCase):
    def test_env_overrides(self):
        lp = _import("labpaths")
        try:
            with mock.patch.dict(os.environ, {"MAMELAB_RL": "/x/rl", "MAMELAB_RESULTS": "/x/res"}):
                lp = importlib.reload(lp)
                self.assertEqual(lp.RL, Path("/x/rl"))
                self.assertEqual(lp.RESULTS, Path("/x/res"))
                self.assertEqual(lp.DEV, Path("~/Code/robotron").expanduser())
        finally:
            importlib.reload(lp)
        self.assertEqual(lp.RESULTS, Path("~/Code/robotron_data/mamelab/results").expanduser())
        self.assertTrue((lp.REPO / "brain.py").exists())


if __name__ == "__main__":
    unittest.main()
