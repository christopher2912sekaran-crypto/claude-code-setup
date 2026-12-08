#!/usr/bin/env python3
"""Self-test for scripts/share_file.py. Prints PASS/FAIL; exit 1 on FAIL.
Usage: python scripts/test_share_file.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SF = os.path.join(ROOT, "scripts", "share_file.py")
FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + str(detail)))
    if not cond:
        FAILS.append(name)


def put(path, data):
    with open(path, "wb") as f:
        f.write(data)
    return path


def main():
    d = tempfile.mkdtemp(prefix="sf-test-")
    share = os.path.join(d, "share")
    env = dict(os.environ, CC_SHARE=share, CLAUDE_CODE_SESSION_ID="sess-1")

    def run(*files):
        p = subprocess.run([sys.executable, "-I", SF] + list(files), env=env, capture_output=True)
        return p.returncode, p.stdout.decode(), p.stderr.decode()

    try:
        note = put(os.path.join(d, "note.md"), b"hello\n")
        png = put(os.path.join(d, "shot.png"), b"\x89PNG\r\n\x1a\n\0\0" + b"pass" + b"word = x")
        rc, out, err = run(note, png)
        lines = out.strip().splitlines()
        check("copies and prints Attachment lines", rc == 0 and len(lines) == 2
              and all(l.startswith("Attachment: ") for l in lines), out + err)
        got = lines[0][len("Attachment: "):] if lines else ""
        check("path under share/session", got.startswith(share.replace("\\", "/") + "/sess-1/")
              and got.endswith("-note.md") and os.path.isfile(got), got)
        check("binary not scanned for text", rc == 0, err)

        sec = put(os.path.join(d, "conf.txt"), b"ok\napi_tok" + b"en = abc123\n")
        rc, out, err = run(note, sec)
        check("secret line refused, nothing copied", rc == 1 and not out and "line 2" in err, out + err)
        allowed = put(os.path.join(d, "doc.txt"), b"tok" + b"en = <yours>  # staged-check: ok\n")
        rc, out, err = run(allowed)
        check("allow comment respected", rc == 0, err)
        env_file = put(os.path.join(d, ".env"), b"A=1\n")
        key = put(os.path.join(d, "server.pem"), b"x\n")
        rc, out, err = run(env_file)
        check(".env refused", rc == 1 and "file name" in err, err)
        rc, out, err = run(key)
        check("key file refused", rc == 1, err)
        gc = put(os.path.join(d, ".git-credentials"), b"x\n")
        rc, out, err = run(gc)
        check(".git-credentials refused", rc == 1 and "file name" in err, err)
        os.makedirs(os.path.join(d, "b"))
        note2 = put(os.path.join(d, "b", "note.md"), b"second\n")
        rc, out, err = run(note, note2)
        paths = [l[len("Attachment: "):] for l in out.strip().splitlines()]
        check("same name twice: two distinct copies", rc == 0 and len(set(paths)) == 2
              and all(os.path.isfile(x) for x in paths)
              and open(paths[1], "rb").read() == b"second\n", out + err)
        rc, out, err = run(os.path.join(d, "missing.txt"))
        check("missing file refused", rc == 1 and "not a file" in err, err)
        rc, out, err = run()
        check("no args: usage, exit 2", rc == 2, rc)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
