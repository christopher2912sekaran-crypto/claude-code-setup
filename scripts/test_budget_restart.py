#!/usr/bin/env python3
"""Self-test for scripts/budget_restart.py. Uses a fake ~/.claude (CC_CLAUDE_HOME)
with no bridge window, so nothing real is opened. Prints PASS/FAIL; exit 1 on FAIL.
Usage: python scripts/test_budget_restart.py
"""
import json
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

        # Step 3 with a fake claude: it records its args and plays the receiving tab.
        fake = os.path.join(d, "fake_claude.py")
        argsf = os.path.join(d, "args.json")
        state = os.path.join(home, "sessions", "4242.json")
        with open(fake, "w", encoding="utf-8") as f:
            f.write(
                "import json, os, sys\n"
                "json.dump(sys.argv[1:], open(%r, 'w'))\n"
                "mode = os.environ['FAKE_MODE']\n"
                "if mode == 'sent':\n"
                "    s = json.load(open(%r)); s['status'] = 'busy'; json.dump(s, open(%r, 'w'))\n"
                "print('thinking...')\n"
                "print('SENT my-proj-7' if mode in ('sent', 'deaf') else 'NOSEND no match')\n" % (argsf, state, state))
        os.makedirs(os.path.dirname(state))

        def put_state():
            with open(state, "w") as f:
                json.dump({"pid": 4242, "cwd": proj, "name": "my-proj-7", "nameSource": "derived",
                           "status": "idle"}, f)

        def deliver(mode, *extra):
            put_state()
            e = dict(env, CC_CLAUDE_CMD=fake, FAKE_MODE=mode)
            p = subprocess.run([sys.executable, "-I", BR, proj, "--deliver-pid", "4242"] + list(extra),
                               env=e, capture_output=True, timeout=200)
            return p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace")

        rc, out = deliver("sent", "--message", "Title: T\nMode: autonomous")
        args = json.load(open(argsf))
        check("deliver: sent and busy, exit 0", rc == 0 and "started" in out, out)
        check("sender: headless haiku, two tools only", args[:2] == ["-p", "--model"] and "haiku" in args
              and "ListAgents,SendMessage" in args and args[-2] == "--", args)
        check("sender prompt: name hint, folder prefix, message", '"my-proj-7"' in args[-1]
              and '"my-proj"' in args[-1] and "BEGIN\nTitle: T\nMode: autonomous\nEND" in args[-1], args[-1])
        rc, out = deliver("none")
        check("deliver: NOSEND gives exit 4", rc == 4 and "did not send" in out, out)
        check("default message is an autonomous chain start", "Mode: autonomous" in json.load(open(argsf))[-1]
              and "Chain: 1" in json.load(open(argsf))[-1], "")
        rc, out = run(proj, "--deliver-pid", "999")
        check("deliver: unknown pid gives exit 4", rc == 4 and "no session state" in out, out)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
