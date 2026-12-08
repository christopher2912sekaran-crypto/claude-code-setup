#!/usr/bin/env python3
"""Away-mode hook (brief A20): Stop, PermissionRequest, PreToolUse(AskUserQuestion).

Only while the AWAY flag file exists (~/.claude/AWAY, or $CC_AWAY_FLAG): queues one
phone-sized mail per waiting session into <away dir>/outbox/<code>.json, where
<away dir> is $CC_AWAY_DIR or ~/.claude/away_mail (not 'away':
Windows names ignore case, so it would clash with the AWAY flag file). It never sends mail itself and never
blocks: always exits 0 with no output. scripts/away_mail.py sends the queue
(dry-run by default) and watches for the reply carrying the code.

Mail shape: headline of at most 10 words, at most 3 fact lines, "Needs you: <verb>".
Stop is mailed at most once per session per $CC_AWAY_QUIET_MIN minutes (default 30);
questions and permission requests always.
Standard library only; run as `python -I -S away_notify.py`. Errors: <temp>/cc_away.log.
"""
import json
import os
import secrets
import sys
import tempfile
import time

HOME = os.path.expanduser("~")
LOG = os.path.join(tempfile.gettempdir(), "cc_away.log")


def flag_path():
    return os.environ.get("CC_AWAY_FLAG") or os.path.join(HOME, ".claude", "AWAY")


def away_dir():
    return os.environ.get("CC_AWAY_DIR") or os.path.join(HOME, ".claude", "away_mail")


def clip(text, n):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 3] + "..."


def words(text, n):
    w = str(text).split()
    return " ".join(w[:n]) + (" ..." if len(w) > n else "")


def compose(p):
    """(headline, facts, needs) for a hook payload, or None to skip."""
    event = p.get("hook_event_name", "")
    folder = os.path.basename((p.get("cwd") or "").rstrip("/\\")) or "?"
    tool = p.get("tool_name", "")
    ti = p.get("tool_input") or {}
    if event == "PreToolUse" and tool == "AskUserQuestion":
        qs = ti.get("questions") or []
        q = qs[0] if qs else {}
        opts = [o.get("label", "") for o in q.get("options") or [] if isinstance(o, dict)]
        facts = ["Q: " + clip(q.get("question", "?"), 160)]
        if opts:
            facts.append("Options: " + clip(" / ".join(opts), 160))
        if len(qs) > 1:
            facts.append("%d more question(s) in the tab" % (len(qs) - 1))
        return words("%s asks: %s" % (folder, q.get("question", "a question")), 10), facts, "answer"
    if event == "PermissionRequest":
        what = ti.get("command") or ti.get("file_path") or ti.get("url") or ""
        facts = ["Tool: " + clip(tool or "?", 60)]
        if what:
            facts.append("On: " + clip(what, 120))
        return words("%s wants permission for %s" % (folder, tool or "a tool"), 10), facts, "approve or deny"
    if event == "Stop":
        if p.get("stop_hook_active"):
            return None
        return words("%s stopped and is waiting" % folder, 10), ["Folder: " + clip(p.get("cwd", "?"), 120)], "reply or resume"
    return None


def recently_mailed(d, session, minutes):
    path = os.path.join(d, "last_stop", "%s.txt" % "".join(c for c in session if c.isalnum() or c in "-_"))
    now = time.time()
    try:
        if now - os.path.getmtime(path) < minutes * 60:
            return True
    except OSError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(str(now))
    return False


def main():
    if not os.path.exists(flag_path()):
        return
    raw = sys.stdin.read()
    p = json.loads(raw) if raw.strip() else {}
    got = compose(p)
    if not got:
        return
    headline, facts, needs = got
    d = away_dir()
    session = p.get("session_id", "") or "unknown"
    if p.get("hook_event_name") == "Stop":
        try:
            quiet = float(os.environ.get("CC_AWAY_QUIET_MIN", "30"))
        except ValueError:
            quiet = 30.0
        if recently_mailed(d, session, quiet):
            return
    code = "R" + secrets.token_hex(3).upper()
    item = {
        "code": code,
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "event": p.get("hook_event_name", ""),
        "session_id": session,
        "cwd": p.get("cwd", ""),
        "headline": headline,
        "facts": facts[:3],
        "needs": needs,
    }
    out = os.path.join(d, "outbox")
    os.makedirs(out, exist_ok=True)
    tmp = os.path.join(out, code + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(item, f, indent=1)
    os.replace(tmp, os.path.join(out, code + ".json"))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never break the session
        try:
            with open(LOG, "a", encoding="utf-8") as f:
                f.write("%s %r\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), e))
        except OSError:
            pass
    sys.exit(0)
