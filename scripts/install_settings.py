#!/usr/bin/env python3
"""Register the method's hooks in the user-level ~/.claude/settings.json.

Idempotent: earlier entries for context_guard.py / session_title.py are
replaced, everything else in the file is kept. A timestamped backup is
written before any change. Hooks belong at user level only: a hook that is
also registered in a project runs twice.

--away also registers hooks/away_notify.py (A20) on Stop, PermissionRequest and
PreToolUse(AskUserQuestion); without it, an earlier away registration is removed.

Usage: python install_settings.py --python PY --cco DIR [--settings PATH] [--away] [--dry-run]
"""
import argparse
import json
import os
import shutil
import time

GUARD_MATCHER = "Read|Bash|Grep|Glob|WebFetch|Agent|Task|mcp__.*"
OURS = ("context_guard.py", "session_title.py", "away_notify.py")


def cmd(python, cco, script):
    return '"%s" -I -S "%s/hooks/%s"' % (python, cco, script)


def strip_ours(groups):
    kept = []
    for g in groups or []:
        hooks = [h for h in g.get("hooks", [])
                 if not any(o in h.get("command", "") for o in OURS)]
        if hooks:
            kept.append(dict(g, hooks=hooks))
    return kept


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--python", required=True)
    ap.add_argument("--cco", required=True)
    ap.add_argument("--settings", default=os.path.join(os.path.expanduser("~"), ".claude", "settings.json"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--away", action="store_true")
    a = ap.parse_args()
    py, cco = a.python.replace("\\", "/"), a.cco.replace("\\", "/").rstrip("/")

    settings = {}
    if os.path.isfile(a.settings):
        with open(a.settings, encoding="utf-8") as f:
            settings = json.load(f)
    hooks = settings.setdefault("hooks", {})

    post = strip_ours(hooks.get("PostToolUse"))
    post.append({"matcher": GUARD_MATCHER, "hooks": [
        {"type": "command", "command": cmd(py, cco, "context_guard.py"), "timeout": 15}]})
    hooks["PostToolUse"] = post

    ups = strip_ours(hooks.get("UserPromptSubmit"))
    ups.append({"hooks": [
        {"type": "command", "command": cmd(py, cco, "context_guard.py"), "timeout": 15},
        {"type": "command", "command": cmd(py, cco, "session_title.py"), "timeout": 15}]})
    hooks["UserPromptSubmit"] = ups

    away = {"type": "command", "command": cmd(py, cco, "away_notify.py"), "timeout": 10}
    for event, matcher in (("Stop", None), ("PermissionRequest", None), ("PreToolUse", "AskUserQuestion")):
        groups = strip_ours(hooks.get(event))
        if a.away:
            g = {"hooks": [dict(away)]}
            if matcher:
                g = {"matcher": matcher, "hooks": [dict(away)]}
            groups.append(g)
        if groups:
            hooks[event] = groups
        else:
            hooks.pop(event, None)

    out = json.dumps(settings, indent=2) + "\n"
    if a.dry_run:
        print(out)
        return
    if os.path.isfile(a.settings):
        backup = "%s.bak-%s" % (a.settings, time.strftime("%Y%m%d-%H%M%S"))
        shutil.copy2(a.settings, backup)
        print("backup: " + backup)
    os.makedirs(os.path.dirname(a.settings), exist_ok=True)
    with open(a.settings, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print("hooks registered in " + a.settings)


if __name__ == "__main__":
    main()
