"""--no-deep-proof, --no-session-log and the console_output.txt copy.

The run tests drive cli.main in hardware mode with the real vision loop,
bookkeeper and telemetry; only the eye, the pad, the brain and the HUD reader
are stubs. One scripted game at wave 95, then a blank HUD = game over.

    python -m unittest robotron_ai.tests.test_session_log -v
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from .. import BUILD_ID, cli, console_log, harness, hud_ocr, telemetry
from ..engine import clearance_planner as cp
from .test_trace import FakeBrain, FakeController, FakePerception, _frame

GAME_TICKS = 140

# Every file opened for writing and directory made, while a list is here.
_writes = None


def _audit(event, args):
    if _writes is None:
        return
    if event == "open":
        path, mode, flags = args
        writing = (any(c in mode for c in "wax+") if mode
                   else flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))
        if writing and isinstance(path, (str, bytes)) and path != os.devnull:
            _writes.append(os.fsdecode(path))
    elif event == "os.mkdir":
        _writes.append(os.fsdecode(args[0]))


sys.addaudithook(_audit)


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class _Bookkeeper(hud_ocr.VisionBookkeeper):
    GAME_OVER_S = 0.3

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.deaths = 1             # a game with no death is the attract demo


class RunTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.root = os.path.join(self.d, "sessions")
        self.home = os.path.join(self.d, "hardware_report")
        self.cwd = os.getcwd()
        os.chdir(self.d)
        self.images = []
        self.at_exit = None
        self.raise_at = None            # (tick, exception) from the eye

    def tearDown(self):
        os.chdir(self.cwd)
        cp.set_tick_scale(1.0)          # the loop adapts it to the test's cadence
        shutil.rmtree(self.d, ignore_errors=True)

    def _perception(self, cfg):
        script = [((100.0, 100.0), [(150.0, 100.0, 'Grunt')], _frame(90))] * GAME_TICKS
        script += [(None, [], _frame(0))]
        eye = self.eye = FakePerception(script)
        inner = eye.perceive

        def perceive(state):
            if self.raise_at and eye.i >= self.raise_at[0]:
                raise self.raise_at[1]
            if eye.i > 3000:
                raise AssertionError("--games did not end the run")
            return inner(state)
        eye.perceive = perceive
        return eye

    def run_cli(self, *extra, perception=None, controller=None):
        test = self

        class HudReader:
            def read(self, frame):
                if test.eye.i <= GAME_TICKS:
                    return dict(score=1000, wave=95, lives=3, conf=1.0)
                return dict(score=None, wave=None, lives=None, conf=0.0)

        def fake_exit(code):
            test.exit_code = code
            files = test.find("console_output.txt")
            test.at_exit = _read(files[0]) if files else None

        import cv2
        real_imwrite = cv2.imwrite

        def imwrite(path, *a):
            test.images.append(path)
            return real_imwrite(path, *a)

        argv = ["--mode", "hardware", "--hz", "100", "--eye-sync", "0",
                "--games", "1", "--loop", "--sessions-dir", self.root, *extra]
        out, err = io.StringIO(), io.StringIO()
        streams = (sys.stdout, sys.stderr)
        with mock.patch.object(cli, "_build_perception", perception or self._perception), \
                mock.patch.object(cli, "_build_controller",
                                  controller or (lambda cfg: _Pad())), \
                mock.patch.object(cli.brain_mod, "ChampionBrain", lambda **k: FakeBrain()), \
                mock.patch.object(harness, "ensure_game_running", lambda *a, **k: True), \
                mock.patch.object(hud_ocr, "HudReader", HudReader), \
                mock.patch.object(hud_ocr, "VisionBookkeeper", _Bookkeeper), \
                mock.patch.object(telemetry.DeepProof, "DELAY_S", 0.0), \
                mock.patch.object(telemetry, "DEFAULT_DIR", self.home), \
                mock.patch.object(cv2, "imwrite", imwrite), \
                mock.patch.object(cli.os, "_exit", fake_exit), \
                mock.patch.dict(sys.modules, {"torch": None}), \
                mock.patch.dict(os.environ), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                cli.main(argv)
            finally:
                self.out, self.err = out.getvalue(), err.getvalue()
                self.assertIs(sys.stdout, out)          # the tee is gone
                self.assertIs(sys.stderr, err)
        self.assertEqual((sys.stdout, sys.stderr), streams)

    def find(self, name):
        return sorted(os.path.join(r, f) for r, ds, fs in os.walk(self.d)
                      for f in fs + ds if f == name)

    def session(self):
        folders = os.listdir(self.root)
        self.assertEqual(len(folders), 1)
        return os.path.join(self.root, folders[0])

    def report(self):
        return json.loads(_read(os.path.join(self.session(), "report.json")))

    def assert_game_ended(self):
        self.assertIn("[hud] GAME OVER  W95", self.out)
        self.assertIn("(--games 1) — stopping", self.out)
        self.assertEqual(self.exit_code, 0)

    # ── default ────────────────────────────────────────────────────────
    def test_default_session_folder_is_self_contained(self):
        self.run_cli()
        self.assert_game_ended()
        s = self.session()
        for name in ("report.json", "console_output.txt", "hud_waves.jsonl",
                     "hud_waves_raw.jsonl", "decisions.jsonl.gz",
                     "trace_summary.json", "deep", "deaths"):
            self.assertTrue(os.path.exists(os.path.join(s, name)), name)
        kinds = {n.rsplit("_", 1)[1] for n in os.listdir(os.path.join(s, "deep"))}
        self.assertEqual(kinds, {"wave.png", "final.png", "gameover.png"})
        log = _read(os.path.join(s, "console_output.txt"))
        self.assertEqual(log, self.out)     # everything, from the first line
        self.assertTrue(log.startswith("[cli] no --port given"))
        self.assertIn(f"[cli] build: {BUILD_ID}", log)
        self.assertIn(">>> send that whole folder back", self.at_exit)
        self.assertEqual(self.report()["games"][0]["wave"], 95)

    # ── --no-deep-proof ────────────────────────────────────────────────
    def test_no_deep_proof(self):
        self.run_cli("--no-deep-proof")
        self.assert_game_ended()
        self.assertEqual(self.find("deep"), [])
        self.assertFalse([p for p in self.images if "deep" in p.split(os.sep)])
        rep = self.report()
        self.assertEqual(rep["deep_frames"]["saved"], 0)
        self.assertEqual((rep["games"][0]["wave"], rep["games"][0]["score"]), (95, 1000))
        self.assertTrue(self.find("hud_waves.jsonl"))
        self.assertTrue(self.find("decisions.jsonl.gz"))

    # ── --no-session-log ───────────────────────────────────────────────
    def test_no_session_log_writes_nothing(self):
        global _writes
        _writes = []
        try:
            self.run_cli("--no-session-log", "--trace-dir", os.path.join(self.d, "t"))
        finally:
            writes, _writes = _writes, None
        self.assert_game_ended()
        self.assertEqual([p for p in writes if "__pycache__" not in p], [])
        self.assertEqual(self.images, [])
        self.assertEqual(os.listdir(self.d), [])
        self.assertIn("sessions=off", self.out)
        self.assertIn("wave log: off", self.out)
        self.assertIn("session logging off: no report written", self.out)

    def test_no_session_log_honours_explicit_hud_log(self):
        wl = os.path.join(self.d, "mine", "waves.jsonl")
        self.run_cli("--no-session-log", "--hud-log", wl)
        self.assert_game_ended()
        self.assertEqual(os.listdir(self.d), ["mine"])
        self.assertEqual(sorted(os.listdir(os.path.join(self.d, "mine"))),
                         ["hud_waves_raw.jsonl", "waves.jsonl"])

    def test_bare_hud_log_filename_is_written(self):
        self.run_cli("--no-session-log", "--hud-log", "waves.jsonl")
        self.assertEqual(sorted(os.listdir(self.d)),
                         ["hud_waves_raw.jsonl", "waves.jsonl"])

    def test_explicit_hud_log_beats_session_folder(self):
        wl = os.path.join(self.d, "waves.jsonl")
        self.run_cli("--hud-log", wl)
        self.assertEqual(self.find("waves.jsonl"), [wl])
        self.assertEqual(self.find("hud_waves.jsonl"), [])

    # ── failures ───────────────────────────────────────────────────────
    def test_crash_in_the_loop_lands_in_the_file(self):
        self.raise_at = (30, RuntimeError("card unplugged"))
        # the stub exit returns, so the error carries on; the real one
        # ends the process there, with what is in the file by then
        with self.assertRaises(RuntimeError):
            self.run_cli()
        self.assertEqual(self.exit_code, 0)
        self.assertIn("RuntimeError: card unplugged", self.err)
        self.assertIn("Traceback (most recent call last)", self.at_exit)
        self.assertEqual(self.at_exit.count("RuntimeError: card unplugged"), 1)
        self.assertTrue(self.find("report.json"))

    def test_ctrl_c_in_the_loop(self):
        self.raise_at = (30, KeyboardInterrupt())
        self.run_cli()
        self.assertIn("[cli] stopped by user", self.at_exit)
        self.assertTrue(self.find("report.json"))

    def test_startup_crash_still_leaves_a_console_file(self):
        def controller(cfg):
            raise OSError("cannot open COM3")
        with self.assertRaises(OSError):
            self.run_cli(controller=controller)
        log = _read(os.path.join(self.session(), "console_output.txt"))
        self.assertIn("[cli] build:", log)
        self.assertIn("OSError: cannot open COM3", log)

    def test_sys_exit_message_is_shown_and_logged(self):
        def perception(cfg):
            sys.exit("error: weights not found: x.pt")
        with self.assertRaises(SystemExit):
            self.run_cli(perception=perception)
        self.assertIn("error: weights not found", self.err)
        log = _read(os.path.join(self.session(), "console_output.txt"))
        self.assertIn("error: weights not found", log)

    def test_startup_crash_with_no_session_log_writes_nothing(self):
        def controller(cfg):
            raise OSError("cannot open COM3")
        with self.assertRaises(OSError):
            self.run_cli("--no-session-log", controller=controller)
        self.assertEqual(os.listdir(self.d), [])

    def test_list_knobs_makes_no_folder(self):
        self.run_cli("--list-knobs")
        self.assertEqual(os.listdir(self.d), [])


class _Pad(FakeController):
    def close(self):
        pass


class FlagTest(unittest.TestCase):
    def _cfg(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()):
            return cli.resolve_config(["--mode", "hardware", *argv])

    def test_defaults_keep_logging_on(self):
        c = self._cfg()
        self.assertEqual((c.no_session_log, c.no_deep_proof, c.no_trace),
                         (False, False, False))

    def test_no_deep_proof_alone(self):
        c = self._cfg("--no-deep-proof")
        self.assertEqual((c.no_session_log, c.no_deep_proof, c.no_trace),
                         (False, True, False))

    def test_no_session_log_implies_the_others(self):
        c = self._cfg("--no-session-log")
        self.assertEqual((c.no_session_log, c.no_deep_proof, c.no_trace),
                         (True, True, True))

    def test_config_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "rig.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"no_session_log": True}, f)
            c = self._cfg("--config", path)
        self.assertTrue(c.no_session_log and c.no_trace and c.no_deep_proof)

    def test_help_lists_the_flags(self):
        text = cli.build_parser().format_help()
        self.assertIn("--no-session-log", text)
        self.assertIn("--no-deep-proof", text)


class ConsoleLogTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.out, self.err = io.StringIO(), io.StringIO()
        self.saved = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = self.out, self.err
        self.log = console_log.ConsoleLog()
        self.log.install()

    def tearDown(self):
        self.log.close()
        sys.stdout, sys.stderr = self.saved
        shutil.rmtree(self.d, ignore_errors=True)

    def _file(self):
        return _read(os.path.join(self.d, "s", console_log.FILENAME))

    def test_buffers_until_the_folder_exists(self):
        print("before — ✓")
        print("oops", file=sys.stderr)
        self.assertEqual(os.listdir(self.d), [])
        self.log.attach(os.path.join(self.d, "s"))
        sys.stdout.writelines(["after\n"])
        self.assertEqual(self._file(), "before — ✓\noops\nafter\n")   # line-buffered
        self.assertEqual(self.out.getvalue(), "before — ✓\nafter\n")
        self.assertEqual(self.err.getvalue(), "oops\n")

    def test_appends_to_an_existing_file(self):
        self.log.attach(os.path.join(self.d, "s"))
        print("one")
        self.log.close()
        self.log = console_log.ConsoleLog()
        self.log.install()
        self.log.attach(os.path.join(self.d, "s"))
        print("two")
        self.assertEqual(self._file(), "one\ntwo\n")

    def test_traceback(self):
        self.log.attach(os.path.join(self.d, "s"))
        try:
            raise ValueError("boom")
        except ValueError as e:
            self.log.record_exception(e)
        self.log.record_exception(SystemExit(0))
        self.assertIn("Traceback (most recent call last)", self._file())
        self.assertTrue(self._file().endswith("ValueError: boom\n"))

    def test_delegates_stream_attributes(self):
        self.log.close()
        with open(os.path.join(self.d, "c"), "w", encoding="utf-8") as real:
            sys.stdout = real
            log = console_log.ConsoleLog()
            log.install()
            self.assertEqual(sys.stdout.encoding, real.encoding)
            self.assertEqual(sys.stdout.fileno(), real.fileno())
            self.assertFalse(sys.stdout.isatty())
            sys.stdout.flush()
            log.close()
            self.assertIs(sys.stdout, real)

    def test_write_error_disables_the_file_only(self):
        self.log.attach(os.path.join(self.d, "s"))
        real = self.log._file

        class Full:
            def write(self, text):
                raise OSError(28, "No space left on device")

            def close(self):
                real.close()
        self.log._file = Full()
        print("still on the console")
        print("and again")
        self.assertEqual(self.out.getvalue(), "still on the console\nand again\n")
        self.assertEqual(self.err.getvalue().count("console log disabled"), 1)

    def test_unwritable_folder(self):
        blocker = os.path.join(self.d, "file")
        open(blocker, "w").close()
        self.log.attach(os.path.join(blocker, "s"))
        print("fine")
        self.assertEqual(self.out.getvalue(), "fine\n")
        self.assertIn("console log disabled", self.err.getvalue())

    def test_close_restores_and_a_kept_tee_still_prints(self):
        kept = sys.stdout
        self.log.close()
        self.log.close()
        self.assertIs(sys.stdout, self.out)
        kept.write("late")
        self.assertEqual(self.out.getvalue(), "late")


if __name__ == "__main__":
    unittest.main()
