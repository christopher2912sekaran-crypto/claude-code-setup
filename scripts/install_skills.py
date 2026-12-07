#!/usr/bin/env python3
"""Copy skills (and optionally agents) into ~/.claude, filling placeholders.

Each skill folder skills/<name>/ is copied whole (SKILL.md plus any helper
scripts beside it) to ~/.claude/skills/<name>/. In text files {{CCO_PATH}}
becomes the method repo's absolute path and {{PYTHON_PATH}} the interpreter.
Every file is written to <file>.new first and then moved into place, so a
failed copy never leaves a truncated skill.

Usage: python install_skills.py --cco DIR --python PY [--agents] [--dry-run] NAME...
"""
import argparse
import os
import sys


def fill(data, cco, py):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return data
    return text.replace("{{CCO_PATH}}", cco).replace("{{PYTHON_PATH}}", py).encode("utf-8")


def put(dst, data, dry):
    if dry:
        print("  would write " + dst)
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".new"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, dst)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cco", required=True)
    ap.add_argument("--python", required=True)
    ap.add_argument("--home", default=os.path.join(os.path.expanduser("~"), ".claude"))
    ap.add_argument("--agents", action="store_true", help="also install agents/*.md")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("names", nargs="+")
    a = ap.parse_args()
    cco = a.cco.replace("\\", "/").rstrip("/")
    py = a.python.replace("\\", "/")

    for name in a.names:
        src_root = os.path.join(cco, "skills", name)
        if not os.path.isfile(os.path.join(src_root, "SKILL.md")):
            sys.exit("no such skill: " + name)
        n = 0
        for dirpath, dirs, files in os.walk(src_root):
            dirs[:] = [d for d in dirs if d != "__pycache__"]
            for fn in files:
                src = os.path.join(dirpath, fn)
                rel = os.path.relpath(src, src_root)
                with open(src, "rb") as f:
                    data = fill(f.read(), cco, py)
                put(os.path.join(a.home, "skills", name, rel), data, a.dry_run)
                n += 1
        print("skill %-15s %d file(s)" % (name, n))

    if a.agents:
        for fn in sorted(os.listdir(os.path.join(cco, "agents"))):
            if fn.endswith(".md"):
                with open(os.path.join(cco, "agents", fn), "rb") as f:
                    data = fill(f.read(), cco, py)
                put(os.path.join(a.home, "agents", fn), data, a.dry_run)
        print("agents installed at user level")


if __name__ == "__main__":
    main()
