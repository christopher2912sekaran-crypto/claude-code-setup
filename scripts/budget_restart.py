#!/usr/bin/env python3
"""Daily budget-reset restart (method A22): open a lead tab for a project after 00:00 UTC.

  budget_restart.py <root> [--quiet-min 15] [--prompt TEXT] [--dry-run] [--no-fallback]

Run it from an OS scheduler job a few minutes after 00:00 UTC (lines below); a
CronCreate inside a session dies with its tab. It does nothing (exit 3) when:
  - HANDOFF_STOP exists in <root> or in <root>/docs/handoffs/;
  - a transcript of <root>'s project (a session or its subagents) changed in the
    last --quiet-min minutes: a lead is still working.
Otherwise it opens one tab through the bridge (handoff_tab.py open) and, on
Windows with no bridge window, through open_tab.ps1 once.
The prompt goes into the new tab's input box; the extension does not send it
(brief Part C1), so the tab starts working when someone presses Enter or a
session messages it.

Exit: 0 opened (or would open, with --dry-run), 1 open failed, 2 no bridge window
and no fallback, 3 skipped.
Env: CC_CLAUDE_HOME overrides ~/.claude (tests).

Scheduler lines (00:05 UTC; convert to local time, e.g. 05:35 at UTC+05:30):
  Windows: schtasks /Create /SC DAILY /ST 05:35 /TN "Claude budget restart <name>"
           /TR "\"C:\\Python314\\python.exe\" \"<cco>\\scripts\\budget_restart.py\" \"<root>\""
  cron (UTC clock): 5 0 * * * python3 <cco>/scripts/budget_restart.py <root> >> /tmp/cc_restart.log 2>&1
"""
import argparse
import datetime as dt
import glob
import os
import re
import subprocess
import sys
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


def default_prompt():
    day = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    return ("Title: Restart %s - daily budget reset\n"
            "Read the newest lead note in docs/handoffs/ and continue its Next section; "
            "follow \"Receiving a handoff\" in the session-handoff skill. Chain: 1." % day)


def log(msg):
    print("%s budget_restart: %s" % (dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), msg), flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Daily budget-reset restart (A22)")
    ap.add_argument("root")
    ap.add_argument("--quiet-min", type=float, default=15)
    ap.add_argument("--prompt")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-fallback", action="store_true")
    a = ap.parse_args(argv)
    root = os.path.abspath(a.root)
    if not os.path.isdir(root):
        log("no such folder: " + root)
        return 1

    s = stop_file(root)
    if s:
        log("skipped: " + s)
        return 3
    t, p = newest_transcript(root)
    age = time.time() - t
    if p and age < a.quiet_min * 60:
        log("skipped: a session is active (%s changed %.0f s ago)" % (os.path.basename(p), age))
        return 3

    prompt = a.prompt or default_prompt()
    tab = [sys.executable, os.path.join(HERE, "handoff_tab.py"), "open", root, "--prompt", prompt]
    if a.dry_run:
        log("would open a tab in " + root)
        return 0
    rc = subprocess.call(tab)
    if rc == 0:
        log("opened a tab in %s; the prompt waits in its input box" % root)
        return 0
    if rc != 2:
        log("handoff_tab open failed (exit %d)" % rc)
        return 1
    if a.no_fallback or os.name != "nt":
        log("no bridge window for " + root)
        return 2
    ps1 = os.path.join(HERE, "open_tab.ps1")
    rc = subprocess.call(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1,
                          "-Folder", os.path.basename(root)])
    log("open_tab.ps1 exit %d" % rc)
    return 0 if rc == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
