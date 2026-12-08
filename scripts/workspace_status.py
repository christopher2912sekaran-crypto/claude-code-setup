#!/usr/bin/env python3
"""Status of a multi-repo effort (brief A19, part D), read from files and git only.

Usage:
  workspace_status.py status <effort dir or WORKSPACE.md> [--since YYYY-MM-DD[THH:MM]]
      4-part digest: done since / doing / waiting on you / next.
      --since defaults to the newest "## <date>" heading in RESUME_LOG.md, else 24 h ago.
  workspace_status.py next <effort> <owner>
      The owner's next board row: its lowest `todo` row whose Needs is "-" or only done rows.
      Prints "#n <item>" or "none" (exit 0 either way).
  workspace_status.py check <effort>
      Format check: sections, member folders exist, unique board and Needs-user numbers,
      board items at most 2 lines (~200 chars), file size. Exit 1 on errors.
  workspace_status.py new <workspace repo dir> <effort name>
      Create <dir>/<effort>/ from templates/workspace-repo/effort/. Refuses if it exists.

Reads only: WORKSPACE.md, RESUME_LOG.md, each member's newest lead note, `git log`.
Writes only with `new`. Standard library only.
"""
import argparse
import datetime as dt
import glob
import os
import re
import shutil
import subprocess
import sys

CCO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(CCO, "templates", "workspace-repo", "effort")
SECTIONS = ("Members", "Contracts", "Effort rules", "Board", "Needs user")
MAX_BYTES = 10 * 1024
ITEM_CHARS = 200


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def effort_file(arg):
    return arg if arg.lower().endswith(".md") else os.path.join(arg, "WORKSPACE.md")


def sections(text):
    """{heading: [lines]} for '## ' headings."""
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            cur = m.group(1)
            out[cur] = []
        elif cur is not None:
            out[cur].append(line)
    return out


def table(lines):
    """Rows of a markdown table as dicts keyed by lower-case header."""
    rows, head = [], None
    for line in lines:
        s = line.strip()
        if not s.startswith("|"):
            if head and rows:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if head is None:
            head = [c.lower() for c in cells]
        elif all(re.fullmatch(r":?-+:?", c) for c in cells if c):
            continue
        else:
            cells += [""] * (len(head) - len(cells))
            rows.append(dict(zip(head, cells)))
    return rows


def field(text, name):
    m = re.search(r"^%s:\s*(.*)$" % re.escape(name), text, re.M)
    return m.group(1).strip() if m else ""


def needs_user(lines):
    """Open numbered items: (n, text). '(dropped' or '(seen' closes one."""
    out = []
    for line in lines:
        m = re.match(r"^\s*(\d+)\.\s+(.*)$", line)
        if m and not re.search(r"\((dropped|seen)\b", m.group(2), re.I):
            out.append((int(m.group(1)), m.group(2)))
    return out


def all_numbers(lines, pattern):
    return [int(m.group(1)) for m in (re.match(pattern, l) for l in lines) if m]


def load(path):
    text = read(path)
    sec = sections(text)
    return {
        "dir": os.path.dirname(os.path.abspath(path)),
        "text": text,
        "sec": sec,
        "status": field(text, "Status"),
        "freeze": field(text, "Freeze"),
        "members": table(sec.get("Members", [])),
        "board": table(sec.get("Board", [])),
        "needs": needs_user(sec.get("Needs user", [])),
    }


def num(row):
    m = re.match(r"#?(\d+)", row.get("#", ""))
    return int(m.group(1)) if m else None


def status_of(row):
    return row.get("status", "").strip().lower()


def ready(row, board):
    """A todo row whose Needs is '-' or only done rows."""
    if status_of(row) != "todo":
        return False
    needs = row.get("needs", "").strip()
    if needs in ("", "-"):
        return True
    done = {num(r) for r in board if status_of(r) == "done"}
    ids = re.findall(r"#?(\d+)", needs)
    words = re.sub(r"[#\d,\s]+", "", needs)
    return bool(ids) and not words and all(int(i) in done for i in ids)


