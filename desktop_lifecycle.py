"""Browser leases and Windows process ownership for the desktop host."""
import os
import re
import subprocess
import threading
import time


class CaptureChildren:
    """Serialize Stop with child creation so cleanup cannot miss a late child."""
    def __init__(self):
        self.stopped = threading.Event()
        self.lock = threading.Lock()
        self.processes = []

    def start(self, command, **options):
        with self.lock:
            if self.stopped.is_set():return None
            child = subprocess.Popen(command, **options)
            self.processes.append(child)
            return child

    def terminate(self):
        with self.lock:
            if self.stopped.is_set():return False
            self.stopped.set()
            for child in self.processes:
                if child.poll() is None:
                    try:child.terminate()
                    except ProcessLookupError:pass
            return True

    def reap(self):
        for child in self.processes:
            try:child.wait(timeout=2)
            except subprocess.TimeoutExpired:
                child.kill();child.wait(timeout=2)


def session_cleanup_command(path):
    return owned_cleanup_command(path,r'/data/local/tmp/sharpcapture-[0-9a-f]{12}','CaptureCmd.bin','capture.pid')


def audio_cleanup_command(path):
    return owned_cleanup_command(path,r'/data/local/tmp/sharpcapture-audio-[0-9a-f]{12}','sharp_audio','audio.pid')


def owned_cleanup_command(path,pattern,binary,pidfile):
    if not isinstance(path,str) or not re.fullmatch(pattern,path):
        raise ValueError('Invalid capture session path')
    return (f'd={path}; if test -f "$d/{pidfile}"; then p=$(cat "$d/{pidfile}"); '
            'case "$p" in *[!0-9]*|"") exit 1;; *) '
            f'if test "$(readlink /proc/$p/exe)" = "$d/{binary}"; then '
            'kill "$p" 2>/dev/null; i=0; '
            f'while test "$(readlink /proc/$p/exe)" = "$d/{binary}"; do '
            'i=$((i+1)); test "$i" -lt 30 || exit 1; sleep 0.1; done; fi;; esac; fi')


class ViewerLeases:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.lock = threading.Lock()
        self.deadlines = {}
        self.start_deadline = clock() + 90

    def heartbeat(self, viewer):
        with self.lock:
            # Allow background-tab timer throttling and temporary network loss.
            self.deadlines[viewer] = self.clock() + 90

    def leave(self, viewer):
        with self.lock:
            if viewer in self.deadlines:
                self.deadlines[viewer] = self.clock() + 8

    def expired(self):
        with self.lock:
            now = self.clock()
            if not self.deadlines:return now >= self.start_deadline
            return all(deadline <= now for deadline in self.deadlines.values())


def own_windows_children(on_close):
    """Kill inherited children even if Windows forcibly closes the console.

    Keep the job handle and callback alive until process exit. Normal console
    close first attempts TV cleanup; the job is the local process fallback.
    """
    if os.name != 'nt':return None
    import ctypes
    from ctypes import wintypes

    class BasicLimits(ctypes.Structure):
        _fields_ = [('process_time', ctypes.c_longlong), ('job_time', ctypes.c_longlong),
                    ('flags', wintypes.DWORD), ('minimum', ctypes.c_size_t),
                    ('maximum', ctypes.c_size_t), ('active', wintypes.DWORD),
                    ('affinity', ctypes.c_size_t), ('priority', wintypes.DWORD),
                    ('scheduling', wintypes.DWORD)]

    class IO(ctypes.Structure):
        _fields_ = [(name, ctypes.c_ulonglong) for name in
                    ('reads', 'writes', 'other', 'read_bytes', 'write_bytes', 'other_bytes')]

    class ExtendedLimits(ctypes.Structure):
        _fields_ = [('basic', BasicLimits), ('io', IO), ('process_memory', ctypes.c_size_t),
                    ('job_memory', ctypes.c_size_t), ('peak_process', ctypes.c_size_t),
                    ('peak_job', ctypes.c_size_t)]

    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    job = kernel.CreateJobObjectW(None, None)
    if not job:raise ctypes.WinError(ctypes.get_last_error())
    limits = ExtendedLimits()
    limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)) or not kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess()):
        error = ctypes.get_last_error()
        kernel.CloseHandle(job)
        raise ctypes.WinError(error)
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)

    @callback_type
    def console_handler(event):
        if event not in (2, 5, 6):return False
        try:on_close()
        except Exception:pass
        return True

    kernel.SetConsoleCtrlHandler.argtypes = [callback_type, wintypes.BOOL]
    if not kernel.SetConsoleCtrlHandler(console_handler, True):raise ctypes.WinError(ctypes.get_last_error())
    return job, console_handler
