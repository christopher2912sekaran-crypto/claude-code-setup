#!/usr/bin/env python3
"""Check what is staged before a commit.

Fails (exit 1) when the index holds files that must never be committed
(.env, venvs, node_modules, databases, logs, screenshots,
settings.local.json) or when added lines in the staged diff look like
secrets. A line ending in the comment `staged-check: ok` is skipped.

Usage (from the project root): python staged_check.py
"""
import re
import subprocess
import sys

FORBIDDEN = [
    (r"(^|/)\.env(\.(?!example$|sample$|template$)[^/]*)?$", ".env file"),
    (r"(^|/)\.?venv[^/]*/|(^|/)site-packages/", "virtualenv"),
    (r"(^|/)node_modules/", "node_modules"),
    (r"\.(db|sqlite|sqlite3|db3)(-journal|-wal|-shm)?$", "database"),
    (r"\.log$|(^|/)logs?/", "log"),
    (r"(^|/)screenshots?/|screenshot[^/]*\.(png|jpe?g|webp)$|(^|/)workspace/shots/", "screenshot"),
    (r"(^|/)settings\.local\.json$", "settings.local.json"),
]

SECRETS = [
    (r"password\s*[=:]", "password="),  # staged-check: ok
    (r"secret\s*[=:]", "secret="),  # staged-check: ok
    (r"token\s*[=:]", "token="),  # staged-check: ok
    (r"\bbearer\s+[A-Za-z0-9._~+/=-]{8,}", "bearer"),
    (r"authorization\s*:", "authorization:"),  # staged-check: ok
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "PRIVATE KEY"),
    (r"\bAKIA[0-9A-Z]{16}\b", "AWS key"),
    (r"\bpat_[A-Za-z0-9_]{10,}", "pat_ token"),
    (r"\bgh[pousr]_[A-Za-z0-9]{20,}", "GitHub token"),
]
ALLOW = "staged-check: ok"


def git(*args):
    p = subprocess.run(["git"] + list(args), capture_output=True)
    if p.returncode != 0:
        sys.stderr.write(p.stderr.decode("utf-8", "replace"))
        sys.exit(2)
    return p.stdout.decode("utf-8", "replace")


def main():
    files = [f for f in git("diff", "--cached", "--name-only", "-z").split("\0") if f]
    if not files:
        print("Nothing staged.")
        return 0

    problems = []
    for f in files:
        for pat, what in FORBIDDEN:
            if re.search(pat, f.replace("\\", "/"), re.I):
                problems.append("FORBIDDEN %s: %s" % (what, f))
                break

    diff = git("diff", "--cached", "-U0", "--no-color", "--no-ext-diff")
    current, line_no = None, 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else line[4:]
            continue
        if line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            line_no = int(m.group(1)) if m else 0
            continue
        if line.startswith("+"):
            text = line[1:]
            if ALLOW not in text:
                for pat, what in SECRETS:
                    if re.search(pat, text, re.I):
                        problems.append("SECRET? %s at %s:%d" % (what, current, line_no))
                        break
            line_no += 1

    print("Staged: %d file(s)" % len(files))
    if problems:
        for p in problems:
            print(p)
        print("FAIL: %d problem(s). Unstage or fix; mark a false positive with "
              "a trailing comment '%s'." % (len(problems), ALLOW))
        return 1
    print("PASS: no forbidden files, no secret-looking lines.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
