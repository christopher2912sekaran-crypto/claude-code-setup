#!/usr/bin/env python3
"""Self-test for scripts/handoff_tab.py (and the bridge's label matching).

Uses a fake ~/.claude in a temp folder (CC_CLAUDE_HOME) and a thread that plays
one bridge window: it writes a heartbeat, claims requests for its root by
rename and writes results, like bridge/extension.js. Prints PASS/FAIL per
check; exit 1 on any FAIL.
Usage: python scripts/test_handoff_tab.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAB = os.path.join(ROOT, "scripts", "handoff_tab.py")
EXT = os.path.join(ROOT, "bridge", "extension.js")
FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + detail))
    if not cond:
        FAILS.append(name)


def run(home, *args, env=None):
    e = dict(os.environ, CC_CLAUDE_HOME=home)
    e.update(env or {})
    p = subprocess.run([sys.executable, "-I", TAB] + list(args), capture_output=True,
                       env=e, timeout=60)
    return p.returncode, p.stdout.decode().strip()


def put(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:   # atomic, like the bridge
        json.dump(obj, f)
    try:
        os.replace(path + ".tmp", path)
    except PermissionError:     # Windows: a reader has it open; the bridge also skips that beat
        pass


class FakeWindow(threading.Thread):
    def __init__(self, home, root, tabs):
        super().__init__(daemon=True)
        self.b = os.path.join(home, "handoff_bridge")
        self.root, self.tabs, self.seen, self.stop = root, tabs, [], False
        for d in ("windows", "requests", "claimed", "results"):
            os.makedirs(os.path.join(self.b, d), exist_ok=True)
        self.beat()

    def beat(self):
        put(os.path.join(self.b, "windows", "4242.json"),
            {"pid": 4242, "roots": [self.root], "tabs": self.tabs, "ts": int(time.time() * 1000)})

    def run(self):
        ticks = 0
        while not self.stop:
            ticks += 1
            if ticks % 5 == 0:
                self.beat()
            for n in os.listdir(os.path.join(self.b, "requests")):
                src = os.path.join(self.b, "requests", n)
                try:
                    with open(src, encoding="utf-8") as f:
                        req = json.load(f)
                except (OSError, ValueError):
                    continue
                if os.path.normcase(req.get("root", "")) != os.path.normcase(self.root):
                    continue
                os.replace(src, os.path.join(self.b, "claimed", n))
                self.seen.append(req)
                ok = req["op"] == "open" or req.get("title") in self.tabs
                put(os.path.join(self.b, "results", n), {"ok": ok, "op": req["op"], "pid": 4242})
            time.sleep(0.1)


def test_no_bridge(home, root):
    rc, out = run(home, "open", root)
    check("open without bridge exits 2", rc == 2, out)
    rc, _ = run(home, "windows")
    check("windows without bridge exits 2", rc == 2)


def test_bridge(home, root):
    w = FakeWindow(home, root, ["Sprint 2 - bridge", "Sprint 3 - metrics"])
    w.start()
    try:
        rc, out = run(home, "windows")
        check("windows lists the live window", rc == 0 and "4242" in out, out)
        rc, out = run(home, "open", root.upper(), "--prompt", "hi")
        check("open is claimed (root case-insensitive)", rc == 0 and '"ok": true' in out, out)
        check("open carries the prompt", w.seen and w.seen[-1].get("prompt") == "hi")
        rc, out = run(home, "open", os.path.join(root, "other"))
        check("open for another root exits 2", rc == 2, out)
        rc, out = run(home, "close", root, "Sprint 3 - metrics")
        check("close sends title and delay", rc == 0 and w.seen[-1].get("delayMs") == 8000, out)
        rc, out = run(home, "close", root, "nope")
        check("close of an unknown tab exits 1", rc == 1, out)

        sid = "11111111-2222-3333-4444-555555555555"
        tdir = os.path.join(home, "projects", "x-proj")
        os.makedirs(tdir, exist_ok=True)
        with open(os.path.join(tdir, sid + ".jsonl"), "w", encoding="utf-8") as f:
            for rec in ({"type": "ai-title", "aiTitle": "Sprint 3 - metrics"},
                        {"type": "custom-title", "customTitle": "Old name"},
                        {"type": "custom-title", "customTitle": "Sprint 2 - bridge"}):
                f.write(json.dumps(rec) + "\n")
        rc, out = run(home, "close-self", root, env={"CLAUDE_CODE_SESSION_ID": sid})
        check("close-self uses the last custom title", rc == 0 and w.seen[-1].get("title") == "Sprint 2 - bridge", out)
        rc, out = run(home, "close-self", root, env={"CLAUDE_CODE_SESSION_ID": ""})
        check("close-self without session id exits 1", rc == 1, out)
    finally:
        w.stop = True
        w.join(2)
    # stale heartbeat: the window is dead
    put(os.path.join(home, "handoff_bridge", "windows", "4242.json"),
        {"pid": 4242, "roots": [root], "tabs": [], "ts": int(time.time() * 1000) - 60000})
    rc, out = run(home, "open", root)
    check("stale heartbeat counts as no bridge", rc == 2, out)


def test_wait_new(home, root):
    sdir = os.path.join(home, "sessions")
    now = int(time.time() * 1000)
    put(os.path.join(sdir, "100.json"), {"pid": 100, "cwd": root, "startedAt": now - 3600000,
                                         "sessionId": "old"})
    with open(os.path.join(sdir, "100.abc.key"), "w") as f:
        f.write("not json")
    rc, out = run(home, "wait-new", root, "--timeout", "2", "--interval", "0.2")
    check("wait-new ignores old sessions and times out", rc == 1, out)

    def later():
        time.sleep(1)
        put(os.path.join(sdir, "200.json"), {"pid": 200, "cwd": root.upper(), "sessionId": "new",
                                             "startedAt": int(time.time() * 1000),
                                             "name": "proj-49", "nameSource": "derived"})
    threading.Thread(target=later, daemon=True).start()
    rc, out = run(home, "wait-new", root, "--timeout", "10", "--interval", "0.2")
    check("wait-new finds the new session", rc == 0 and "pid=200 id=new" in out, out)
    check("wait-new hides a non-hook name", "name=" not in out, out)
    put(os.path.join(sdir, "200.json"), {"pid": 200, "cwd": root, "sessionId": "new",
                                         "startedAt": int(time.time() * 1000),
                                         "name": "Sprint 3 - x", "nameSource": "hook"})
    rc, out = run(home, "wait-new", root, "--timeout", "5", "--interval", "0.2")
    check("wait-new prints a hook name", "name=Sprint 3 - x" in out, out)


def test_label_match():
    node = shutil.which("node")
    if not node:
        print("SKIP label matching (no node)")
        return
    js = ("const M=require('module');const o=M._load;M._load=function(r,...a){"
          "return r==='vscode'?{}:o.call(this,r,...a)};"
          "const {labelMatches:m}=require(process.argv[1]);"
          "console.log(JSON.stringify([m('Sprint 2 - bridge','Sprint 2 - bridge'),"
          "m('Sprint 2 - Tier 2 handoff...','Sprint 2 - Tier 2 handoff bridge'),"
          "m('Sprint...','Sprint 2 - x'),m('Sprint 3 - x...','Sprint 2 - x'),m('Sprint','Sprint 2')]))")
    p = subprocess.run([node, "-e", js, EXT], capture_output=True, timeout=30)
    out = p.stdout.decode().strip()
    check("bridge label matching", out == "[true,true,false,false,false]", out + p.stderr.decode()[-200:])


def main():
    tmp = tempfile.mkdtemp(prefix="cc_tab_test_")
    try:
        root = os.path.join(tmp, "proj")
        os.makedirs(root)
        home = os.path.join(tmp, "claude")
        test_no_bridge(home, root)
        test_bridge(home, root)
        test_wait_new(home, root)
        test_label_match()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
