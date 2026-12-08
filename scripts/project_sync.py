#!/usr/bin/env python3
"""Copy the method's per-project files into a project, or update them.

Used by the project-setup skill. Never overwrites a file the project has
changed: such files get a diff and a copy of the new template in
.claude/cco-incoming/ for the lead to merge by hand.

Copies (from this repo -> project):
  templates/CLAUDE.md          -> CLAUDE.md
  templates/docs/**            -> docs/**
  templates/workspace/**       -> workspace/**
  skills/<name>/** (not project-setup) -> .claude/skills/<name>/**
  agents/*.md                  -> .claude/agents/*.md

.claude/cco-copies.txt holds "<sha1> <path>" per copied file: the sha1 of
the template content last applied there. Per file:
  missing, never copied      -> copy                       (added)
  missing, copied before     -> leave out (project removed it)
  same as template           -> nothing                    (same)
  unchanged since last copy  -> replace with new template  (updated)
  otherwise (adapted / pre-existing) -> diff + cco-incoming (merge)
After merging by hand: project_sync.py <project> --mark-merged <path> ...

{{CCO_PATH}} and {{PYTHON_PATH}} in templates are filled in at copy time.
Usage: python project_sync.py <project_dir> [--python PATH] [--mark-merged PATH ...]
"""
import argparse
import difflib
import hashlib
import os
import re
import shutil
import sys

CCO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORD = ".claude/cco-copies.txt"
INCOMING = ".claude/cco-incoming"
PLACEHOLDER_RE = re.compile(r"\{\{[A-Z0-9_]+\}\}")
SKIP_SKILLS = {"project-setup", "method-improve", "session-attachments"}
DIFF_LINES = 80


def fwd(p):
    return p.replace("\\", "/")


def sha1(data):
    return hashlib.sha1(data).hexdigest()


def walk(src_root, dst_prefix):
    out = []
    for dirpath, _, names in os.walk(src_root):
        for n in sorted(names):
            src = os.path.join(dirpath, n)
            rel = fwd(os.path.relpath(src, src_root))
            out.append((src, dst_prefix + rel))
    return out


def copy_map():
    m = [(os.path.join(CCO, "templates", "CLAUDE.md"), "CLAUDE.md")]
    m += walk(os.path.join(CCO, "templates", "docs"), "docs/")
    m += walk(os.path.join(CCO, "templates", "workspace"), "workspace/")
    skills = os.path.join(CCO, "skills")
    for name in sorted(os.listdir(skills)):
        if name not in SKIP_SKILLS and os.path.isdir(os.path.join(skills, name)):
            m += walk(os.path.join(skills, name), ".claude/skills/%s/" % name)
    agents = os.path.join(CCO, "agents")
    for n in sorted(os.listdir(agents)):
        if n.endswith(".md"):
            m.append((os.path.join(agents, n), ".claude/agents/" + n))
    return m


def render(src, python):
    with open(src, "rb") as f:
        data = f.read()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    text = text.replace("{{CCO_PATH}}", fwd(CCO)).replace("{{PYTHON_PATH}}", fwd(python))
    return text.encode("utf-8")


def load_record(project):
    rec = {}
    path = os.path.join(project, RECORD)
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                parts = line.rstrip("\n").split(" ", 1)
                if len(parts) == 2:
                    rec[parts[1]] = parts[0]
    return rec


def save_record(project, rec):
    path = os.path.join(project, RECORD)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for rel in sorted(rec):
            f.write("%s %s\n" % (rec[rel], rel))


def write(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def prune(d, stop):
    """Remove empty folders from d up to (not including) stop."""
    while os.path.normcase(d) != os.path.normcase(stop) and os.path.isdir(d) and not os.listdir(d):
        os.rmdir(d)
        d = os.path.dirname(d)


def show_diff(rel, current, new):
    a = current.decode("utf-8", "replace").splitlines()
    b = new.decode("utf-8", "replace").splitlines()
    lines = list(difflib.unified_diff(a, b, "project/" + rel, "template/" + rel, lineterm="", n=2))
    for line in lines[:DIFF_LINES]:
        print("    " + line)
    if len(lines) > DIFF_LINES:
        print("    ... %d more diff lines; compare with %s/%s" % (len(lines) - DIFF_LINES, INCOMING, rel))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("project")
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--mark-merged", nargs="+", default=[], metavar="PATH")
    args = ap.parse_args()
    project = os.path.abspath(args.project)
    if not os.path.isdir(project):
        sys.exit("No such folder: " + project)

    rec = load_record(project)
    cmap = copy_map()
    by_rel = {rel: src for src, rel in cmap}

    if args.mark_merged:
        for rel in map(fwd, args.mark_merged):
            if rel not in by_rel:
                print("not a method file: " + rel)
                continue
            rec[rel] = sha1(render(by_rel[rel], args.python))
            inc = os.path.join(project, INCOMING, rel)
            if os.path.isfile(inc):
                os.remove(inc)
                prune(os.path.dirname(inc), os.path.join(project, ".claude"))
            print("marked merged: " + rel)
        save_record(project, rec)
        return

    result = {"added": [], "updated": [], "same": [], "merge": [], "removed-by-project": []}
    for src, rel in cmap:
        new = render(src, args.python)
        t_sha = sha1(new)
        dst = os.path.join(project, rel)
        if not os.path.exists(dst):
            if rel in rec:
                result["removed-by-project"].append(rel)
                continue
            write(dst, new)
            rec[rel] = t_sha
            result["added"].append(rel)
            continue
        with open(dst, "rb") as f:
            cur = f.read()
        d_sha = sha1(cur)
        if d_sha == t_sha:
            rec[rel] = t_sha
            result["same"].append(rel)
        elif rec.get(rel) == d_sha:
            write(dst, new)
            rec[rel] = t_sha
            result["updated"].append(rel)
        else:
            write(os.path.join(project, INCOMING, rel), new)
            result["merge"].append((rel, cur, new))
    save_record(project, rec)

    for key in ("added", "updated", "removed-by-project"):
        if result[key]:
            print("%s (%d):" % (key.upper(), len(result[key])))
            for rel in result[key]:
                print("  " + rel)
    print("SAME: %d file(s) already match the method." % len(result["same"]))
    if result["merge"]:
        print("MERGE NEEDED (%d): the project's file differs; nothing was overwritten." % len(result["merge"]))
        print("  New template copies are in %s/. Merge by hand, then run:" % INCOMING)
        print('  "%s" "%s" "%s" --mark-merged %s' % (fwd(sys.executable), fwd(os.path.abspath(__file__)),
                                                   fwd(project), " ".join(r for r, _, _ in result["merge"])))
        for rel, cur, new in result["merge"]:
            print("  --- " + rel)
            show_diff(rel, cur, new)

    left = {}
    for _, rel in cmap:
        p = os.path.join(project, rel)
        if os.path.isfile(p):
            with open(p, encoding="utf-8", errors="replace") as f:
                found = sorted(set(PLACEHOLDER_RE.findall(f.read())))
            if found:
                left[rel] = found
    if left:
        print("PLACEHOLDERS LEFT:")
        for rel, ph in left.items():
            print("  %s: %s" % (rel, ", ".join(ph)))
    print("Recorded %d file(s) in %s" % (len(rec), RECORD))


if __name__ == "__main__":
    main()
