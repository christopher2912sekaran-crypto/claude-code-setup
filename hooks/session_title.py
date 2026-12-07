#!/usr/bin/env python3
"""Session title hook (UserPromptSubmit).

If the prompt has a line `Title: <name>` in its first 2000 characters (also
looked for in the 2000 characters after a <cross-session-message ...> opening
tag), it:

1. prints {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
   "sessionTitle": <title>}}, which renames the session straight away;
2. appends {"type": "custom-title", "sessionId": .., "customTitle": ..} to the
   transcript, only if the last custom-title there differs (for older
   extension versions);
3. sets `Live session: <title> (<YYYY-MM-DD HH:MM>)` under `## Live session`
   in the nearest docs/HANDOFF.md at or above cwd, never above the git top
   level, and only if that file exists.

Never blocks: always exits 0. Errors go to <temp>/cc_session_title.log.
Standard library only; run as `python -I -S session_title.py`.
"""
import json
import os
import re
import sys
import tempfile
import time

LOG_PATH = os.path.join(tempfile.gettempdir(), "cc_session_title.log")
WINDOW = 2000
MAX_TITLE = 120

TITLE_RE = re.compile(r"^[ \t>*_`#-]*Title:[ \t]*(.+?)[ \t]*$", re.M | re.I)
WRAPPER_RE = re.compile(r"<cross-session-message\b[^>]*>", re.I)
LIVE_HEADING_RE = re.compile(r"^##[ \t]+Live session[ \t]*(?=\r?$)", re.M | re.I)
LIVE_LINE_RE = re.compile(r"^Live session:[^\r\n]*", re.M)
NEXT_HEADING_RE = re.compile(r"^#{1,2}[ \t]", re.M)


def log(msg):
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except OSError:
        pass


def find_title(prompt):
    windows = [prompt[:WINDOW]]
    m = WRAPPER_RE.search(prompt)
    if m:
        windows.append(prompt[m.end():m.end() + WINDOW])
    for text in windows:
        t = TITLE_RE.search(text)
        if t:
            title = t.group(1).strip().strip("*_`\"'").strip()
            if title:
                return title[:MAX_TITLE]
    return None


def last_custom_title(path):
    last = None
    with open(path, "rb") as f:
        for line in f:
            if b'"custom-title"' not in line:
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            if obj.get("type") == "custom-title":
                last = obj.get("customTitle")
    return last


def append_custom_title(path, session_id, title):
    if not path or not os.path.isfile(path):
        return
    if last_custom_title(path) == title:
        return
    entry = json.dumps({"type": "custom-title", "sessionId": session_id,
                        "customTitle": title})
    with open(path, "rb+") as f:
        f.seek(0, os.SEEK_END)
        prefix = b""
        if f.tell() > 0:
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n":
                prefix = b"\n"
        f.write(prefix + entry.encode("utf-8") + b"\n")


def git_top(start):
    d = os.path.abspath(start)
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def find_handoff(cwd):
    top = git_top(cwd)
    d = os.path.abspath(cwd)
    while True:
        cand = os.path.join(d, "docs", "HANDOFF.md")
        if os.path.isfile(cand):
            return cand
        if top is None or os.path.normcase(d) == os.path.normcase(top):
            return None
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def update_handoff(path, title):
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    nl = "\r\n" if "\r\n" in text else "\n"
    line = "Live session: %s (%s)" % (title, time.strftime("%Y-%m-%d %H:%M"))

    head = LIVE_HEADING_RE.search(text)
    if head:
        nxt = NEXT_HEADING_RE.search(text, head.end())
        end = nxt.start() if nxt else len(text)
        section = text[head.end():end]
        lm = LIVE_LINE_RE.search(section)
        if lm:
            new_section = section[:lm.start()] + line + section[lm.end():]
        else:
            new_section = nl + nl + line + section
        new = text[:head.end()] + new_section + text[end:]
    else:
        sep = "" if text.endswith(("\n", "\r")) or not text else nl
        new = text + sep + nl + "## Live session" + nl + nl + line + nl

    if new != text:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(new)


def main():
    raw = sys.stdin.buffer.read().decode("utf-8", "replace")
    if not raw.strip():
        return
    payload = json.loads(raw)
    title = find_title(payload.get("prompt") or "")
    if not title:
        return

    sys.stdout.write(json.dumps({"hookSpecificOutput": {
        "hookEventName": "UserPromptSubmit", "sessionTitle": title}}))
    sys.stdout.flush()

    try:
        append_custom_title(payload.get("transcript_path"),
                            payload.get("session_id"), title)
    except Exception as exc:
        log("transcript: %r" % (exc,))
    try:
        handoff = find_handoff(payload.get("cwd") or os.getcwd())
        if handoff:
            update_handoff(handoff, title)
    except Exception as exc:
        log("handoff: %r" % (exc,))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        log("error: %r" % (exc,))
    sys.exit(0)
