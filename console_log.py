"""Copy of the console into <session>/console_output.txt.

stdout and stderr keep going to the console; every write is also kept here.
The session folder does not exist yet when the first lines are printed, so
text is buffered until attach(). The file is line-buffered and never fsynced
(the decision loop prints from its own thread), and a disk error switches the
copy off without touching the console. Output written by native libraries
straight to the OS handles is not seen.
"""
import os
import sys
import threading
import traceback

FILENAME = "console_output.txt"


class _Tee:
    """One wrapped stream. Everything except write/writelines (isatty,
    encoding, fileno, flush, reconfigure...) is the real stream's."""

    def __init__(self, stream, log):
        self._stream = stream
        self._log = log

    def write(self, text):
        try:
            return self._stream.write(text)
        finally:
            self._log.write(text)

    def writelines(self, lines):
        for line in lines:
            self.write(line)

    def __getattr__(self, name):
        return getattr(self._stream, name)


class ConsoleLog:
    def __init__(self):
        self._lock = threading.RLock()
        self._pending = []          # text printed before attach()
        self._file = None
        self._closed = False
        self._installed = []        # (name, original, tee)
        self.path = None
        # () -> session folder, for a run that ends before one was made
        # (a startup crash). None = no file wanted.
        self.fallback_dir = None

    def install(self):
        for name in ("stdout", "stderr"):
            stream = getattr(sys, name)
            if stream is None:
                continue
            tee = _Tee(stream, self)
            setattr(sys, name, tee)
            self._installed.append((name, stream, tee))

    def attach(self, folder):
        """Open the file (appending: two runs in one minute share a folder)
        and write out what was buffered."""
        with self._lock:
            if self._closed or self.path is not None:
                return
            self.path = os.path.join(folder, FILENAME)
            try:
                os.makedirs(folder, exist_ok=True)
                self._file = open(self.path, "a", encoding="utf-8",
                                  errors="replace", buffering=1)
                self._file.write("".join(self._pending))
                self._pending = []
            except (OSError, ValueError) as e:
                self._disable(e)

    def write(self, text):
        """Into the file (or the buffer) only, not the console."""
        with self._lock:
            if self._closed:
                return
            try:
                if self._file is not None:
                    self._file.write(text)
                else:
                    self._pending.append(text)
            except (OSError, ValueError, TypeError) as e:
                self._disable(e)

    def record_exception(self, exc):
        """An exception on its way out of the program: the interpreter prints
        it on the console after restore(), so put it in the file here."""
        if isinstance(exc, SystemExit):
            if isinstance(exc.code, str):
                self.write(exc.code + "\n")
            return
        self.write("".join(traceback.format_exception(
            type(exc), exc, exc.__traceback__)))

    def _disable(self, error):
        self._closed = True
        self._pending = []
        f, self._file = self._file, None
        try:
            if f is not None:
                f.close()
        except (OSError, ValueError):
            pass
        for name, original, _tee in self._installed:
            if name == "stderr":
                try:
                    original.write(f"[cli] console log disabled: {error}\n")
                except (OSError, ValueError):
                    pass

    def close(self):
        """Put the streams back and close the file. Safe to call twice. A
        tee somebody kept (a logging handler) still reaches the console."""
        if self.path is None and self.fallback_dir is not None:
            self.attach(self.fallback_dir())
        with self._lock:
            for name, original, tee in self._installed:
                if getattr(sys, name) is tee:
                    setattr(sys, name, original)
            self._closed = True
            self._pending = []
            f, self._file = self._file, None
            if f is not None:
                try:
                    f.close()
                except (OSError, ValueError):
                    pass
            self.fallback_dir = None
            self._installed = []
