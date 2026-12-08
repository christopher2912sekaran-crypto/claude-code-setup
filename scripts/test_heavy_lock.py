#!/usr/bin/env python3
"""Self-test for scripts/heavy_lock.py: serialises, passes exit codes, survives a
killed holder, gives up waiting after CC_HEAVY_WAIT. Prints PASS/FAIL; exit 1 on FAIL.
Usage: python scripts/test_heavy_lock.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HL = os.path.join(ROOT, "scripts", "heavy_lock.py")
PY = sys.executable
FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + str(detail)))
    if not cond:
        FAILS.append(name)


def start(env, *cmd):
    return subprocess.Popen([PY, "-I", HL, "--"] + list(cmd), env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def main():
    d = tempfile.mkdtemp(prefix="hl-test-")
    env = dict(os.environ, CC_HEAVY_LOCK=os.path.join(d, "x.lock"), CC_HEAVY_WAIT="30")
    try:
        p = subprocess.run([PY, "-I", HL, "--", PY, "-c", "import sys; sys.exit(3)"], env=env, capture_output=True)
        check("exit code passed through", p.returncode == 3, p.returncode)

        # Two holders, each appends start/end marks; intervals must not overlap.
        log = os.path.join(d, "log.txt")
        body = ("import time,sys; f=open(sys.argv[1],'a'); f.write('s %f\\n' % time.time()); f.flush(); "
                "time.sleep(1.5); f.write('e %f\\n' % time.time()); f.close()")
        a = start(env, PY, "-c", body, log)
        time.sleep(0.5)
        b = start(env, PY, "-c", body, log)
        a.wait(30)
        _, berr = b.communicate(timeout=30)
        marks = [l.split()[0] for l in open(log)]
        check("one at a time", marks == ["s", "e", "s", "e"], marks)
        check("waiter says who holds it", b"held by pid" in berr, berr)

        # A killed holder must not block the next run.
        k = start(env, PY, "-c", "import time; time.sleep(15)")
        time.sleep(1.0)
        k.kill()
        k.wait(10)
        t0 = time.time()
        p = subprocess.run([PY, "-I", HL, "--", PY, "-c", "pass"], env=env, capture_output=True, timeout=30)
        check("killed holder releases lock", p.returncode == 0 and time.time() - t0 < 10, (p.returncode, time.time() - t0))

        # Max wait reached: run anyway.
        h = start(env, PY, "-c", "import time; time.sleep(20)")
        time.sleep(1.0)
        env2 = dict(env, CC_HEAVY_WAIT="1")
        p = subprocess.run([PY, "-I", HL, "--", PY, "-c", "pass"], env=env2, capture_output=True, timeout=30)
        check("runs anyway after max wait", p.returncode == 0 and b"running anyway" in p.stderr, p.stderr)
        h.kill()
        h.wait(10)

        p = subprocess.run([PY, "-I", HL], env=env, capture_output=True)
        check("no command: usage, exit 2", p.returncode == 2, p.returncode)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
