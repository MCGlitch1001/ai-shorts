"""How much memory this computer has left, on macOS, Linux and Windows. Standard library only."""
import os
import platform
import subprocess

GB = 1024 ** 3


def _sysctl(name):
    r = subprocess.run(["sysctl", "-n", name], capture_output=True, text=True, timeout=10)
    return int(r.stdout.strip())


def memory():
    """(available GB, total GB), or None when this computer won't say (renders then run without the memory guard)."""
    try:
        if os.name == "nt":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                    (n, ctypes.c_ulonglong) for n in ("total", "avail", "total_page", "avail_page",
                                                      "total_virtual", "avail_virtual", "avail_extended")]
            s = Status()
            s.length = ctypes.sizeof(s)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)):
                return None
            return s.avail / GB, s.total / GB
        if platform.system() == "Darwin":
            total = _sysctl("hw.memsize") / GB
            return total * _sysctl("kern.memorystatus_level") / 100, total   # the level is the % still available
        info = {}
        with open("/proc/meminfo") as f:
            for line in f:
                key, value = line.split(":", 1)
                info[key] = int(value.split()[0]) * 1024
        return info["MemAvailable"] / GB, info["MemTotal"] / GB
    except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError):
        return None
