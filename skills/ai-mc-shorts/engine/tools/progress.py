"""Two-line output for the render commands: a live progress bar, and one line for warnings and errors. Everything the
tools print goes to a log file instead. Standard library only.

Tools call report(fraction, label) to say how far they are; mcs.py runs them inside a Display, which draws the lines."""
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import time

ENV = "MC_PROGRESS"
MARK = "@@PROGRESS "
DONE = "@@SCENE_DONE"
ERROR = re.compile(r"\bFAIL(ED)?\b|\bfailed\b|Traceback|\b\w*Error\b|\bERROR\b|game closed")
WARN = re.compile(r"\bWARN(ING)?\b")
SUMMARY = re.compile(r"^\s*(QA|AUDIT)\b.*(: OK|PASS|\d+ FAIL)|^\s*FAILED: |^Traceback|smooth: FAIL above")   # repeats, not new issues


def report(fraction, label):
    """Called by a tool: how far this run is (0 to 1) and what it's doing. Silent unless a Display is listening."""
    if os.environ.get(ENV):
        print(f"{MARK}{max(0.0, min(1.0, fraction)):.4f} {label}", flush=True)


def scene_done():
    """Called by a tool each time one scene has rendered successfully."""
    if os.environ.get(ENV):
        print(DONE, flush=True)


class Display:
    """with Display("film", log_path) as d: rc = d.run(cmd). Two lines: the bar, then the latest warning or error."""

    def __init__(self, title, log_path, out=None, scenes=0):
        self.title, self.log_path, self.out = title, log_path, out or sys.stdout
        self.tty = self.out.isatty() and os.environ.get("TERM") != "dumb"
        self.fraction, self.label, self.rc = 0.0, "starting", 0
        self.errors, self.warnings, self.last_line = [], [], ""
        self.lo, self.hi = 0.0, 1.0
        self.drawn = False
        self.scenes, self.scenes_done = scenes, 0   # scenes: how many there are to render (0: no counter)

    def __enter__(self):
        if os.name == "nt":
            os.system("")   # turns ANSI escape codes on in the Windows console
        self.log = open(self.log_path, "w", encoding="utf-8")
        self.t0 = time.time()
        return self

    def __exit__(self, exc_type, exc, _tb):
        if exc_type is KeyboardInterrupt:
            self.rc, self.label = 130, "stopped"
        elif exc is not None:
            self.rc = 1
            self._line(f"Error: {exc}")
        self.log.close()
        if not self.rc:
            self.fraction, self.label = 1.0, "done"
        elif self.label != "stopped":
            self.label = "failed"
        self._draw(final=True)
        return False

    def run(self, cmd, span=(0.0, 1.0)):
        """Run one tool; span is the part of the whole bar it covers."""
        self.lo, self.hi = span
        env = dict(os.environ, **{ENV: "1", "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"})
        p = subprocess.Popen([str(c) for c in cmd], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        lines = queue.Queue()

        def read():
            for line in p.stdout:
                lines.put(line)
            lines.put(None)
        threading.Thread(target=read, daemon=True).start()
        idle_after_exit = 0
        try:
            while True:
                try:
                    line = lines.get(timeout=0.5)
                    idle_after_exit = 0
                    if line is None:
                        break
                    self._line(line.rstrip("\r\n"))
                except queue.Empty:
                    if p.poll() is not None:   # something it started still holds the pipe: don't wait for that
                        idle_after_exit += 1
                        if idle_after_exit > 3:
                            break
                self._draw()
            rc = p.wait()
        except KeyboardInterrupt:
            p.wait()
            raise
        if rc and not self.errors:
            self.errors.append(self.last_line or f"exit code {rc}")
        self.rc |= rc
        return rc

    def _line(self, line):
        if line == DONE:
            self.scenes_done += 1
            return
        if line.startswith(MARK):
            frac, _, label = line[len(MARK):].partition(" ")
            self.fraction = max(self.fraction, self.lo + float(frac) * (self.hi - self.lo))
            self.label = label
            return
        if not self.log.closed:
            self.log.write(line + "\n")
            self.log.flush()
        text = line.strip()
        if not text:
            return
        self.last_line = text
        if SUMMARY.search(text):
            return
        if ERROR.search(text):
            self.errors.append(text)
        elif WARN.search(text):
            self.warnings.append(text)

    def _bar(self):
        secs = int(time.time() - self.t0)
        width = 30
        full = int(self.fraction * width)
        try:
            "█░".encode(getattr(self.out, "encoding", None) or "ascii")
            on, off = "█", "░"
        except (UnicodeError, LookupError):
            on, off = "#", "-"
        count = f"[{self.scenes_done}/{self.scenes} scenes] " if self.scenes else ""
        return (f"{self.title} {on * full}{off * (width - full)} {int(self.fraction * 100):3d}% "
                f"{secs // 60}:{secs % 60:02d}  {count}{self.label}")

    def _status(self, final):
        def count(n, word):
            return f"{n} {word}{'' if n == 1 else 's'}"
        head = f"{count(len(self.errors), 'error')}, {count(len(self.warnings), 'warning')}"
        latest = (self.errors or self.warnings or [""])[-1]
        tail = f" | log: {self.log_path}" if final else ""
        if not self.tty:
            return f"{head}{': ' + latest[:300] if latest else ''}{tail}"
        room = shutil.get_terminal_size().columns - 1 - len(head) - len(tail) - 2
        if len(latest) > room:
            latest = latest[:max(0, room - 3)] + "..." if room > 3 else ""
        return f"{head}{': ' + latest if latest else ''}{tail}"

    def _draw(self, final=False):
        if not self.tty:   # piped (an agent or a file): only the finished two lines
            if final:
                print(self._bar(), self._status(True), sep="\n", file=self.out, flush=True)
            return
        cols = shutil.get_terminal_size().columns - 1
        bar, status = self._bar()[:cols], self._status(final)
        if not final:
            status = status[:cols]
        back = "\r\033[1A" if self.drawn else "\r"
        self.out.write(f"{back}\033[K{bar}\n\033[K{status}" + ("\n" if final else ""))
        self.out.flush()
        self.drawn = True
