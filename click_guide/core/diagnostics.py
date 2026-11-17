"""Leituras de diagnóstico. Nunca são chamadas pelo callback de áudio.

Memória e CPU usam APIs por plataforma. Quando o SO não expõe o dado,
as funções devolvem None e a interface continua sem esses números.
"""

from __future__ import annotations

import os
import sys
import threading
import time


def memory_rss_mb() -> float | None:
    if sys.platform.startswith("linux"):
        value = _linux_rss_mb()
        if value is not None:
            return value
    if sys.platform == "darwin":
        value = _posix_maxrss_mb()
        if value is not None:
            return value
    if sys.platform == "win32":
        value = _windows_rss_mb()
        if value is not None:
            return value
    return _posix_maxrss_mb()


def thread_report() -> str:
    names = sorted(thread.name for thread in threading.enumerate())
    return f"{len(names)}: " + ", ".join(names)


class CpuSampler:
    def __init__(self) -> None:
        self._backend = _select_cpu_backend()
        self._last = self._backend.read() if self._backend else None
        self._time = time.monotonic()

    def percent(self) -> float | None:
        if self._backend is None or self._last is None:
            return None
        current = self._backend.read()
        now = time.monotonic()
        if current is None:
            return None
        elapsed = now - self._time
        if elapsed <= 0:
            return None
        used = self._backend.delta(self._last, current)
        self._last = current
        self._time = now
        if used is None:
            return None
        return max(0.0, used / elapsed * 100.0)


def _linux_rss_mb() -> float | None:
    try:
        with open("/proc/self/status", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) / 1024.0
    except OSError:
        return None
    return None


def _posix_maxrss_mb() -> float | None:
    try:
        import resource
    except ImportError:
        return None
    try:
        raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    except (AttributeError, OSError, ValueError):
        return None
    if raw <= 0:
        return None
    # Linux/BSD: KB. macOS: bytes.
    if sys.platform == "darwin":
        return raw / (1024.0 * 1024.0)
    return raw / 1024.0


def _windows_rss_mb() -> float | None:
    try:
        import ctypes
        from ctypes import wintypes
    except ImportError:
        return None

    class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    counters = PROCESS_MEMORY_COUNTERS()
    counters.cb = ctypes.sizeof(counters)
    get_counters = ctypes.windll.psapi.GetProcessMemoryInfo
    get_counters.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESS_MEMORY_COUNTERS), wintypes.DWORD]
    get_counters.restype = wintypes.BOOL
    handle = ctypes.windll.kernel32.GetCurrentProcess()
    if not get_counters(handle, ctypes.byref(counters), counters.cb):
        return None
    return counters.WorkingSetSize / (1024.0 * 1024.0)


class _CpuBackend:
    def read(self):  # pragma: no cover - interface
        raise NotImplementedError

    def delta(self, previous, current) -> float | None:  # pragma: no cover - interface
        raise NotImplementedError


class _LinuxProcCpu(_CpuBackend):
    def __init__(self) -> None:
        self._ticks = _clock_ticks()

    def read(self):
        try:
            with open("/proc/self/stat", encoding="utf-8") as handle:
                content = handle.read()
            tail = content.rsplit(")", 1)[1].split()
            return int(tail[11]) + int(tail[12])
        except (OSError, IndexError, ValueError):
            return None

    def delta(self, previous, current) -> float | None:
        if self._ticks <= 0:
            return None
        return (current - previous) / self._ticks


class _PosixTimesCpu(_CpuBackend):
    def read(self):
        try:
            import resource
        except ImportError:
            return None
        try:
            usage = resource.getrusage(resource.RUSAGE_SELF)
        except (AttributeError, OSError, ValueError):
            return None
        return usage.ru_utime + usage.ru_stime

    def delta(self, previous, current) -> float | None:
        return max(0.0, current - previous)


class _WindowsTimesCpu(_CpuBackend):
    def read(self):
        try:
            import ctypes
            from ctypes import wintypes
        except ImportError:
            return None

        class FILETIME(ctypes.Structure):
            _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

        creation = FILETIME()
        exit_time = FILETIME()
        kernel = FILETIME()
        user = FILETIME()
        ok = ctypes.windll.kernel32.GetProcessTimes(
            ctypes.windll.kernel32.GetCurrentProcess(),
            ctypes.byref(creation),
            ctypes.byref(exit_time),
            ctypes.byref(kernel),
            ctypes.byref(user),
        )
        if not ok:
            return None
        return _filetime_seconds(kernel) + _filetime_seconds(user)

    def delta(self, previous, current) -> float | None:
        return max(0.0, current - previous)


def _filetime_seconds(value) -> float:
    ticks = (value.dwHighDateTime << 32) | value.dwLowDateTime
    return ticks / 10_000_000.0


def _clock_ticks() -> float:
    try:
        return float(os.sysconf("SC_CLK_TCK"))
    except (AttributeError, OSError, ValueError):
        return 100.0


def _select_cpu_backend() -> _CpuBackend | None:
    if sys.platform.startswith("linux"):
        return _LinuxProcCpu()
    if sys.platform == "win32":
        return _WindowsTimesCpu()
    if sys.platform == "darwin" or os.name == "posix":
        return _PosixTimesCpu()
    return None
