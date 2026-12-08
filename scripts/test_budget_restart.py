#!/usr/bin/env python3
"""Self-test for scripts/budget_restart.py. Uses a fake ~/.claude (CC_CLAUDE_HOME)
with no bridge window, so nothing real is opened. Prints PASS/FAIL; exit 1 on FAIL.
Usage: python scripts/test_budget_restart.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BR = os.path.join(ROOT, "scripts", "budget_restart.py")
FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + str(detail)))
    if not cond:
        FAILS.append(name)


def touch(path, age_s=0):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a"):
        pass
    t = time.time() - age_s
    os.utime(path, (t, t))


def main():
    d = tempfile.mkdtemp(prefix="br-test-")
    home = os.path.join(d, "home")
    proj = os.path.join(d, "My Proj")
    os.makedirs(os.path.join(proj, "docs", "handoffs"))
    tdir = os.path.join(home, "projects", re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(proj)))
    env = dict(os.environ, CC_CLAUDE_HOME=home)

    def run(*args):
        p = subprocess.run([sys.executable, "-I", BR] + list(args), env=env, capture_output=True, timeout=60)
        return p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")

    try:
        rc, out = run(proj, "--dry-run")
        check("no transcripts: would open", rc == 0 and "would open" in out, out)
        touch(os.path.join(tdir, "s1.jsonl"), age_s=3600)
        rc, out = run(proj, "--dry-run")
        check("old transcript: would open", rc == 0, out)
        touch(os.path.join(tdir, "s1", "subagents", "agent-a.jsonl"), age_s=60)
        rc, out = run(proj, "--dry-run")
        check("recent subagent transcript: skipped", rc == 3 and "active" in out, out)
        rc, out = run(proj, "--dry-run", "--quiet-min", "0.5")
        check("--quiet-min honoured", rc == 0, out)
        os.remove(os.path.join(tdir, "s1", "subagents", "agent-a.jsonl"))
        upper = os.path.join(home, "projects", os.path.basename(tdir).upper())
        os.rename(tdir, upper)
        touch(os.path.join(upper, "s2.jsonl"), age_s=10)
        rc, out = run(proj, "--dry-run")
        check("folder matched case-insensitively", rc == 3, out)
        shutil.rmtree(upper)

        touch(os.path.join(proj, "HANDOFF_STOP"))
        rc, out = run(proj, "--dry-run")
        check("HANDOFF_STOP in root: skipped", rc == 3 and "HANDOFF_STOP" in out, out)
        os.remove(os.path.join(proj, "HANDOFF_STOP"))
        touch(os.path.join(proj, "docs", "handoffs", "HANDOFF_STOP"))
        rc, out = run(proj, "--dry-run")
        check("HANDOFF_STOP in notes folder: skipped", rc == 3, out)
        os.remove(os.path.join(proj, "docs", "handoffs", "HANDOFF_STOP"))

        rc, out = run(proj, "--no-fallback")
        check("no bridge window, no fallback: exit 2", rc == 2 and "no bridge window" in out, out)
        rc, out = run(os.path.join(d, "missing"))
        check("missing root: exit 1", rc == 1, out)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
