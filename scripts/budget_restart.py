#!/usr/bin/env python3
"""Daily budget-reset restart (method A22): open a lead tab for a project after 00:00 UTC.

  budget_restart.py <root> [--quiet-min 15] [--message TEXT] [--dry-run] [--no-fallback]
  budget_restart.py <root> --deliver-pid PID     only step 3, for a tab already open

Run it from an OS scheduler job a few minutes after 00:00 UTC (lines below); a
CronCreate inside a session dies with its tab. It does nothing (exit 3) when:
  - HANDOFF_STOP exists in <root> or in <root>/docs/handoffs/;
  - a transcript of <root>'s project (a session or its subagents) changed in the
    last --quiet-min minutes: a lead is still working.
Otherwise:
  1. opens one tab through the bridge (handoff_tab.py open), or on Windows with no
     bridge window through open_tab.ps1 once;
  2. waits for its session (handoff_tab.py wait-new, up to 10 min);
  3. starts it: a prompt in the input box is never sent (brief C1), but a new tab
     acts on a cross-session message (C3). Messages need a sending session, so a
     short headless `claude -p` (haiku, ListAgents + SendMessage only) sends the
     restart message to the one idle peer that started in the last 10 min with
     the new session's name or the folder's name prefix. Then it checks that the
     session went busy.

Exit: 0 started (or would start, with --dry-run), 1 open failed, 2 no bridge window
and no fallback, 3 skipped, 4 tab opened but not started (rerun with --deliver-pid).
Env: CC_CLAUDE_HOME overrides ~/.claude (tests); CC_CLAUDE_CMD the claude command
(a .py path runs with this Python; tests).

Scheduler lines (00:05 UTC; convert to local time, e.g. 05:35 at UTC+05:30):
  Windows: schtasks /Create /SC DAILY /ST 05:35 /TN "Claude budget restart <name>"
           /TR "\"C:\\Python314\\python.exe\" \"<cco>\\scripts\\budget_restart.py\" \"<root>\""
  cron (UTC clock): 5 0 * * * python3 <cco>/scripts/budget_restart.py <root> >> /tmp/cc_restart.log 2>&1
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HOME = os.environ.get("CC_CLAUDE_HOME") or os.path.join(os.path.expanduser("~"), ".claude")
HERE = os.path.dirname(os.path.abspath(__file__))


def project_dirs(root):
    """Transcript folders for root: the exact munged name, else a case-insensitive match."""
    base = os.path.join(HOME, "projects")
    folder = re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(root))
    exact = os.path.join(base, folder)
    if os.path.isdir(exact):
        return [exact]
    return [d for d in glob.glob(os.path.join(base, "*")) if os.path.basename(d).lower() == folder.lower()]


def newest_transcript(root):
    """(mtime, path) of the newest .jsonl for root, sessions and subagents; (0, None) if none."""
    best = (0.0, None)
    for d in project_dirs(root):
        for p in glob.glob(os.path.join(d, "*.jsonl")) + glob.glob(os.path.join(d, "*", "subagents", "*.jsonl")):
            try:
                best = max(best, (os.path.getmtime(p), p))
            except OSError:
                pass
    return best


def stop_file(root):
    for p in (os.path.join(root, "HANDOFF_STOP"), os.path.join(root, "docs", "handoffs", "HANDOFF_STOP")):
        if os.path.exists(p):
            return p
    return None


def default_message():
    day = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    return ("Title: Restart %s - daily budget reset\n"
            "Mode: autonomous\n"
            "Chain: 1\n"
            "Read the newest lead note in docs/handoffs/ and continue its Next section; "
            "follow \"Receiving a handoff\" in the session-handoff skill." % day)


def read_state(pid):
    try:
        with open(os.path.join(HOME, "sessions", "%s.json" % pid), encoding="utf-8") as f:
            s = json.load(f)
        return s if isinstance(s, dict) else {}
    except (OSError, ValueError):
        return {}


def claude_cmd():
    c = os.environ.get("CC_CLAUDE_CMD") or shutil.which("claude") or "claude"
    return [sys.executable, c] if c.endswith(".py") else [c]


def sender_prompt(hint, prefix, message):
    return (
        "You are a one-shot message relay. Do exactly this, nothing else:\n"
        "1. Call ListAgents once.\n"
        "2. Among the peer sessions (not this one), find the ones that are idle, started at most 10 minutes "
        "ago, and whose name is exactly \"%s\" or starts with \"%s\" (case-insensitive).\n"
        "3. If exactly one matches, call SendMessage once: to = its name as listed (add its [ref] only if two "
        "rows share the name), message = the text between the BEGIN and END lines below, verbatim, without "
        "those two lines. Otherwise send nothing.\n"
        "4. Print one final line: SENT <name>, or NOSEND <reason>.\n"
        "BEGIN\n%s\nEND" % (hint, prefix, message))


def deliver(root, pid, message, sender_timeout=300, busy_wait=120):
    """Send message to the session with this pid; return 0 if it went busy, else 4."""
    st = read_state(pid)
    if not st:
        log("no session state for pid %s" % pid)
        return 4
    prefix = re.sub(r"[^a-z0-9]+", "-", os.path.basename(root).lower()).strip("-")
    hint = st.get("name") or prefix
    cmd = claude_cmd() + ["-p", "--model", "haiku", "--no-session-persistence",
                          "--allowedTools", "ListAgents,SendMessage", "--", sender_prompt(hint, prefix, message)]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=sender_timeout, cwd=tempfile.gettempdir())
    except (OSError, subprocess.TimeoutExpired) as e:
        log("sender failed: %s" % e)
        return 4
    out = p.stdout.decode("utf-8", "replace").strip()
    err = p.stderr.decode("utf-8", "replace").strip()
    last = out.splitlines()[-1] if out else "(no output; exit %d) %s" % (p.returncode, err[-300:])
    if not last.startswith("SENT"):
        log("sender did not send: " + last[:200])
        return 4
    log("sender: " + last[:200])
    end = time.time() + busy_wait
    while time.time() < end:
        st = read_state(pid)
        if st.get("status") == "busy" or st.get("nameSource") == "hook":
            log("session %s started" % pid)
            return 0
        time.sleep(2)
    log("message sent but session %s did not go busy within %d s" % (pid, busy_wait))
    return 4


def log(msg):
    print("%s budget_restart: %s" % (dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), msg), flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Daily budget-reset restart (A22)")
    ap.add_argument("root")
    ap.add_argument("--quiet-min", type=float, default=15)
    ap.add_argument("--message")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-fallback", action="store_true")
    ap.add_argument("--deliver-pid")
    ap.add_argument("--wait-timeout", type=int, default=600)
    a = ap.parse_args(argv)
    root = os.path.abspath(a.root)
    if not os.path.isdir(root):
        log("no such folder: " + root)
        return 1
    message = a.message or default_message()
    if a.deliver_pid:
        return deliver(root, a.deliver_pid, message)

    s = stop_file(root)
    if s:
        log("skipped: " + s)
        return 3
    t, p = newest_transcript(root)
    age = time.time() - t
    if p and age < a.quiet_min * 60:
        log("skipped: a session is active (%s changed %.0f s ago)" % (os.path.basename(p), age))
        return 3

    if a.dry_run:
        log("would open and start a tab in " + root)
        return 0
    tab = [sys.executable, os.path.join(HERE, "handoff_tab.py")]
    rc = subprocess.call(tab + ["open", root])   # no prompt: a later Enter must not start a second run
    if rc == 2 and not a.no_fallback and os.name == "nt":
        rc = subprocess.call(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                              os.path.join(HERE, "open_tab.ps1"), "-Folder", os.path.basename(root)])
        log("open_tab.ps1 exit %d" % rc)
        rc = 0 if rc == 0 else 1
    if rc == 2:
        log("no bridge window for " + root)
        return 2
    if rc != 0:
        log("opening the tab failed (exit %d)" % rc)
        return 1
    w = subprocess.run(tab + ["wait-new", root, "--timeout", str(a.wait_timeout)], capture_output=True)
    m = re.search(r"pid=(\d+)", w.stdout.decode("utf-8", "replace"))
    if w.returncode != 0 or not m:
        log("tab opened but no new session seen within %d s" % a.wait_timeout)
        return 4
    log("new session pid " + m.group(1))
    return deliver(root, m.group(1), message)


if __name__ == "__main__":
    sys.exit(main())
