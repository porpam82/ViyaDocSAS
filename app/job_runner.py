"""Private child entry point; no auth bootstrap and no queue startup."""
import ctypes
import os
import signal
import sys


def main():
    parent = int(sys.argv[3])
    if os.getppid() != parent:
        return 1
    try:
        if ctypes.CDLL(None).prctl(1, signal.SIGTERM) != 0:
            return 1
        if os.getppid() != parent:
            return 1
    except (AttributeError, OSError):
        return 1
    import resource
    memory = int(os.environ.get('JOB_MEMORY_MB', '2048')) * 1024 * 1024
    seconds = int(os.environ.get('JOB_TIMEOUT_SECONDS', '600'))
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds + 1))
    from .jobs import process
    process(sys.argv[1], sys.argv[2])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
