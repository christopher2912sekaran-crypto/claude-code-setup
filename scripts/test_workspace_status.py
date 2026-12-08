#!/usr/bin/env python3
"""Self-test for scripts/workspace_status.py. Prints PASS/FAIL; exit 1 on FAIL.
Usage: python scripts/test_workspace_status.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WS = os.path.join(ROOT, "scripts", "workspace_status.py")
FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + str(detail)))
    if not cond:
        FAILS.append(name)


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return path


def run(*args):
    r = subprocess.run([sys.executable, WS] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def git(repo, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    subprocess.run(["git", "-C", repo] + list(args), capture_output=True, env=env, check=True)


BOARD = """# Effort: shop

Status: signed off 2026-12-01
Freeze: none

## Members
| Folder | Remote | Branch | Role | Lead notes | Mode |
|---|---|---|---|---|---|
| ../../api | origin | main | backend, owns API | docs/handoffs | chain |
| ../../web | origin | main | frontend | docs/handoffs | chain |
| ../../old | origin | main | retired | docs/handoffs | done |

## Contracts
| Contract | Owner | Doc | Users |
|---|---|---|---|
| orders API | api | docs/api.md | web |

## Effort rules
- one review per feature

## Board
| # | Item | Owner | Needs | Status | Live session |
|---|---|---|---|---|---|
| 1 | Orders endpoint | api | - | done | - |
| 2 | Orders page | web | #1 | todo | - |
| 3 | Refunds endpoint | api | user | todo | - |
| 4 | Refund page | web | #3 | todo | - |
| 5 | Auth tokens | api | - | todo | - |
| 6 | Search box | web | - | doing | web-12 |

## Needs user
1. Pick a payment provider
2. (dropped 2026-12-02) Old question
3. Approve the refund rules
"""


def main():
    d = tempfile.mkdtemp(prefix="ws-test-")
    try:
        eff = os.path.join(d, "workspace", "shop")
        path = put(os.path.join(eff, "WORKSPACE.md"), BOARD)
        put(os.path.join(eff, "RESUME_LOG.md"), "# Resume log\n\n## 2026-12-01T09:00\nstarted\n## 2000-01-01\nold\n")
        for m in ("api", "web", "old"):
            os.makedirs(os.path.join(d, m))
        has_git = shutil.which("git") is not None
        if has_git:
            git(os.path.join(d, "api"), "init", "-q", "-b", "main")
            put(os.path.join(d, "api", "a.txt"), "x\n")
            git(os.path.join(d, "api"), "add", "a.txt")
            git(os.path.join(d, "api"), "commit", "-q", "-m", "add orders endpoint")
        put(os.path.join(d, "api", "docs", "handoffs", "2026-12-01-session-lead-9.md"),
            "# old\n## Needs user first\n- stale item\n")
        put(os.path.join(d, "api", "docs", "handoffs", "2026-12-02-session-lead-10.md"),
            "# Sprint 10\n## Needs user first\n- Rotate the staging key\n## Done\nBoard item #5: doing\nBoard item #1: done\n")

        rc, out, err = run("next", eff, "web")
        check("next: lowest ready todo (Needs only done rows)", rc == 0 and out.strip() == "#2 Orders page", out + err)
        rc, out, err = run("next", eff, "api")
        check("next: skips rows needing the user", out.strip() == "#5 Auth tokens", out)
        rc, out, err = run("next", eff, "nobody")
        check("next: none for unknown owner", out.strip() == "none", out)

        rc, out, err = run("status", path)
        check("status: exit 0", rc == 0, err)
        check("status: since = newest RESUME_LOG heading", "since 2026-12-01T09:00" in out, out)
        for part in ("Done since:", "Doing:", "Waiting on you:", "Next:"):
            check("status: has " + part, part in out, out)
        check("status: doing row with live session", "#6 Search box (web, live: web-12)" in out, out)
        check("status: open needs-user items, dropped hidden",
              "1. Pick a payment provider" in out and "3. Approve" in out and "Old question" not in out, out)
        check("status: newest lead note's needs only", "api: Rotate the staging key" in out and "stale item" not in out, out)
        check("status: board report differing from board", "#5 doing (reported by api)" in out
              and "#1 done (reported" not in out, out)
        check("status: busy member gets no next; idle one does", "web: #" not in out and "api: #5 Auth tokens" in out, out)
        check("status: done member skipped in next", "old:" not in out, out)
        if has_git:
            check("status: commits counted", "api: 1 commit, newest:" in out, out)
        rc, out, err = run("status", eff, "--since", "2099-01-01")
        check("status: --since honoured", "since 2099-01-01" in out and "commit" not in out, out)

        rc, out, err = run("check", eff)
        check("check: valid file passes", rc == 0 and "check: PASS" in out, out)
        put(path, BOARD.replace("| 5 | Auth", "| 4 | Auth").replace("3. Approve", "1. Approve")
            .replace("Freeze: none\n", "").replace("| api | - | done |", "| api | - | finished |") + "x" * 11000)
        rc, out, err = run("check", eff)
        check("check: catches reused numbers, bad status, no Freeze, size", rc == 1
              and "board numbers reused: [4]" in out and "Needs-user numbers reused: [1]" in out
              and "Freeze" in out and "status must be" in out and "move history" in out, out)

        repo = os.path.join(d, "wsrepo")
        os.makedirs(repo)
        rc, out, err = run("new", repo, "billing")
        made = os.path.join(repo, "billing", "WORKSPACE.md")
        check("new: creates effort from template", rc == 0 and os.path.isfile(made)
              and os.path.isfile(os.path.join(repo, "billing", "RESUME_LOG.md")), out + err)
        check("new: name filled in", os.path.isfile(made) and "# Effort: billing" in open(made, encoding="utf-8").read())
        rc, out, err = run("check", os.path.join(repo, "billing"))
        check("new: fresh template passes check", rc == 0, out)
        rc, out, err = run("new", repo, "billing")
        check("new: refuses existing", rc == 1 and "exists" in err, err)
        rc, out, err = run("new", repo, "../evil")
        check("new: refuses path-like names", rc == 2, rc)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
