#!/usr/bin/env python3
"""Client for the handoff bridge VS Code extension (method A11).

  handoff_tab.py open <root> [--prompt TEXT]
  handoff_tab.py close <root> <title> [--delay-ms 8000]
  handoff_tab.py close-self <root>          titles from this session's transcript
  handoff_tab.py windows                    live bridge windows
  handoff_tab.py wait-new <root> [--timeout 600]

Exit codes: 0 ok, 1 failed or timed out, 2 no live bridge window for <root>
(fall back to open_tab.ps1). Run wait-new in the background.

wait-new watches ~/.claude/sessions/<pid>.json for a session whose cwd equals
<root> (case-insensitive) that started at most 15 s before the call. It never
opens the .key files there. It prints pid and id, and the name only when
nameSource is "hook" (other names differ from what ListAgents shows).

Env: CC_CLAUDE_HOME overrides ~/.claude (tests).
"""
import argparse
import glob
import json
import os
import re
import sys
import time
import uuid

HOME = os.environ.get("CC_CLAUDE_HOME") or os.path.join(os.path.expanduser("~"), ".claude")
BRIDGE = os.path.join(HOME, "handoff_bridge")
STALE_S = 10        # a heartbeat older than this is a dead window
CLAIM_S = 10        # a live window claims within ~0.7 s; give it 10
RESULT_S = 20
EARLY_S = 15        # wait-new accepts sessions started this long before the call


def norm(p):
    return os.path.abspath(p).replace("\\", "/").rstrip("/").lower()


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def live_windows():
    now = time.time() * 1000
    out = []
    for f in glob.glob(os.path.join(BRIDGE, "windows", "*.json")):
        w = read_json(f)
        if isinstance(w, dict) and now - w.get("ts", 0) <= STALE_S * 1000:
            out.append(w)
    return out


def windows_for(root, tries=3):
    # A heartbeat can be unreadable for a moment while the bridge replaces it.
    r = norm(root)
    for i in range(tries):
        ws = [w for w in live_windows() if r in {norm(x) for x in w.get("roots") or []}]
        if ws or i == tries - 1:
            return ws
        time.sleep(0.3)


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f)
    os.replace(tmp, path)


def request(root, op, **fields):
    """Send one request; return the result dict, or None if no window claimed it."""
    if not windows_for(root):
        return None
    rid = uuid.uuid4().hex
    req = {"op": op, "root": root, "ts": int(time.time() * 1000)}
    req.update({k: v for k, v in fields.items() if v is not None})
    write_json(os.path.join(BRIDGE, "requests", rid + ".json"), req)
    pending = os.path.join(BRIDGE, "requests", rid + ".json")
    result = os.path.join(BRIDGE, "results", rid + ".json")
    end_claim = time.time() + CLAIM_S
    while os.path.exists(pending):
        if time.time() > end_claim:
            try:
                os.remove(pending)
                return None
            except OSError:
                break       # claimed just now
        time.sleep(0.2)
    end = time.time() + RESULT_S
    while time.time() < end:
        res = read_json(result)
        if res is not None:
            return res
        time.sleep(0.2)
    return {"ok": False, "error": "claimed but no result within %d s" % RESULT_S}


def report(res):
    if res is None:
        print("no bridge window for this root; fall back to open_tab.ps1")
        return 2
    print(json.dumps(res))
    return 0 if res.get("ok") else 1


def transcript_titles(session_id, root):
    """Return [custom title, ai title] (each may be None) from the transcript."""
    proj = re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(root))
    cands = [os.path.join(HOME, "projects", proj, session_id + ".jsonl")]
    cands += glob.glob(os.path.join(HOME, "projects", "*", session_id + ".jsonl"))
    custom = ai = None
    for path in cands:
        if not os.path.isfile(path):
            continue
        with open(path, "rb") as f:
            for line in f:
                if b"-title" not in line:
                    continue
                try:
                    obj = json.loads(line)
                except ValueError:
                    continue
                if obj.get("type") == "custom-title" and obj.get("customTitle"):
                    custom = obj["customTitle"]
                elif obj.get("type") == "ai-title" and obj.get("aiTitle"):
                    ai = obj["aiTitle"]
        break
    return custom, ai


def cmd_close_self(a):
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not sid:
        print("CLAUDE_CODE_SESSION_ID is not set")
        return 1
    titles = [t for t in transcript_titles(sid, a.root) if t]
    if not titles:
        print("no title found in this session's transcript")
        return 1
    res = None
    for t in titles:
        res = request(a.root, "close", title=t, delayMs=a.delay_ms)
        if res is None or res.get("ok"):
            break
    return report(res)


def cmd_wait_new(a):
    start = time.time()
    since = (start - EARLY_S) * 1000
    r = norm(a.root)
    while time.time() - start < a.timeout:
        for f in glob.glob(os.path.join(HOME, "sessions", "*.json")):
            s = read_json(f)
            if not isinstance(s, dict) or not s.get("cwd"):
                continue
            if norm(s["cwd"]) == r and s.get("startedAt", 0) >= since:
                line = "pid=%s id=%s" % (s.get("pid", os.path.basename(f)[:-5]), s.get("sessionId", "?"))
                if s.get("nameSource") == "hook" and s.get("name"):
                    line += " name=%s" % s["name"]
                print(line)
                return 0
        time.sleep(a.interval)
    print("no new session in %s within %d s" % (a.root, a.timeout))
    return 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("open"); p.add_argument("root"); p.add_argument("--prompt")
    p = sub.add_parser("close"); p.add_argument("root"); p.add_argument("title")
    p.add_argument("--delay-ms", type=int, default=8000)
    p = sub.add_parser("close-self"); p.add_argument("root")
    p.add_argument("--delay-ms", type=int, default=8000)
    sub.add_parser("windows")
    p = sub.add_parser("wait-new"); p.add_argument("root")
    p.add_argument("--timeout", type=int, default=600)
    p.add_argument("--interval", type=float, default=2.0)
    a = ap.parse_args(argv)

    if a.cmd == "open":
        return report(request(a.root, "open", prompt=a.prompt))
    if a.cmd == "close":
        return report(request(a.root, "close", title=a.title, delayMs=a.delay_ms))
    if a.cmd == "close-self":
        return cmd_close_self(a)
    if a.cmd == "windows":
        ws = live_windows()
        for w in ws:
            print(json.dumps({k: w.get(k) for k in ("pid", "roots", "tabs")}))
        return 0 if ws else 2
    return cmd_wait_new(a)


if __name__ == "__main__":
    sys.exit(main())
