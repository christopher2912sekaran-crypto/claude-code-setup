#!/usr/bin/env python3
"""Run a heavy command (full test suite, build) one at a time per machine (method A21).

  python heavy_lock.py -- <cmd> [args...]

Takes an OS file lock (msvcrt on Windows, flock elsewhere), so a crashed holder
never blocks anyone: the OS drops the lock with the process. Waits up to 60 min,
then runs anyway and says so. Exit code is the command's.
Env: CC_HEAVY_LOCK lock file path (default <temp>/cc_heavy.lock),
     CC_HEAVY_WAIT max wait in seconds (default 3600).
Who holds it: <lock file>.info (pid, start time, command).
"""
import os
import subprocess
import sys
import tempfile
import time

if os.name == "nt":
    import msvcrt

    def try_lock(f):
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False
else:
    import fcntl

    def try_lock(f):
        try:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False


def holder(info):
    try:
        with open(info, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return "unknown"


def main(argv):
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    path = os.environ.get("CC_HEAVY_LOCK") or os.path.join(tempfile.gettempdir(), "cc_heavy.lock")
    info = path + ".info"
    max_wait = float(os.environ.get("CC_HEAVY_WAIT") or 3600)
    f = open(path, "a+")
    start = time.time()
    locked = try_lock(f)
    if not locked:
        print("heavy_lock: waiting, held by " + holder(info), file=sys.stderr, flush=True)
        while not locked and time.time() - start < max_wait:
            time.sleep(min(2.0, max(0.1, max_wait / 10)))
            locked = try_lock(f)
        if not locked:
            print("heavy_lock: waited %.0f s, running anyway" % (time.time() - start), file=sys.stderr, flush=True)
    if locked:
        try:
            with open(info, "w", encoding="utf-8") as g:
                g.write("pid %d since %s: %s\n" % (os.getpid(), time.strftime("%H:%M:%S"), " ".join(argv)[:200]))
        except OSError:
            pass
    try:
        return subprocess.call(argv)
    except OSError as e:
        print("heavy_lock: cannot run %s: %s" % (argv[0], e), file=sys.stderr)
        return 127
    finally:
        f.close()   # releases the lock


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