def next_row(ws, owner):
    rows = [r for r in ws["board"] if r.get("owner", "").lower() == owner.lower() and ready(r, ws["board"])]
    rows.sort(key=lambda r: num(r) or 10 ** 9)
    return rows[0] if rows else None


def member_folder(ws, m):
    folder = m.get("folder", "")
    return folder if os.path.isabs(folder) else os.path.normpath(os.path.join(ws["dir"], folder))


def member_name(m):
    return os.path.basename(m.get("folder", "").rstrip("/\\")) or m.get("folder", "")


def lead_key(path):
    m = re.match(r"(\d{4}-\d{2}-\d{2})-session-lead-(\d+)\.md$", os.path.basename(path))
    return (m.group(1), int(m.group(2))) if m else ("", 0)


def newest_lead(folder, notes):
    paths = glob.glob(os.path.join(folder, notes or "docs/handoffs", "*-session-lead-*.md"))
    return max(paths, key=lead_key) if paths else None


def note_parts(path):
    """(needs-user bullets, board reports [(n, state)]) from a lead note."""
    text = read(path)
    sec = sections(text)
    needs = []
    for head, lines in sec.items():
        if head.lower().startswith("needs user"):
            needs = [l.strip()[2:].strip() for l in lines if l.strip().startswith(("- ", "* "))]
    reports = [(int(n), s.lower()) for n, s in
               re.findall(r"Board item #(\d+):\s*(done|doing|blocked)", text, re.I)]
    return needs, reports


def commits_since(folder, branch, since):
    if not os.path.isdir(os.path.join(folder, ".git")) and not os.path.isfile(os.path.join(folder, ".git")):
        return None
    cmd = ["git", "-C", folder, "log", "--oneline", "--since=" + since]
    if branch and branch != "-":
        cmd.append(branch)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode:
        return None
    return [l for l in r.stdout.splitlines() if l.strip()]


