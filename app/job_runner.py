"""Private child entry point; no auth bootstrap and no queue startup."""
import ctypes
import os
import resource
import signal
import sys


def protect_private_worker(parent):
    """Disable memory dumps before loading any uploaded evidence.

    The hard core limit also survives exec into the parser/diagram subprocesses.
    Linux dumpability protects this process from process-memory core collection;
    a new exec may reset that flag, so it is not claimed as a child sandbox.
    """
    try:
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        libc = ctypes.CDLL(None, use_errno=True)
        prctl = libc.prctl
        prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong,
                         ctypes.c_ulong, ctypes.c_ulong]
        prctl.restype = ctypes.c_int
        if prctl(4, 0, 0, 0, 0) != 0 or prctl(3, 0, 0, 0, 0) != 0:
            return False
        if prctl(1, signal.SIGTERM, 0, 0, 0) != 0:
            return False
        return os.getppid() == parent
    except (AttributeError, OSError, ValueError):
        return False


def main():
    parent = int(sys.argv[3])
    if os.getppid() != parent:
        return 1
    if not protect_private_worker(parent):
        return 1
    memory = int(os.environ.get('JOB_MEMORY_MB', '2048')) * 1024 * 1024
    seconds = int(os.environ.get('JOB_TIMEOUT_SECONDS', '1800'))
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds + 1))
    from .jobs import process
    process(sys.argv[1], sys.argv[2])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
