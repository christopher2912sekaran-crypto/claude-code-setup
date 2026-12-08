#!/usr/bin/env python3
"""Self-test for hooks/away_notify.py and scripts/away_mail.py (A20). Nothing is mailed.
Prints PASS/FAIL; exit 1 on FAIL. Usage: python scripts/test_away.py
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(ROOT, "hooks", "away_notify.py")
MAIL = os.path.join(ROOT, "scripts", "away_mail.py")
FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + str(detail)))
    if not cond:
        FAILS.append(name)


def main():
    d = tempfile.mkdtemp(prefix="away-test-")
    flag = os.path.join(d, "AWAY")
    env = dict(os.environ, CC_AWAY_DIR=os.path.join(d, "away_mail"), CC_AWAY_FLAG=flag)
    for n in ("AWAY_MAIL_TO", "AWAY_SMTP_HOST", "AWAY_SMTP_USER", "AWAY_SMTP_PASSWORD", "AWAY_IMAP_HOST"):
        env.pop(n, None)
    outbox = os.path.join(d, "away_mail", "outbox")

    def hook(payload):
        r = subprocess.run([sys.executable, "-I", "-S", HOOK], input=json.dumps(payload),
                           capture_output=True, text=True, env=env)
        return r.returncode, r.stdout

    def mail(*args):
        r = subprocess.run([sys.executable, MAIL] + list(args), capture_output=True, text=True, env=env)
        return r.returncode, r.stdout, r.stderr

    def queued():
        out = []
        for p in sorted(glob.glob(os.path.join(outbox, "*.json"))):
            with open(p, encoding="utf-8") as f:
                out.append(json.load(f))
        return out

    ask = {"hook_event_name": "PreToolUse", "tool_name": "AskUserQuestion", "session_id": "s1",
           "cwd": "C:/work/shop-api", "tool_input": {"questions": [
               {"question": "Which payment provider should the checkout use for the first release of the shop?",
                "options": [{"label": "Stripe"}, {"label": "Adyen"}]}, {"question": "second?"}]}}
    stop = {"hook_event_name": "Stop", "session_id": "s2", "cwd": "C:/work/shop-web", "stop_hook_active": False}
    perm = {"hook_event_name": "PermissionRequest", "session_id": "s3", "cwd": "C:/work/shop-api",
            "tool_name": "Bash", "tool_input": {"command": "git push origin feature/x"}}
    try:
        rc, out = hook(ask)
        check("no AWAY flag: nothing queued, exit 0, silent", rc == 0 and out == "" and not queued(), queued())
        open(flag, "w").close()
        rc, out = hook(ask)
        q = queued()
        check("question queued", rc == 0 and out == "" and len(q) == 1, q)
        it = q[0] if q else {}
        check("headline at most 10 words (+ellipsis)", len(it.get("headline", "").replace(" ...", "").split()) <= 10, it)
        check("at most 3 facts; question, options, more count", 0 < len(it.get("facts", [])) <= 3
              and "Stripe / Adyen" in " ".join(it.get("facts", [])) and "1 more" in " ".join(it.get("facts", [])), it)
        check("needs verb and reply code", it.get("needs") == "answer" and it.get("code", "").startswith("R"), it)
        hook(perm)
        check("permission request queued with command", any("git push" in " ".join(x["facts"]) for x in queued()), queued())
        hook(stop)
        hook(stop)
        check("Stop mailed once per quiet window", sum(1 for x in queued() if x["event"] == "Stop") == 1, queued())
        hook(dict(stop, session_id="s4", stop_hook_active=True))
        check("stop_hook_active skipped", not any(x["session_id"] == "s4" for x in queued()))
        r = subprocess.run([sys.executable, "-I", "-S", HOOK], input="not json", capture_output=True, text=True, env=env)
        check("bad input: still exit 0", r.returncode == 0 and r.stdout == "", r.stdout)

        rc, out, err = mail("flush", "--send")
        check("--send without settings refused, nothing sent", rc == 3 and "AWAY_SMTP_HOST" in err
              and len(queued()) == 3, err)
        rc, out, err = mail("env")
        check("env prints names only", rc == 0 and "AWAY_MAIL_TO: not set" in out, out)
        code = it.get("code", "R000000")
        rc, out, err = mail("flush")
        sent = os.path.join(d, "away_mail", "sent", code + ".eml")
        check("dry-run flush writes .eml, empties outbox", rc == 0 and out.count("DRY-RUN") == 3
              and os.path.isfile(sent) and not queued(), out + err)
        body = open(sent, encoding="utf-8").read() if os.path.isfile(sent) else ""
        check("mail: code in subject, Needs you line, dry-run header",
              ("[%s]" % code) in body and "Needs you: answer" in body and "X-Dry-Run: yes" in body, body)

        replies = os.path.join(d, "inbox")
        os.makedirs(replies)
        rc, out, err = mail("serve", "--reply-dir", replies, "--once")
        check("serve: no reply yet", rc == 0 and "NO REPLY" in out, out + err)
        shutil.copy(sent, os.path.join(replies, "self-copy.eml"))
        rc, out, err = mail("serve", "--reply-dir", replies, "--once")
        check("serve: own notice in inbox (mail to self) is not a reply", rc == 0 and "NO REPLY" in out, out + err)
        with open(os.path.join(replies, "r.eml"), "w", encoding="utf-8") as f:
            f.write("From: me@example.invalid\nSubject: Re: [%s] shop-api asks\n\nStripe, and keep it test mode.\n\n"
                    "On Tue someone wrote:\n> Which payment provider\n" % code)
        rc, out, err = mail("serve", "--reply-dir", replies, "--once")
        check("serve: reply matched to session", rc == 0 and out.startswith("REPLY %s s1 C:/work/shop-api" % code), out + err)
        check("serve: reply text without quoted history", "Stripe, and keep it test mode." in out
              and "Which payment" not in out, out)
        saved = os.path.join(d, "away_mail", "replies", code + ".txt")
        check("serve: reply saved, item done", os.path.isfile(saved)
              and os.path.isfile(os.path.join(d, "away_mail", "done", code + ".json")), saved)
        os.remove(flag)
        rc, out, err = mail("serve", "--reply-dir", replies, "--once")
        check("serve: exits when AWAY flag removed", rc == 0 and "AWAY OFF" in out, out)
        rc, out, err = mail("serve")
        check("dry-run serve without --reply-dir refused", rc == 2, err)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