def default_since(ws):
    log = os.path.join(ws["dir"], "RESUME_LOG.md")
    if os.path.isfile(log):
        dates = re.findall(r"^##\s+(\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2})?)", read(log), re.M)
        if dates:
            return max(dates).replace(" ", "T")
    return (dt.datetime.now() - dt.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M")


def cmd_status(a):
    ws = load(effort_file(a.effort))
    since = a.since or default_since(ws)
    done, doing, waiting, nxt, apply = [], [], [], [], []
    for r in ws["board"]:
        st = status_of(r)
        if st == "doing":
            live = r.get("live session", "-") or "-"
            doing.append("#%s %s (%s, live: %s)" % (num(r), r.get("item", ""), r.get("owner", ""), live))
        elif st == "blocked":
            waiting.append("#%s blocked: %s (%s, needs %s)" % (num(r), r.get("item", ""), r.get("owner", ""), r.get("needs", "")))
    for n, t in ws["needs"]:
        waiting.append("%d. %s" % (n, t))
    board_state = {num(r): status_of(r) for r in ws["board"]}
    for m in ws["members"]:
        name, mode = member_name(m), m.get("mode", "").lower()
        folder = member_folder(ws, m)
        if not os.path.isdir(folder):
            waiting.append("member %s: folder missing (%s)" % (name, folder))
            continue
        cs = commits_since(folder, m.get("branch", ""), since)
        if cs:
            done.append("%s: %d commit%s, newest: %s" % (name, len(cs), "" if len(cs) == 1 else "s", cs[0]))
        lead = newest_lead(folder, m.get("lead notes", ""))
        if lead:
            needs, reports = note_parts(lead)
            for b in needs:
                if b.lower() not in ("none", "nothing", "-"):
                    waiting.append("%s: %s" % (name, b))
            for n, s in reports:
                if board_state.get(n) != s:
                    apply.append("#%d %s (reported by %s)" % (n, s, name))
        if mode in ("paused", "done"):
            continue
        busy = any(status_of(r) == "doing" and r.get("owner", "").lower() == name.lower() for r in ws["board"])
        if not busy:
            r = next_row(ws, name)
            nxt.append("%s: %s" % (name, "#%s %s" % (num(r), r.get("item", "")) if r else "no ready board row"))
    for r in ws["board"]:
        if status_of(r) == "done":
            done.append("#%s %s (%s)" % (num(r), r.get("item", ""), r.get("owner", "")))

    print("Effort: %s | Status: %s | Freeze: %s | since %s" % (
        os.path.basename(ws["dir"]), ws["status"] or "?", ws["freeze"] or "none", since))
    for title, items in (("Done since", done), ("Doing", doing), ("Waiting on you", waiting), ("Next", nxt)):
        print("%s:" % title)
        for i in items or ["none"]:
            print("  - " + i)
    if apply:
        print("Board updates to apply:")
        for i in apply:
            print("  - " + i)
    return 0


def cmd_next(a):
    ws = load(effort_file(a.effort))
    r = next_row(ws, a.owner)
    print("#%s %s" % (num(r), r.get("item", "")) if r else "none")
    return 0


def cmd_check(a):
    path = effort_file(a.effort)
    ws = load(path)
    errs, warns = [], []
    for s in SECTIONS:
        if s not in ws["sec"]:
            errs.append("missing section: ## %s" % s)
    if not ws["status"]:
        errs.append("missing Status: line")
    elif ws["status"].split()[0].lower() not in ("draft", "signed", "paused", "done"):
        errs.append("Status must be draft / signed off / paused / done, not %r" % ws["status"])
    if not field(ws["text"], "Freeze"):
        errs.append("missing Freeze: line (write 'Freeze: none')")
    for m in ws["members"]:
        if not os.path.isdir(member_folder(ws, m)):
            errs.append("member folder missing: %s" % m.get("folder"))
        if m.get("mode", "").lower() not in ("chain", "interactive", "paused", "done"):
            errs.append("member %s: mode must be chain|interactive|paused|done" % member_name(m))
    nums = [num(r) for r in ws["board"]]
    if None in nums:
        errs.append("board row without a number")
    dup = sorted({n for n in nums if n is not None and nums.count(n) > 1})
    if dup:
        errs.append("board numbers reused: %s" % dup)
    for r in ws["board"]:
        if len(r.get("item", "")) > ITEM_CHARS:
            warns.append("board #%s item over %d chars (keep to 2 lines)" % (num(r), ITEM_CHARS))
        if status_of(r) not in ("todo", "doing", "blocked", "done"):
            errs.append("board #%s: status must be todo|doing|blocked|done" % num(r))
    nu = all_numbers(ws["sec"].get("Needs user", []), r"^\s*(\d+)\.\s")
    dup = sorted({n for n in nu if nu.count(n) > 1})
    if dup:
        errs.append("Needs-user numbers reused: %s" % dup)
    size = os.path.getsize(path)
    if size > MAX_BYTES:
        warns.append("WORKSPACE.md is %d KB: move history to RESUME_LOG.md" % (size // 1024))
    for e in errs:
        print("ERROR " + e)
    for w in warns:
        print("WARN  " + w)
    print("check: %s (%d errors, %d warnings)" % ("FAIL" if errs else "PASS", len(errs), len(warns)))
    return 1 if errs else 0


def cmd_new(a):
    if not re.fullmatch(r"[A-Za-z0-9._-]+", a.name):
        print("effort name: letters, digits, . _ - only", file=sys.stderr)
        return 2
    dest = os.path.join(a.repo, a.name)
    if os.path.exists(dest):
        print("refusing: %s exists" % dest, file=sys.stderr)
        return 1
    shutil.copytree(TEMPLATE, dest)
    ws = os.path.join(dest, "WORKSPACE.md")
    text = read(ws).replace("{{EFFORT_NAME}}", a.name)
    with open(ws, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("created %s" % dest)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("status"); p.add_argument("effort"); p.add_argument("--since")
    p.set_defaults(fn=cmd_status)
    p = sub.add_parser("next"); p.add_argument("effort"); p.add_argument("owner"); p.set_defaults(fn=cmd_next)
    p = sub.add_parser("check"); p.add_argument("effort"); p.set_defaults(fn=cmd_check)
    p = sub.add_parser("new"); p.add_argument("repo"); p.add_argument("name"); p.set_defaults(fn=cmd_new)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
